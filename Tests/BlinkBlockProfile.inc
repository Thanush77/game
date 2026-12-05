// SPDX-License-Identifier: GPL-2.0-or-later
// Optional bounded diagnostics. Counts are sampled Space-Saving estimates,
// not a complete execution trace, exact frequencies, or timing attribution.
// Guest execution is unchanged; captured memory is owned read-only input data.
#define PROFILE_SLOTS 64U
typedef struct {
    uint64_t address,samples,error,instructions,gpr[16],data_address;
    uint32_t flags,data_bytes,replayable;
    AdapterBlock block;
    uint8_t data[4096];
} AdapterProfileEntry;
typedef struct AdapterProfile {
    uint32_t random;
    uint64_t selected,completed,partial;
    AdapterProfileEntry entries[PROFILE_SLOTS];
} AdapterProfile;
static struct AdapterProfile *profile_create(void) { return calloc(1,sizeof(AdapterProfile)); }

static void profile_capture(uc_engine *uc,AdapterProfileEntry *entry,const AdapterBlock *block) {
    struct Machine *m=uc->machine;
    entry->block=*block;entry->address=block->address;
    entry->flags=get_flags(uc);
    for(unsigned i=0;i<16;i++)entry->gpr[i]=Read64(m->weg[i]);
    entry->replayable=1;entry->data_bytes=0;entry->data_address=0;
    uint64_t low=UINT64_MAX,high=0;
    for(unsigned i=0;i<block->count;i++) {
        const AdapterBlockOperation *op=&block->operations[i];u64 rde=op->decoded.op.rde;
        unsigned opcode=(unsigned)Mopcode(rde);
        if(!op->integer_kind) {
            if(i+1==block->count && block_terminal(rde))continue;
            entry->replayable=0;break;
        }
        bool to_reg=(op->integer_kind==INTEGER_MOV && opcode==0x8b) ||
            (op->integer_kind==INTEGER_ALU && (opcode&2)) ||
            (op->integer_kind==INTEGER_MOV_BYTE && opcode==0x8a) ||
            op->integer_kind==INTEGER_MOVZX_BYTE || op->integer_kind==INTEGER_MOVSX_BYTE ||
            op->integer_kind==INTEGER_IMUL32;
        bool store=op->integer_kind!=INTEGER_TEST &&
            !(op->integer_kind==INTEGER_ALU && ((opcode>>3)&7)==7) &&
            !(op->integer_kind==INTEGER_ALU_IMMEDIATE && ModrmReg(rde)==7);
        unsigned destination=to_reg ? RexrReg(rde) : RexbRm(rde);
        if(store && (to_reg || IsModrmRegister(rde)) && (destination==4 || destination==5)) {
            entry->replayable=0;break;
        }
        if(IsModrmRegister(rde))continue;
        if(!op->address_fast || op->address_rip || op->address_index>=0 ||
           (op->address_base!=4 && op->address_base!=5) || m->ss.base) { entry->replayable=0;break; }
        uint64_t address=entry->gpr[(unsigned)op->address_base]+(uint64_t)op->decoded.op.disp;
        unsigned bytes=(op->integer_kind==INTEGER_MOV_BYTE || op->integer_kind==INTEGER_MOVZX_BYTE ||
            op->integer_kind==INTEGER_MOVSX_BYTE) ? 1 : RegLog2(rde)==3 ? 8 : 4;
        if(!valid_range(address,bytes)) { entry->replayable=0;break; }
        if(address<low)low=address;if(address+bytes>high)high=address+bytes;
    }
    if(!entry->replayable || low==UINT64_MAX)return;
    if(high-low>sizeof(entry->data)) { entry->replayable=0;return; }
    for(uint64_t address=low;address<high;) {
        AdapterPage *page=find_page(uc,address);
        if(!page || !(page->permission&UC_PROT_READ)) { entry->replayable=0;return; }
        uint8_t *data=page_data(uc,page);
        if(!data) { entry->replayable=0;return; }
        size_t bytes=4096-(size_t)(address&4095);if(bytes>high-address)bytes=(size_t)(high-address);
        memcpy(entry->data+(address-low),data+(address&4095),bytes);address+=bytes;
    }
    entry->data_address=low;entry->data_bytes=(uint32_t)(high-low);
}
static AdapterProfileEntry *profile_begin(uc_engine *uc,const AdapterBlock *block) {
    AdapterProfile *profile=uc->profile;
    uint32_t value=profile->random ? profile->random : UINT32_C(0x875239ab);
    value^=value<<13;value^=value>>17;value^=value<<5;profile->random=value;
    if(value&1023U)return NULL;
    add_counter(&profile->selected,1);
    AdapterProfileEntry *minimum=&profile->entries[0];
    for(unsigned i=0;i<PROFILE_SLOTS;i++) {
        AdapterProfileEntry *entry=&profile->entries[i];
        if(entry->samples && entry->address==block->address && entry->block.bytes==block->bytes &&
           !memcmp(entry->block.original,block->original,block->bytes))return entry;
        if(entry->samples<minimum->samples)minimum=entry;
    }
    uint64_t error=minimum->samples;
    memset(minimum,0,sizeof(*minimum));minimum->samples=error;minimum->error=error;
    profile_capture(uc,minimum,block);return minimum;
}
static void profile_finish(uc_engine *uc,AdapterProfileEntry *entry,unsigned instructions,unsigned expected) {
    if(!entry)return;
    if(instructions!=expected) { add_counter(&uc->profile->partial,1);return; }
    add_counter(&entry->samples,1);add_counter(&entry->instructions,instructions);
    add_counter(&uc->profile->completed,1);
}
uc_err uc_blink_write_block_profile(const uc_engine *uc,FILE *output) {
    if(!uc || uc->magic!=ADAPTER_MAGIC)return UC_ERR_HANDLE;
    if(!output || uc->depth || uc->callback_depth)return UC_ERR_ARG;
    const AdapterProfile *profile=uc->profile;
    fprintf(output,"{\"schemaVersion\":1,\"samplingDenominator\":1024,\"selected\":%llu,\"completed\":%llu,\"partial\":%llu,\"blocks\":[",
        (unsigned long long)profile->selected,(unsigned long long)profile->completed,(unsigned long long)profile->partial);
    unsigned records=0;
    for(unsigned i=0;i<PROFILE_SLOTS;i++) {
        const AdapterProfileEntry *entry=&profile->entries[i];if(entry->samples<=entry->error)continue;
        if(records++)fputc(',',output);
        fprintf(output,"{\"address\":%llu,\"sampleEstimate\":%llu,\"sampleError\":%llu,\"observedInstructionsSinceAdmission\":%llu,\"replayable\":%s,\"flags\":%u,\"gpr\":[",
            (unsigned long long)entry->address,(unsigned long long)entry->samples,(unsigned long long)entry->error,
            (unsigned long long)entry->instructions,entry->replayable ? "true" : "false",entry->flags);
        for(unsigned j=0;j<16;j++)fprintf(output,"%s%llu",j ? "," : "",(unsigned long long)entry->gpr[j]);
        fputs("],\"code\":\"",output);
        for(unsigned j=0;j<entry->block.bytes;j++)fprintf(output,"%02x",entry->block.original[j]);
        fprintf(output,"\",\"dataAddress\":%llu,\"data\":\"",(unsigned long long)entry->data_address);
        for(unsigned j=0;j<entry->data_bytes;j++)fprintf(output,"%02x",entry->data[j]);
        fputs("\",\"operations\":[",output);
        for(unsigned j=0;j<entry->block.count;j++) {
            const AdapterBlockOperation *op=&entry->block.operations[j];u64 rde=op->decoded.op.rde;
            fprintf(output,"%s{\"opcode\":%u,\"kind\":%u,\"length\":%u,\"width\":%u,\"reg\":%u,\"rm\":%u,\"registerOperand\":%s,\"alu\":%u,\"base\":%d,\"index\":%d,\"displacement\":%lld,\"immediate\":%llu}",
                j ? "," : "",(unsigned)Mopcode(rde),op->integer_kind,op->decoded.length,1U<<RegLog2(rde),
                (unsigned)RexrReg(rde),(unsigned)RexbRm(rde),IsModrmRegister(rde) ? "true" : "false",(unsigned)ModrmReg(rde),
                op->address_base,op->address_index,(long long)op->decoded.op.disp,(unsigned long long)op->decoded.op.uimm0);
        }
        fputs("]}",output);
    }
    fputs("]}",output);return ferror(output) ? UC_ERR_RESOURCE : UC_ERR_OK;
}

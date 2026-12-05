// SPDX-License-Identifier: GPL-2.0-or-later
// Experimental signed AOT blocks, enabled explicitly before mapping. Byte
// matching preserves the original program/version. All VM views are checked
// owned DATA, borrowed only for this synchronous batch. No host code is emitted.
#include "AotBlockReplay.h"
// Cached page lookup; a page whose storage is not yet recorded takes the
// original path, which resolves it.
static bool aot_page(uc_engine *uc,uint64_t base,uint32_t *permission,uint8_t **data) {
    return cached_page(uc,base,permission,data);
}
#ifdef PC_JSNOW_SIGNED_BLOCKS
static bool signed_operand_page(const AdapterBlockOperation *op,const PCAotReplayState *state,uint64_t *page) {
    if(!op->memory_bytes || !op->address_fast || op->address_rip)return false;
    uint64_t address=(uint64_t)op->address_disp;
    if(op->address_base>=0)address+=state->reg[(unsigned)op->address_base];
    if(op->address_index>=0)address+=state->reg[(unsigned)op->address_index]<<op->address_scale;
    if((address>>47) || (address&4095)>4096-op->memory_bytes)return false;
    *page=address&~UINT64_C(4095);return true;
}
static bool signed_data_views(uc_engine *uc,const AdapterBlock *block,PCAotReplayState *state) {
    // Optional compiled blocks may use any GPR as a data pointer. RBP is
    // often a counter in optimized Windows code. Borrow actual operand pages,
    // not an assumed stack frame. Changed EAs still meet memory()'s bounds
    // on EVERY native operation; leaving a view publishes an exact prefix.
    bool memory=false;
    for(unsigned pass=0;pass<2 && !state->data;pass++)for(unsigned i=0;i<block->count;i++) {
        const AdapterBlockOperation *op=&block->operations[i];uint64_t page;uint32_t permission;uint8_t *data;
        if(!op->memory_bytes)continue;
        memory=true;
        if(!pass && !op->memory_write)continue;
        if(!signed_operand_page(op,state,&page) || !aot_page(uc,page,&permission,&data))continue;
        // A writable view must not modify executable bytes or cached code.
        // Executable/self-modifying data stays on the original checked path.
        if((permission&(UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC))!=(UC_PROT_READ|UC_PROT_WRITE))continue;
        if(page<=block->address+block->bytes-1 && page+4096>block->address)continue;
        state->data_address=page;state->data_bytes=4096;state->data=data;break;
    }
    for(unsigned i=0;i<block->count;i++) {
        const AdapterBlockOperation *op=&block->operations[i];uint64_t page;uint32_t permission;uint8_t *data;
        if(!op->memory_bytes)continue;
        memory=true;
        if(!signed_operand_page(op,state,&page) ||
           (state->data && page==state->data_address) || !aot_page(uc,page,&permission,&data) ||
           !(permission&UC_PROT_READ))continue;
        state->aux_address=page;state->aux_bytes=4096;state->aux=data;break;
    }
    return !memory || state->data || state->aux;
}
#endif
static unsigned execute_aot(uc_engine *uc,const AdapterBlock *block,uint64_t until,size_t budget,
                             uint64_t deadline,bool *deadline_reached) {
    *deadline_reached=false;
    if(!uc->aot_dispatch || block->count>budget || (until>=block->address && until-block->address<block->bytes))return 0;
    // block_for revalidates all current instruction bytes and recomputes this
    // match after any mutation. No registry scan on repeated decoded blocks.
    const PCAotReplayBlock *compiled=block->aot_compiled;
    if(!compiled || compiled->pointer_slot_count>1 || uc->machine->ss.base || uc->machine->ds.base)return 0;
    struct Machine *m=uc->machine;
    uint32_t accessed=UINT16_MAX,written=UINT16_MAX;bool writes_flags=true;
#ifdef PC_JSNOW_SIGNED_BLOCKS
    bool signed_entry=false;
#endif
#ifdef PC_JSNOW_SIGNED_BLOCKS
    // The original registry has no effects metadata and retains full transfer.
    // Optional entries describe actual emitted source, including partial exits.
    uintptr_t native_base=(uintptr_t)pc_jsnow_signed_blocks,native_entry=(uintptr_t)compiled;
    if(native_entry>=native_base && native_entry-native_base<sizeof(*compiled)*pc_jsnow_signed_block_count &&
       (native_entry-native_base)%sizeof(*compiled)==0) {
        const PCAotReplayEffects *effects=&pc_jsnow_signed_effects[(native_entry-native_base)/sizeof(*compiled)];
        signed_entry=true;
        accessed=effects->accessed_registers;written=effects->written_registers;writes_flags=effects->writes_flags!=0;
        if((accessed&written)!=written || !(accessed&(1U<<5)))abort();
    }
#endif
    PCAotReplayState state={.ip=(uint64_t)m->ip,.flags=get_flags(uc)};
    for(uint32_t mask=accessed;mask;mask&=mask-1) {
        unsigned i=(unsigned)__builtin_ctz(mask);state.reg[i]=Read64(m->weg[i]);
    }
#ifdef PC_JSNOW_SIGNED_BLOCKS
    if(signed_entry) {
        if(compiled->pointer_slot_count || !signed_data_views(uc,block,&state))return 0;
    } else {
#endif
    uint64_t primary=state.reg[5]&~UINT64_C(4095);bool memory=false;
    for(unsigned i=0;i<block->count;i++) {
        const AdapterBlockOperation *op=&block->operations[i];u64 rde=op->decoded.op.rde;
        if(!op->integer_kind) {
#ifdef PC_JSNOW_SIGNED_BLOCKS
            unsigned opcode=(unsigned)Mopcode(rde);
            if(conditional_branch(rde) || opcode==0x8d || (opcode>=0xb8 && opcode<=0xbf))continue;
            if(opcode!=0xc1 && opcode!=0xd1 && opcode!=0xd3) {
                if(i+1!=block->count || !block_terminal(rde))return 0;
                continue;
            }
#else
            if(i+1!=block->count || !block_terminal(rde))return 0;continue;
#endif
        }
        if(IsModrmRegister(rde))continue;
        if(!op->address_fast || op->address_rip)return 0;
        memory=true;
        if((op->address_base==4 || op->address_base==5) && op->address_index<0) {
            uint64_t address=state.reg[(unsigned)op->address_base]+(uint64_t)op->decoded.op.disp;
            unsigned bytes=RegLog2(rde)==3 ? 8 : 4;
            if((address&~UINT64_C(4095))!=primary || (address&4095)>4096-bytes)return 0;
        }
    }
    if(memory) {
        uint32_t permission;uint8_t *data;
        if(!aot_page(uc,primary,&permission,&data) ||
           (permission&(UC_PROT_READ|UC_PROT_WRITE))!=(UC_PROT_READ|UC_PROT_WRITE) ||
           primary==(block->address&~UINT64_C(4095)))return 0;
        state.data_address=primary;state.data_bytes=4096;state.data=data;
    }
    if(compiled->pointer_slot_count) {
        if(!state.data)return 0;
        int base=compiled->pointer_bases[0];if(base!=4 && base!=5)return 0;
        uint64_t address=state.reg[base]+(uint64_t)(int64_t)compiled->pointer_displacements[0];
        if(address<primary || address-primary>4088)return 0;
        uint64_t pointer=Read64(state.data+(address-primary)),secondary=pointer&~UINT64_C(4095);
        uint32_t permission;uint8_t *data;
        if(!aot_page(uc,secondary,&permission,&data) || !(permission&UC_PROT_READ))return 0;
        state.aux_address=secondary;state.aux_bytes=4096;state.aux=data;
    }
#ifdef PC_JSNOW_SIGNED_BLOCKS
    }
#endif
    if(!compiled->execute_batch)return 0;
    unsigned blocks=0,completed=0;
    do {
        unsigned remaining=(unsigned)budget-completed;
        unsigned quantum=uc->aot_chunked && remaining>1024 ? 1024 : remaining,chunk_blocks=0;
        unsigned count=compiled->execute_batch(&state,quantum,&chunk_blocks);
        if(count>quantum || count!=state.completed || chunk_blocks>count/block->count ||
           count-chunk_blocks*block->count>=block->count)abort(); // corrupt signed registry
        if(!count)break;
        completed+=count;blocks+=chunk_blocks;
        if(!uc->aot_chunked)break;
        // No guest callback or native provider occurs while these views are
        // borrowed. Current permissions/lifetimes cannot change concurrently.
        if(clock_us()>=deadline) { *deadline_reached=true;break; }
        if(state.ip!=block->address || count!=chunk_blocks*block->count)break;
    } while(block->count<=budget-completed);
    if(!completed)return 0;
    for(uint32_t mask=written;mask;mask&=mask-1) {
        unsigned i=(unsigned)__builtin_ctz(mask);Write64(m->weg[i],state.reg[i]);
    }
    if(writes_flags)set_flags(uc,state.flags);
    m->ip=state.ip;m->oplen=0;
    m->xedd=(struct XedDecodedInst *)&block->operations[block->count-1].decoded;
    add_counter(&uc->execution_stats.aot_dispatch_instructions,completed);
    add_counter(&uc->execution_stats.aot_dispatch_blocks,blocks);
    return completed;
}

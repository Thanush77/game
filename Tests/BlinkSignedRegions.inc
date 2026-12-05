// SPDX-License-Identifier: GPL-2.0-or-later
// Opt-in first-party connected-region dispatch. Register operations and checked
// borrowed reads only; no guest calls/stores/services occur in the native chunk.
#ifdef PC_JSNOW_SIGNED_REGIONS
static bool signed_region_views(uc_engine *uc,const PCJsnowSignedRegion *region,PCAotReplayState *state) {
    if(region->read_count>512 || (region->read_count && !region->reads))abort();
    // Probe only mapped readable pages, without reading operands or invoking
    // fault handlers. Addresses changed by earlier native operations remain
    // checked by memory() on EVERY actual read. A missing view returns the
    // exact completed prefix to the ordinary CPU; no substitute bytes exist.
    for(unsigned i=0;i<region->read_count && (!state->data || !state->aux);i++) {
        const PCJsnowRegionRead *read=&region->reads[i];
        if(read->base<-1 || read->base>15 || read->index<-1 || read->index>15 ||
           read->scale>3 || (read->bytes!=4 && read->bytes!=8))abort();
        uint64_t address=(uint64_t)read->displacement;
        if(read->rip_relative)address+=read->next_ip;
        else if(read->base>=0)address+=state->reg[(unsigned)read->base];
        if(read->index>=0)address+=state->reg[(unsigned)read->index]<<read->scale;
        if((address>>47) || (address&4095)>4096-read->bytes)continue;
        uint64_t page=address&~UINT64_C(4095);uint32_t permission=0;uint8_t *data=NULL;
        if(state->data && state->data_address==page)continue;
        if(!cached_page(uc,page,&permission,&data) || !(permission&UC_PROT_READ))continue;
        if(!state->data) {
            state->data=data;state->data_address=page;state->data_bytes=4096;
        } else {
            state->aux=data;state->aux_address=page;state->aux_bytes=4096;
        }
    }
    return !region->read_count || state->data || state->aux;
}
static unsigned execute_signed_region(uc_engine *uc,const AdapterBlock *block,
                                      uint64_t until,size_t budget,uint64_t deadline,bool *deadline_reached) {
    *deadline_reached=false;
    if(!uc->signed_regions || !uc->aot_dispatch || !budget || uc->machine->ss.base || uc->machine->ds.base)return 0;
    // Hook callbacks may change code, state or permissions. Preserve their
    // exact instruction boundaries by using the ordinary checked path.
    for(size_t h=0;h<uc->hook_count;h++)if(uc->hooks[h].type==UC_HOOK_CODE)return 0;
    for(size_t i=0;i<pc_jsnow_signed_region_count;i++) {
        const PCJsnowSignedRegion *region=&pc_jsnow_signed_regions[i];
        if(region->address!=block->address)continue;
        if(region->piece_count<2 || region->piece_count>8 || !region->execute)abort();
        bool valid=true;
        for(unsigned p=0;p<region->piece_count;p++) {
            const PCJsnowRegionPiece *piece=&region->pieces[p];
            uint32_t permission=0;uint8_t *bytes=NULL;
            if(!piece->code_bytes || piece->code_bytes>4096-(piece->address&4095) ||
               (until>=piece->address && until-piece->address<piece->code_bytes) ||
               !cached_page(uc,piece->address&~UINT64_C(4095),&permission,&bytes) ||
               (permission&(UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC))!=(UC_PROT_READ|UC_PROT_EXEC) ||
               !block_bytes_equal(piece->code,bytes+(piece->address&4095),piece->code_bytes)) {
                valid=false;break;
            }
        }
        if(!valid)continue;
        if(clock_us()>=deadline) { *deadline_reached=true;return 0; }
        struct Machine *m=uc->machine;
        PCAotReplayState state={.ip=(uint64_t)m->ip,.flags=get_flags(uc)};
        uint32_t accessed=region->effects.accessed_registers,written=region->effects.written_registers;
        if((accessed&written)!=written)abort();
        for(uint32_t mask=accessed;mask;mask&=mask-1) {
            unsigned r=(unsigned)__builtin_ctz(mask);state.reg[r]=Read64(m->weg[r]);
        }
        if(!signed_region_views(uc,region,&state))return 0;
        // Always return through the interpreter's <=1024-instruction deadline,
        // stop and cancellation checkpoint. No timer or observer is bypassed.
        unsigned quantum=budget>1024 ? 1024 : (unsigned)budget,blocks=0;
        unsigned count=region->execute(&state,quantum,&blocks);
        if(count>quantum || count!=state.completed || blocks>count)abort();
        if(!count)return 0;
        for(uint32_t mask=written;mask;mask&=mask-1) {
            unsigned r=(unsigned)__builtin_ctz(mask);Write64(m->weg[r],state.reg[r]);
        }
        if(region->effects.writes_flags)set_flags(uc,state.flags);
        m->ip=state.ip;m->oplen=0;
        add_counter(&uc->execution_stats.aot_dispatch_instructions,count);
        add_counter(&uc->execution_stats.aot_dispatch_blocks,blocks);
        add_counter(&uc->execution_stats.signed_region_instructions,count);
        add_counter(&uc->execution_stats.signed_region_entries,1);
        if(clock_us()>=deadline)*deadline_reached=true;
        return count;
    }
    return 0;
}
#endif

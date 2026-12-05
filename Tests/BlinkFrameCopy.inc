// SPDX-License-Identifier: GPL-2.0-or-later
// This signed handler specializes instruction semantics, not a game address
// or function. No guest initialization, validation, or branch is skipped.
static const uint8_t frame_copy_code[]={
    0x48,0x8b,0x45,0x00,0x48,0x8b,0x55,0x08,0x0f,0xb6,0x00,0x88,0x02,
    0x83,0x45,0x10,0x01,0x48,0x83,0x45,0x00,0x01,0x48,0x83,0x45,0x08,0x01,
    0x8b,0x45,0x10,0x8b,0x55,0x40,0x3b,0xc2,0x0f,0x82,0xd7,0xff,0xff,0xff};
// The decoded block is exactly this loop body (blocks stop here).
static bool frame_copy_prefix(const AdapterBlock *block,const uint8_t *bytes) {
    return block->count==11 && block->bytes==sizeof(frame_copy_code) && !memcmp(bytes,frame_copy_code,sizeof(frame_copy_code));
}
// A view can alias the frame through a different guest mapping. Compare host
// ranges, not just guest page identities, before coalescing frame updates.
static unsigned frame_copy_before_range(const uint8_t *view,const uint8_t *frame,unsigned span,unsigned bytes) {
    uintptr_t start=(uintptr_t)view,control=(uintptr_t)frame;
    if(start>=control) {
        if(start-control<span)return 0;
    } else if(control-start<bytes)bytes=(unsigned)(control-start);
    return bytes;
}
static bool frame_copy_overlaps(const uint8_t *a,unsigned na,const uint8_t *b,unsigned nb) {
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return x>=y ? x-y<nb : y-x<na;
}
#ifdef PC_BLINK_BULK_FRAME_COPY
static unsigned frame_copy_bulk(struct Machine *m,uint8_t *frame,uint8_t *source,uint8_t *destination,
                                uint64_t source_address,uint64_t destination_address,uint32_t count,
                                uint32_t limit,size_t budget,uint64_t loop_pc,const uint8_t *live_code) {
    size_t cycles=budget/11;
    unsigned readable=4096-(unsigned)(source_address&4095),writable=4096-(unsigned)(destination_address&4095);
    if(cycles>readable)cycles=readable;
    if(cycles>writable)cycles=writable;
    // This is a do-while loop. Even count>=limit performs one iteration;
    // UINT32_MAX wraps to zero before the unsigned exit comparison.
    uint32_t first=count+1U;
    if(first>=limit)cycles=1;
    else {
        uint64_t before_exit=(uint64_t)limit-first+1;
        if(cycles>before_exit)cycles=(size_t)before_exit;
    }
    cycles=frame_copy_before_range(source,frame,68,(unsigned)cycles);
    cycles=frame_copy_before_range(destination,frame,68,(unsigned)cycles);
    cycles=frame_copy_before_range(destination,live_code,sizeof(frame_copy_code),(unsigned)cycles);
    if(!cycles)return 0;
    uintptr_t src=(uintptr_t)source,dst=(uintptr_t)destination;
    if(dst>src && dst-src<cycles) {
        // Forward overlap propagates bytes; memmove's snapshot would differ.
        // The first distance bytes form a repeating seed. Grow that prefix
        // using disjoint copies, never reading an unwritten destination byte.
        size_t distance=(size_t)(dst-src);
        if(distance==1)memset(destination,*source,cycles);
        else {
            memcpy(destination,source,distance);
            size_t copied=distance;
            while(copied<cycles) {
                size_t bytes=cycles-copied;if(bytes>copied)bytes=copied;
                memcpy(destination+copied,destination,bytes);copied+=bytes;
            }
        }
    } else memmove(destination,source,cycles);
    count+=(uint32_t)cycles;
    Write64(frame,source_address+cycles);Write64(frame+8,destination_address+cycles);
    Write32(frame+16,count);
    Write64(m->weg[0],count);Write64(m->weg[2],limit);
    (void)integer_alu32(m,7,count,limit);
    m->ip=count<limit ? loop_pc : loop_pc+sizeof(frame_copy_code);
    return (unsigned)cycles*11;
}
#endif
static unsigned execute_frame_copy(uc_engine *uc,const AdapterBlock *block,uint64_t until,size_t budget) {
    const uint8_t *code=frame_copy_code;
    struct Machine *m=uc->machine;
    if(!uc->frame_copy || budget<11 || block->count!=11 || block->bytes!=sizeof(frame_copy_code) ||
       memcmp(block->original,code,sizeof(frame_copy_code)))return 0;
    add_counter(&uc->execution_stats.frame_copy_candidates,1);
    if(m->ss.base || m->ds.base ||
       (until>=block->address && until-block->address<sizeof(frame_copy_code)))return 0;
    uint64_t frame=Read64(m->weg[5]),frame_page=frame&~UINT64_C(4095);
    if((frame&4095)>4096-68)return 0;
    // Cached page lookups: in GTA's intro video this runs once per copied byte.
    uint32_t fperm,sperm,dperm,cperm;uint8_t *fpage,*s,*d,*cpage;
    if(!cached_page(uc,block->address&~UINT64_C(4095),&cperm,&cpage) || !(cperm&UC_PROT_EXEC))return 0;
    const uint8_t *live_code=cpage+(block->address&4095);
    if(!cached_page(uc,frame_page,&fperm,&fpage) ||
       (fperm&(UC_PROT_READ|UC_PROT_WRITE))!=(UC_PROT_READ|UC_PROT_WRITE))return 0;
    uint8_t *f=fpage+(frame&4095);
    // Alias mappings can make the control writes modify the running code even
    // when guest page numbers differ. That case needs per-instruction decoding.
    if(frame_copy_overlaps(f,68,live_code,sizeof(frame_copy_code)))return 0;
    uint64_t source=Read64(f),destination=Read64(f+8);
    if(!cached_page(uc,source&~UINT64_C(4095),&sperm,&s) || !(sperm&UC_PROT_READ) ||
       !cached_page(uc,destination&~UINT64_C(4095),&dperm,&d) ||
       (dperm&(UC_PROT_READ|UC_PROT_WRITE))!=(UC_PROT_READ|UC_PROT_WRITE))return 0;
    unsigned si=(unsigned)(source&4095),di=(unsigned)(destination&4095),completed=0;
    uint32_t count=Read32(f+16),limit=Read32(f+64);
#ifdef PC_BLINK_BULK_FRAME_COPY
    // Only the existing serialized, checked and fully decoded execution path
    // can enter here. No native callback or permission change occurs during
    // this bounded view; all intermediate frame stores are unobservable when
    // both copy ranges avoid the control frame. Fault/alias boundaries retain
    // ordinary stepping. The outer dispatcher still bounds deadline checks.
    completed=frame_copy_bulk(m,f,s+si,d+di,source,destination,count,limit,budget,block->address,live_code);
    if(completed)goto completed_batch;
#endif
    // Every native iteration is exactly eleven retired guest instructions.
    // Partial budgets or failed operand guards fall through to normal stepping
    // at the original RIP, preserving the exact prefix and fault position.
    do {
        if(!frame_copy_before_range(d+di,live_code,sizeof(frame_copy_code),1))break;
        // Stack-to-stack copies often share a page with the control frame.
        // Exclude the actual 68-byte frame on EVERY cycle, not the whole page.
        // A subsequent alias falls through before that cycle retires anything.
        bool control_alias=!frame_copy_before_range(s+si,f,68,1) || !frame_copy_before_range(d+di,f,68,1);
        if(control_alias) {
#ifdef PC_BLINK_ALIAS_FRAME_COPY
            // Preserve the original load/store order. A destination byte can
            // change either pointer, the counter or the limit. Reload each
            // control operand AFTER that store, exactly like the eleven x64
            // instructions. No intermediate operation can fault: all frame
            // cells and the single source/destination bytes are guarded above.
            uint8_t byte=s[si];d[di]=byte;
            Write32(f+16,Read32(f+16)+1U);
            Write64(f,Read64(f)+1U);Write64(f+8,Read64(f+8)+1U);
            count=Read32(f+16);limit=Read32(f+64);
            Write64(m->weg[0],count);Write64(m->weg[2],limit);
            (void)integer_alu32(m,7,count,limit);
            m->ip=count<limit ? block->address : block->address+sizeof(frame_copy_code);
            completed+=11;
            add_counter(&uc->execution_stats.frame_copy_control_alias_instructions,11);
            // The byte may have rewritten a pointer. Re-enter the checked
            // dispatcher before borrowing any pages for the next iteration.
            break;
#else
            add_counter(&uc->execution_stats.frame_copy_frame_alias_rejections,1);break;
#endif
        }
        // Deliberately forward, byte by byte: memmove differs when overlapping
        // destination follows source. Each byte is outside the control frame.
        d[di++]=s[si++];
        Write32(f+16,++count);Write64(f,++source);Write64(f+8,++destination);
        Write64(m->weg[0],count);Write64(m->weg[2],limit);
        (void)integer_alu32(m,7,count,limit);
        m->ip=count<limit ? block->address : block->address+sizeof(frame_copy_code);
        completed+=11;
    } while(m->ip==block->address && budget-completed>=11 && si<4096 && di<4096);
    if(!completed)return 0;
#ifdef PC_BLINK_BULK_FRAME_COPY
completed_batch:
#endif
    m->oplen=0;m->xedd=(struct XedDecodedInst *)&block->operations[10].decoded;
    add_counter(&uc->execution_stats.frame_copy_instructions,completed);
    add_counter(&uc->execution_stats.frame_copy_blocks,completed/11);
    return completed;
}

// SPDX-License-Identifier: GPL-2.0-or-later
// Signed, ordinary instruction semantics. No title/address/marker override.
// cmp qword [rax],r8; jne +6; <original match path>; inc rax; cmp rax,rcx; jb loop.
// The original success path is NEVER executed or replaced by this handler.
static const uint8_t memory_search_head[]={0x4c,0x39,0x00,0x75,0x06};
// The decoded block is exactly the comparison head (blocks stop here).
static bool memory_search_prefix(const AdapterBlock *block,const uint8_t *bytes) {
    return block->count==2 && block->bytes==sizeof(memory_search_head) &&
        !memcmp(bytes,memory_search_head,sizeof(memory_search_head));
}
static unsigned execute_memory_search(uc_engine *uc,const AdapterBlock *block,uint64_t until,size_t budget) {
    const uint8_t *head=memory_search_head;
    static const uint8_t tail[]={0x48,0xff,0xc0,0x48,0x3b,0xc1,0x72,0xed};
    if(!uc->memory_search || budget<5 || block->count!=2 || block->bytes!=sizeof(memory_search_head) ||
        memcmp(block->original,head,sizeof(memory_search_head)))return 0;
    add_counter(&uc->execution_stats.memory_search_candidates,1);
    struct Machine *m=uc->machine;
    if(m->ds.base || (block->address&4095)>4096-19 ||
       (until>=block->address && until-block->address<19))return 0;
    // block_for checked the current instruction's executable page. Re-read
    // BOTH paths' current code from that page; bytes are never cached, and the
    // page lookup cache is invalidated by every map/protect/unmap.
    uint32_t permission;uint8_t *code,*data;
    if(!cached_page(uc,block->address&~UINT64_C(4095),&permission,&code) || !(permission&UC_PROT_EXEC))return 0;
    code+=block->address&4095;
    if(memcmp(code,head,sizeof(memory_search_head)) || memcmp(code+11,tail,sizeof(tail)))return 0;
    // A code hook in any skipped instruction must retain ordinary delivery.
    for(size_t i=0;i<uc->hook_count;i++) {
        const AdapterHook *h=&uc->hooks[i];
        if((h->type&UC_HOOK_CODE) && (h->begin>h->end ||
           (h->begin<=block->address+18 && h->end>=block->address)))return 0;
    }
    uint64_t cursor=Read64(m->weg[0]),limit=Read64(m->weg[1]),key=Read64(m->weg[8]);
    if(cursor>=limit || (cursor&4095)>4096-8)return 0;
    if(!cached_page(uc,cursor&~UINT64_C(4095),&permission,&data) || !(permission&UC_PROT_READ))return 0;
    data+=cursor&4095;
    size_t cycles=budget/5,available=4096-(size_t)(cursor&4095)-7;
    if(cycles>available)cycles=available;
    if(cycles>limit-cursor)cycles=(size_t)(limit-cursor);
    size_t mismatches=0;
    while(mismatches<cycles) {
        // All eight bytes of EVERY skipped guest read lie in this currently
        // readable page. No read hooks/MMIO are supported by the adapter. The
        // low byte filters unequal qwords only; it cannot invent a match.
        const uint8_t *possible=memchr(data+mismatches,(uint8_t)key,cycles-mismatches);
        if(!possible) { mismatches=cycles;break; }
        mismatches=(size_t)(possible-data);
        if(Read64(possible)==key)break;
        mismatches++;
    }
    if(!mismatches)return 0;
    cursor+=mismatches;Write64(m->weg[0],cursor);
    // The last CMP overwrites all arithmetic flags changed by the preceding
    // CMP/INC. Reuse Blink's original signed 64-bit subtraction semantics.
    (void)Sub64(m,cursor,limit);
    m->ip=cursor<limit ? block->address : block->address+19;
    m->oplen=0;m->xedd=(struct XedDecodedInst *)&block->operations[1].decoded;
    unsigned retired=(unsigned)(5*mismatches);
    add_counter(&uc->execution_stats.memory_search_instructions,retired);
    add_counter(&uc->execution_stats.memory_search_blocks,mismatches);
    return retired;
}

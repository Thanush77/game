// SPDX-License-Identifier: GPL-2.0-or-later
// Link register-only backward control flow as decoded DATA. Code is already
// checked and nonwritable; no callback, data access or mapping change can occur
// here. Writable code and cold operations retain the ordinary checked runner.
// A chunk never crosses a caller budget or 1024-instruction time checkpoint.
// All five objects are separately owned allocations/locals. Restrict expresses
// that existing ownership contract to LLVM. Keep this loop separate from the
// outer setjmp runner so its register allocation is independent of fault exits.
static __attribute__((noinline)) unsigned jsnow_run_ir(struct Machine *restrict m,
    const AdapterBlock *restrict block,unsigned *restrict index,uint64_t *restrict ip,unsigned budget,
    uint64_t until,LazyFlags *restrict lazy) {
    unsigned i=*index,completed=0;
    bool observe_until=until>=block->address && until-block->address<=block->bytes;
    while(i<block->count && completed<budget) {
        const JSnowIROperation *op=&block->compact[i];
        if(!op->form || (observe_until && *ip==until))break;
        int handled=jsnow_execute_ir(m,op,lazy);
        if(!handled)break;
        completed++;
        if(handled==2) {
            *ip=m->ip;
            if(!(op->flags&JSNOW_IR_BACK_EDGE)) { i=UINT_MAX;break; }
            i=op->reserved;
        } else { *ip+=op->length;i++; }
    }
    *index=i;return completed;
}

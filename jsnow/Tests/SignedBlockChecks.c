// SPDX-License-Identifier: GPL-2.0-or-later
// Generated native routines versus the scalar reference CPU. Authored state;
// never a game launch, captured player state, or a performance qualification.
#include "../Compiler/SignedBlocks.h"
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DATA UINT64_C(0x200000000)
#define AUX (DATA+8192)
static const int regs[16]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
    UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,
    UC_X86_REG_R9,UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,
    UC_X86_REG_R14,UC_X86_REG_R15};
static uint32_t seed=0x4a2637d1;
static size_t active_block;
static unsigned active_trial,checks,cases,full,partial,guard_misses,live_native,nonframe_memory_native;
static unsigned guard_cases,pointer_register_native;
static uint32_t random32(void) { uint32_t x=seed;x^=x<<13;x^=x>>17;x^=x<<5;return seed=x; }
static uint64_t random64(void) { return ((uint64_t)random32()<<32)|random32(); }
static void check(int truth,const char *what) {
    checks++;if(!truth){fprintf(stderr,"signed block %zu trial %u: %s\n",active_block,active_trial,what);exit(1);}
}
static void ok(uc_err e) {
    if(e){fprintf(stderr,"signed block %zu trial %u: %s\n",active_block,active_trial,uc_strerror(e));exit(2);}
}
static uc_engine *create(const PCAotReplayBlock *b,uint64_t code,int accelerated) {
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    ok(uc_blink_require_api_backing_updates(uc));
    if(accelerated){ok(uc_blink_enable_block_dispatch(uc));ok(uc_blink_enable_aot_dispatch(uc));
        ok(uc_blink_enable_chunked_aot_dispatch(uc));}
    uint64_t base=code&~UINT64_C(4095);
    ok(uc_mem_map(uc,base,8192,UC_PROT_READ|UC_PROT_EXEC));
    ok(uc_mem_write(uc,code,b->code,b->code_bytes));
    ok(uc_mem_map(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
    ok(uc_mem_map(uc,AUX,4096,UC_PROT_READ));return uc;
}
static void restore(uc_engine *uc,const PCAotReplayState *s,const uint8_t *data,const uint8_t *aux) {
    for(unsigned i=0;i<16;i++)ok(uc_reg_write(uc,regs[i],&s->reg[i]));
    ok(uc_reg_write(uc,UC_X86_REG_EFLAGS,&s->flags));ok(uc_reg_write(uc,UC_X86_REG_RIP,&s->ip));
    ok(uc_mem_write(uc,DATA,data,4096));ok(uc_mem_write(uc,AUX,aux,4096));
}
static void compare_reference(uc_engine *uc,const PCAotReplayState *native,const uint8_t *data,const uint8_t *aux) {
    for(unsigned i=0;i<16;i++) {
        uint64_t v=0;ok(uc_reg_read(uc,regs[i],&v));
        if(v!=native->reg[i])fprintf(stderr,"reg%u expected=%" PRIx64 " actual=%" PRIx64 "\n",i,v,native->reg[i]);
        check(v==native->reg[i],"general register equivalence");
    }
    uint64_t ip=0;uint32_t flags=0;ok(uc_reg_read(uc,UC_X86_REG_RIP,&ip));ok(uc_reg_read(uc,UC_X86_REG_EFLAGS,&flags));
    if(ip!=native->ip || flags!=native->flags)fprintf(stderr,"PC expected=%" PRIx64 " actual=%" PRIx64
        " flags expected=%x actual=%x\n",ip,native->ip,flags,native->flags);
    check(ip==native->ip,"next instruction equivalence");check(flags==native->flags,"flags equivalence");
    uint8_t bytes[4096];ok(uc_mem_read(uc,DATA,bytes,4096));check(!memcmp(bytes,data,4096),"mutable data equivalence");
    ok(uc_mem_read(uc,AUX,bytes,4096));check(!memcmp(bytes,aux,4096),"read-only data unchanged");
}
static void authored(PCAotReplayState *s,uint8_t *data,uint8_t *aux,uint64_t code,unsigned trial) {
    *s=(PCAotReplayState){.ip=code,.data_address=DATA,.data_bytes=4096,.data=data,
        .aux_address=AUX,.aux_bytes=4096,.aux=aux,.flags=0x202|(random32()&0x8d5)};
    static const uint64_t edges[]={0,1,31,32,63,64,0x7fffffff,0x80000000,0xffffffff,
        UINT64_C(0x100000000),UINT64_C(0x7fffffffffffffff),UINT64_C(0x8000000000000000),UINT64_MAX};
    for(unsigned i=0;i<16;i++) {
        s->reg[i]=trial<13 ? edges[(trial+i)%13] : random64();
        if(trial%4==1)s->reg[i]=DATA+256+8*(random32()%128);
        if(trial%4==2)s->reg[i]=random32()&15;
    }
    s->reg[4]=DATA+2048;s->reg[5]=DATA+(trial%11==0 ? 4088 : 2048);
    if(trial%4==1)s->reg[5]=0x1d991b; // A loop counter, not a mapped frame pointer.
    for(unsigned i=0;i<4096;i+=8) {
        uint64_t x=trial%3==0 ? DATA+(random32()%504)*8 : random64();
        memcpy(data+i,&x,8);x=random64();memcpy(aux+i,&x,8);
    }
    // Expose partial exits from a deliberately shorter borrowed view.
    if(trial%17==0)s->data_bytes=0;
    else if(trial%19==0)s->data_bytes=2050;
}
static void code_hook(uc_engine *uc,uint64_t pc,uint32_t bytes,void *opaque) {
    (void)uc;(void)pc;(void)bytes;(*(unsigned *)opaque)++;
}
static void memory_guards(const PCAotReplayBlock *b) {
    uint64_t code=b->address;
    uc_engine *reference=create(b,code,0),*adapter=create(b,code,1);
    for(unsigned trial=0;trial<2;trial++)for(unsigned mode=0;mode<8;mode++) {
        active_trial=1000+trial*8+mode;
        uint8_t data[4096],aux[4096],extra[4096];PCAotReplayState state;
        authored(&state,data,aux,code,trial ? 13 : 1);
        if(mode==5)for(unsigned i=0;i<16;i++)state.reg[i]=DATA+4094;
        uc_hook hooks[2]={0};unsigned hits[2]={0};
        for(unsigned cpu=0;cpu<2;cpu++) {
            uc_engine *uc=cpu ? adapter : reference;
            restore(uc,&state,data,aux);
            if(mode==0)ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ));
            if(mode==1)ok(uc_mem_protect(uc,AUX,4096,UC_PROT_NONE));
            if(mode==2)ok(uc_mem_protect(uc,DATA,4096,UC_PROT_NONE));
            if(mode==3)ok(uc_mem_protect(uc,DATA,4096,UC_PROT_ALL));
            if(mode==4) {
                // Populate decoded/data caches before replacing the allocation
                // at the same guest address. No borrowed view may survive it.
                (void)uc_emu_start(uc,code,UINT64_MAX,1000000,1);
                restore(uc,&state,data,aux);
                ok(uc_mem_unmap(uc,DATA,4096));
                ok(uc_mem_map(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
                ok(uc_mem_write(uc,DATA,data,4096));
            }
            if(mode==5) {
                memset(extra,0x5a,sizeof(extra));
                ok(uc_mem_map(uc,DATA+4096,4096,UC_PROT_READ|UC_PROT_WRITE));
                ok(uc_mem_write(uc,DATA+4096,extra,4096));
            }
            if(mode==6) {
                uint8_t changed=b->code[b->code_bytes-1]^1;
                ok(uc_mem_write(uc,code+b->code_bytes-1,&changed,1));
            }
            if(mode==7)ok(uc_hook_add(uc,&hooks[cpu],UC_HOOK_CODE,(void *)code_hook,&hits[cpu],code,code+b->code_bytes));
        }
        PCBlinkExecutionStats before[2],after[2];
        ok(uc_blink_execution_stats(reference,&before[0]));ok(uc_blink_execution_stats(adapter,&before[1]));
        uc_err original=uc_emu_start(reference,code,UINT64_MAX,1000000,b->instructions);
        uc_err candidate=uc_emu_start(adapter,code,UINT64_MAX,1000000,b->instructions);
        check(candidate==original,"permission/mapping/code-change fault matches reference");
        PCAotReplayState expected={0};
        for(unsigned i=0;i<16;i++)ok(uc_reg_read(reference,regs[i],&expected.reg[i]));
        ok(uc_reg_read(reference,UC_X86_REG_RIP,&expected.ip));
        ok(uc_reg_read(reference,UC_X86_REG_EFLAGS,&expected.flags));
        ok(uc_mem_read(reference,DATA,data,4096));ok(uc_mem_read(reference,AUX,aux,4096));
        compare_reference(adapter,&expected,data,aux);
        ok(uc_blink_execution_stats(reference,&after[0]));ok(uc_blink_execution_stats(adapter,&after[1]));
        check(after[0].retired_instructions-before[0].retired_instructions==
              after[1].retired_instructions-before[1].retired_instructions,"guard/fault retires exact prefix");
        if(mode==5) {
            uint8_t actual[4096];ok(uc_mem_read(reference,DATA+4096,extra,4096));
            ok(uc_mem_read(adapter,DATA+4096,actual,4096));
            check(!memcmp(actual,extra,4096),"cross-page second-page writes match");
        }
        if(mode==7)check(hits[0]==hits[1] && hits[0]>0,"code hooks see every original instruction");
        for(unsigned cpu=0;cpu<2;cpu++) {
            uc_engine *uc=cpu ? adapter : reference;
            if(mode==0 || mode==2 || mode==3)ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
            if(mode==1)ok(uc_mem_protect(uc,AUX,4096,UC_PROT_READ));
            if(mode==5)ok(uc_mem_unmap(uc,DATA+4096,4096));
            if(mode==6)ok(uc_mem_write(uc,code,b->code,b->code_bytes));
            if(mode==7)ok(uc_hook_del(uc,hooks[cpu]));
        }
        guard_cases++;
    }
    ok(uc_close(reference));ok(uc_close(adapter));
}
int main(int argc,char **argv) {
    if(argc!=2 || !pc_jsnow_signed_block_count)return 2;
    unsigned blocks_with_full=0,blocks_with_prefix=0;
    for(active_block=0;active_block<pc_jsnow_signed_block_count;active_block++) {
        const PCAotReplayBlock *b=&pc_jsnow_signed_blocks[active_block];
        const PCAotReplayEffects *effect=&pc_jsnow_signed_effects[active_block];
        check(b->execute && b->execute_batch && b->instructions>=2,"complete executable registry entry");
        check((effect->accessed_registers&effect->written_registers)==effect->written_registers,"written registers imported");
        unsigned was_full=full,was_prefix=partial;
        for(unsigned relocation=0;relocation<2;relocation++) {
            uint64_t code=b->address+(relocation ? UINT64_C(0x100000000) : 0);
            uc_engine *reference=create(b,code,0),*adapter=create(b,code,1);
            for(active_trial=0;active_trial<96;active_trial++) {
                uint8_t initial_data[4096],initial_aux[4096],native_data[4096],native_aux[4096];
                PCAotReplayState initial;authored(&initial,initial_data,initial_aux,code,active_trial);
                for(unsigned mode=0;mode<2;mode++) {
                    memcpy(native_data,initial_data,4096);memcpy(native_aux,initial_aux,4096);
                    PCAotReplayState native=initial;native.data=native_data;native.aux=native_aux;
                    unsigned completed=0,batches=0;int accepted=0;
                    unsigned budget=active_trial%6==0 ? b->instructions-1 :
                        active_trial%6==1 ? b->instructions : 2*b->instructions+3;
                    if(mode)completed=b->execute_batch(&native,budget,&batches);
                    else {accepted=b->execute(&native);completed=native.completed;}
                    check(completed==native.completed,"published completion count");
                    check(completed<=(mode ? budget : b->instructions),"exact instruction budget");
                    if(!mode){if(accepted)full++;else if(completed)partial++;else guard_misses++;}
                    restore(reference,&initial,initial_data,initial_aux);
                    if(completed)ok(uc_emu_start(reference,code,UINT64_MAX,1000000,completed));
                    compare_reference(reference,&native,native_data,native_aux);
                    for(unsigned i=0;i<16;i++)if(!(effect->written_registers&(1U<<i)))
                        check(native.reg[i]==initial.reg[i],"nonwritten register preserved");
                    if(!effect->writes_flags)check(native.flags==initial.flags,"nonwritten flags preserved");

                    // Repeat using exactly the imported registers available to
                    // the optional adapter. Compare outputs and owned memory.
                    uint8_t sparse_data[4096],sparse_aux[4096];
                    memcpy(sparse_data,initial_data,4096);memcpy(sparse_aux,initial_aux,4096);
                    PCAotReplayState sparse=initial;sparse.data=sparse_data;sparse.aux=sparse_aux;
                    for(unsigned i=0;i<16;i++)if(!(effect->accessed_registers&(1U<<i)))sparse.reg[i]=0;
                    unsigned sparse_batches=0;
                    if(mode)check(b->execute_batch(&sparse,budget,&sparse_batches)==completed,"selective import completion");
                    else check(b->execute(&sparse)==accepted,"selective import acceptance");
                    check(sparse.ip==native.ip && sparse.completed==completed && sparse.flags==native.flags,"selective import control/flags");
                    for(unsigned i=0;i<16;i++)if(effect->written_registers&(1U<<i))
                        check(sparse.reg[i]==native.reg[i],"selective import register result");
                    check(!memcmp(sparse_data,native_data,4096) && !memcmp(sparse_aux,native_aux,4096),"selective import memory result");

                    // Exercise registry selection, live guards and publication.
                    // Both views must match the adapter's actual full-page ABI.
                    if(!mode && completed && initial.data_bytes==4096) {
                        restore(adapter,&initial,initial_data,initial_aux);
                        PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(adapter,&before));
                        ok(uc_emu_start(adapter,code,UINT64_MAX,1000000,completed));
                        compare_reference(adapter,&native,native_data,native_aux);
                        ok(uc_blink_execution_stats(adapter,&after));
                        if(after.aot_dispatch_instructions>before.aot_dispatch_instructions)live_native++;
                        if(initial.reg[5]<DATA && completed>=b->instructions &&
                           after.aot_dispatch_instructions-before.aot_dispatch_instructions>=completed &&
                           memcmp(native_data,initial_data,4096))nonframe_memory_native++;
                        if(completed>=b->instructions &&
                           after.aot_dispatch_instructions-before.aot_dispatch_instructions>=completed &&
                           (native.reg[4]!=initial.reg[4] || native.reg[5]!=initial.reg[5]))pointer_register_native++;
                    }
                    cases++;
                }
            }
            ok(uc_close(reference));ok(uc_close(adapter));
        }
        blocks_with_full+=full>was_full;blocks_with_prefix+=partial>was_prefix;
        memory_guards(b);
    }
    check(live_native>0,"live optional registry actually entered");
    check(nonframe_memory_native>0,"native memory writes execute with an unmapped counter in RBP");
    check(pointer_register_native>0,"native routines publish changed guest RSP/RBP");
    FILE *f=fopen(argv[1],"wx");if(!f)return 2;
    fprintf(f,"{\"scope\":\"Authored CPU differential, not GTA or FPS qualification\",\"passed\":true,"
        "\"blocks\":%zu,\"cases\":%u,\"checks\":%u,\"fullExecutions\":%u,\"partialExecutions\":%u,"
        "\"guardMisses\":%u,\"blocksWithFullExecution\":%u,\"blocksWithPartialExecution\":%u,"
        "\"liveNativeTrials\":%u,\"nonFrameMemoryNativeTrials\":%u,\"pointerRegisterNativeTrials\":%u,"
        "\"memoryGuardCases\":%u,\"runtimeCodeGeneration\":false,\"gameplayQualified\":false}\n",
        pc_jsnow_signed_block_count,cases,checks,full,partial,guard_misses,blocks_with_full,blocks_with_prefix,
        live_native,nonframe_memory_native,pointer_register_native,guard_cases);
    if(fclose(f))return 2;printf("%u cases over %zu native blocks passed\n",cases,pc_jsnow_signed_block_count);return 0;
}

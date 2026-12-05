// SPDX-License-Identifier: GPL-2.0-or-later
// Connected original CPU-byte regions against the retained checked CPU.
// No PC game is launched and no phone performance claim follows this check.
#include "../Compiler/SignedRegions.h"
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define DATA UINT64_C(0x200000000)
#define AUX (DATA+8192)

static const int regs[16]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
    UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,UC_X86_REG_R9,
    UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15};
static unsigned cases,guards,checks;
static uint64_t seed=UINT64_C(0x22c1639a548bb731);
static uint64_t random64(void) { seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;return seed; }
static void check(int b,const char *why) { checks++;if(!b) { fprintf(stderr,"region check: %s\n",why);exit(1); } }
static void ok(uc_err e) { if(e) { fprintf(stderr,"region CPU: %s\n",uc_strerror(e));exit(2); } }
static uc_engine *create(const PCJsnowSignedRegion *r,int accelerated) {
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));ok(uc_blink_require_api_backing_updates(uc));
    if(accelerated) {
        ok(uc_blink_enable_block_dispatch(uc));ok(uc_blink_enable_aot_dispatch(uc));
        if(accelerated==1) {
            ok(uc_blink_enable_signed_regions(uc));
            check(uc_blink_enable_signed_regions(uc)==UC_ERR_ARG,"duplicate opt-in rejected");
        }
    }
    uint64_t pages[16]={0};unsigned count=0;
    for(unsigned p=0;p<r->piece_count;p++) {
        const PCJsnowRegionPiece *b=&r->pieces[p];uint64_t base=b->address&~UINT64_C(4095);unsigned i;
        for(i=0;i<count;i++)if(pages[i]==base)break;
        if(i==count) { check(count<16,"bounded mapped pages");pages[count++]=base;ok(uc_mem_map(uc,base,4096,UC_PROT_READ|UC_PROT_EXEC)); }
        ok(uc_mem_write(uc,b->address,b->code,b->code_bytes));
    }
    if(r->read_count) {
        ok(uc_mem_map(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
        ok(uc_mem_map(uc,AUX,4096,UC_PROT_READ));
    }
    if(accelerated)check(uc_blink_enable_signed_regions(uc)==UC_ERR_ARG,"post-mapping opt-in rejected");
    return uc;
}
static uint8_t data[4096],aux[4096];
static void initial(PCAotReplayState *s,const PCJsnowSignedRegion *r,unsigned trial) {
    *s=(PCAotReplayState){.ip=r->address,.flags=0x202|(random64()&0x8d5)};
    static const uint64_t edge[]={0,1,2,31,32,63,64,0x7fffffff,0x80000000,0xffffffff,UINT64_MAX};
    for(unsigned i=0;i<16;i++)s->reg[i]=trial<11 ? edge[(trial+i)%11] : random64();
    if(r->read_count) {
        memset(data,0,sizeof(data));memset(aux,0,sizeof(aux));
        for(unsigned i=0;i<sizeof(aux);i+=8) { uint64_t v=random64();memcpy(aux+i,&v,8); }
        uint64_t pointer=AUX;uint32_t count=16;
        memcpy(data+160,&pointer,8);memcpy(data+168,&count,4);
        s->reg[3]=DATA+128;s->reg[2]=trial%16;s->reg[1]=AUX+s->reg[2]*16;
        s->reg[9]=trial%3 ? 0 : random64();
        s->data=data;s->data_address=DATA;s->data_bytes=trial%17 ? 4096 : 0;
        s->aux=aux;s->aux_address=AUX;s->aux_bytes=trial%19 ? 4096 : 0;
    }
}
static void restore(uc_engine *uc,const PCAotReplayState *s) {
    for(unsigned i=0;i<16;i++)ok(uc_reg_write(uc,regs[i],&s->reg[i]));
    ok(uc_reg_write(uc,UC_X86_REG_RIP,&s->ip));ok(uc_reg_write(uc,UC_X86_REG_EFLAGS,&s->flags));
    if(s->data) {
        ok(uc_mem_write(uc,DATA,data,4096));ok(uc_mem_write(uc,AUX,aux,4096));
    }
}
static PCAotReplayState read_state(uc_engine *uc) {
    PCAotReplayState s={0};
    for(unsigned i=0;i<16;i++)ok(uc_reg_read(uc,regs[i],&s.reg[i]));
    ok(uc_reg_read(uc,UC_X86_REG_RIP,&s.ip));ok(uc_reg_read(uc,UC_X86_REG_EFLAGS,&s.flags));return s;
}
static void equal(const PCAotReplayState *a,const PCAotReplayState *b) {
    if(a->ip!=b->ip || a->flags!=b->flags || memcmp(a->reg,b->reg,sizeof(a->reg))) {
        fprintf(stderr,"nativePC=%" PRIx64 " refPC=%" PRIx64 " flags=%x/%x\n",a->ip,b->ip,a->flags,b->flags);
        for(unsigned i=0;i<16;i++)if(a->reg[i]!=b->reg[i])fprintf(stderr,"reg%u=%" PRIx64 "/%" PRIx64 "\n",i,a->reg[i],b->reg[i]);
        check(0,"exact architectural state");
    }
    checks++;
}
static void hook(uc_engine *uc,uint64_t pc,uint32_t bytes,void *opaque) {
    (void)uc;(void)pc;(void)bytes;(*(unsigned *)opaque)++;
}
static uint64_t nanos(void) {
    struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))exit(2);
    return (uint64_t)t.tv_sec*UINT64_C(1000000000)+(uint64_t)t.tv_nsec;
}
static void reset_changed(uc_engine *uc,const PCJsnowSignedRegion *r,const PCAotReplayState *s) {
    for(uint32_t mask=r->effects.written_registers;mask;mask&=mask-1) {
        unsigned reg=(unsigned)__builtin_ctz(mask);ok(uc_reg_write(uc,regs[reg],&s->reg[reg]));
    }
    ok(uc_reg_write(uc,UC_X86_REG_EFLAGS,&s->flags));
}
static int benchmark(const char *path) {
    FILE *out=fopen(path,"wx");if(!out)return 2;
    fprintf(out,"{\"scope\":\"Local original Windows-runtime CPU-region execution; not game FPS, phone performance or Telegram execution\",\"samples\":[");
    unsigned sample=0;
    for(size_t i=0;i<pc_jsnow_signed_region_count;i++) {
        const PCJsnowSignedRegion *r=&pc_jsnow_signed_regions[i];PCAotReplayState s={.ip=r->address,.flags=0x202};
        // Deterministic input follows both pieces in these three original
        // regions. Independent semantics have already been checked above.
        s.reg[2]=256;s.reg[7]=1;s.reg[15]=1;
        if(r->address==UINT64_C(0x17002800f))s.reg[1]=2;
        if(r->read_count) { initial(&s,r,1);s.reg[2]=0;s.reg[9]=0; }
        PCAotReplayState expected=s;unsigned blocks=0,n=r->execute(&expected,r->read_count ? 1024 : 31,&blocks);
        check(n>0,"benchmark follows real original instructions");
        uc_engine *engines[2]={create(r,2),create(r,1)};
        for(unsigned mode=0;mode<2;mode++) {
            restore(engines[mode],&s);
            for(unsigned warmup=0;warmup<100;warmup++) {
                reset_changed(engines[mode],r,&s);ok(uc_emu_start(engines[mode],s.ip,0,1000000,n));
            }
        }
        for(unsigned trial=0;trial<6;trial++)for(unsigned order=0;order<2;order++) {
            unsigned mode=(order+trial)%2,calls=2000;uc_engine *uc=engines[mode];
            PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(uc,&before));
            uint64_t start=nanos();
            for(unsigned call=0;call<calls;call++) {
                reset_changed(uc,r,&s);ok(uc_emu_start(uc,s.ip,0,1000000,n));
            }
            uint64_t elapsed=nanos()-start;
            ok(uc_blink_execution_stats(uc,&after));PCAotReplayState actual=read_state(uc);equal(&expected,&actual);
            check(after.retired_instructions-before.retired_instructions==(uint64_t)n*calls,"timed exact retirement");
            check((after.signed_region_instructions>before.signed_region_instructions)==(mode==1),"timed execution path identity");
            if(sample++)fputc(',',out);
            fprintf(out,"{\"entry\":%" PRIu64 ",\"trial\":%u,\"mode\":\"%s\",\"calls\":%u,\"instructionsPerCall\":%u,\"nanoseconds\":%" PRIu64 "}",r->address,trial,mode ? "connected-region" : "existing-block-dispatch",calls,n,elapsed);
        }
        ok(uc_close(engines[0]));ok(uc_close(engines[1]));
    }
    fprintf(out,"]}\n");return fclose(out) ? 2 : 0;
}
int main(int argc,char **argv) {
    if(argc==3 && !strcmp(argv[1],"--benchmark"))return benchmark(argv[2]);
    if(argc!=2)return 2;FILE *out=fopen(argv[1],"wx");if(!out)return 2;
    uint64_t integrated_instructions=0;
    for(size_t i=0;i<pc_jsnow_signed_region_count;i++) {
        const PCJsnowSignedRegion *r=&pc_jsnow_signed_regions[i];uc_engine *ref=create(r,0),*fast=create(r,1);
        for(unsigned trial=0;trial<64;trial++)for(unsigned bi=0;bi<35;bi++) {
            unsigned budget=bi<32 ? bi : bi==32 ? 63 : bi==33 ? 127 : 1024;
            PCAotReplayState s;initial(&s,r,trial);PCAotReplayState native=s;unsigned blocks=0;
            unsigned n=r->execute(&native,budget,&blocks);
            check(n<=budget && n==native.completed && blocks<=n,"exact bounded retirement");
            restore(ref,&s);
            if(n)ok(uc_emu_start(ref,s.ip,0,1000000,n));
            PCAotReplayState actual=read_state(ref);equal(&native,&actual);cases++;
            if(n) {
                restore(fast,&s);
                PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(fast,&before));
                ok(uc_emu_start(fast,s.ip,0,1000000,n));actual=read_state(fast);equal(&native,&actual);
                ok(uc_blink_execution_stats(fast,&after));
                check(after.retired_instructions-before.retired_instructions==n,"integrated exact retirement");
                integrated_instructions+=after.signed_region_instructions-before.signed_region_instructions;
            }
        }
        // Code changes, writable/NX pages, instruction hooks and interior stop
        // addresses must force the ordinary CPU path with the original behavior.
        for(unsigned mode=0;mode<(r->read_count ? 12U : 6U);mode++) {
            uc_engine *a=create(r,1),*b=create(r,0);PCAotReplayState s;initial(&s,r,32);unsigned hits[2]={0};uc_hook h[2]={0};
            PCBlinkExecutionStats before_a,before_b;
            if(mode==10) {
                s.reg[2]=255;s.reg[1]=AUX+4080;uint32_t count=1024;memcpy(data+168,&count,4);
            }
            if(mode==11)s.reg[1]=0; // The real read computes a new, mapped EA.
            const PCJsnowRegionPiece *piece=&r->pieces[r->piece_count-1];uint64_t until=0;
            for(unsigned cpu=0;cpu<2;cpu++) {
                uc_engine *uc=cpu ? b : a;restore(uc,&s);
                if(mode==0) { uint8_t changed=(uint8_t)(piece->code[0]^1);ok(uc_mem_write(uc,piece->address,&changed,1)); }
                if(mode==1)ok(uc_mem_protect(uc,piece->address&~UINT64_C(4095),4096,UC_PROT_ALL));
                if(mode==2)ok(uc_mem_protect(uc,piece->address&~UINT64_C(4095),4096,UC_PROT_READ));
                if(mode==3)ok(uc_hook_add(uc,&h[cpu],UC_HOOK_CODE,(void *)hook,&hits[cpu],1,0));
                if(mode==4)until=piece->address;
                if(mode==5) { uint64_t page=piece->address&~UINT64_C(4095);ok(uc_mem_unmap(uc,page,4096));ok(uc_mem_map(uc,page,4096,UC_PROT_READ|UC_PROT_EXEC)); }
                if(mode==6)ok(uc_mem_protect(uc,DATA,4096,UC_PROT_NONE));
                if(mode==7)ok(uc_mem_protect(uc,AUX,4096,UC_PROT_NONE));
                if(mode==8)ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ));
                if(mode==9) {
                    // Populate operand caches, replace the allocation at the
                    // same guest address, and change a controlling value.
                    ok(uc_emu_start(uc,s.ip,0,1000000,12));restore(uc,&s);
                    ok(uc_mem_unmap(uc,DATA,4096));ok(uc_mem_map(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
                    ok(uc_mem_write(uc,DATA,data,4096));uint32_t count=3;ok(uc_mem_write(uc,DATA+168,&count,4));
                }
            }
            ok(uc_blink_execution_stats(a,&before_a));ok(uc_blink_execution_stats(b,&before_b));
            unsigned budget=r->read_count ? 31 : 4;
            uc_err ea=uc_emu_start(a,s.ip,until,1000000,budget),eb=uc_emu_start(b,s.ip,until,1000000,budget);
            check(ea==eb,"guarded execution/fault equivalence");PCAotReplayState sa=read_state(a),sb=read_state(b);equal(&sa,&sb);
            check(hits[0]==hits[1],"instruction hooks preserved");
            PCBlinkExecutionStats stats,refstats;ok(uc_blink_execution_stats(a,&stats));ok(uc_blink_execution_stats(b,&refstats));
            check(stats.retired_instructions-before_a.retired_instructions==refstats.retired_instructions-before_b.retired_instructions,"guarded exact completed prefix");
            if(mode<6)check(stats.signed_region_instructions==before_a.signed_region_instructions,"invalid code region not used");
            if(mode==8 || mode==9)check(stats.signed_region_instructions>before_a.signed_region_instructions,"read-only/replaced readable data supported");
            ok(uc_close(a));ok(uc_close(b));guards++;
        }
        ok(uc_close(ref));ok(uc_close(fast));
    }
    check(integrated_instructions>0,"new runtime path actually exercised");
    fprintf(out,"{\"scope\":\"Connected original CPU regions, host semantics only\",\"regions\":%zu,\"cases\":%u,\"guards\":%u,\"checks\":%u,\"integratedRegionInstructions\":%" PRIu64 ",\"gameExecuted\":false,\"phoneUsed\":false,\"fpsQualified\":false}\n",pc_jsnow_signed_region_count,cases,guards,checks,integrated_instructions);
    if(fclose(out))return 2;return 0;
}

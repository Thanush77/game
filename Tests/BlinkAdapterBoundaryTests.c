// SPDX-License-Identifier: GPL-2.0-or-later
// CPU embedding conformance gates, not Windows/graphics/GTA qualification.
#include <unicorn/unicorn.h>
#include <unicorn/x86.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifndef PC_BLINK_BACKEND
#define PC_BLINK_BACKEND 0
#endif
#ifndef PC_BLINK_BLOCK_DISPATCH
#define PC_BLINK_BLOCK_DISPATCH 0
#endif
#if PC_BLINK_BACKEND
#include "BlinkUnicornAdapter.h"
#endif
#define CODE 0x140000000ULL
#define STACK 0x70000000ULL
#define GATE 0x71000000ULL
#define DATA 0x72000000ULL
static unsigned checks;
static void check(int yes,const char *name) {
    if(!yes) { fprintf(stderr,"FAILED: %s\n",name);exit(1); }
    ++checks;
}
static void ok(uc_err e,const char *name) { check(e==UC_ERR_OK,name); }
static uc_engine *engine(void) {
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc),"open x64");
#if PC_BLINK_BACKEND && PC_BLINK_BLOCK_DISPATCH
    ok(uc_blink_enable_block_dispatch(uc),"enable experimental decoded-data dispatch before maps");
#endif
    ok(uc_mem_map(uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC),"guest code high address");
    ok(uc_mem_map(uc,STACK,65536,UC_PROT_READ|UC_PROT_WRITE),"stack");
    ok(uc_mem_map(uc,GATE,4096,UC_PROT_READ|UC_PROT_EXEC),"return gate");
    ok(uc_mem_map(uc,DATA,8192,UC_PROT_READ|UC_PROT_WRITE),"data");
    return uc;
}
static uint64_t get(uc_engine *uc,int reg) {
    uint64_t v=0;ok(uc_reg_read(uc,reg,&v),"read register");return v;
}
static void put(uc_engine *uc,int reg,uint64_t v) { ok(uc_reg_write(uc,reg,&v),"write register"); }
static uc_err execute(uc_engine *uc,const uint8_t *code,size_t bytes) {
    uint64_t sp=STACK+65536-40;
    uc_err e=uc_mem_write(uc,CODE,code,bytes);
    if(e)return e;
    e=uc_ctl_remove_cache(uc,CODE,CODE+4096);if(e)return e;
    e=uc_mem_write(uc,sp,&(uint64_t){GATE},8);if(e)return e;
    e=uc_reg_write(uc,UC_X86_REG_RSP,&sp);if(e)return e;
    return uc_emu_start(uc,CODE,GATE,1000000,10000);
}
static void fetch_hook(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)uc;(void)at;(void)size;(*(unsigned *)opaque)++;
}
static void mutable_fetch_boundaries(void) {
    uc_engine *uc=engine();const uint8_t leaf[]={0xb8,42,0,0,0,0xc3};
    ok(execute(uc,leaf,sizeof(leaf)),"execute before installing any code hook");
    unsigned calls=0;uc_hook hook=0;
    ok(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)fetch_hook,&calls,CODE,CODE),"install hook after previously unhooked execution");
    ok(execute(uc,leaf,sizeof(leaf)),"new hook is visible on a previously executed page");
    check(calls==1,"new exact hook runs once");
    ok(uc_hook_del(uc,hook),"remove hook before another execution");
    ok(execute(uc,leaf,sizeof(leaf)),"removed hook page remains executable");check(calls==1,"removed hook never fires again");
    ok(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)fetch_hook,&calls,1,0),"install all-address hook");
    ok(execute(uc,leaf,sizeof(leaf)),"global hook covers both leaf instructions");check(calls==3,"unbounded code hook retains exact callback count");
    ok(uc_hook_del(uc,hook),"remove global hook");
    ok(uc_mem_protect(uc,CODE,4096,UC_PROT_READ),"revoke instruction execution on cached page");
    check(execute(uc,leaf,sizeof(leaf))==UC_ERR_FETCH_PROT,"old instruction page permission cannot authorize execution after revoke");
    ok(uc_mem_protect(uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC),"restore original execute permission");
    ok(execute(uc,leaf,sizeof(leaf)),"restored instruction execution succeeds");
    ok(uc_mem_unmap(uc,CODE,4096),"unmap previously executed instruction page");
    check(uc_emu_start(uc,CODE,GATE,1000000,10)==UC_ERR_FETCH_UNMAPPED,"unmapped page cannot reuse previous permissions");
    ok(uc_mem_map(uc,CODE,4096,UC_PROT_READ),"remap same address without execute");
    check(execute(uc,leaf,sizeof(leaf))==UC_ERR_FETCH_PROT,"new mapping at same address retains its own non-executable permission");
    ok(uc_mem_protect(uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC),"enable fresh mapping");
    ok(uc_mem_map(uc,CODE+4096,4096,UC_PROT_READ),"map non-executable page next to code");
    const uint8_t crossing[]={0x48,0xb8,42,0,0,0,0,0,0,0};
    ok(uc_mem_write(uc,CODE+4093,crossing,sizeof(crossing)),"write one instruction across executable boundary");
    check(uc_emu_start(uc,CODE+4093,GATE,1000000,1)==UC_ERR_FETCH_PROT,"entire cross-page instruction requires execute permission");
    ok(uc_mem_protect(uc,CODE+4096,4096,UC_PROT_READ|UC_PROT_EXEC),"enable full crossing instruction");
    ok(uc_emu_start(uc,CODE+4093,GATE,1000000,1),"execute instruction after both pages authorize it");
    check(get(uc,UC_X86_REG_RAX)==42 && get(uc,UC_X86_REG_RIP)==CODE+4103,"cross-page CPU result and instruction length remain exact");
    ok(uc_close(uc),"close mutable fetch boundary engine");
}
#if PC_BLINK_BACKEND
static void execution_counters(void) {
    uc_engine *uc=engine();PCBlinkExecutionStats stats;
    memset(&stats,0xa5,sizeof(stats));
    check(uc_blink_execution_stats(NULL,&stats)==UC_ERR_HANDLE,"counter read rejects invalid engine");
    check(stats.retired_instructions==UINT64_C(0xa5a5a5a5a5a5a5a5),"invalid counter read leaves output untouched");
    check(uc_blink_execution_stats(uc,NULL)==UC_ERR_ARG,"counter read rejects missing output");
    ok(uc_blink_execution_stats(uc,&stats),"read fresh engine counters");
    check(!stats.retired_instructions&&!stats.run_calls,"fresh engine retires no instructions");
    const uint8_t leaf[]={0xb8,42,0,0,0,0xc3};
    ok(execute(uc,leaf,sizeof(leaf)),"retire two authored leaf instructions");
    ok(uc_blink_execution_stats(uc,&stats),"read exact leaf counters");
    check(stats.retired_instructions==2&&stats.run_calls==1,"MOV and RET counted exactly once");
    PCBlinkExecutionStats repeated;
    ok(uc_blink_execution_stats(uc,&repeated),"repeat read-only counter snapshot");
    check(!memcmp(&stats,&repeated,sizeof(stats)),"counter observation changes no execution state");
    ok(uc_emu_start(uc,CODE,GATE,1000000,1),"retire one bounded instruction");
    ok(uc_blink_execution_stats(uc,&stats),"read count-bounded counters");
    check(stats.retired_instructions==3&&stats.run_calls==2,"instruction budget leaves RET uncounted");
    const uint8_t invalid[]={0x0f,0x0b};
    check(execute(uc,invalid,sizeof(invalid))==UC_ERR_INSN_INVALID,"authored UD2 faults");
    ok(uc_blink_execution_stats(uc,&stats),"read fault counters");
    check(stats.retired_instructions==3&&stats.run_calls==3,"faulting instruction is not retired");
    check(stats.backing_boundary_calls>=6&&!stats.backing_bytes_published,"unbacked VM publishes no caller bytes");
    ok(uc_close(uc),"close counter engine");
}
#endif
#if PC_BLINK_BACKEND && PC_BLINK_BLOCK_DISPATCH
static void block_stop(uc_engine *uc,uint64_t address,uint32_t size,void *opaque) {
    (void)address;(void)size;(*(unsigned *)opaque)++;ok(uc_emu_stop(uc),"stop exactly at middle code hook");
}
static void block_dispatch_boundaries(void) {
    uc_engine *uc=engine();PCBlinkExecutionStats before,after;
    check(uc_blink_enable_block_dispatch(NULL)==UC_ERR_HANDLE,"block opt-in rejects invalid engine");
    check(uc_blink_enable_block_dispatch(uc)==UC_ERR_ARG,"cannot reconfigure mapped engine block dispatch");
    const uint8_t body[]={0xb8,1,0,0,0,0x83,0xc0,2,0x89,0xc2,0xc3};
    ok(execute(uc,body,sizeof(body)),"execute authored ordinary RX block");
    check(get(uc,UC_X86_REG_RAX)==3&&get(uc,UC_X86_REG_RDX)==3,"ordinary block preserves 32-bit register arithmetic");
    ok(uc_blink_execution_stats(uc,&before),"read real block execution count");
    check(before.block_dispatch_attempts>0 && before.retired_instructions==4,"block path is exercised with exact instruction retirement");
    uint8_t five=5;ok(uc_mem_write(uc,CODE+7,&five,1),"API rewrites cached block immediate");
    uint64_t sp=STACK+65536-40,stop=GATE;
    ok(uc_mem_write(uc,sp,&stop,8),"restore stack after cached run");put(uc,UC_X86_REG_RSP,sp);
    ok(uc_emu_start(uc,CODE,GATE,1000000,100),"changed block bytes are decoded afresh");
    check(get(uc,UC_X86_REG_RAX)==6&&get(uc,UC_X86_REG_RDX)==6,"cached metadata cannot preserve the old immediate");
    unsigned calls=0;uc_hook hook=0;
    ok(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)block_stop,&calls,CODE+5,CODE+5),"install a hook inside cached block");
    ok(uc_blink_execution_stats(uc,&before),"counter before hooked run");
    ok(uc_emu_start(uc,CODE,GATE,1000000,100),"cached block yields to original per-instruction hook semantics");
    ok(uc_blink_execution_stats(uc,&after),"counter after hooked run");
    check(calls==1 && get(uc,UC_X86_REG_RIP)==CODE+5 && get(uc,UC_X86_REG_RAX)==1 &&
        after.retired_instructions-before.retired_instructions==1 &&
        after.block_dispatch_attempts==before.block_dispatch_attempts,"hook stops before ADD; cached block cannot skip it");
    ok(uc_hook_del(uc,hook),"remove block-interior hook");
    ok(uc_emu_start(uc,CODE,GATE,1000000,1),"instruction budget can stop within a block");
    check(get(uc,UC_X86_REG_RIP)==CODE+5&&get(uc,UC_X86_REG_RAX)==1,"one-instruction slice stops at exact next RIP");
    ok(uc_emu_start(uc,CODE+5,GATE,1000000,2),"resume remaining ordinary instructions under their own budget");
    check(get(uc,UC_X86_REG_RIP)==CODE+10&&get(uc,UC_X86_REG_RDX)==6,"two-instruction slice leaves RET unexecuted");
    ok(uc_mem_protect(uc,CODE,4096,UC_PROT_READ),"revoke execute from block's code page");
    check(uc_emu_start(uc,CODE,GATE,1000000,100)==UC_ERR_FETCH_PROT,"cached block never grants revoked execute permission");
    ok(uc_mem_protect(uc,CODE,4096,UC_PROT_ALL),"enable writable code for genuine self modification");
    uint8_t self[]={0x48,0xb8,0,0,0,0,0,0,0,0,0xc6,0x00,43,0xb8,1,0,0,0,0xc3};
    uint64_t patch=CODE+14;memcpy(self+2,&patch,8);
    ok(uc_blink_execution_stats(uc,&before),"counter before writable code");
    ok(execute(uc,self,sizeof(self)),"writable code uses original instruction fetch after each store");
    ok(uc_blink_execution_stats(uc,&after),"counter after genuine self modification");
    check(get(uc,UC_X86_REG_RAX)==43&&after.block_dispatch_attempts>before.block_dispatch_attempts,
        "writable block notices the changed future MOV and executes its current bytes");
    uint8_t branch_self[]={0x48,0xb8,0,0,0,0,0,0,0,0,0x66,0xc7,0x00,0xeb,0x02,
        0xb8,0x90,0x90,0x90,0x90,0xb8,43,0,0,0,0xc3};
    patch=CODE+15;memcpy(branch_self+2,&patch,8);
    ok(execute(uc,branch_self,sizeof(branch_self)),"guest changes a future cached MOV into a shorter branch");
    check(get(uc,UC_X86_REG_RAX)==43,"changed instruction length and branch target use original fetching semantics");
    branch_self[13]=0x0f;branch_self[14]=0x0b;
    ok(uc_blink_execution_stats(uc,&before),"counter before guest writes a future illegal instruction");
    check(execute(uc,branch_self,sizeof(branch_self))==UC_ERR_INSN_INVALID,"guest-written future UD2 is never replaced by old block metadata");
    ok(uc_blink_execution_stats(uc,&after),"counter after rewritten future fault");
    check(get(uc,UC_X86_REG_RIP)==CODE+15 && after.retired_instructions-before.retired_instructions==2,
        "changed future instruction faults at exact RIP after only the two real prior instructions");
    ok(uc_mem_protect(uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC),"restore nonwritable RX code");
    const uint8_t fault[]={0xb8,1,0,0,0,0x83,0xc0,2,0x48,0xb9,0,0,0,0xad,0xde,0,0,0,0x48,0x89,0x01,0xc3};
    ok(uc_blink_execution_stats(uc,&before),"counter before block-interior memory fault");
    check(execute(uc,fault,sizeof(fault))==UC_ERR_WRITE_UNMAPPED,"actual unmapped store faults within a block");
    ok(uc_blink_execution_stats(uc,&after),"counter after block-interior memory fault");
    check(get(uc,UC_X86_REG_RIP)==CODE+18&&get(uc,UC_X86_REG_RAX)==3&&
        after.retired_instructions-before.retired_instructions==3,"block fault preserves prior instructions and exact fault RIP without retiring the store");
    ok(uc_close(uc),"close block boundary engine");
}
static bool condition(unsigned cc,unsigned flags) {
    bool cf=flags&1,pf=flags&4,zf=flags&0x40,sf=flags&0x80,of=flags&0x800;
    switch(cc) {
    case 0:return of;case 1:return !of;case 2:return cf;case 3:return !cf;
    case 4:return zf;case 5:return !zf;case 6:return cf||zf;case 7:return !cf&&!zf;
    case 8:return sf;case 9:return !sf;case 10:return pf;case 11:return !pf;
    case 12:return sf!=of;case 13:return sf==of;case 14:return zf||(sf!=of);
    default:return !zf&&(sf==of);
    }
}
static void block_branch_boundaries(void) {
    uc_engine *uc=engine();PCBlinkExecutionStats before,after;
    for(unsigned near=0;near<2;near++)for(unsigned cc=0;cc<16;cc++)for(unsigned bits=0;bits<32;bits++) {
        unsigned flags=0x202|(bits&1)|((bits&2)<<1)|((bits&4)<<4)|((bits&8)<<4)|((bits&16)<<7);
        uint8_t body[17]={0xb8,11,0,0,0};unsigned at=5;
        if(near) { body[at++]=0x0f;body[at++]=(uint8_t)(0x80+cc);body[at++]=5;at+=3; }
        else { body[at++]=(uint8_t)(0x70+cc);body[at++]=5; }
        body[at++]=0xb8;body[at++]=22;at+=3;body[at++]=0xc3;
        put(uc,UC_X86_REG_EFLAGS,flags);ok(uc_blink_execution_stats(uc,&before),"counter before authored conditional block");
        ok(execute(uc,body,at),"original branch handler executes all real condition-code states");
        ok(uc_blink_execution_stats(uc,&after),"counter after authored conditional block");
        bool taken=condition(cc,flags);
        check(get(uc,UC_X86_REG_RAX)==(taken?11:22),"cached terminal branch follows exact architectural flags");
        check(after.retired_instructions-before.retired_instructions==(taken?3:4),"branch counts only the path actually executed");
        check(after.block_dispatch_attempts>before.block_dispatch_attempts,"conditional branch workload uses decoded-data block path");
        ok(uc_emu_start(uc,CODE,GATE,1000000,2),"instruction budget can stop immediately after terminal branch");
        check(get(uc,UC_X86_REG_RIP)==CODE+(near?11:7)+(taken?5:0),"count-limited branch leaves exact next RIP");
    }
    ok(uc_mem_map(uc,CODE+4096,4096,UC_PROT_READ),"map nonexecutable branch destination");
    const uint8_t target=0xc3;ok(uc_mem_write(uc,CODE+4096,&target,1),"initialize genuine destination instruction");
    const uint8_t jump[]={0xb8,11,0,0,0,0xe9,0xf6,0x0f,0,0};
    ok(uc_blink_execution_stats(uc,&before),"counter before branch into denied page");
    check(execute(uc,jump,sizeof(jump))==UC_ERR_FETCH_PROT,"block branch does not grant target execute permission");
    ok(uc_blink_execution_stats(uc,&after),"counter after target fetch fault");
    check(get(uc,UC_X86_REG_RIP)==CODE+4096 && after.retired_instructions-before.retired_instructions==2,
          "target fetch fault preserves the two completed instructions and exact branch destination");
    ok(uc_emu_start(uc,CODE,CODE+4096,1000000,100),"until sentinel stops after branch before target fetch");
    check(get(uc,UC_X86_REG_RIP)==CODE+4096,"until sentinel is observed even on a nonexecutable destination");
    ok(uc_mem_protect(uc,CODE+4096,4096,UC_PROT_READ|UC_PROT_EXEC),"authorize target fetch independently");
    unsigned calls=0;uc_hook hook=0;
    ok(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)block_stop,&calls,CODE+4096,CODE+4096),"hook branch destination on different page");
    ok(uc_blink_execution_stats(uc,&before),"counter before branch destination hook");
    ok(execute(uc,jump,sizeof(jump)),"block branch yields to target's live code hook");
    ok(uc_blink_execution_stats(uc,&after),"counter after branch destination hook");
    check(calls==1&&get(uc,UC_X86_REG_RIP)==CODE+4096 && after.retired_instructions-before.retired_instructions==2,
          "target hook fires before its instruction retires");
    ok(uc_hook_del(uc,hook),"remove branch target hook");
    ok(uc_mem_protect(uc,CODE,4096,UC_PROT_ALL),"permit guest to rewrite cached terminal branch");
    uint8_t modified[]={0x48,0xb8,0,0,0,0,0,0,0,0,0xc6,0x00,0x74,0x31,0xc0,0x75,5,
        0xb8,11,0,0,0,0xb8,43,0,0,0,0xc3};
    uint64_t patch=CODE+15;memcpy(modified+2,&patch,8);
    ok(execute(uc,modified,sizeof(modified)),"guest rewrites future cached JNE into JZ before it executes");
    check(get(uc,UC_X86_REG_RAX)==43,"rewritten terminal branch uses new opcode and real flags");
    const uint8_t loop[]={0x31,0xd2,0xff,0xc2,0xeb,0xfc};
    ok(uc_mem_write(uc,CODE,loop,sizeof(loop)),"initialize authored backward branch loop");
    ok(uc_blink_execution_stats(uc,&before),"counter before finite backward loop slice");
    ok(uc_emu_start(uc,CODE,GATE,1000000,100001),"backward cached branches honor exact instruction budget");
    ok(uc_blink_execution_stats(uc,&after),"counter after finite backward loop slice");
    check(get(uc,UC_X86_REG_RDX)==50000&&get(uc,UC_X86_REG_RIP)==CODE+2&&
          after.retired_instructions-before.retired_instructions==100001,"backward branch loop retires exact path without extra work");
    ok(uc_blink_execution_stats(uc,&before),"counter before time-bounded branch loop");
    ok(uc_emu_start(uc,CODE,GATE,1,0),"explicit deadline interrupts unlimited cached branch loop");
    ok(uc_blink_execution_stats(uc,&after),"counter after time-bounded branch loop");
    check(after.retired_instructions-before.retired_instructions<=1024,"cached backward loop cannot skip the per-instruction deadline polls");
    ok(uc_close(uc),"close terminal branch engine");
}
#endif
static void leaf_and_flags(void) {
    uc_engine *uc=engine();
    const uint8_t flags[]={0x48,0xb8,0x02,0x02,0,0,0,0,0,0,0x50,0x9d,0x9c,0x58,0xc3};
    ok(execute(uc,flags,sizeof(flags)),"execute POPFQ/PUSHFQ");
    check(get(uc,UC_X86_REG_RAX)==0x202,"architectural flags have no reserved/lazy bits");
    const uint8_t lahf[]={0x9f,0x0f,0xb6,0xc4,0xc3};
    ok(execute(uc,lahf,sizeof(lahf)),"LAHF visible flags");
    check(get(uc,UC_X86_REG_RAX)==2,"LAHF reserved bit pattern");
    uint16_t selector=0x33;uint8_t out[10];memset(out,0xa5,sizeof(out));
    ok(uc_reg_write(uc,UC_X86_REG_CS,&selector),"write16bit CS");
    ok(uc_reg_read(uc,UC_X86_REG_CS,out+3),"read16bit CS");
    check(out[3]==0x33 && out[4]==0 && out[2]==0xa5 && out[5]==0xa5,"segment typed width canaries");
    uc_context *ctx=NULL;ok(uc_context_alloc(uc,&ctx),"allocate architectural context");
    put(uc,UC_X86_REG_EFLAGS,0xed7);ok(uc_context_save(uc,ctx),"save condition/direction flags");
    put(uc,UC_X86_REG_EFLAGS,0x202);ok(uc_context_restore(uc,ctx),"restore flags");
    check((get(uc,UC_X86_REG_EFLAGS)&0xcd5)==(0xed7&0xcd5),"condition/parity/DF restored");
    ok(uc_context_free(ctx),"free context");ok(uc_close(uc),"close");
}
typedef struct { unsigned calls;uint64_t changed; } GateState;
static void gate(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)size;GateState *state=opaque;state->calls++;
    check(at==GATE,"before instruction callback address");
    put(uc,UC_X86_REG_RAX,state->changed);
    put(uc,UC_X86_REG_RIP,GATE+16);uc_emu_stop(uc);
}
static void pointer_and_gate(void) {
    uc_engine *uc=engine();uint8_t *backing=calloc(1,4096);check(backing!=NULL,"caller buffer");
    const uint64_t addr=0x150000000ULL,alias=0x160000000ULL;
    ok(uc_mem_map_ptr(uc,addr,4096,UC_PROT_READ|UC_PROT_WRITE,backing),"map caller-owned pointer");
    uc_err e=uc_mem_map_ptr(uc,alias,4096,UC_PROT_READ|UC_PROT_WRITE,backing);
    int aliases=e==UC_ERR_OK;
    check(aliases || (PC_BLINK_BACKEND && e!=UC_ERR_OK),"alias accepted or explicitly unsupported");
    uint8_t code[]={0x48,0xba,0,0,0,0,0,0,0,0,0x48,0xc7,0x02,0x2a,0,0,0,0xc3};
    memcpy(code+2,&addr,8);ok(execute(uc,code,sizeof(code)),"write through caller-backed guest");
    uint64_t value=0;memcpy(&value,backing,8);check(value==42,"guest write visible in caller buffer at return");
    if(aliases) { ok(uc_mem_read(uc,alias,&value,8),"read alias");check(value==42,"accepted alias coherent"); }
    value=77;memcpy(backing,&value,8);
    uint8_t read[]={0x48,0xba,0,0,0,0,0,0,0,0,0x48,0x8b,0x02,0xc3};memcpy(read+2,&addr,8);
    ok(execute(uc,read,sizeof(read)),"read host mutation");check(get(uc,UC_X86_REG_RAX)==77,"host mutation visible before guest call");
    GateState state={.changed=99};uc_hook hook;
    ok(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)gate,&state,GATE,GATE),"code gate hook");
    ok(uc_ctl_remove_cache(uc,GATE,GATE+4096),"invalidate prior sentinel exit block");
    uint64_t sp=STACK+65536-40;put(uc,UC_X86_REG_RSP,sp);
    ok(uc_mem_write(uc,sp,&(uint64_t){GATE},8),"call sentinel");
    ok(uc_emu_start(uc,CODE,UINT64_MAX,1000000,10000),"callback stop");
    if(state.calls!=1 || get(uc,UC_X86_REG_RAX)!=99 || get(uc,UC_X86_REG_RIP)!=GATE+16)
        fprintf(stderr,"gate diagnostic calls=%u RAX=%llu RIP=%llx\n",state.calls,
            (unsigned long long)get(uc,UC_X86_REG_RAX),(unsigned long long)get(uc,UC_X86_REG_RIP));
    check(state.calls==1 && get(uc,UC_X86_REG_RAX)==99 && get(uc,UC_X86_REG_RIP)==GATE+16,"callback RIP survives old RET");
    backing[24]=0x93;
    if(aliases)ok(uc_mem_unmap(uc,alias,4096),"unmap alias");
    ok(uc_mem_unmap(uc,addr,4096),"unmap caller buffer");
    check(backing[24]==0x93,"host mutation preserved across unmap");
    ok(uc_mem_map_ptr(uc,addr,4096,UC_PROT_READ|UC_PROT_WRITE,backing),"map for close ownership");
    backing[25]=0x94;
    backing[0]=0x12;check(backing[0]==0x12,"caller remains owner");
    ok(uc_close(uc),"close pointer case");
    check(backing[25]==0x94,"host mutation preserved across close");free(backing);
}
typedef struct { uint8_t *backing;uint64_t address;unsigned calls; } CoherentState;
static void coherent_gate(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)at;(void)size;CoherentState *state=opaque;state->calls++;
    uint64_t v=0;
    ok(uc_mem_read(uc,state->address,&v,8),"callback reads published guest write");
    check(v==42,"guest store visible at callback entry");
    v=99;memcpy(state->backing,&v,8);
    ok(uc_mem_read(uc,state->address,&v,8),"native read after direct caller mutation");
    check(v==99,"caller mutation immediately visible inside callback");
    v=0xaabb;memcpy(state->backing+32,&v,8);
    uint64_t sp=get(uc,UC_X86_REG_RSP);
    ok(uc_mem_read(uc,sp,&v,8),"unbacked stack read after unrelated host mutation");
    check(v==CODE+22,"native stack read keeps original return address");
    uc_context *outer=NULL;ok(uc_context_alloc(uc,&outer),"coherent nested context");
    ok(uc_context_save(uc,outer),"coherent save outer context");
    sp=STACK+32768-40;uint64_t stop=GATE+64;
    ok(uc_mem_write(uc,sp,&stop,8),"coherent nested sentinel");put(uc,UC_X86_REG_RSP,sp);
    ok(uc_emu_start(uc,CODE+128,stop,1000000,1000),"nested caller-backed guest store");
    ok(uc_mem_read(uc,state->address+16,&v,8),"outer callback reads nested publication");
    check(v==77,"nested guest write visible to outer native callback");
    ok(uc_context_restore(uc,outer),"coherent restore outer context");
    ok(uc_context_free(outer),"coherent free outer context");
}
static void pointer_read_coherence(void) {
    uc_engine *uc=engine();uint8_t *backing=calloc(1,8192);check(backing!=NULL,"coherence caller buffer");
    uint64_t addr=0x150000000ULL;
    ok(uc_mem_map_ptr(uc,addr,8192,UC_PROT_READ|UC_PROT_WRITE,backing),"coherence backed pages");
    ok(uc_mem_map(uc,addr+8192,4096,UC_PROT_READ|UC_PROT_WRITE),"coherence adjacent unbacked page");
    uint8_t tail[8]={1,2,3,4,5,6,7,8},head[8]={9,10,11,12,13,14,15,16};
    memcpy(backing+4088,tail,8);memcpy(backing+4096,head,8);
    ok(uc_mem_read(uc,addr+4088,backing+4090,16),"overlapping cross-page caller destination");
    check(!memcmp(backing+4090,tail,8)&&!memcmp(backing+4098,head,8),"native read snapshots later source pages before overlapping write");
    memcpy(backing+8184,tail,8);ok(uc_mem_write(uc,addr+8192,head,8),"native write adjacent page");
    ok(uc_mem_protect(uc,addr,12288,UC_PROT_NONE),"guest no-access pages retain native API access");
    uint8_t joined[16];ok(uc_mem_read(uc,addr+8184,joined,sizeof(joined)),"cross-page caller/unbacked native read");
    check(!memcmp(joined,tail,8)&&!memcmp(joined+8,head,8),"cross-page native read coherent despite guest protection");
    memset(joined,0xa5,sizeof(joined));
    check(uc_mem_read(uc,addr+12280,joined,sizeof(joined))==UC_ERR_READ_UNMAPPED,"native cross-page unmapped read rejected");
    for(unsigned i=0;i<sizeof(joined);i++)check(joined[i]==0xa5,"failed native read keeps complete output");
    ok(uc_mem_protect(uc,addr,12288,UC_PROT_READ|UC_PROT_WRITE),"restore guest data access");
    const uint8_t ret=0xc3;ok(uc_mem_write(uc,GATE+32,&ret,1),"coherence native gate RET");
    CoherentState state={.backing=backing,.address=addr};uc_hook hook;
    ok(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)coherent_gate,&state,GATE+32,GATE+32),"coherence native gate");
    // mov rdx,addr; mov qword [rdx],42; call rax; mov rax,[rdx+32]; ret
    uint8_t outer[]={0x48,0xba,0,0,0,0,0,0,0,0,0x48,0xc7,0x02,42,0,0,0,
        0x48,0x89,0xc0,0xff,0xd0,0x90,0x48,0x8b,0x42,32,0xc3};
    memcpy(outer+2,&addr,8);put(uc,UC_X86_REG_RAX,GATE+32);
    uint8_t inner[]={0x48,0xba,0,0,0,0,0,0,0,0,0x48,0xc7,0x42,16,77,0,0,0,0xc3};
    memcpy(inner+2,&addr,8);ok(uc_mem_write(uc,CODE+128,inner,sizeof(inner)),"coherence nested code");
    ok(execute(uc,outer,sizeof(outer)),"guest resumes after coherent nested callback");
    check(state.calls==1&&get(uc,UC_X86_REG_RAX)==0xaabb,"unrelated native mutation imported before guest resumes");
    ok(uc_close(uc),"close coherence engine");free(backing);
}
typedef struct {
    uint8_t *backing,*code_backing;
    uint64_t address,code_address;
    unsigned outer_calls,inner_calls;
} PublicationState;
static void publication_inner_gate(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)at;(void)size;PublicationState *state=opaque;state->inner_calls++;
    uint64_t value=0;memcpy(&value,state->backing+4096,8);
    check(value==99,"nested guest store published before nested native callback");
    value=101;memcpy(state->backing+4096,&value,8);
    ok(uc_mem_protect(uc,state->address+4096,4096,UC_PROT_READ),"nested callback downgrades guest data protection");
    memcpy(&value,state->backing+4096,8);check(value==101,"nested downgrade preserves newer caller mutation");
    value=202;ok(uc_mem_write(uc,state->address+4104,&value,8),"native API write bypasses nested guest RO protection");
    memcpy(&value,state->backing+4104,8);check(value==202,"native RO API write immediately publishes backing");
}
static void publication_outer_gate(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)at;(void)size;PublicationState *state=opaque;state->outer_calls++;
    uint64_t value=0;memcpy(&value,state->backing,8);
    check(value==42,"pending guest store published before outer protection downgrade");
    value=77;memcpy(state->backing,&value,8);
    ok(uc_mem_protect(uc,state->address,4096,UC_PROT_READ),"outer callback downgrades writable page to RO");
    memcpy(&value,state->backing,8);check(value==77,"outer downgrade cannot overwrite newer caller bytes");
    value=88;ok(uc_mem_write(uc,state->address+8,&value,8),"native write to downgraded RO page");
    memcpy(&value,state->backing+8,8);check(value==88,"downgraded RO API write updates caller backing");
    // A callback can modify caller-owned executable bytes directly. Incoming
    // synchronization must continue scanning RX pages even when outgoing
    // publication skipped them; the resumed guest must decode the new bytes.
    state->code_backing[1]=73;
    state->backing[8192]=0xd3;
    ok(uc_mem_unmap(uc,state->address+8192,4096),"native callback relinquishes readonly backing view");
    check(state->backing[8192]==0xd3,"callback unmap retains newer caller RO bytes");
    uc_context *outer=NULL;ok(uc_context_alloc(uc,&outer),"publication nested caller context");
    ok(uc_context_save(uc,outer),"save caller before nested publication");
    uint64_t sp=STACK+32768-40,stop=GATE+64;
    ok(uc_mem_write(uc,sp,&stop,8),"publication nested sentinel");
    put(uc,UC_X86_REG_RSP,sp);put(uc,UC_X86_REG_R11,GATE+48);
    ok(uc_emu_start(uc,CODE+128,stop,1000000,1000),"nested execution crosses publication/protection boundary");
    check(get(uc,UC_X86_REG_RAX)==101,"nested guest imports RO edits after nested callback");
    memcpy(&value,state->backing+4096,8);check(value==101,"nested completion preserves caller RO value");
    ok(uc_context_restore(uc,outer),"restore outer state after nested publication");
    ok(uc_context_free(outer),"free publication caller context");
    value=211;memcpy(state->backing,&value,8);
}
static void backing_publication_boundaries(void) {
    uc_engine *uc=engine();uint8_t *backing=calloc(1,12288),*code=calloc(1,4096);
    check(backing && code,"publication caller allocations");
    const uint64_t address=0x180000000ULL,code_address=0x190000000ULL;
    const uint8_t function[]={0xb8,1,0,0,0,0xc3};memcpy(code,function,sizeof(function));
    ok(uc_mem_map_ptr(uc,address,8192,UC_PROT_READ|UC_PROT_WRITE,backing),"publication writable backing");
    ok(uc_mem_map_ptr(uc,address+8192,4096,UC_PROT_READ,backing+8192),"publication readonly lifetime backing");
    ok(uc_mem_map_ptr(uc,code_address,4096,UC_PROT_READ|UC_PROT_EXEC,code),"publication caller-owned RX code");
    const uint8_t ret=0xc3;ok(uc_mem_write(uc,GATE+32,&ret,1),"publication outer native gate RET");
    ok(uc_mem_write(uc,GATE+48,&ret,1),"publication inner native gate RET");
    PublicationState state={.backing=backing,.code_backing=code,.address=address,.code_address=code_address};
    uc_hook outer_hook,inner_hook;
    ok(uc_hook_add(uc,&outer_hook,UC_HOOK_CODE,(void *)publication_outer_gate,&state,GATE+32,GATE+32),"publication outer native gate");
    ok(uc_hook_add(uc,&inner_hook,UC_HOOK_CODE,(void *)publication_inner_gate,&state,GATE+48,GATE+48),"publication nested native gate");
    uint8_t inner[]={0x48,0xba,0,0,0,0,0,0,0,0,0x48,0xc7,0x02,99,0,0,0,
        0x41,0xff,0xd3,0x48,0x8b,0x02,0xc3};
    uint64_t second=address+4096;memcpy(inner+2,&second,8);
    ok(uc_mem_write(uc,CODE+128,inner,sizeof(inner)),"publication nested guest code");
    uint8_t outer[]={0x48,0xba,0,0,0,0,0,0,0,0,0x48,0xc7,0x02,42,0,0,0,
        0xff,0xd0,0x48,0x8b,0x1a,0x41,0xff,0xd3,0xc3};
    memcpy(outer+2,&address,8);put(uc,UC_X86_REG_RAX,GATE+32);put(uc,UC_X86_REG_R11,code_address);
    ok(execute(uc,outer,sizeof(outer)),"outer execution resumes after nested protection changes");
    check(state.outer_calls==1 && state.inner_calls==1,"both native publication callbacks ran once");
    check(get(uc,UC_X86_REG_RBX)==211 && get(uc,UC_X86_REG_RAX)==73,"guest sees final caller RO data and changed RX instructions");
    uint64_t value=0;memcpy(&value,backing,8);check(value==211,"RO outgoing skip preserves final native edit");
    memcpy(&value,backing+8,8);check(value==88,"RO outgoing skip retains native API write");
    memcpy(&value,backing+4096,8);check(value==101,"nested downgraded data persists after outer return");
    memcpy(&value,backing+4104,8);check(value==202,"nested readonly API writes persist after outer return");
    check(backing[8192]==0xd3,"unmapped readonly caller allocation remains owned by caller");

    // Stopped callers may edit both RO data and RX code without using uc_*.
    // Every new run still imports those pages, and invalidates changed code.
    value=212;memcpy(backing,&value,8);code[1]=74;
    // TCI exposes its direct map_ptr bytes but does not automatically detect
    // caller code changes for translation-cache invalidation. Blink's tested
    // boundary contract deliberately performs that detection itself.
    if(!PC_BLINK_BACKEND)ok(uc_ctl_remove_cache(uc,code_address,code_address+4096),"reference caller-code cache invalidation");
    uint8_t read_and_call[]={0x48,0xba,0,0,0,0,0,0,0,0,0x48,0x8b,0x1a,0x41,0xff,0xd3,0xc3};
    memcpy(read_and_call+2,&address,8);put(uc,UC_X86_REG_R11,code_address);
    ok(execute(uc,read_and_call,sizeof(read_and_call)),"new run imports direct caller RO and RX edits");
    check(get(uc,UC_X86_REG_RBX)==212 && get(uc,UC_X86_REG_RAX)==74,"new run observes edited readonly data and recached code");
    value=313;ok(uc_mem_write(uc,address,&value,8),"stopped native write to readonly mapped data");
    memcpy(&value,backing,8);check(value==313,"stopped RO API write immediately updates caller");
    ok(execute(uc,read_and_call,sizeof(read_and_call)),"guest reads stopped RO API write");
    check(get(uc,UC_X86_REG_RBX)==313,"native RO write survives skipped publication");

    ok(uc_mem_protect(uc,address,8192,UC_PROT_READ|UC_PROT_WRITE),"reenable writes after readonly publication");
    uint8_t write_again[]={0x48,0xba,0,0,0,0,0,0,0,0,0x48,0xc7,0x02,0xbc,1,0,0,
        0x48,0xc7,0x82,0,0x10,0,0,0x2b,2,0,0,0xc3};
    memcpy(write_again+2,&address,8);ok(execute(uc,write_again,sizeof(write_again)),"guest writes after protection reenabled");
    memcpy(&value,backing,8);check(value==444,"reenabled first page publishes new guest store");
    memcpy(&value,backing+4096,8);check(value==555,"reenabled second page publishes new guest store");
    value=666;memcpy(backing,&value,8);
    ok(uc_mem_protect(uc,address,8192,UC_PROT_READ),"stopped downgrade retains caller authority");
    memcpy(&value,backing,8);check(value==666,"stopped downgrade cannot republish stale guest bytes");
    code[1]=75;ok(uc_close(uc),"close optimized publication engine");
    memcpy(&value,backing,8);check(value==666 && code[1]==75,"close does not overwrite owned readonly backing");
    free(code);free(backing);
}
static void fxsave_rotations(void) {
    uc_engine *uc=engine();uc_context *ctx=NULL;
    ok(uc_context_alloc(uc,&ctx),"raw80 context allocation");
    const uint8_t save[]={0x48,0x0f,0xae,0x02,0xc3};
    const uint8_t restore[]={0x48,0x0f,0xae,0x0a,0xc3};
    const uint64_t fp_ip=0x170012345ULL,fp_dp=0x18006789aULL;
    for(unsigned top=0;top<8;top++) {
        uint16_t cw=0x27f,sw=(uint16_t)(top<<11),tw=0;
        uint8_t raw[8][16]={0};
        for(unsigned i=0;i<8;i++) {
            unsigned tag=i%4;tw|=(uint16_t)(tag<<(i*2));
            uint64_t mant=tag==1 ? 0 : (0x8000000000000000ULL|i);
            uint16_t exp=tag==1 ? 0 : tag==2 ? 0x7fff : 0x3fff;
            memcpy(raw[i],&mant,8);memcpy(raw[i]+8,&exp,2);
            ok(uc_reg_write(uc,UC_X86_REG_FP0+i,raw[i]),"opaque full80 FP write");
        }
        ok(uc_reg_write(uc,UC_X86_REG_FPCW,&cw),"FPCW");
        ok(uc_reg_write(uc,UC_X86_REG_FPSW,&sw),"FPSW TOP");
        ok(uc_reg_write(uc,UC_X86_REG_FPTAG,&tw),"full physical tags");
        ok(uc_reg_write(uc,UC_X86_REG_FIP,&fp_ip),"64bit FIP");
        ok(uc_reg_write(uc,UC_X86_REG_FDP,&fp_dp),"64bit FDP");
        for(unsigned i=0;i<16;i++) { uint64_t vector[2]={0x1122334455667700ULL+i,0xaabbccddeeff0000ULL+i};
            ok(uc_reg_write(uc,UC_X86_REG_XMM0+i,vector),"write XMM state"); }
        ok(uc_context_save(uc,ctx),"save raw80 context");
        uint8_t zero[16]={0};ok(uc_reg_write(uc,UC_X86_REG_FP0,zero),"mutate FP");
        ok(uc_context_restore(uc,ctx),"restore raw80 context");
        uint8_t surrounding[544];memset(surrounding,0xa5,sizeof(surrounding));
        ok(uc_mem_write(uc,DATA,surrounding,sizeof(surrounding)),"FXSAVE canaries");
        put(uc,UC_X86_REG_RDX,DATA+16);ok(execute(uc,save,sizeof(save)),"FXSAVE64");
        ok(uc_mem_read(uc,DATA,surrounding,sizeof(surrounding)),"read512byte save");
        for(unsigned i=0;i<16;i++)check(surrounding[i]==0xa5 && surrounding[528+i]==0xa5,"save bounds");
        uint8_t *frame=surrounding+16;unsigned abridged=0;
        for(unsigned i=0;i<8;i++) {
            if(((tw>>(2*i))&3)!=3)abridged|=1U<<i;
            check(!memcmp(frame+32+16*i,raw[(top+i)&7],10),"logical ST order and opaque80 bits");
        }
        check(frame[4]==abridged,"abridged tag is physical nonempty bitmap");
        uint64_t actual_ip=0,actual_dp=0;memcpy(&actual_ip,frame+8,8);memcpy(&actual_dp,frame+16,8);
        if(actual_ip!=fp_ip || (PC_BLINK_BACKEND && actual_dp!=fp_dp))fprintf(stderr,"FP pointer diagnostic expected=%llx,%llx actual=%llx,%llx\n",
            (unsigned long long)fp_ip,(unsigned long long)fp_dp,(unsigned long long)actual_ip,(unsigned long long)actual_dp);
        check(actual_ip==fp_ip && (!PC_BLINK_BACKEND || actual_dp==fp_dp),"64bit FIP and strict Blink FDP save");
        for(unsigned i=0;i<16;i++) { uint64_t vector[2]={0x1122334455667700ULL+i,0xaabbccddeeff0000ULL+i};
            check(!memcmp(frame+160+i*16,vector,16),"all16XMM save"); }
        uint16_t empty=0xffff;ok(uc_reg_write(uc,UC_X86_REG_FPTAG,&empty),"clear tags before FXRSTOR");
        for(unsigned i=0;i<16;i++)ok(uc_reg_write(uc,UC_X86_REG_XMM0+i,zero),"clear vectors before FXRSTOR");
        put(uc,UC_X86_REG_RDX,DATA+16);ok(execute(uc,restore,sizeof(restore)),"FXRSTOR64 actual instruction");
        uint16_t restored_sw=0,restored_tw=0;
        ok(uc_reg_read(uc,UC_X86_REG_FPSW,&restored_sw),"restored FPSW");
        ok(uc_reg_read(uc,UC_X86_REG_FPTAG,&restored_tw),"restored full tags");
        check(restored_sw==sw && restored_tw==tw,"restore every TOP/tag combination");
        for(unsigned i=0;i<8;i++) { uint8_t actual[16]={0};ok(uc_reg_read(uc,UC_X86_REG_FP0+i,actual),"restored physical FP");
            check(!memcmp(actual,raw[i],10),"restored opaque raw80 physical data"); }
        for(unsigned i=0;i<16;i++) { uint64_t actual[2],vector[2]={0x1122334455667700ULL+i,0xaabbccddeeff0000ULL+i};
            ok(uc_reg_read(uc,UC_X86_REG_XMM0+i,actual),"restored vector");check(!memcmp(actual,vector,16),"all16XMM restored"); }
    }
    ok(uc_context_free(ctx),"free raw context");ok(uc_close(uc),"close FP case");
}
typedef struct { unsigned calls;int fail; } NestedState;
static void nested_gate(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)at;(void)size;NestedState *state=opaque;state->calls++;
    uc_context *outer=NULL;ok(uc_context_alloc(uc,&outer),"nested caller context");
    ok(uc_context_save(uc,outer),"save nested caller");
    uint64_t sp=STACK+32768-40,stop=GATE+64;
    ok(uc_mem_write(uc,sp,&stop,8),"nested sentinel");put(uc,UC_X86_REG_RSP,sp);
    uc_err error=uc_emu_start(uc,CODE+128,stop,1000000,1000);
    uint64_t returned=get(uc,UC_X86_REG_RAX);
    check(state->fail ? error==UC_ERR_INSN_INVALID : error==UC_ERR_OK && returned==40,"nested isolated outcome");
    ok(uc_context_restore(uc,outer),"restore caller after nested run");
    ok(uc_context_free(outer),"free nested context");
    put(uc,UC_X86_REG_RAX,state->fail ? 41 : returned);
}
static void nested_callbacks(void) {
    uc_engine *uc=engine();NestedState state={0};uc_hook hook;
    const uint8_t ret=0xc3;ok(uc_mem_write(uc,GATE+32,&ret,1),"native gate RET");
    ok(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)nested_gate,&state,GATE+32,GATE+32),"nested callback hook");
    const uint8_t inner[]={0xb8,40,0,0,0,0xc3};
    ok(uc_mem_write(uc,CODE+128,inner,sizeof(inner)),"nested success code");
    uint8_t outer[]={0x49,0xbb,0,0,0,0,0,0,0,0,0x41,0xff,0xd3,0x48,0x83,0xc0,1,0xc3};
    uint64_t target=GATE+32;memcpy(outer+2,&target,8);
    ok(execute(uc,outer,sizeof(outer)),"outer run after nested callback");
    check(state.calls==1 && get(uc,UC_X86_REG_RAX)==41,"outer state resumes after nested call");
    const uint8_t invalid[]={0x0f,0x0b};state.fail=1;
    ok(uc_mem_write(uc,CODE+128,invalid,sizeof(invalid)),"nested fault code");
    ok(execute(uc,outer,sizeof(outer)),"outer survives nested fault");
    check(state.calls==2 && get(uc,UC_X86_REG_RAX)==42,"nested fault does not stop/corrupt parent");
    ok(uc_close(uc),"close nested engine");
}
static void fxrestore_validation(void) {
    uc_engine *uc=engine();uint8_t frame[512]={0};
    uint16_t cw=0x27f;uint32_t invalid_mxcsr=0x10000;
    memcpy(frame,&cw,2);memcpy(frame+24,&invalid_mxcsr,4);
    ok(uc_mem_write(uc,DATA,frame,sizeof(frame)),"invalid restore input");
    const uint8_t restore[]={0x48,0x0f,0xae,0x0a,0xc3};
    put(uc,UC_X86_REG_RDX,DATA);put(uc,UC_X86_REG_RAX,0x123456);
    uint16_t prior_cw=0,prior_sw=0,prior_tag=0;
    ok(uc_reg_read(uc,UC_X86_REG_FPCW,&prior_cw),"prior FPCW");
    ok(uc_reg_read(uc,UC_X86_REG_FPSW,&prior_sw),"prior FPSW");
    ok(uc_reg_read(uc,UC_X86_REG_FPTAG,&prior_tag),"prior tags");
    check(execute(uc,restore,sizeof(restore))==UC_ERR_EXCEPTION,"invalid MXCSR rejected");
    uint16_t actual=0;ok(uc_reg_read(uc,UC_X86_REG_FPCW,&actual),"failure FPCW");check(actual==prior_cw,"invalid restore keeps FPCW");
    ok(uc_reg_read(uc,UC_X86_REG_FPSW,&actual),"failure FPSW");check(actual==prior_sw,"invalid restore keeps FPSW");
    ok(uc_reg_read(uc,UC_X86_REG_FPTAG,&actual),"failure tags");check(actual==prior_tag,"invalid restore keeps tags");
    check(get(uc,UC_X86_REG_RAX)==0x123456,"invalid restore keeps integer state");
    uint8_t after[512];ok(uc_mem_read(uc,DATA,after,sizeof(after)),"invalid restore frame readback");
    check(!memcmp(after,frame,sizeof(frame)),"invalid restore input not modified");
    put(uc,UC_X86_REG_RDX,DATA+1);
    check(execute(uc,restore,sizeof(restore))==UC_ERR_EXCEPTION,"misaligned FXRSTOR rejected");
    ok(uc_close(uc),"close validation engine");
}
static void protection_and_syscalls(void) {
    uc_engine *uc=engine();
    ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ),"protect first guest page only");
    const uint8_t store[]={0x48,0xc7,0x02,0x2a,0,0,0,0xc3};
    put(uc,UC_X86_REG_RDX,DATA);
    check(execute(uc,store,sizeof(store))==UC_ERR_WRITE_PROT,"guest readonly write fault");
    put(uc,UC_X86_REG_RDX,DATA+4096);ok(execute(uc,store,sizeof(store)),"adjacent guest page writable");
    const uint8_t first[]={0xb8,42,0,0,0,0xc3},second[]={0xb8,43,0,0,0,0xc3};
    ok(execute(uc,first,sizeof(first)),"first decoded code");check(get(uc,UC_X86_REG_RAX)==42,"first result");
    ok(uc_ctl_remove_cache(uc,CODE,CODE+4096),"invalidate guest decode cache");
    ok(execute(uc,second,sizeof(second)),"rewritten code");check(get(uc,UC_X86_REG_RAX)==43,"cache rewrite observed");
    if(PC_BLINK_BACKEND) {
        const uint8_t syscall[]={0x66,0x0f,0x05};
        check(execute(uc,syscall,sizeof(syscall))!=UC_ERR_OK,"prefixed syscall cannot enter Linux host");
        const uint8_t interrupt[]={0xcd,0x80};
        check(execute(uc,interrupt,sizeof(interrupt))!=UC_ERR_OK,"INT80 cannot enter Linux host");
    }
    ok(uc_close(uc),"close protection case");
}
typedef struct { unsigned calls;uc_mem_type type;uint64_t address,ip;int size; } AtomicFault;
static bool atomic_fault(uc_engine *uc,uc_mem_type type,uint64_t address,int size,int64_t value,void *opaque) {
    (void)value;AtomicFault *fault=opaque;
    ++fault->calls;fault->type=type;fault->address=address;fault->size=size;fault->ip=get(uc,UC_X86_REG_RIP);
    return false;
}
static void atomic_inputs(uc_engine *uc,uint64_t address,uint64_t low,uint64_t high,uint64_t newlow,uint64_t newhigh,uint32_t flags) {
    put(uc,UC_X86_REG_RDI,address);put(uc,UC_X86_REG_RAX,low);put(uc,UC_X86_REG_RDX,high);
    put(uc,UC_X86_REG_RBX,newlow);put(uc,UC_X86_REG_RCX,newhigh);put(uc,UC_X86_REG_EFLAGS,flags);
}
static void atomic_fault_state(uc_engine *uc,uint64_t address,const uint64_t before[2],uint32_t flags) {
    check(get(uc,UC_X86_REG_RAX)==before[0] && get(uc,UC_X86_REG_RDX)==before[1],"CAS fault preserves compare registers");
    check(get(uc,UC_X86_REG_RBX)==0x1122334455667788ULL && get(uc,UC_X86_REG_RCX)==0x8877665544332211ULL,"CAS fault preserves replacement registers");
    check(get(uc,UC_X86_REG_RDI)==address && get(uc,UC_X86_REG_RIP)==CODE,"CAS fault keeps operand and original RIP");
    check(get(uc,UC_X86_REG_EFLAGS)==flags,"CAS fault preserves all flags");
}
static void compare_exchange_atomics(void) {
    uc_engine *uc=engine();
    const uint8_t cas16[]={0xf0,0x48,0x0f,0xc7,0x0f,0xc3};
    const uint8_t cas8[]={0xf0,0x0f,0xc7,0x0f,0xc3};
    const uint64_t initial[2]={0xfedcba9812345678ULL,0x98765432abcdef01ULL};
    const uint64_t replacement[2]={0x1122334455667788ULL,0x8877665544332211ULL};
    uint64_t actual[2]={0};uint32_t prior;
    ok(uc_mem_write(uc,DATA,initial,16),"initialize CMPXCHG16B destination");
    atomic_inputs(uc,DATA,initial[0],initial[1],replacement[0],replacement[1],0xa97);
    prior=(uint32_t)get(uc,UC_X86_REG_EFLAGS);
    ok(execute(uc,cas16,sizeof(cas16)),"LOCK CMPXCHG16B successful comparison");
    ok(uc_mem_read(uc,DATA,actual,16),"read CMPXCHG16B replacement");
    check(!memcmp(actual,replacement,16),"successful16B compare replaces complete destination");
    check(get(uc,UC_X86_REG_RAX)==initial[0] && get(uc,UC_X86_REG_RDX)==initial[1],"successful16B compare preserves expected registers");
    check(get(uc,UC_X86_REG_RBX)==replacement[0] && get(uc,UC_X86_REG_RCX)==replacement[1],"successful16B compare preserves replacement registers");
    check(get(uc,UC_X86_REG_EFLAGS)==(prior|0x40U),"successful16B compare changes only ZF");
    atomic_inputs(uc,DATA,initial[0],initial[1],0,0,0xad7);prior=(uint32_t)get(uc,UC_X86_REG_EFLAGS);
    ok(execute(uc,cas16,sizeof(cas16)),"LOCK CMPXCHG16B failed comparison");
    check(get(uc,UC_X86_REG_RAX)==replacement[0] && get(uc,UC_X86_REG_RDX)==replacement[1],"failed16B compare loads full RDX:RAX");
    check(get(uc,UC_X86_REG_EFLAGS)==(prior&~0x40U),"failed16B compare changes only ZF");
    ok(uc_mem_read(uc,DATA,actual,16),"read failed16B comparison destination");
    check(!memcmp(actual,replacement,16),"failed16B compare leaves destination bytes unchanged");

    // 8B is allowed at unaligned and split-page addresses. Upper halves of
    // expected registers survive success, but EDX:EAX assignments on failure
    // must clear their upper32 bits.
    const uint64_t addresses[]={DATA,DATA+3,DATA+4092};
    for(unsigned i=0;i<sizeof(addresses)/sizeof(addresses[0]);i++) {
        uint64_t address=addresses[i],low=0xc0decafe12345678ULL,high=0xdeadbeeffedcba98ULL;
        uint64_t combined=(replacement[1]&0xffffffffULL)<<32 | (replacement[0]&0xffffffffULL);
        ok(uc_mem_write(uc,address,initial,8),"initialize8B destination at page boundary case");
        atomic_inputs(uc,address,low,high,replacement[0],replacement[1],0xa97);
        prior=(uint32_t)get(uc,UC_X86_REG_EFLAGS);
        ok(execute(uc,cas8,sizeof(cas8)),"LOCK CMPXCHG8B aligned/unaligned/split success");
        ok(uc_mem_read(uc,address,actual,8),"read complete8B replacement");
        check(actual[0]==combined,"successful8B compare commits whole replacement including split page");
        check(get(uc,UC_X86_REG_RAX)==low && get(uc,UC_X86_REG_RDX)==high,"successful8B compare preserves full expected registers");
        check(get(uc,UC_X86_REG_EFLAGS)==(prior|0x40U),"successful8B comparison changes only ZF");
        atomic_inputs(uc,address,low,high,0,0,0xad7);prior=(uint32_t)get(uc,UC_X86_REG_EFLAGS);
        ok(execute(uc,cas8,sizeof(cas8)),"LOCK CMPXCHG8B mismatching comparison");
        check(get(uc,UC_X86_REG_RAX)==(combined&0xffffffffULL) && get(uc,UC_X86_REG_RDX)==(combined>>32),"failed8B comparison zero extends EAX/EDX writes");
        check(get(uc,UC_X86_REG_EFLAGS)==(prior&~0x40U),"failed8B comparison changes only ZF");
        ok(uc_mem_read(uc,address,actual,8),"read failed8B destination");check(actual[0]==combined,"failed8B comparison preserves destination");
    }
    // Exercise genuine bus initialization and repeated LOCK operations rather
    // than qualify shared-memory threading unsupported by this embedding.
    const uint8_t loop[]={0x48,0x8b,0x07,0x48,0x8b,0x57,0x08,0x48,0x8d,0x58,0x01,
        0x48,0x8d,0x4a,0x01,0xf0,0x48,0x0f,0xc7,0x0f,0x75,0xf1,0x49,0xff,0xc8,0x75,0xe5,0xc3};
    const uint64_t start[2]={7,13};ok(uc_mem_write(uc,DATA,start,16),"initialize repeated128-bit counter");
    put(uc,UC_X86_REG_RDI,DATA);put(uc,UC_X86_REG_R8,256);
    ok(execute(uc,loop,sizeof(loop)),"256 genuine locked128-bit compare exchanges");
    ok(uc_mem_read(uc,DATA,actual,16),"read repeated128-bit result");
    check(actual[0]==263 && actual[1]==269 && get(uc,UC_X86_REG_R8)==0,"bounded CAS loop commits both halves exactly");

    AtomicFault fault={0};uc_hook hook;
    ok(uc_hook_add(uc,&hook,UC_HOOK_MEM_INVALID,(void *)atomic_fault,&fault,1,0),"atomic invalid-memory diagnostics");
    ok(uc_mem_write(uc,DATA,initial,16),"initialize protected16B operand");
    ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ),"protect CAS destination against writes");
    for(unsigned mismatch=0;mismatch<2;mismatch++) {
        uint64_t compare[2]={initial[0]+mismatch,initial[1]};
        atomic_inputs(uc,DATA,compare[0],compare[1],replacement[0],replacement[1],0xad7);
        prior=(uint32_t)get(uc,UC_X86_REG_EFLAGS);fault=(AtomicFault){0};
        check(execute(uc,cas16,sizeof(cas16))==UC_ERR_WRITE_PROT,"16B CAS requires writable operand on success and mismatch");
        atomic_fault_state(uc,DATA,compare,prior);
        check(fault.calls==1 && fault.type==UC_MEM_WRITE_PROT && fault.address==DATA && fault.size==16 && fault.ip==CODE,"16B write fault reports exact operand width and original instruction");
        ok(uc_mem_read(uc,DATA,actual,16),"read protected16B operand");check(!memcmp(actual,initial,16),"write-denied CAS never alters destination");
    }
    ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE),"restore CAS first-page writes");
    ok(uc_mem_write(uc,DATA+4092,initial,8),"initialize split8B fault operand");
    const uint64_t compare[2]={0xdeadbeef12345679ULL,0xdecafbadfedcba98ULL};
    ok(uc_mem_protect(uc,DATA+4096,4096,UC_PROT_READ),"protect split operand second page");
    atomic_inputs(uc,DATA+4092,compare[0],compare[1],replacement[0],replacement[1],0xad7);
    prior=(uint32_t)get(uc,UC_X86_REG_EFLAGS);fault=(AtomicFault){0};
    check(execute(uc,cas8,sizeof(cas8))==UC_ERR_WRITE_PROT,"mismatching split8B compare still preflights second-page write");
    atomic_fault_state(uc,DATA+4092,compare,prior);
    check(fault.calls==1 && fault.type==UC_MEM_WRITE_PROT && fault.address==DATA+4096 && fault.size==8 && fault.ip==CODE,"split8B write fault identifies second page and full operand");
    ok(uc_mem_read(uc,DATA+4092,actual,8),"read split8B operand after fault");check(actual[0]==initial[0],"split-page fault never partially writes or updates comparison state");
    ok(uc_mem_protect(uc,DATA+4096,4096,UC_PROT_NONE),"deny split operand second-page reads");
    atomic_inputs(uc,DATA+4092,compare[0],compare[1],replacement[0],replacement[1],0xad7);
    prior=(uint32_t)get(uc,UC_X86_REG_EFLAGS);fault=(AtomicFault){0};
    check(execute(uc,cas8,sizeof(cas8))==UC_ERR_READ_PROT,"split8B read preflight rejects inaccessible second page");
    atomic_fault_state(uc,DATA+4092,compare,prior);
    check(fault.calls==1 && fault.type==UC_MEM_READ_PROT && fault.address==DATA+4096 && fault.size==8 && fault.ip==CODE,"split8B read fault gives exact second page and width");
    ok(uc_mem_protect(uc,DATA+4096,4096,UC_PROT_READ|UC_PROT_WRITE),"restore split CAS second page");
    atomic_inputs(uc,DATA+8192,compare[0],compare[1],replacement[0],replacement[1],0xad7);
    prior=(uint32_t)get(uc,UC_X86_REG_EFLAGS);fault=(AtomicFault){0};
    check(execute(uc,cas16,sizeof(cas16))==UC_ERR_READ_UNMAPPED,"unmapped16B operand faults before mutation");
    atomic_fault_state(uc,DATA+8192,compare,prior);
    check(fault.calls==1 && fault.type==UC_MEM_READ_UNMAPPED && fault.address==DATA+8192 && fault.size==16 && fault.ip==CODE,"unmapped16B fault precise");
    atomic_inputs(uc,DATA+1,compare[0],compare[1],replacement[0],replacement[1],0xad7);
    prior=(uint32_t)get(uc,UC_X86_REG_EFLAGS);fault=(AtomicFault){0};
    check(execute(uc,cas16,sizeof(cas16))==UC_ERR_EXCEPTION,"misaligned16B operand raises CPU exception");
    atomic_fault_state(uc,DATA+1,compare,prior);check(!fault.calls,"alignment exception is not mislabeled as memory protection");
    ok(uc_close(uc),"close CAS engine without destroying global bus");
    uc=engine();ok(uc_mem_write(uc,DATA,start,16),"second engine CAS state");
    atomic_inputs(uc,DATA,start[0],start[1],replacement[0],replacement[1],0xa97);
    ok(execute(uc,cas16,sizeof(cas16)),"global bus survives first engine destruction");
    ok(uc_mem_read(uc,DATA,actual,16),"second engine CAS output");check(!memcmp(actual,replacement,16),"second engine genuine locked compare works");
    ok(uc_close(uc),"close second CAS engine");
}
int main(void) {
#if PC_BLINK_BACKEND
    execution_counters();
#endif
#if PC_BLINK_BACKEND && PC_BLINK_BLOCK_DISPATCH
    block_dispatch_boundaries();
    block_branch_boundaries();
#endif
    mutable_fetch_boundaries();
    fprintf(stderr,"Stage: flags/context\n");leaf_and_flags();
    fprintf(stderr,"Stage: pointer/callback\n");pointer_and_gate();
    if(PC_BLINK_BACKEND) { fprintf(stderr,"Stage: caller-backed read coherence\n");pointer_read_coherence(); }
    fprintf(stderr,"Stage: backing publication boundaries\n");backing_publication_boundaries();
    fprintf(stderr,"Stage: raw80 save\n");fxsave_rotations();
    fprintf(stderr,"Stage: nested callbacks\n");nested_callbacks();
    fprintf(stderr,"Stage: restore validation\n");fxrestore_validation();
    fprintf(stderr,"Stage: protections/syscalls\n");protection_and_syscalls();
    fprintf(stderr,"Stage: checked8/16-byte atomics\n");compare_exchange_atomics();
    printf("%u CPU embedding boundary checks passed (%s)\n",checks,PC_BLINK_BACKEND ? "Blink" : "TCI reference");
    return 0;
}

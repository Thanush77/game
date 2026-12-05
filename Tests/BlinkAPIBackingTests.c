// SPDX-License-Identifier: GPL-2.0-or-later
// Explicit backing ownership conformance only, never GTA qualification.
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define CODE UINT64_C(0x140000000)
#define DATA UINT64_C(0x150000000)
#define STACK UINT64_C(0x70000000)
#define GATE UINT64_C(0x71000000)
#define STACK_BYTES 65536U
#define DATA_BYTES (6U*4096U)
static unsigned checks;
static bool idle_skip;
static bool direct_backing;
typedef struct { uc_engine *uc;uint8_t *code,*data;unsigned outer_calls,inner_calls; } Fixture;
static void check(bool yes,const char *name) {
    if(!yes) { fprintf(stderr,"FAILED: %s\n",name);exit(1); }checks++;
}
static void ok(uc_err error,const char *name) { check(error==UC_ERR_OK,name); }
static void put(uc_engine *uc,int reg,uint64_t v) { ok(uc_reg_write(uc,reg,&v),"write register"); }
static uint64_t get(uc_engine *uc,int reg) { uint64_t v=0;ok(uc_reg_read(uc,reg,&v),"read register");return v; }
static uint64_t value(const uint8_t *p) { uint64_t v;memcpy(&v,p,8);return v; }
static Fixture fixture(bool api_only) {
    Fixture f={0};ok(uc_open(UC_ARCH_X86,UC_MODE_64,&f.uc),"open genuine Blink engine");
    if(direct_backing)ok(uc_blink_enable_direct_backing(f.uc),"enable direct borrowed backing before maps");
    if(idle_skip) {
        ok(uc_blink_enable_idle_publication_skip(f.uc),"enable conservative idle boundary skipping before maps");
        ok(uc_blink_enable_idle_publication_skip(f.uc),"repeat unmapped opt-in remains idempotent");
    }
#if defined(PC_BLINK_BLOCK_DISPATCH) && PC_BLINK_BLOCK_DISPATCH
    ok(uc_blink_enable_block_dispatch(f.uc),"enable experimental decoded-data dispatch before maps");
#endif
    if(api_only) {
        ok(uc_blink_require_api_backing_updates(f.uc),"enable explicit ownership before first map");
        ok(uc_blink_require_api_backing_updates(f.uc),"repeated unmapped ownership opt-in is idempotent");
    }
    if(direct_backing) {
        check(!posix_memalign((void **)&f.code,4096,4096),"aligned code backing");
        check(!posix_memalign((void **)&f.data,4096,DATA_BYTES),"aligned data backing");
        memset(f.code,0,4096);memset(f.data,0,DATA_BYTES);
    } else { f.code=calloc(1,4096);f.data=calloc(1,DATA_BYTES);check(f.code&&f.data,"allocate owned backing"); }
    ok(uc_mem_map_ptr(f.uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC,f.code),"map caller code as RX data");
    ok(uc_mem_map_ptr(f.uc,DATA,DATA_BYTES,UC_PROT_READ|UC_PROT_WRITE,f.data),"map complete caller data");
    ok(uc_mem_map(f.uc,STACK,STACK_BYTES,UC_PROT_READ|UC_PROT_WRITE),"map unbacked stack");
    ok(uc_mem_map(f.uc,GATE,4096,UC_PROT_READ|UC_PROT_EXEC),"map unbacked gates");
    check(uc_blink_require_api_backing_updates(f.uc)==UC_ERR_ARG,"cannot change contract after any mapping");
    check(uc_blink_enable_idle_publication_skip(f.uc)==UC_ERR_ARG,"idle skipping cannot change after mappings");
    const uint8_t ret=0xc3;
    ok(uc_mem_write(f.uc,GATE+32,&ret,1),"initialize native callback RET");
    ok(uc_mem_write(f.uc,GATE+48,&ret,1),"initialize nested callback RET");
    put(f.uc,UC_X86_REG_EFLAGS,0x202);return f;
}
static void finish(Fixture *f) {
    if(direct_backing) {
        PCBlinkExecutionStats stats={0};ok(uc_blink_execution_stats(f->uc,&stats),"direct backing stats");
        check(stats.direct_backing_pages_mapped>=7,"real borrowed page admission");
    }
    ok(uc_close(f->uc),"close engine without taking caller backing ownership");free(f->code);free(f->data);
}
static uc_err run(Fixture *f,uint64_t address) {
    uint64_t sp=STACK+STACK_BYTES-40,stop=GATE;
    uc_err e=uc_mem_write(f->uc,sp,&stop,8);if(e)return e;
    e=uc_reg_write(f->uc,UC_X86_REG_RSP,&sp);if(e)return e;
    return uc_emu_start(f->uc,address,GATE,2000000,100000);
}
static uc_err code(Fixture *f,const uint8_t *bytes,size_t size) {
    uc_err e=uc_mem_write(f->uc,CODE,bytes,size);return e?e:run(f,CODE);
}
static void reset_data(Fixture *f,uint8_t fill) {
    uint8_t bytes[DATA_BYTES];memset(bytes,fill,sizeof(bytes));
    ok(uc_mem_write(f->uc,DATA,bytes,sizeof(bytes)),"reset complete backing through UC API");
}
static void entire_data(Fixture *f,const uint8_t *expected,const char *name) {
    uint8_t actual[DATA_BYTES];ok(uc_mem_read(f->uc,DATA,actual,sizeof(actual)),"read full published data");
    check(!memcmp(actual,expected,sizeof(actual)),name);
    check(!memcmp(f->data,expected,sizeof(actual)),"every guest byte published to caller backing");
}
static void default_gate(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)at;(void)size;Fixture *f=opaque;f->outer_calls++;
    check(value(f->data)==42,"generic callback sees published guest store");
    uint64_t v=99;memcpy(f->data,&v,8);
    ok(uc_mem_read(uc,DATA,&v,8),"generic API read sees direct callback edit");
    check(v==99,"generic callback caller remains authoritative");
}
static void default_direct_edits(void) {
    Fixture f=fixture(false);const uint8_t leaf[]={0xb8,1,0,0,0,0xc3};
    ok(code(&f,leaf,sizeof(leaf)),"cache original generic RX instruction");
    f.code[1]=43;ok(run(&f,CODE),"generic run imports direct RX caller patch");
    check(get(f.uc,UC_X86_REG_RAX)==43,"generic direct code patch decoded afresh");
    uint64_t v=77;memcpy(f.data,&v,8);put(f.uc,UC_X86_REG_RDI,DATA);
    const uint8_t read[]={0x48,0x8b,0x07,0xc3};
    ok(code(&f,read,sizeof(read)),"generic run imports direct RW caller edit");
    check(get(f.uc,UC_X86_REG_RAX)==77,"generic direct data edit visible");
    uc_hook hook=0;ok(uc_hook_add(f.uc,&hook,UC_HOOK_CODE,(void *)default_gate,&f,GATE+32,GATE+32),"generic direct-edit callback");
    const uint8_t callback[]={0x48,0xc7,0x07,42,0,0,0,0x41,0xff,0xd3,0x48,0x8b,0x07,0xc3};
    put(f.uc,UC_X86_REG_R11,GATE+32);ok(code(&f,callback,sizeof(callback)),"generic callback mutation imported on resume");
    check(f.outer_calls==1&&get(f.uc,UC_X86_REG_RAX)==99,"generic direct callback mutation survives resume");finish(&f);
}
static void explicit_api_writes(bool api_only) {
    Fixture f=fixture(api_only);const uint8_t leaf[]={0xb8,1,0,0,0,0xc3};
    ok(code(&f,leaf,sizeof(leaf)),"execute original backed RX function");
    uint8_t changed=73;ok(uc_mem_write(f.uc,CODE+1,&changed,1),"API patch to guest RX function");
    check(f.code[1]==73,"RX API write immediately mirrors caller");ok(run(&f,CODE),"API code patch invalidates decode cache");
    check(get(f.uc,UC_X86_REG_RAX)==73,"guest executes API-patched RX bytes");
    uint64_t v=313;ok(uc_mem_write(f.uc,DATA,&v,8),"explicit writable API update");
    check(value(f.data)==313,"RW API update immediately mirrors caller");
    put(f.uc,UC_X86_REG_RDI,DATA);const uint8_t read[]={0x48,0x8b,0x07,0xc3};
    ok(code(&f,read,sizeof(read)),"guest sees writable API update");check(get(f.uc,UC_X86_REG_RAX)==313,"RW API value exact");
    ok(uc_mem_protect(f.uc,DATA,4096,UC_PROT_READ),"stopped caller downgrades data to RO");
    v=414;ok(uc_mem_write(f.uc,DATA,&v,8),"API write bypasses guest RO protection");
    ok(run(&f,CODE),"guest sees API update to RO backing");
    check(get(f.uc,UC_X86_REG_RAX)==414&&value(f.data)==414,"RO API write remains coherent");finish(&f);
}
static void repeated_stores(bool api_only) {
    Fixture f=fixture(api_only);uint8_t expected[DATA_BYTES];uint64_t pattern=UINT64_C(0x1122334455667788);
    reset_data(&f,0xa5);memset(expected,0xa5,sizeof(expected));
    const uint8_t stosq[]={0xf3,0x48,0xab,0xc3};size_t words=(4*4096-32)/8;
    put(f.uc,UC_X86_REG_RDI,DATA+13);put(f.uc,UC_X86_REG_RCX,words);put(f.uc,UC_X86_REG_RAX,pattern);
    for(size_t i=0;i<words;i++)memcpy(expected+13+8*i,&pattern,8);
    ok(code(&f,stosq,sizeof(stosq)),"generic REP STOSQ publishes every crossed page");
    entire_data(&f,expected,"forward repeated stores preserve full canaries");
    reset_data(&f,0xa5);memset(expected,0xa5,sizeof(expected));words=1025;
    const uint8_t reverse[]={0xfd,0xf3,0x48,0xab,0xfc,0xc3};size_t last=4*4096+7;
    put(f.uc,UC_X86_REG_RDI,DATA+last);put(f.uc,UC_X86_REG_RCX,words);put(f.uc,UC_X86_REG_RAX,pattern);
    for(size_t i=0;i<words;i++)memcpy(expected+last-8*i,&pattern,8);
    ok(code(&f,reverse,sizeof(reverse)),"backward REP STOSQ publishes all earlier pages");
    entire_data(&f,expected,"backward repeated stores preserve all canaries");
    for(size_t i=0;i<sizeof(expected);i++)expected[i]=(uint8_t)(i*31U+9U);
    ok(uc_mem_write(f.uc,DATA,expected,sizeof(expected)),"API initializes repeated-move input");
    memmove(expected+3*4096+7,expected+3,1025*8);
    const uint8_t movsq[]={0xf3,0x48,0xa5,0xc3};
    put(f.uc,UC_X86_REG_RSI,DATA+3);put(f.uc,UC_X86_REG_RDI,DATA+3*4096+7);put(f.uc,UC_X86_REG_RCX,1025);
    ok(code(&f,movsq,sizeof(movsq)),"generic REP MOVSQ publishes every destination page");
    entire_data(&f,expected,"repeated moves preserve complete copied ranges and canaries");finish(&f);
}
static void atomic_stores(bool api_only) {
    Fixture f=fixture(api_only);uint8_t expected[DATA_BYTES];memset(expected,0xa5,sizeof(expected));reset_data(&f,0xa5);
    const uint8_t cas8[]={0xf0,0x0f,0xc7,0x0f,0xc3};uint64_t address=DATA+4092;
    uint64_t initial=UINT64_C(0x12345678aabbccdd),replacement=UINT64_C(0x3344556699aabbcc);
    ok(uc_mem_write(f.uc,address,&initial,8),"initialize split-page 8-byte CAS");
    put(f.uc,UC_X86_REG_RDI,address);put(f.uc,UC_X86_REG_RAX,(uint32_t)initial);put(f.uc,UC_X86_REG_RDX,initial>>32);
    put(f.uc,UC_X86_REG_RBX,(uint32_t)replacement);put(f.uc,UC_X86_REG_RCX,replacement>>32);
    ok(code(&f,cas8,sizeof(cas8)),"read-reserved split-page CMPXCHG8B commits backing");
    memcpy(expected+4092,&replacement,8);entire_data(&f,expected,"split-page atomic replacement exact");
    const uint8_t cas16[]={0xf0,0x48,0x0f,0xc7,0x0f,0xc3};const uint64_t first[2]={7,13},next[2]={263,269};
    address=DATA+8192;ok(uc_mem_write(f.uc,address,first,16),"initialize read-reserved 16-byte CAS");
    put(f.uc,UC_X86_REG_RDI,address);put(f.uc,UC_X86_REG_RAX,first[0]);put(f.uc,UC_X86_REG_RDX,first[1]);
    put(f.uc,UC_X86_REG_RBX,next[0]);put(f.uc,UC_X86_REG_RCX,next[1]);
    ok(code(&f,cas16,sizeof(cas16)),"CMPXCHG16B commits both read-reserved halves");
    memcpy(expected+8192,next,16);entire_data(&f,expected,"all atomic and earlier dirty pages published");finish(&f);
}
typedef struct {
    Fixture *fixture;unsigned calls;uint64_t pattern;
    uc_mem_type last_type;uint64_t last_address;int last_size;int64_t last_write;
} FaultState;
static bool partial_fault(uc_engine *uc,uc_mem_type type,uint64_t address,int size,int64_t write,void *opaque) {
    (void)uc;FaultState *s=opaque;s->calls++;
    s->last_type=type;s->last_address=address;s->last_size=size;s->last_write=write;
    check(type==UC_MEM_WRITE_PROT&&address==DATA+4096,"partial REP reports real denied destination");
    check(value(s->fixture->data+4080)==s->pattern&&value(s->fixture->data+4088)==s->pattern,
          "fault callback already sees every earlier successful store");return false;
}
static void partial_repeated_fault(bool api_only) {
    Fixture f=fixture(api_only);reset_data(&f,0xa5);uint8_t expected[DATA_BYTES];memset(expected,0xa5,sizeof(expected));
    uint64_t pattern=UINT64_C(0x0123456789abcdef);FaultState state={.fixture=&f,.pattern=pattern};uc_hook hook=0;
    ok(uc_hook_add(f.uc,&hook,UC_HOOK_MEM_INVALID,(void *)partial_fault,&state,1,0),"capture partial REP fault");
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_READ),"deny repeated-store second page");
    put(f.uc,UC_X86_REG_RDI,DATA+4080);put(f.uc,UC_X86_REG_RCX,4);put(f.uc,UC_X86_REG_RAX,pattern);
    const uint8_t rep[]={0xf3,0x48,0xab,0xc3};uc_err result=code(&f,rep,sizeof(rep));
    if(result!=UC_ERR_WRITE_PROT || state.calls!=1) {
        fprintf(stderr,"partial REP diagnosis: apiOnly=%u result=%d (%s) faultCalls=%u "
                "lastType=%d lastAddress=0x%llx lastSize=%d lastWrite=0x%llx\n",
                api_only?1U:0U,(int)result,uc_strerror(result),state.calls,(int)state.last_type,
                (unsigned long long)state.last_address,state.last_size,(unsigned long long)state.last_write);
        fprintf(stderr,"backing bytes [DATA+4080, DATA+4112):");
        for(size_t i=4080;i<4112;i++)fprintf(stderr," %02x",f.data[i]);
        fputc('\n',stderr);
    }
    check(result==UC_ERR_WRITE_PROT,"partial REP really faults");
    check(state.calls==1,"single actual partial-store fault observed");memcpy(expected+4080,&pattern,8);memcpy(expected+4088,&pattern,8);
    entire_data(&f,expected,"fault exit retains completed prefix and untouched denied page");finish(&f);
}
static void checked_string_semantics(bool api_only) {
    Fixture f=fixture(api_only);reset_data(&f,0xa5);
    const uint8_t stosq[]={0xf3,0x48,0xab,0xc3};
    put(f.uc,UC_X86_REG_RDI,DATA+4092);put(f.uc,UC_X86_REG_RCX,2);put(f.uc,UC_X86_REG_RAX,0);
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_READ),"deny half of first split element");
    check(code(&f,stosq,sizeof(stosq))==UC_ERR_WRITE_PROT,"split REP element faults before any bytes change");
    check(get(f.uc,UC_X86_REG_RDI)==DATA+4092&&get(f.uc,UC_X86_REG_RCX)==2,"faulted first element leaves indexes and count unchanged");
    check(value(f.data+4088)==UINT64_C(0xa5a5a5a5a5a5a5a5),"writable half of denied element untouched");
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_READ|UC_PROT_WRITE),"repair denied page for guest restart");
    ok(run(&f,CODE),"restart same REP with preserved registers");
    check(get(f.uc,UC_X86_REG_RCX)==0&&get(f.uc,UC_X86_REG_RDI)==DATA+4108,"restarted REP commits exactly remaining elements");
    check(value(f.data+4092)==0&&value(f.data+4100)==0,"restart publishes both repaired elements");
    const uint8_t movsb[]={0xf3,0xa4,0xc3};
    put(f.uc,UC_X86_REG_RSI,DATA);put(f.uc,UC_X86_REG_RDI,DATA);put(f.uc,UC_X86_REG_RCX,16);
    ok(code(&f,movsb,sizeof(movsb)),"REP self-copy executes every element");
    check(get(f.uc,UC_X86_REG_RCX)==0&&get(f.uc,UC_X86_REG_RSI)==DATA+16&&get(f.uc,UC_X86_REG_RDI)==DATA+16,"self-copy consumes count and advances both indexes");
    put(f.uc,UC_X86_REG_RSI,UINT64_MAX);put(f.uc,UC_X86_REG_RDI,UINT64_MAX);put(f.uc,UC_X86_REG_RCX,0);
    ok(code(&f,movsb,sizeof(movsb)),"zero REP count never accesses invalid indexes");
    check(get(f.uc,UC_X86_REG_RSI)==UINT64_MAX&&get(f.uc,UC_X86_REG_RDI)==UINT64_MAX,"zero count preserves index payload");
    const uint8_t scas[]={0xae,0xc3};uint8_t one=1;ok(uc_mem_write(f.uc,DATA,&one,1),"SCAS operand");
    put(f.uc,UC_X86_REG_RAX,0);put(f.uc,UC_X86_REG_RDI,DATA);put(f.uc,UC_X86_REG_RCX,999);
    ok(code(&f,scas,sizeof(scas)),"single SCAS ignores count");
    check((get(f.uc,UC_X86_REG_EFLAGS)&0x8d5)==0x95,"SCAS subtracts destination from accumulator with correct flags");
    check(get(f.uc,UC_X86_REG_RCX)==999&&get(f.uc,UC_X86_REG_RDI)==DATA+1,"single SCAS advances once without decrementing count");
    const uint8_t cmps[]={0xf3,0xa6,0xc3};const uint8_t source[]={1,2,3},dest[]={1,4,3};
    ok(uc_mem_write(f.uc,DATA,source,3),"REPE source");ok(uc_mem_write(f.uc,DATA+32,dest,3),"REPE destination");
    put(f.uc,UC_X86_REG_RSI,DATA);put(f.uc,UC_X86_REG_RDI,DATA+32);put(f.uc,UC_X86_REG_RCX,3);
    ok(code(&f,cmps,sizeof(cmps)),"REPE compare stops at differing second element");
    check(get(f.uc,UC_X86_REG_RCX)==1&&get(f.uc,UC_X86_REG_RSI)==DATA+2&&get(f.uc,UC_X86_REG_RDI)==DATA+34,"REPE retains correct completed prefix");
    check((get(f.uc,UC_X86_REG_EFLAGS)&0x41)==1,"CMPS uses source minus destination");
    const uint8_t scan_fault[]={0xf2,0xae,0xc3};one=1;ok(uc_mem_write(f.uc,DATA+4095,&one,1),"faulting REPNE first byte");
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_NONE),"deny REPNE second read");
    put(f.uc,UC_X86_REG_RAX,0);put(f.uc,UC_X86_REG_RDI,DATA+4095);put(f.uc,UC_X86_REG_RCX,2);put(f.uc,UC_X86_REG_EFLAGS,0x202);
    check(code(&f,scan_fault,sizeof(scan_fault))==UC_ERR_READ_PROT,"REPNE read fault occurs after successful comparison");
    check(get(f.uc,UC_X86_REG_RDI)==DATA+4096&&get(f.uc,UC_X86_REG_RCX)==1,"fault retains completed comparison index and count");
    check((get(f.uc,UC_X86_REG_EFLAGS)&0x8d5)==0,"REPNE fault restores instruction-entry arithmetic flags");
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_READ|UC_PROT_WRITE),"repair comparison read page");
    const uint64_t low=UINT64_C(0x50000000);ok(uc_mem_map(f.uc,low,4096,UC_PROT_READ|UC_PROT_WRITE),"map 32-bit address operand");
    uint32_t word=0x89abcdef;ok(uc_mem_write(f.uc,low,&word,4),"address override LODSD operand");
    const uint8_t lodsd[]={0x67,0xad,0xc3};put(f.uc,UC_X86_REG_RSI,UINT64_C(0xabc0000050000000));put(f.uc,UC_X86_REG_RAX,UINT64_MAX);
    ok(code(&f,lodsd,sizeof(lodsd)),"address override uses low32 source index");
    check(get(f.uc,UC_X86_REG_RAX)==word&&get(f.uc,UC_X86_REG_RSI)==low+4,"LODSD clears high RAX and address update clears high RSI");
    reset_data(&f,0xa5);put(f.uc,UC_X86_REG_RDI,DATA);put(f.uc,UC_X86_REG_RCX,UINT64_MAX);put(f.uc,UC_X86_REG_RAX,0);
    const uint8_t stosb[]={0xf3,0xaa};ok(uc_mem_write(f.uc,CODE,stosb,sizeof(stosb)),"initialize bounded huge REP");
    uint64_t sp=STACK+STACK_BYTES-40;put(f.uc,UC_X86_REG_RSP,sp);
    check(uc_emu_start(f.uc,CODE,GATE,1,1)==UC_ERR_OK,"explicit deadline interrupts huge REP without completing it");
    check(get(f.uc,UC_X86_REG_RIP)==CODE&&get(f.uc,UC_X86_REG_RCX)>UINT64_MAX-2048,"interrupted REP keeps restart PC and bounded partial count");
    check(get(f.uc,UC_X86_REG_RDI)<DATA+2048,"inner deadline bounds actual destination progress");
    const uint8_t locked[]={0xf0,0xaa,0xc3};check(code(&f,locked,sizeof(locked))==UC_ERR_INSN_INVALID,"LOCK string instruction is rejected");
    const uint8_t io[]={0xf3,0x6c,0xc3};check(code(&f,io,sizeof(io))==UC_ERR_INSN_INVALID,"string port IO cannot escape user-mode bridge");
    finish(&f);
}
static void bulk_string_semantics(bool api_only) {
    Fixture f=fixture(api_only);uint8_t expected[DATA_BYTES];
    const uint64_t pattern=UINT64_C(0x0123456789abcdef);
    for(unsigned width=0;width<4;width++) {
        reset_data(&f,0xa5);memset(expected,0xa5,sizeof(expected));
        uint8_t instruction[4]={0xf3,0xaa,0xc3,0};size_t length=3;
        if(width==1) { instruction[0]=0x66;instruction[1]=0xf3;instruction[2]=0xab;instruction[3]=0xc3;length=4; }
        if(width==2)instruction[1]=0xab;
        if(width==3) { instruction[1]=0x48;instruction[2]=0xab;instruction[3]=0xc3;length=4; }
        unsigned unit=1U<<width,count=8192/unit;
        for(unsigned i=0;i<count;i++)memcpy(expected+125+i*unit,&pattern,unit);
        put(f.uc,UC_X86_REG_RAX,pattern);put(f.uc,UC_X86_REG_RDI,DATA+125);put(f.uc,UC_X86_REG_RCX,count);
        ok(code(&f,instruction,length),"bulk STOS across unaligned page boundaries");
        entire_data(&f,expected,"bulk pattern matches scalar element semantics");
        check(get(f.uc,UC_X86_REG_RDI)==DATA+125+8192 && !get(f.uc,UC_X86_REG_RCX),"bulk STOS final registers");
    }
    reset_data(&f,0);for(unsigned i=0;i<DATA_BYTES;i++)expected[i]=(uint8_t)(i*73+11);
    ok(uc_mem_write(f.uc,DATA,expected,sizeof(expected)),"initialize bulk-copy source");
    const uint8_t movsb[]={0xf3,0xa4,0xc3};
    memcpy(expected+8195,expected+127,6000);
    put(f.uc,UC_X86_REG_RSI,DATA+127);put(f.uc,UC_X86_REG_RDI,DATA+8195);put(f.uc,UC_X86_REG_RCX,6000);
    ok(code(&f,movsb,sizeof(movsb)),"bulk MOVSB unequal page offsets");entire_data(&f,expected,"bulk MOVSB full contents");
    reset_data(&f,0xa5);memset(expected,0xa5,sizeof(expected));expected[0]=0x37;
    ok(uc_mem_write(f.uc,DATA,expected,sizeof(expected)),"initialize overlap propagation");
    for(unsigned i=1;i<=2048;i++)expected[i]=expected[i-1];
    put(f.uc,UC_X86_REG_RSI,DATA);put(f.uc,UC_X86_REG_RDI,DATA+1);put(f.uc,UC_X86_REG_RCX,2048);
    ok(code(&f,movsb,sizeof(movsb)),"overlapping forward REP propagates");entire_data(&f,expected,"overlap must not use memmove");
    reset_data(&f,0xa5);memset(expected,0xa5,sizeof(expected));
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_READ),"deny page after bulk prefix");
    put(f.uc,UC_X86_REG_RDI,DATA);put(f.uc,UC_X86_REG_RCX,8192);put(f.uc,UC_X86_REG_RAX,0x6b);
    const uint8_t stosb[]={0xf3,0xaa,0xc3};
    check(code(&f,stosb,sizeof(stosb))==UC_ERR_WRITE_PROT,"bulk REP faults at first denied page");
    memset(expected,0x6b,4096);entire_data(&f,expected,"bulk fault preserves completed prefix only");
    check(get(f.uc,UC_X86_REG_RDI)==DATA+4096 && get(f.uc,UC_X86_REG_RCX)==4096,"bulk fault restart registers");
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_READ|UC_PROT_WRITE),"repair bulk REP page");
    ok(run(&f,CODE),"restart bulk REP at same instruction");memset(expected+4096,0x6b,4096);
    entire_data(&f,expected,"bulk restart commits only remaining bytes");
    reset_data(&f,0x2d);memset(expected,0x2d,sizeof(expected));
    memset(expected+12288,0xa5,8192);ok(uc_mem_write(f.uc,DATA,expected,sizeof(expected)),"distinct source-fault destination sentinels");
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_NONE),"deny second MOVS source page");
    put(f.uc,UC_X86_REG_RSI,DATA);put(f.uc,UC_X86_REG_RDI,DATA+12288);put(f.uc,UC_X86_REG_RCX,8192);
    check(code(&f,movsb,sizeof(movsb))==UC_ERR_READ_PROT,"bulk MOVS faults before reading denied source");
    check(get(f.uc,UC_X86_REG_RSI)==DATA+4096 && get(f.uc,UC_X86_REG_RDI)==DATA+16384 && get(f.uc,UC_X86_REG_RCX)==4096,"source fault retains exact completed prefix registers");
    memset(expected+12288,0x2d,4096);entire_data(&f,expected,"source fault never touches denied page or later destination");
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_READ|UC_PROT_WRITE),"repair source page");
    reset_data(&f,0xa5);memset(expected,0xa5,sizeof(expected));
    put(f.uc,UC_X86_REG_EFLAGS,0x602);put(f.uc,UC_X86_REG_RDI,DATA+8191);put(f.uc,UC_X86_REG_RCX,8192);
    put(f.uc,UC_X86_REG_RAX,0x4c);ok(code(&f,stosb,sizeof(stosb)),"backward REP retains scalar direction semantics");
    memset(expected,0x4c,8192);entire_data(&f,expected,"backward REP contents");
    check(get(f.uc,UC_X86_REG_RDI)==DATA-1 && !get(f.uc,UC_X86_REG_RCX),"backward REP final registers");
    put(f.uc,UC_X86_REG_EFLAGS,0x202);
    if(direct_backing) {
        const uint64_t alias=UINT64_C(0x160000000);
        reset_data(&f,0xa5);memset(expected,0xa5,sizeof(expected));expected[0]=0x73;
        ok(uc_mem_write(f.uc,DATA,expected,sizeof(expected)),"initialize direct alias source");
        check(uc_mem_map_ptr(f.uc,alias,DATA_BYTES,UC_PROT_READ|UC_PROT_WRITE,f.data)==UC_ERR_ARG,"overlapping caller aliases remain rejected by the VM contract");
        entire_data(&f,expected,"rejected alias never alters caller storage");
    }
    PCBlinkExecutionStats stats={0};ok(uc_blink_execution_stats(f.uc,&stats),"bulk counters");
#if !defined(PC_BLINK_REP_CHUNKS) || PC_BLINK_REP_CHUNKS
    check(stats.rep_chunk_calls>0 && stats.rep_chunk_bytes>=40000,"bulk path actually exercised");
#else
    check(!stats.rep_chunk_calls && !stats.rep_chunk_bytes,"scalar control retains ordinary behavior");
#endif
    finish(&f);
}
static void inner_gate(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)at;(void)size;Fixture *f=opaque;f->inner_calls++;
    check(value(f->data+4096)==99,"nested native boundary publishes pending guest store");
    check(uc_blink_require_api_backing_updates(uc)==UC_ERR_ARG,"nested callback cannot switch ownership");
    uint64_t v=101;ok(uc_mem_write(uc,DATA+4096,&v,8),"nested native API mutation");
    ok(uc_mem_protect(uc,DATA+4096,4096,UC_PROT_READ),"nested callback retires RW page");
    v=202;ok(uc_mem_write(uc,DATA+4104,&v,8),"nested API write on downgraded RO page");
}
static void outer_gate(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)at;(void)size;Fixture *f=opaque;f->outer_calls++;
    check(value(f->data)==42,"outer callback sees complete guest publication");
    uint64_t v=77;ok(uc_mem_write(uc,DATA,&v,8),"outer native API update before downgrade");
    ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ),"outer callback retires writable backing");
    v=88;ok(uc_mem_write(uc,DATA+8,&v,8),"outer native API RO write");
    uint8_t instruction=73;ok(uc_mem_write(uc,CODE+257,&instruction,1),"callback API patch to cached RX function");
    uc_context *saved=NULL;ok(uc_context_alloc(uc,&saved),"allocate outer context");ok(uc_context_save(uc,saved),"save outer CPU state");
    uint64_t sp=STACK+32768-40,stop=GATE+64;ok(uc_mem_write(uc,sp,&stop,8),"nested return sentinel");
    put(uc,UC_X86_REG_RSP,sp);put(uc,UC_X86_REG_RDI,DATA+4096);put(uc,UC_X86_REG_R11,GATE+48);
    ok(uc_emu_start(uc,CODE+128,stop,2000000,10000),"nested guest resumes through native API ownership");
    check(get(uc,UC_X86_REG_RAX)==101&&value(f->data+4096)==101&&value(f->data+4104)==202,
          "nested guest and published RO backing retain native updates");
    ok(uc_context_restore(uc,saved),"restore outer CPU context");ok(uc_context_free(saved),"free outer context");
    v=211;ok(uc_mem_write(uc,DATA,&v,8),"final outer API update on readonly page");
    instruction=0xd3;ok(uc_mem_write(uc,DATA+8192,&instruction,1),"API view mutation before unmap");
    ok(uc_mem_unmap(uc,DATA+8192,4096),"callback relinquishes caller-owned view");
    check(f->data[8192]==0xd3,"unmapping retains owned caller bytes");
}
static void nested_and_protection(bool api_only) {
    Fixture f=fixture(api_only);uc_hook outer=0,inner=0;
    const uint8_t leaf[]={0xb8,1,0,0,0,0xc3};ok(uc_mem_write(f.uc,CODE+256,leaf,sizeof(leaf)),"initialize cached RX leaf");
    ok(run(&f,CODE+256),"cache RX leaf before callback mutation");
    const uint8_t nested[]={0x48,0xc7,0x07,99,0,0,0,0x41,0xff,0xd3,0x48,0x8b,0x07,0xc3};
    ok(uc_mem_write(f.uc,CODE+128,nested,sizeof(nested)),"initialize nested guest program");
    ok(uc_hook_add(f.uc,&outer,UC_HOOK_CODE,(void *)outer_gate,&f,GATE+32,GATE+32),"attach outer native callback");
    ok(uc_hook_add(f.uc,&inner,UC_HOOK_CODE,(void *)inner_gate,&f,GATE+48,GATE+48),"attach nested native callback");
    const uint8_t main[]={0x48,0xc7,0x07,42,0,0,0,0x41,0xff,0xd3,0x48,0x8b,0x1f,0x41,0xff,0xd2,0xc3};
    put(f.uc,UC_X86_REG_RDI,DATA);put(f.uc,UC_X86_REG_R11,GATE+32);put(f.uc,UC_X86_REG_R10,CODE+256);
    ok(code(&f,main,sizeof(main)),"outer execution resumes after nested callbacks and downgrades");
    check(f.outer_calls==1&&f.inner_calls==1,"both native boundaries reached exactly once");
    check(get(f.uc,UC_X86_REG_RBX)==211&&get(f.uc,UC_X86_REG_RAX)==73,"guest observes final RO API data and RX instruction patch");
    check(value(f.data)==211&&value(f.data+8)==88&&value(f.data+4096)==101&&value(f.data+4104)==202,
          "all nested/protection native writes remain published");
    uint64_t v=313;ok(uc_mem_write(f.uc,DATA,&v,8),"stopped readonly API update after nested run");
    const uint8_t read[]={0x48,0x8b,0x07,0xc3};ok(code(&f,read,sizeof(read)),"new run sees stopped RO API update");
    check(get(f.uc,UC_X86_REG_RAX)==313,"stopped readonly API update exact");
    ok(uc_mem_protect(f.uc,DATA,8192,UC_PROT_READ|UC_PROT_WRITE),"reenable guest writes after RO publication");
    const uint8_t store[]={0x48,0xc7,0x07,0xbc,1,0,0,0x48,0xc7,0x87,0,0x10,0,0,0x2b,2,0,0,0xc3};
    ok(code(&f,store,sizeof(store)),"guest stores after protection reenabled");
    check(value(f.data)==444&&value(f.data+4096)==555,"reenabled pages publish new guest stores");finish(&f);
}
static void page_lifetimes(bool api_only) {
    Fixture f=fixture(api_only),other=fixture(api_only);
    const uint8_t increment[]={0x48,0xff,0x07,0xc3};
    uint64_t v=13;
    ok(uc_mem_write(f.uc,DATA+4096,&v,8),"initialize original view before pointer cache");
    v=1000;ok(uc_mem_write(other.uc,DATA+4096,&v,8),"same guest address belongs to another VM");
    put(f.uc,UC_X86_REG_RDI,DATA+4096);put(other.uc,UC_X86_REG_RDI,DATA+4096);
    ok(code(&f,increment,sizeof(increment)),"warm original VM data and publication");
    ok(code(&other,increment,sizeof(increment)),"warm distinct VM at same guest address");
    check(value(f.data+4096)==14&&value(other.data+4096)==1001,"VM data allocations remain distinct");
    // Insert enough lower-address pages to move and grow the adapter's map
    // array, then remove only the middle page of a caller-owned allocation.
    ok(uc_mem_map(f.uc,UINT64_C(0x20000000),257*4096,UC_PROT_READ|UC_PROT_WRITE),"grow and move page metadata array");
    ok(uc_mem_unmap(f.uc,DATA+4096,4096),"discard committed middle page and its cached data pointer");
    uint8_t *replacement=calloc(1,4096);check(replacement!=NULL,"allocate independent replacement caller view");
    v=100;memcpy(replacement,&v,8);
    ok(uc_mem_map_ptr(f.uc,DATA+4096,4096,UC_PROT_READ|UC_PROT_WRITE,replacement),"remap same guest address to new VM data");
    ok(run(&f,CODE),"guest store follows replacement page after metadata movement");
    check(value(replacement)==101&&value(f.data+4096)==14,"new view published without touching relinquished backing");
    check(value(other.data+4096)==1001,"remapping one VM leaves other VM unchanged");
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_NONE),"remove actual guest permissions from cached page");
    check(run(&f,CODE)==UC_ERR_WRITE_PROT,"cached native data grants no guest read-modify-write permission");
    check(value(replacement)==101,"faulting protected store leaves replacement untouched");
    v=211;ok(uc_mem_write(f.uc,DATA+4096,&v,8),"debug API writes cached anonymous data through PROT_NONE");
    ok(uc_mem_protect(f.uc,DATA+4096,4096,UC_PROT_READ|UC_PROT_WRITE),"restore guest permissions without replacing anonymous data");
    ok(run(&f,CODE),"restored guest access sees intervening API mutation");
    check(value(replacement)==212&&value(f.data+4096)==14,"permission changes preserve owned replacement data");
    ok(uc_mem_unmap(f.uc,DATA+4096,4096),"discard cached replacement view");
    free(replacement);
    ok(uc_mem_map(f.uc,DATA+4096,4096,UC_PROT_READ|UC_PROT_WRITE),"remap freed backed address as zeroed anonymous data");
    ok(run(&f,CODE),"guest writes new unbacked page after backing was freed");
    v=0;ok(uc_mem_read(f.uc,DATA+4096,&v,8),"read new unbacked page through VM data");
    check(v==1&&value(f.data+4096)==14,"new unbacked mapping starts fresh and never revives old backing");
    ok(run(&other,CODE),"other VM remains executable after first VM page replacement");
    check(value(other.data+4096)==1002,"other VM retains its independent committed data");
    finish(&f);finish(&other);
}
typedef struct { unsigned calls; } GuardState;
static bool active_guard(uc_engine *uc,uc_mem_type type,uint64_t address,int size,int64_t value_,void *opaque) {
    (void)type;(void)address;(void)size;(void)value_;((GuardState *)opaque)->calls++;
    check(uc_blink_require_api_backing_updates(uc)==UC_ERR_ARG,"active empty engine cannot switch contract");return false;
}
static void stopping_gate(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)at;(void)size;Fixture *f=opaque;
    check(value(f->data)==42,"pending guest store publishes before the stopping callback");
    uint64_t changed=43;ok(uc_mem_write(uc,DATA,&changed,8),"native callback writes both owned views");
    ok(uc_emu_stop(uc),"stop this run without executing a gate RET");
}
static void idle_stopping_boundary(void) {
    Fixture f=fixture(true);uc_hook hook=0;
    ok(uc_hook_add(f.uc,&hook,UC_HOOK_CODE,(void *)stopping_gate,&f,GATE+32,GATE+32),"attach stopping native boundary");
    const uint8_t body[]={0x48,0xb8,0,0,0,0x50,1,0,0,0,0x48,0xc7,0x00,42,0,0,0,
        0x48,0xb8,0x20,0,0,0x71,0,0,0,0,0xff,0xe0};
    ok(code(&f,body,sizeof(body)),"real guest write and native stopping callback execute");
    check(value(f.data)==43,"native update remains visible after the redundant run boundary");
    PCBlinkExecutionStats stats={0};ok(uc_blink_execution_stats(f.uc,&stats),"observe completed CPU counters");
    check(stats.retired_instructions==4 && (direct_backing ? !stats.backing_bytes_published : stats.backing_bytes_published>=4096),"actual guest write visible with expected copy path");
    check(idle_skip ? stats.backing_idle_publications_skipped>=1 : !stats.backing_idle_publications_skipped,
        "only explicit idle mode skips the no-instruction second boundary");
    finish(&f);
}
static void ownership_guards(void) {
    check(uc_blink_require_api_backing_updates(NULL)==UC_ERR_HANDLE,"null engine ownership query rejected");
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc),"open guard engine");GuardState state={0};uc_hook hook=0;
    ok(uc_hook_add(uc,&hook,UC_HOOK_MEM_INVALID,(void *)active_guard,&state,1,0),"attach unmapped fetch guard");
    check(uc_emu_start(uc,CODE,GATE,100000,1)==UC_ERR_FETCH_UNMAPPED,"unmapped guard fetch really faults");
    check(state.calls==1,"active guard callback observed without any previous mapping");
    ok(uc_blink_require_api_backing_updates(uc),"stopped never-mapped engine can choose contract");
    ok(uc_mem_map(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE),"guard engine first actual mapping");
    ok(uc_mem_unmap(uc,DATA,4096),"guard engine releases its only mapping");
    check(uc_blink_require_api_backing_updates(uc)==UC_ERR_ARG,"unmap cannot erase mapping-history guard");
    ok(uc_close(uc),"close guard engine");
}
static void mixed_direct_and_mirrored(void) {
    Fixture f=fixture(true);uint8_t *allocation=calloc(1,8192+4096);
    check(allocation!=NULL,"fallback caller buffer");
    uint8_t *unaligned=allocation+1;uint64_t addr=DATA+DATA_BYTES+4096;
    ok(uc_mem_map_ptr(f.uc,addr,8192,UC_PROT_READ|UC_PROT_WRITE,unaligned),"unaligned fallback map");
    put(f.uc,UC_X86_REG_RDI,addr+4093);
    const uint8_t add[]={0x48,0xff,0x07,0xc3};
    ok(code(&f,add,sizeof(add)),"cross-page fallback update beside direct pages");
    check(value(unaligned+4093)==1,"fallback mirror published correctly");
    PCBlinkExecutionStats stats={0};ok(uc_blink_execution_stats(f.uc,&stats),"mixed mode stats");
    check(stats.direct_backing_pages_mapped==(direct_backing ? 7U : 0U),"unaligned fallback never mislabeled direct");
    ok(uc_mem_unmap(f.uc,addr,8192),"release fallback map");
    check(value(unaligned+4093)==1,"unmap never clears caller buffer");free(allocation);
    ok(uc_mem_unmap(f.uc,DATA,4096),"detach actual borrowed leaf");
    ok(uc_blink_execution_stats(f.uc,&stats),"detached borrowed leaf stats");
    check(stats.direct_backing_pages_detached==(direct_backing ? 1U : 0U),"borrow detached before core frees allocation");
    finish(&f);
}
static int benchmark_bulk_strings(void) {
    direct_backing=true;idle_skip=true;Fixture f=fixture(true);
    const uint8_t stosq[]={0xf3,0x48,0xab,0xc3};ok(uc_mem_write(f.uc,CODE,stosq,sizeof(stosq)),"benchmark program");
    clock_t began=clock();
    for(unsigned i=0;i<2000;i++) {
        put(f.uc,UC_X86_REG_RDI,DATA);put(f.uc,UC_X86_REG_RCX,DATA_BYTES/8);put(f.uc,UC_X86_REG_RAX,i);
        ok(run(&f,CODE),"benchmark REP execution");
    }
    double seconds=(double)(clock()-began)/CLOCKS_PER_SEC;
    PCBlinkExecutionStats stats;ok(uc_blink_execution_stats(f.uc,&stats),"benchmark counters");
    for(unsigned i=0;i<DATA_BYTES;i+=8)check(value(f.data+i)==1999,"benchmark final pattern");
    printf("{\"cpuSeconds\":%.6f,\"bytes\":%u,\"repChunkBytes\":%llu,\"scope\":\"authored host REP fill benchmark, not GTA FPS\"}\n",seconds,2000U*DATA_BYTES,(unsigned long long)stats.rep_chunk_bytes);
    finish(&f);return 0;
}
int main(int argc,char **argv) {
    if(argc==2 && !strcmp(argv[1],"--benchmark"))return benchmark_bulk_strings();
    for(unsigned direct=0;direct<2;direct++)for(unsigned skip=0;skip<2;skip++) {
        direct_backing=direct!=0;
        mixed_direct_and_mirrored();
        idle_skip=skip!=0;ownership_guards();default_direct_edits();idle_stopping_boundary();
        for(unsigned mode=0;mode<2;mode++) {
            explicit_api_writes(mode!=0);repeated_stores(mode!=0);atomic_stores(mode!=0);
            partial_repeated_fault(mode!=0);checked_string_semantics(mode!=0);bulk_string_semantics(mode!=0);nested_and_protection(mode!=0);
            page_lifetimes(mode!=0);
        }
    }
    printf("{\"passed\":true,\"checks\":%u,\"defaultDirectCallerEditsPreserved\":true,"
           "\"apiOnlyBackingContractTested\":true,\"gtaTested\":false,\"standaloneGta60SecondsQualified\":false,"
           "\"idleSkippingCompared\":true,\"directBackingCompared\":true,\"scope\":\"Blink backing ownership, direct data pages and no-instruction publication skip\"}\n",checks);
    return 0;
}

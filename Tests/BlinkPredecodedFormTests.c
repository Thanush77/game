// SPDX-License-Identifier: GPL-2.0-or-later
// Differential check of the adapter's pre-decoded block path against Blink's
// own single-instruction path (block dispatch off) on the same random register,
// flag and memory states. Every integer form, the extra forms (LEA, MOV r,imm,
// Jcc, 64-bit IMUL and shifts), 128-bit SSE moves, and exact instruction-budget
// and `until` stops inside longer blocks. Authored encodings only; no game code.
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CODE UINT64_C(0x140000000)
#define DATA UINT64_C(0x180000000)
#define STACK UINT64_C(0x70000000)
static unsigned checks,cases;
static uint64_t seed=0x9e3779b97f4a7c15ULL;
static uint64_t rnd(void) { seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;return seed; }
static void ok(uc_err e,int line) { if(e) { fprintf(stderr,"engine error %s at line %d\n",uc_strerror(e),line);exit(1); } }
#define OK(x) ok((x),__LINE__)
static const int gpr[16]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,UC_X86_REG_RSP,UC_X86_REG_RBP,
    UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,UC_X86_REG_R9,UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,
    UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15};
static const int xmm[16]={UC_X86_REG_XMM0,UC_X86_REG_XMM1,UC_X86_REG_XMM2,UC_X86_REG_XMM3,UC_X86_REG_XMM4,
    UC_X86_REG_XMM5,UC_X86_REG_XMM6,UC_X86_REG_XMM7,UC_X86_REG_XMM8,UC_X86_REG_XMM9,UC_X86_REG_XMM10,
    UC_X86_REG_XMM11,UC_X86_REG_XMM12,UC_X86_REG_XMM13,UC_X86_REG_XMM14,UC_X86_REG_XMM15};
typedef struct { uint64_t reg[16],flags,rip;uint8_t vec[16][16];uint8_t data[8192];uc_err error; } State;
// Pass 1 maps the code page read/execute; pass 2 read/write/execute, where the
// block path checks each instruction's bytes instead of the whole block.
static bool writable_code;
static uc_engine *engine(bool blocks) {
    uc_engine *uc=NULL;OK(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    if(blocks)OK(uc_blink_enable_block_dispatch(uc));
    OK(uc_mem_map(uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC|(writable_code ? UC_PROT_WRITE : 0)));
    OK(uc_mem_map(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
    OK(uc_mem_map(uc,DATA+4096,4096,UC_PROT_READ));   // stores here fault
    OK(uc_mem_map(uc,STACK,65536,UC_PROT_READ|UC_PROT_WRITE));
    return uc;
}
static void load(uc_engine *uc,const State *s,const uint8_t *code,size_t length) {
    OK(uc_mem_write(uc,CODE,code,length));
    OK(uc_mem_write(uc,DATA,s->data,4096));
    for(unsigned i=0;i<16;i++) { OK(uc_reg_write(uc,gpr[i],&s->reg[i]));OK(uc_reg_write(uc,xmm[i],s->vec[i])); }
    OK(uc_reg_write(uc,UC_X86_REG_EFLAGS,&s->flags));
}
static void save(uc_engine *uc,State *s,uc_err error) {
    memset(s,0,sizeof(*s));s->error=error;
    for(unsigned i=0;i<16;i++) { OK(uc_reg_read(uc,gpr[i],&s->reg[i]));OK(uc_reg_read(uc,xmm[i],s->vec[i])); }
    OK(uc_reg_read(uc,UC_X86_REG_EFLAGS,&s->flags));OK(uc_reg_read(uc,UC_X86_REG_RIP,&s->rip));
    OK(uc_mem_read(uc,DATA,s->data,4096));
}
static uc_engine *fast,*reference;
static PCBlinkExecutionStats fast_before;
// Runs one state on both engines and requires identical results.
static void compare(const char *name,const uint8_t *code,size_t length,const State *in,uint64_t until,size_t count) {
    State a,b;
    load(fast,in,code,length);load(reference,in,code,length);
    uc_err ea=uc_emu_start(fast,CODE,until,0,count),eb=uc_emu_start(reference,CODE,until,0,count);
    save(fast,&a,ea);save(reference,&b,eb);
    checks++;
    if(memcmp(&a,&b,sizeof(a))) {
        fprintf(stderr,"MISMATCH %s (count %zu until +%llu): error %d/%d rip %llx/%llx flags %llx/%llx\n",name,count,
            (unsigned long long)(until-CODE),ea,eb,(unsigned long long)a.rip,(unsigned long long)b.rip,
            (unsigned long long)a.flags,(unsigned long long)b.flags);
        for(unsigned i=0;i<16;i++)if(a.reg[i]!=b.reg[i])fprintf(stderr,"  r%u %llx / %llx (in %llx)\n",i,
            (unsigned long long)a.reg[i],(unsigned long long)b.reg[i],(unsigned long long)in->reg[i]);
        for(unsigned i=0;i<16;i++)if(memcmp(a.vec[i],b.vec[i],16))fprintf(stderr,"  xmm%u differs\n",i);
        if(memcmp(a.data,b.data,4096))fprintf(stderr,"  data differs\n");
        exit(1);
    }
}
static void random_state(State *s) {
    memset(s,0,sizeof(*s));
    for(unsigned i=0;i<16;i++) {
        uint64_t r=rnd();
        // Mostly small/edge values so flags, overflow and zero cases occur.
        switch(r&7) { case 0:s->reg[i]=0;break;case 1:s->reg[i]=1;break;case 2:s->reg[i]=~UINT64_C(0);break;
        case 3:s->reg[i]=UINT64_C(1)<<63;break;case 4:s->reg[i]=0x7fffffff;break;case 5:s->reg[i]=rnd()&0xff;break;
        default:s->reg[i]=rnd(); }
        for(unsigned j=0;j<16;j++)s->vec[i][j]=(uint8_t)rnd();
    }
    // Memory operands use [rbx+rsi*s+disp8] / [rbp+disp8] / [rsp+disp8].
    s->reg[3]=DATA+(rnd()&4095);                     // rbx: anywhere in the page (cross-page cases too)
    if(!(rnd()&3))s->reg[3]&=~UINT64_C(15);          // often 16-byte aligned
    s->reg[6]=rnd()&15;                              // rsi
    s->reg[5]=DATA+64+(rnd()&1023);                  // rbp
    s->reg[4]=STACK+0x8000;                          // rsp
    for(unsigned i=0;i<4096;i++)s->data[i]=(uint8_t)rnd();
    s->flags=2|(rnd()&0x8d5);                        // CF PF AF ZF SF OF
}
typedef struct { const char *name;uint8_t code[16];unsigned length; } Form;
static void forms(const Form *list,size_t n,unsigned states) {
    uint8_t code[64];
    for(size_t f=0;f<n;f++) {
        // The instruction alone, and after an integer operation so it runs
        // mid-block; NOP padding ends both at a fixed address.
        for(unsigned prefix=0;prefix<2;prefix++) {
            size_t at=0;
            if(prefix) { code[at++]=0x48;code[at++]=0x01;code[at++]=0xd7; } // add rdi,rdx
            memcpy(code+at,list[f].code,list[f].length);at+=list[f].length;
            size_t jump_end=at;
            // mov r14d,0x55, skipped by a taken Jcc. R14 is no form's operand,
            // so every other register's result is compared.
            code[at++]=0x41;code[at++]=0xbe;code[at++]=0x55;code[at++]=0;code[at++]=0;code[at++]=0;
            code[at++]=0x90;
            (void)jump_end;
            for(unsigned s=0;s<states;s++) {
                State in;random_state(&in);
                compare(list[f].name,code,at,&in,CODE+at,0);cases++;
            }
        }
    }
}
static void run_all(void);
int main(void) {
    uint64_t predecoded=0;
    for(unsigned pass=0;pass<2;pass++) {
        writable_code=pass==1;
        fast=engine(true);reference=engine(false);
        OK(uc_blink_execution_stats(fast,&fast_before));
        run_all();
        PCBlinkExecutionStats after;OK(uc_blink_execution_stats(fast,&after));
        predecoded+=after.integer_dispatch_instructions-fast_before.integer_dispatch_instructions;
        OK(uc_close(fast));OK(uc_close(reference));
    }
    if(predecoded<cases) { fprintf(stderr,"pre-decoded path barely used: %llu\n",(unsigned long long)predecoded);return 1; }
    printf("{\"passed\":true,\"reference\":\"blink-single-instruction\",\"cases\":%u,\"checks\":%u,\"predecodedInstructions\":%llu,\"gtaVTested\":false}\n",
        cases,checks,(unsigned long long)predecoded);
    return 0;
}
static void run_all(void) {
    static const Form extra[]={
        // RIP-relative operands into the middle of DATA (fixed by the block
        // address), with and without a segment override (Blink's ComputeAddress
        // reads RIP): a stale RIP would still hit mapped, different bytes.
        {"mov rax,[rip+d]",{0x48,0x8b,0x05,0xf9,0x03,0x00,0x40},7},
        {"add [rip+d],ecx",{0x01,0x0d,0xfa,0x03,0x00,0x40},6},
        {"mov rax,fs:[rip+d]",{0x64,0x48,0x8b,0x05,0xf8,0x03,0x00,0x40},8},
        {"lea rdx,[rip+d]",{0x48,0x8d,0x15,0x10,0,0,0},7},
        {"lea rax,[rbx+rsi*2+8]",{0x48,0x8d,0x44,0x73,0x08},5},
        {"lea eax,[rbx+rsi*2+8]",{0x8d,0x44,0x73,0x08},4},
        {"lea r9,[rip+0x1234]",{0x4c,0x8d,0x0d,0x34,0x12,0,0},7},
        {"lea rcx,[rsp+0x10]",{0x48,0x8d,0x4c,0x24,0x10},5},
        {"lea rdx,[rsi*8+0x100]",{0x48,0x8d,0x14,0xf5,0x00,0x01,0,0},8},
        {"lea r15d,[rbp-1]",{0x44,0x8d,0x7d,0xff},4},
        {"mov eax,imm32",{0xb8,0x78,0x56,0x34,0x92},5},
        {"mov r11d,imm32",{0x41,0xbb,0xff,0xff,0xff,0xff},6},
        {"mov rdi,imm64",{0x48,0xbf,1,2,3,4,5,6,7,0x88},10},
        {"mov r13,imm64",{0x49,0xbd,0xf0,0xde,0xbc,0x9a,0x78,0x56,0x34,0x12},10},
        {"imul rax,rcx,imm32",{0x48,0x69,0xc1,0xf0,0xd8,0xff,0xff},7},
        {"imul r10,[rbx],imm32",{0x4c,0x69,0x13,0x10,0x27,0,0},7},
        {"imul rdx,rbx,imm8",{0x48,0x6b,0xd3,0xfd},4},
        {"imul r8,[rbp+8],imm8",{0x4c,0x6b,0x45,0x08,0x7f},5},
        {"imul rax,rcx",{0x48,0x0f,0xaf,0xc1},4},
        {"imul r12,[rbx+rsi*4]",{0x4c,0x0f,0xaf,0x24,0xb3},5},
        {"shl rcx,5",{0x48,0xc1,0xe1,0x05},4},
        {"shr rdx,63",{0x48,0xc1,0xea,0x3f},4},
        {"sar r9,1",{0x49,0xc1,0xf9,0x01},4},
        {"sal rax,0",{0x48,0xc1,0xf0,0x00},4},
        {"shl qword [rbx],64",{0x48,0xc1,0x23,0x40},4},
        {"sar qword [rbp+16],33",{0x48,0xc1,0x7d,0x10,0x21},5},
        // Step 7: word/dword extensions, shifts by 1 and CL, stack, jumps.
        {"movzx eax,word [rbx]",{0x0f,0xb7,0x03},3},{"movzx r9,cx",{0x4c,0x0f,0xb7,0xc9},4},
        {"movzx edx,word [rbx+rsi]",{0x0f,0xb7,0x14,0x33},4},
        {"movsxd rax,dword [rbx]",{0x48,0x63,0x03},3},{"movsxd r8,ecx",{0x4c,0x63,0xc1},3},
        {"movsxd eax,ecx (no REX.W)",{0x63,0xc1},2},
        {"shl eax,1",{0xd1,0xe0},2},{"shr rax,1",{0x48,0xd1,0xe8},3},{"sar qword [rbx],1",{0x48,0xd1,0x3b},3},
        {"sal edx,1",{0xd1,0xf2},2},
        {"shl eax,cl",{0xd3,0xe0},2},{"shr rdx,cl",{0x48,0xd3,0xea},3},{"sar r8,cl",{0x49,0xd3,0xf8},3},
        {"shl dword [rbx],cl",{0xd3,0x23},2},{"shr qword [rbp+8],cl",{0x48,0xd3,0x6d,0x08},4},
        {"push rbx; pop rdx",{0x53,0x5a},2},{"push rsp; pop rsp",{0x54,0x5c},2},
        {"push r12; pop r13",{0x41,0x54,0x41,0x5d},4},{"pop rsp",{0x5c},1},{"push rax",{0x50},1},
        {"jmp rel8 over marker",{0xeb,0x06},2},{"jmp rel32 over marker",{0xe9,0x06,0,0,0},5},
        // Integer kinds (decoded once; previously re-decoded every run).
        {"add rax,rcx",{0x48,0x01,0xc8},3},{"or ecx,[rbx]",{0x0b,0x0b},2},{"adc [rbx],rdx",{0x48,0x11,0x13},3},
        {"sbb edx,[rbp+4]",{0x1b,0x55,0x04},3},{"and r8,r9",{0x4d,0x21,0xc8},3},{"sub [rbx+rsi],eax",{0x29,0x04,0x33},3},
        {"xor r10d,r11d",{0x45,0x31,0xda},3},{"cmp [rbx],rcx",{0x48,0x39,0x0b},3},{"cmp eax,[rbx]",{0x3b,0x03},2},
        {"add qword [rbx],-1",{0x48,0x83,0x03,0xff},4},{"and eax,imm32",{0x81,0xe0,0xf0,0xff,0x00,0x80},6},
        {"cmp r9,imm8",{0x49,0x83,0xf9,0x10},4},{"sbb dword [rbp],imm32",{0x81,0x5d,0x00,1,0,0,0x80},7},
        {"test rax,rcx",{0x48,0x85,0xc8},3},{"test [rbx],edx",{0x85,0x13},2},
        {"mov rax,[rbx]",{0x48,0x8b,0x03},3},{"mov [rbx+rsi*8+1],r13",{0x4c,0x89,0x6c,0xf3,0x01},5},
        {"mov ecx,edx",{0x89,0xd1},2},{"mov [rbp],eax",{0x89,0x45,0x00},3},{"mov dword [rbx],imm32",{0xc7,0x03,1,2,3,0x84},6},
        {"mov r9d,imm32 (c7)",{0x41,0xc7,0xc1,0xff,0,0,0},7},
        {"mov ah,[rbx]",{0x8a,0x23},2},{"mov [rbx],sil",{0x40,0x88,0x33},3},{"mov bh,ch",{0x88,0xef},2},
        {"movzx eax,byte [rbx]",{0x0f,0xb6,0x03},3},{"movzx r8,ah?->movzx r8d,bl",{0x44,0x0f,0xb6,0xc3},4},
        {"movsx rax,byte [rbx]",{0x48,0x0f,0xbe,0x03},4},{"movsx ecx,dh",{0x0f,0xbe,0xce},3},
        {"imul eax,ecx,imm32",{0x69,0xc1,0x10,0x27,0,0},6},{"imul edx,[rbx]",{0x0f,0xaf,0x13},3},
        {"inc qword [rbx]",{0x48,0xff,0x03},3},{"dec ecx",{0xff,0xc9},2},{"dec dword [rbp+8]",{0xff,0x4d,0x08},3},
        {"shl edx,7",{0xc1,0xe2,0x07},3},{"sar dword [rbx],31",{0xc1,0x3b,0x1f},3},{"shr eax,0",{0xc1,0xe8,0x00},3},
        // 128-bit moves (aligned forms fault unless 16-byte aligned).
        {"movdqa xmm1,[rbx]",{0x66,0x0f,0x6f,0x0b},4},{"movdqu xmm9,[rbx+rsi]",{0xf3,0x44,0x0f,0x6f,0x0c,0x33},6},
        {"movdqa [rbx],xmm3",{0x66,0x0f,0x7f,0x1b},4},{"movdqu [rbx+1],xmm15",{0xf3,0x44,0x0f,0x7f,0x7b,0x01},6},
        {"movaps xmm2,xmm7",{0x0f,0x28,0xd7},3},{"movaps [rbp],xmm0",{0x0f,0x29,0x45,0x00},4},
        {"movapd xmm4,[rbx]",{0x66,0x0f,0x28,0x23},4},{"movups xmm5,[rbx+3]",{0x0f,0x10,0x6b,0x03},4},
        {"movupd [rbx],xmm6",{0x66,0x0f,0x11,0x33},4},{"movss xmm1,[rbx] (not fast)",{0xf3,0x0f,0x10,0x0b},4},
        {"movsd [rbx],xmm2 (not fast)",{0xf2,0x0f,0x11,0x13},4},{"movdqa xmm8,xmm1",{0x66,0x44,0x0f,0x6f,0xc1},5},
    };
    forms(extra,sizeof(extra)/sizeof(extra[0]),150);
    // SSE2 integer operations: register, same register, high registers and
    // memory ([rbx], 16-byte aligned in a quarter of the states).
    static const uint8_t sse_ops[]={0xfc,0xfd,0xfe,0xd4,0xf8,0xf9,0xfa,0xfb,0xec,0xed,0xdc,0xdd,0xe8,0xe9,0xd8,0xd9,
        0xd5,0xe5,0xe4,0xf5,0xee,0xea,0xde,0xda,0xdb,0xdf,0xeb,0xef,0x74,0x75,0x76,0x64,0x65,0x66,
        0x60,0x61,0x62,0x6c,0x68,0x69,0x6a,0x6d,0x63,0x67,0x6b,0xe0,0xe3};
    Form sse[sizeof(sse_ops)*4+16];size_t n_sse=0;
    for(size_t k=0;k<sizeof(sse_ops);k++) {
        sse[n_sse++]=(Form){"sse xmm0,xmm1",{0x66,0x0f,sse_ops[k],0xc1},4};
        sse[n_sse++]=(Form){"sse xmm2,xmm2",{0x66,0x0f,sse_ops[k],0xd2},4};
        sse[n_sse++]=(Form){"sse xmm9,xmm14",{0x66,0x45,0x0f,sse_ops[k],0xce},5};
        sse[n_sse++]=(Form){"sse xmm3,[rbx]",{0x66,0x0f,sse_ops[k],0x1b},4};
    }
    static const Form sse_extra[]={
        {"psrlw xmm0,5",{0x66,0x0f,0x71,0xd0,0x05},5},{"psraw xmm1,15",{0x66,0x0f,0x71,0xe1,0x0f},5},
        {"psraw xmm1,200",{0x66,0x0f,0x71,0xe1,0xc8},5},{"psllw xmm2,16",{0x66,0x0f,0x71,0xf2,0x10},5},
        {"psrld xmm3,1",{0x66,0x0f,0x72,0xd3,0x01},5},{"psrad xmm3,31",{0x66,0x0f,0x72,0xe3,0x1f},5},
        {"pslld xmm7,32",{0x66,0x0f,0x72,0xf7,0x20},5},{"psrlq xmm6,63",{0x66,0x0f,0x73,0xd6,0x3f},5},
        {"psllq xmm10,4",{0x66,0x41,0x0f,0x73,0xf2,0x04},6},{"psrldq xmm4,3",{0x66,0x0f,0x73,0xdc,0x03},5},
        {"pslldq xmm5,17",{0x66,0x0f,0x73,0xfd,0x11},5},{"pslldq xmm5,15",{0x66,0x0f,0x73,0xfd,0x0f},5},
        {"pshufd xmm0,xmm1,1b",{0x66,0x0f,0x70,0xc1,0x1b},5},{"pshufd xmm0,xmm0,e4",{0x66,0x0f,0x70,0xc0,0xe4},5},
        {"pshufd xmm8,[rbx],9c",{0x66,0x44,0x0f,0x70,0x03,0x9c},6},{"pshufd xmm2,[rbx+1],00",{0x66,0x0f,0x70,0x53,0x01,0x00},6}};
    for(size_t k=0;k<sizeof(sse_extra)/sizeof(sse_extra[0]);k++)sse[n_sse++]=sse_extra[k];
    forms(sse,n_sse,60);
    // Every condition code, short and near.
    Form jcc[32];
    for(unsigned c=0;c<16;c++) {
        jcc[c]=(Form){"jcc rel8",{(uint8_t)(0x70+c),0x06},2};
        jcc[16+c]=(Form){"jcc rel32",{0x0f,(uint8_t)(0x80+c),0x06,0,0,0},6};
    }
    forms(jcc,32,120);
    // Exact budgets and `until` stops at every position of a longer block
    // with integer, LEA, Jcc (not taken and taken) and SSE operations.
    static const uint8_t mixed[]={
        0x48,0x01,0xc8, 0x48,0x8d,0x44,0x73,0x08, 0x48,0x69,0xc1,0x10,0x27,0,0, 0x48,0x85,0xc0,
        0x74,0x03, 0x48,0xff,0xc2, 0xb9,1,0,0,0, 0x66,0x0f,0x6f,0x0b, 0x48,0x39,0xd1, 0x7c,0x02,
        0x31,0xc0, 0x48,0xc1,0xe2,0x03, 0x90};
    static const unsigned starts[]={0,3,8,15,18,20,23,28,32,35,37,39,43,44};
    for(unsigned s=0;s<300;s++) {
        State in;random_state(&in);
        for(size_t n=1;n<=14;n++) { compare("mixed budget",mixed,sizeof(mixed),&in,CODE+sizeof(mixed),n);cases++; }
        for(unsigned k=1;k<sizeof(starts)/sizeof(starts[0]);k++) {
            compare("mixed until",mixed,sizeof(mixed),&in,CODE+starts[k],0);cases++;
        }
    }
    // Block chaining: a same-page loop with a call/return, stopped at many
    // instruction budgets and at each loop address (first arrival).
    static const uint8_t loop[]={
        0xb9,0x20,0,0,0,                  // 0  mov ecx,32
        0x48,0x01,0xc8,                   // 5  add rax,rcx
        0x48,0x8d,0x14,0x42,              // 8  lea rdx,[rdx+rax*2]
        0xe8,0x06,0,0,0,                  // 12 call 23
        0xff,0xc9,                        // 17 dec ecx
        0x75,0xf0,                        // 19 jnz 5
        0xeb,0x04,                        // 21 jmp 27
        0x48,0x31,0xc2,                   // 23 xor rdx,rax
        0xc3,                             // 26 ret
        0x90};                            // 27 nop
    static const unsigned loop_stops[]={5,8,12,17,19,21,23,26,27};
    for(unsigned s=0;s<60;s++) {
        State in;random_state(&in);
        for(size_t n=1;n<=228;n+=1+(size_t)(rnd()%7)) { compare("loop budget",loop,sizeof(loop),&in,CODE+sizeof(loop),n);cases++; }
        for(unsigned k=0;k<sizeof(loop_stops)/sizeof(loop_stops[0]);k++) {
            compare("loop until",loop,sizeof(loop),&in,CODE+loop_stops[k],0);cases++;
        }
        compare("loop",loop,sizeof(loop),&in,CODE+sizeof(loop),0);cases++;
    }
    // Flags between operations: each ALU producer (register forms, 32 and
    // 64-bit, edge operands) followed by each reader or partial writer.
    static const uint8_t producers[][4]={
        {0x48,0x01,0xc8,3},{0x01,0xc8,0,2},{0x48,0x09,0xc8,3},{0x21,0xc8,0,2},{0x48,0x29,0xc8,3},
        {0x29,0xc8,0,2},{0x48,0x31,0xc8,3},{0x39,0xc8,0,2},{0x48,0x39,0xc8,3},{0x85,0xc8,0,2},
        {0x48,0x85,0xc8,3},{0x48,0x11,0xc8,3},{0x19,0xc8,0,2},{0x48,0x83,0xc0,0x7f}};
    static const uint8_t readers[][6]={
        {0x48,0x11,0xd3,0,0,3},{0x48,0x19,0xd3,0,0,3},{0x48,0xff,0xc3,0,0,3},{0xff,0xcb,0,0,0,2},
        {0x48,0xc1,0xe3,0x00,0,4},{0xc1,0xe3,0x00,0,0,3},{0x48,0x6b,0xdb,0x03,0,4},{0x6b,0xdb,0x03,0,0,3},
        {0x0f,0x92,0xc3,0,0,3},{0x0f,0x9c,0xc3,0,0,3},{0x0f,0x9a,0xc3,0,0,3},{0x48,0x0f,0x4f,0xda,0,4},
        {0x9c,0x5b,0,0,0,2},{0x48,0x8d,0x1c,0x13,0,4}};
    for(unsigned a=0;a<sizeof(producers)/sizeof(producers[0]);a++) {
        uint8_t code[48];size_t at;
        unsigned plen=producers[a][0]==0x48 && producers[a][1]==0x83 ? 4 : producers[a][3];
        for(unsigned r=0;r<16+sizeof(readers)/sizeof(readers[0]);r++) {
            at=0;memcpy(code+at,producers[a],plen);at+=plen;
            if(r<16) { code[at++]=(uint8_t)(0x70+r);code[at++]=0x06; } // Jcc over the marker
            else { unsigned k=r-16;memcpy(code+at,readers[k],readers[k][5]);at+=readers[k][5]; }
            code[at++]=0x41;code[at++]=0xbe;code[at++]=0x55;code[at++]=0;code[at++]=0;code[at++]=0;
            code[at++]=0x90;
            static const uint64_t edges[]={0,1,2,0x7f,0x80,0x7fffffff,0x80000000,0xffffffff,0x100000000ULL,
                0x7fffffffffffffffULL,0x8000000000000000ULL,~0ULL,0xfffffffffffffffeULL,0x8000000000000001ULL};
            for(unsigned s=0;s<60;s++) {
                State in;random_state(&in);
                if(s<40) { in.reg[0]=edges[s%14];in.reg[1]=edges[(s/14+s*5)%14]; }
                compare("flags pair",code,at,&in,CODE+at,0);cases++;
            }
        }
    }
    // CALL/RET through a same-page function that also pushes and pops.
    static const uint8_t call_ret[]={
        0xe8,0x07,0,0,0,                  // 0  call 12
        0x41,0xbe,0x55,0,0,0,             // 5  mov r14d,0x55
        0x90,                             // 11 (end)
        0x58,0x50,                        // 12 pop rax; push rax (return address)
        0x53,0x5b,                        // 14 push rbx; pop rbx
        0x48,0x01,0xd8,                   // 16 add rax,rbx
        0x48,0x29,0xd8,                   // 19 sub rax,rbx
        0xc3};                            // 22 ret -> 5
    for(unsigned s=0;s<200;s++) {
        State in;random_state(&in);
        compare("call/ret",call_ret,sizeof(call_ret),&in,CODE+11,0);cases++;
        for(size_t n=1;n<=9;n++) { compare("call/ret budget",call_ret,sizeof(call_ret),&in,CODE+11,n);cases++; }
        // An unmapped or read-only stack uses the original handlers (faults).
        in.reg[4]=s&1 ? DATA+4096+64 : 0x1000;
        compare("call/ret bad stack",call_ret,sizeof(call_ret),&in,CODE+11,0);cases++;
    }
    // Self-modifying code (meaningful on the writable pass; on the read-only
    // pass both engines fault on the store). A loop rewrites the immediate of
    // its own ADD each iteration; an instruction patches the next one in the
    // same block before it runs.
    static const uint8_t rewrite_loop[]={
        0xb9,0x04,0,0,0,                  // 0  mov ecx,4
        0x83,0xc0,0x01,                   // 5  add eax,1   (imm at 7)
        0x88,0x0d,0xf9,0xff,0xff,0xff,    // 8  mov [rip-7],cl -> byte 7
        0xff,0xc9,                        // 14 dec ecx
        0x75,0xf3,                        // 16 jnz 5
        0x90};                            // 18
    static const uint8_t patch_next[]={
        0xc6,0x05,0x02,0,0,0,0x05,        // 0  mov byte [rip+2],5 -> byte 9
        0x83,0xc0,0x01,                   // 7  add eax,1 (becomes add eax,5)
        0x48,0x01,0xc8,                   // 10 add rax,rcx
        0x90};                            // 13
    for(unsigned s=0;s<40;s++) {
        State in;random_state(&in);
        compare("rewrite loop",rewrite_loop,sizeof(rewrite_loop),&in,CODE+sizeof(rewrite_loop),0);cases++;
        for(size_t n=1;n<=16;n++) { compare("rewrite loop budget",rewrite_loop,sizeof(rewrite_loop),&in,CODE+sizeof(rewrite_loop),n);cases++; }
        compare("patch next",patch_next,sizeof(patch_next),&in,CODE+sizeof(patch_next),0);cases++;
        // Run the patched code again: the cached block must not be stale.
        compare("patch next again",patch_next,sizeof(patch_next),&in,CODE+sizeof(patch_next),0);cases++;
    }
}

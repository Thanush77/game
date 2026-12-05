// SPDX-License-Identifier: GPL-2.0-or-later
// Reuse the full-register/flags/memory reference harness for new IR transitions.
#define main jsnow_existing_form_suite_main
#include "../../Tests/BlinkPredecodedFormTests.c"
#undef main

int main(void) {
    uint64_t retired=0,compact=0;
    static const uint64_t values[]={0,1,2,0x7f,0x80000000,0xffffffff,
        UINT64_C(0x8000000000000000),UINT64_MAX,UINT64_C(0x12345678abcdef01)};
    static const uint8_t counts[]={0,1,2,31,32,63,64,255};
    static const uint8_t readers[][8]={
        {0x48,0x11,0xdf,0,0,0,0,3}, // adc rdi,rbx
        {0x48,0x19,0xdf,0,0,0,0,3}, // sbb rdi,rbx
        {0x48,0xff,0xc3,0,0,0,0,3}, // inc rbx preserves CF
        {0x48,0xc1,0xe3,0,0,0,0,4}, // shl rbx,0 preserves flags
        {0x48,0x6b,0xdb,3,0,0,0,4}, // imul preserves undefined flags
        {0x0f,0x9a,0xc3,0,0,0,0,3}, // setp reads parity
        {0x9f,0,0,0,0,0,0,1},       // lahf reads flags through generic path
        {0x9c,0x5b,0,0,0,0,0,2},    // pushf/pop rbx, generic observer
        {0x49,0x8b,0x07,0,0,0,0,3}, // faulting load [r15], exact prefix
        {0x48,0xff,0xc3,0x48,0x11,0xdf,0,6}, // inc rbx; adc rdi,rbx
        {0x48,0xff,0xc3,0x48,0xff,0xcb,0,6}, // inc rbx; dec rbx, CF preserved twice
        {0xff,0xc0,0x76,0x06,0,0,0,4}, // inc eax; jbe over marker, retained CF
    };
    for(unsigned pass=0;pass<2;pass++) {
        writable_code=pass!=0;fast=engine(true);reference=engine(false);
        for(unsigned wide=0;wide<2;wide++)for(unsigned shift=0;shift<3;shift++)
        for(unsigned v=0;v<sizeof(values)/sizeof(values[0]);v++)
        for(unsigned n=0;n<sizeof(counts)/sizeof(counts[0]);n++) {
            State in;random_state(&in);in.reg[0]=values[v];in.reg[1]=counts[n];in.reg[15]=0;
            // Four compact operations before the observer qualify for an
            // isolated register trace; MOV-self keeps every input unchanged.
            uint8_t code[32]={0x4d,0x89,0xd2,0x4d,0x89,0xdb,0x48,0x01,0xda};
            size_t prefix=9;if(wide)code[prefix++]=0x48;
            code[prefix++]=0xd3;code[prefix++]=(uint8_t)(shift==0?0xe0:shift==1?0xe8:0xf8);
            for(unsigned r=0;r<16+sizeof(readers)/sizeof(readers[0]);r++) {
                size_t at=prefix;
                if(r<16){code[at++]=(uint8_t)(0x70+r);code[at++]=6;}
                else {unsigned k=r-16;memcpy(code+at,readers[k],readers[k][7]);at+=readers[k][7];}
                code[at++]=0x41;code[at++]=0xbe;code[at++]=0x55;code[at++]=0;code[at++]=0;code[at++]=0;code[at++]=0x90;
                compare("compact shift observer",code,at,&in,CODE+at,0);cases++;
            }
            compare("compact exact shift prefix",code,prefix,&in,CODE+prefix,4);cases++;
        }
        PCBlinkExecutionStats a={0},b={0};OK(uc_blink_execution_stats(fast,&a));OK(uc_blink_execution_stats(reference,&b));
        if(a.retired_instructions!=b.retired_instructions)return 2;
#ifdef PC_JSNOW_LINKED_IR
        if(pass==0 ? !a.compact_ir_instructions : a.compact_ir_instructions!=0)return 3;
#else
        if(!a.compact_ir_instructions)return 3;
#endif
        compact+=a.compact_ir_instructions;retired+=a.retired_instructions;
        OK(uc_close(fast));OK(uc_close(reference));
    }
    printf("{\"passed\":true,\"scope\":\"Compact IR shift flag observers and precise exits; not GTA\",\"cases\":%u,\"retiredInstructions\":%llu,\"compactIRInstructions\":%llu}\n",
        cases,(unsigned long long)retired,(unsigned long long)compact);return 0;
}

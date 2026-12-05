// Independent native Intel RET imm16 stack and flag behavior.
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Native Intel reference required
#endif
#define RUN(n) __asm__ volatile("movq %%rsp,%%r10;subq $65552,%%rsp;movq %%rsp,%%r11;" \
    "pushq %[flags];popfq;leaq 2f(%%rip),%%rax;pushq %%rax;jmp 1f;1:retq $" #n ";" \
    "2:pushfq;popq %%rdx;movq %%rsp,%%rax;subq %%r11,%%rax;movq %%r10,%%rsp" \
    :"=&a"(delta),"=&d"(after):[flags]"r"(flags):"r10","r11","cc","memory")
int main(void){puts("{\"architecture\":\"x86_64\",\"reference\":\"native RET imm16\",\"cases\":[");
    unsigned index=0;
    for(unsigned i=0;i<128;i++){unsigned amount=(unsigned[]){0,1,7,8,32,65535}[i%6];uint64_t delta,after,flags=0x202|(i*37&0x8d5);
        switch(amount){case 0:RUN(0);break;case 1:RUN(1);break;case 7:RUN(7);break;case 8:RUN(8);break;case 32:RUN(32);break;default:RUN(65535);}
        printf("%s{\"immediate\":%u,\"flags\":%" PRIu64 ",\"afterFlags\":%" PRIu64 ",\"stackDelta\":%" PRIu64 "}",index++?",\n":"",amount,flags,after,delta+8);
    }puts("],\"caseCount\":128}");return 0;}

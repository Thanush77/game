#include <stdint.h>
#include <stdio.h>
#ifndef __x86_64__
#error Run this reference on Intel x64
#endif
static void hex(const void *p){const unsigned char *b=p;for(unsigned i=0;i<16;i++)printf("%02x",b[i]);}
int main(void) {
    uint32_t saved,rng=0x75ce3819;unsigned cases=0;__asm__ volatile("stmxcsr %0":"=m"(saved));
    const uint64_t edge[]={0,UINT64_C(0x8000000000000000),UINT64_C(0x3ff0000000000000),UINT64_C(0xbff0000000000000),UINT64_C(0x3ff199999999999a),UINT64_C(0xc00599999999999a),
        UINT64_C(0x41dfffffffc00000),UINT64_C(0x41dffffffff00000),UINT64_C(0x41e0000000000000),UINT64_C(0xc1e0000000000000),UINT64_C(0xc1e0000000100000),
        UINT64_C(0x7ff0000000000000),UINT64_C(0xfff0000000000000),UINT64_C(0x7ff8123456789abc),UINT64_C(0xfff0123456789abc),1,UINT64_C(0x8000000000000001)};
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native CVTTPD2DQ CVTDQ2PD\",\"cases\":[");
    for(unsigned op=0;op<2;op++)for(unsigned mode=0;mode<16;mode++)for(unsigned i=0;i<128;i++) {
        uint64_t input[2],output[2];uint32_t after,csr=0x1f80|((mode&3)<<13)|((mode&4)?0x40:0)|((mode&8)?0x8000:0)|(i&1?4:0);
        for(unsigned lane=0;lane<2;lane++) {rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;input[lane]=(uint64_t)rng<<32;rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;input[lane]|=rng;
            if(!op&&i<68)input[lane]=edge[(i+lane)%17];}
#define EXEC(insn) __asm__ volatile("ldmxcsr %2;movdqu %3,%%xmm0;" insn " %%xmm0,%%xmm0;movdqu %%xmm0,%0;stmxcsr %1":"=m"(output),"=m"(after):"m"(csr),"m"(input):"xmm0","cc","memory")
        if(op){EXEC("cvtdq2pd");}else{EXEC("cvttpd2dq");}
        printf("%s{\"op\":\"%s\",\"initialCSR\":%u,\"csr\":%u,\"input\":\"",cases++?",\n":"",op?"promote":"truncate",csr,after);hex(input);printf("\",\"output\":\"");hex(output);printf("\"}");
    }
    __asm__ volatile("ldmxcsr %0"::"m"(saved));printf("],\"caseCount\":%u}\n",cases);return 0;
}

#include <stdint.h>
#include <stdio.h>
#ifndef __x86_64__
#error Real Intel x64 reference required
#endif
static void hex(const void *p){const unsigned char*b=p;for(unsigned i=0;i<16;i++)printf("%02x",b[i]);}
int main(void) {
    uint32_t saved,rng=0x49a31c27;unsigned cases=0;__asm__ volatile("stmxcsr %0":"=m"(saved));
    const uint32_t s[]={0,0x80000000,0x3f800000,0x40000000,0x40800000,0x41100000,0x7f7fffff,0x00800000,1,0x80000001,0x7f800000,0xff800000,0x7fc12345,0x7f812345,0xbf800000};
    const uint64_t d[]={0,UINT64_C(0x8000000000000000),UINT64_C(0x3ff0000000000000),UINT64_C(0x4000000000000000),UINT64_C(0x4010000000000000),UINT64_C(0x4022000000000000),UINT64_C(0x7fefffffffffffff),UINT64_C(0x0010000000000000),1,UINT64_C(0x8000000000000001),UINT64_C(0x7ff0000000000000),UINT64_C(0xfff0000000000000),UINT64_C(0x7ff8123456789abc),UINT64_C(0x7ff0123456789abc),UINT64_C(0xbff0000000000000)};
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native SQRTPS SQRTPD\",\"cases\":[");
    for(unsigned width=32;width<=64;width*=2)for(unsigned mode=0;mode<16;mode++)for(unsigned i=0;i<128;i++) {
        uint64_t input[2],output[2];uint32_t after,csr=0x1f80|((mode&3)<<13)|((mode&4)?0x40:0)|((mode&8)?0x8000:0)|(i&1?5:0);
        if(width==32){uint32_t v[4];for(unsigned lane=0;lane<4;lane++){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;v[lane]=i<60?s[(i+lane)%15]:(rng&0x7fffffff);}
            __builtin_memcpy(input,v,16);}
        else for(unsigned lane=0;lane<2;lane++){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;input[lane]=(uint64_t)(rng&0x7fffffff)<<32;rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;input[lane]|=rng;if(i<60)input[lane]=d[(i+lane)%15];}
#define EXEC(insn) __asm__ volatile("ldmxcsr %2;movdqu %3,%%xmm0;" insn " %%xmm0,%%xmm0;movdqu %%xmm0,%0;stmxcsr %1":"=m"(output),"=m"(after):"m"(csr),"m"(input):"xmm0","cc","memory")
        if(width==32){EXEC("sqrtps");}else{EXEC("sqrtpd");}
        printf("%s{\"width\":%u,\"initialCSR\":%u,\"csr\":%u,\"input\":\"",cases++?",\n":"",width,csr,after);hex(input);printf("\",\"output\":\"");hex(output);printf("\"}");
    }
    __asm__ volatile("ldmxcsr %0"::"m"(saved));printf("],\"caseCount\":%u}\n",cases);return 0;
}

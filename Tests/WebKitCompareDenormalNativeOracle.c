// Independent Intel SSE comparison results, including DAZ/FTZ and NaN priority.
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Native Intel x86_64 reference required
#endif
int main(void) {
    uint32_t saved;unsigned count=0;__asm__ volatile("stmxcsr %0":"=m"(saved));
    const uint64_t single[]={0,0x80000000,1,0x80000001,0x7fffff,0x807fffff,0x800000,0x80800000,
        0x3f800000,0xbf800000,0x7f800000,0xff800000,0x7fc12345,0xffc54321,0x7f812345,0xff854321};
    const uint64_t dbl[]={0,UINT64_C(0x8000000000000000),1,UINT64_C(0x8000000000000001),
        UINT64_C(0xfffffffffffff),UINT64_C(0x800fffffffffffff),UINT64_C(0x10000000000000),UINT64_C(0x8010000000000000),
        UINT64_C(0x3ff0000000000000),UINT64_C(0xbff0000000000000),UINT64_C(0x7ff0000000000000),UINT64_C(0xfff0000000000000),
        UINT64_C(0x7ff8123456789abc),UINT64_C(0xfff8abcdef012345),UINT64_C(0x7ff0123456789abc),UINT64_C(0xfff023456789abcd)};
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native masked SSE subnormal comparisons\",\"cases\":[");
    for(unsigned width=32;width<=64;width*=2)for(unsigned ordered=0;ordered<2;ordered++)
    for(unsigned mode=0;mode<4;mode++)for(unsigned i=0;i<16;i++)for(unsigned j=0;j<16;j++) {
        uint64_t a=width==32?single[i]:dbl[i],b=width==32?single[j]:dbl[j],flags=0xed7,result;
        uint32_t csr=0x1f80|((mode&1)?0x40:0)|((mode&2)?0x8000:0)|((i+j)&1?0x25:0),after;
#define EXEC(op) __asm__ volatile("ldmxcsr %[csr];movq %[a],%%xmm0;movq %[b],%%xmm1;pushq %[flags];popfq;" op " %%xmm1,%%xmm0;pushfq;popq %[result];stmxcsr %[after];cld" :[result]"=&r"(result),[after]"=m"(after):[csr]"m"(csr),[a]"m"(a),[b]"m"(b),[flags]"r"(flags):"xmm0","xmm1","cc","memory")
        if(width==32){if(ordered){EXEC("comiss");}else{EXEC("ucomiss");}}
        else{if(ordered){EXEC("comisd");}else{EXEC("ucomisd");}}
        printf("%s{\"width\":%u,\"ordered\":%u,\"a\":\"%016" PRIx64 "\",\"b\":\"%016" PRIx64 "\",\"initialCSR\":%u,\"csr\":%u,\"initialFlags\":%u,\"flags\":%u}",
            count++?",\n":"",width,ordered,a,b,csr,after,(unsigned)flags,(unsigned)result);
    }
    __asm__ volatile("ldmxcsr %0"::"m"(saved));printf("],\"caseCount\":%u}\n",count);return 0;
}

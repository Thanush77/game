#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Real Intel x64 reference required
#endif
int main(void) {
    uint32_t saved;unsigned cases=0;__asm__ volatile("stmxcsr %0":"=m"(saved));
    const uint64_t single[]={0,0x80000000,0x3f800000,0xbf800000,0x7f800000,0xff800000,0x7fc12345,0xffc54321,0x7f812345,0xff854321,1,0x80000001};
    const uint64_t dbl[]={0,UINT64_C(0x8000000000000000),UINT64_C(0x3ff0000000000000),UINT64_C(0xbff0000000000000),UINT64_C(0x7ff0000000000000),UINT64_C(0xfff0000000000000),UINT64_C(0x7ff8123456789abc),UINT64_C(0xfff8abcdef012345),UINT64_C(0x7ff0123456789abc),UINT64_C(0xfff023456789abcd),1,UINT64_C(0x8000000000000001)};
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native COMISS COMISD\",\"cases\":[");
    for(unsigned width=32;width<=64;width*=2)for(unsigned i=0;i<12;i++)for(unsigned j=0;j<12;j++)for(unsigned sticky=0;sticky<2;sticky++) {
        const uint64_t a=width==32?single[i]:dbl[i],b=width==32?single[j]:dbl[j];uint32_t csr=0x1f80|(sticky?0x25:0),after;uint64_t flags=0xed7,ff;
#define EXEC(op) __asm__ volatile("ldmxcsr %[csr];movq %[a],%%xmm0;movq %[b],%%xmm1;pushq %[fl];popfq;" op " %%xmm1,%%xmm0;pushfq;popq %[ff];stmxcsr %[after];cld" :[ff]"=&r"(ff),[after]"=m"(after):[csr]"m"(csr),[a]"m"(a),[b]"m"(b),[fl]"r"(flags):"xmm0","xmm1","cc","memory")
        if(width==32){EXEC("comiss");}else{EXEC("comisd");}
        printf("%s{\"width\":%u,\"a\":\"%016" PRIx64 "\",\"b\":\"%016" PRIx64 "\",\"initialCSR\":%u,\"csr\":%u,\"initialFlags\":%u,\"flags\":%u}",cases++?",\n":"",width,a,b,csr,after,(unsigned)flags,(unsigned)ff);
    }
    __asm__ volatile("ldmxcsr %0"::"m"(saved));printf("],\"caseCount\":%u}\n",cases);return 0;
}

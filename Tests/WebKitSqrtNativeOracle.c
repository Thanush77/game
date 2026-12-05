/* Independent Intel x64 SQRTSS/SQRTSD reference. No guest code or JIT. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Native Intel x64 required
#endif
typedef struct {uint8_t b[16];} Vec;
static uint64_t rng=UINT64_C(0x984012aa457838ef);
static uint64_t random64(void){rng^=rng<<13;rng^=rng>>7;rng^=rng<<17;return rng;}
static void print(Vec v){for(unsigned i=0;i<16;i++)printf("%02x",v.b[i]);}
int main(void) {
    const uint32_t f32[]={0,0x80000000,0x3f800000,0x40000000,0x40800000,0x40490fdc,0x00800000,0x7f7fffff,
        1,0x007fffff,0xbf800000,0x7f800000,0xff800000,0x7fc12345,0x7f812345,0xff812345};
    const uint64_t f64[]={0,UINT64_C(0x8000000000000000),UINT64_C(0x3ff0000000000000),UINT64_C(0x4000000000000000),
        UINT64_C(0x4010000000000000),UINT64_C(0x400921fb54442d18),UINT64_C(0x0010000000000000),UINT64_C(0x7fefffffffffffff),
        1,UINT64_C(0x000fffffffffffff),UINT64_C(0xbff0000000000000),UINT64_C(0x7ff0000000000000),UINT64_C(0xfff0000000000000),
        UINT64_C(0x7ff8123456789abc),UINT64_C(0x7ff0123456789abc),UINT64_C(0xfff0123456789abc)};
    unsigned count=0;puts("{\"architecture\":\"x86_64\",\"reference\":\"native SQRTSS and SQRTSD\",\"cases\":[");
    for(unsigned width=32;width<=64;width+=32)for(unsigned i=0;i<512;i++) {
        Vec a,b,out;for(unsigned j=0;j<16;j++){a.b[j]=(uint8_t)random64();b.b[j]=(uint8_t)random64();}
        uint64_t bits=i<128?(width==32?f32[i%16]:f64[i%16]):random64();
        if(i>=128)bits=width==32?((bits&0x7fffff)|((1u+i%254)<<23)):((bits&UINT64_C(0xfffffffffffff))|((uint64_t)(1+i%2046)<<52));
        memcpy(b.b,&bits,width/8);out=a;uint32_t saved,csr=0x1f80|(i&63),after;uint64_t flags=0x202|(random64()&0x8d5),ff;
        if(i%31==0)csr|=0x2000;if(i%47==0)csr|=0x40;if(i%53==0)csr|=0x8000;
        __asm__ volatile("stmxcsr %0":"=m"(saved));
#define RUN(op) __asm__ volatile("ldmxcsr %[csr];movdqu %[a],%%xmm4;movdqu %[b],%%xmm5;pushq %[fl];popfq;" op " %%xmm5,%%xmm4;pushfq;popq %[ff];stmxcsr %[after];movdqu %%xmm4,%[out]" \
        :[out]"=m"(out),[ff]"=&r"(ff),[after]"=m"(after):[csr]"m"(csr),[a]"m"(a),[b]"m"(b),[fl]"r"(flags):"xmm4","xmm5","cc","memory")
        if(width==32){RUN("sqrtss");}else {RUN("sqrtsd");}
#undef RUN
        __asm__ volatile("ldmxcsr %0"::"m"(saved));
        printf("%s{\"width\":%u,\"initialCSR\":%u,\"csr\":%u,\"initialFlags\":%u,\"flags\":%u,\"a\":\"",count?",":"",width,csr,after,(unsigned)flags,(unsigned)ff);
        print(a);printf("\",\"b\":\"");print(b);printf("\",\"value\":\"");print(out);printf("\"}");count++;
    }
    printf("],\"caseCount\":%u,\"widthConversionCases\":[",count);count=0;
    for(unsigned width=32;width<=64;width+=32)for(unsigned i=0;i<512;i++) {
        Vec a,b,out;for(unsigned j=0;j<16;j++){a.b[j]=(uint8_t)random64();b.b[j]=(uint8_t)random64();}
        uint64_t bits=i<128?(width==32?f32[i%16]:f64[i%16]):random64();
        if(i>=128)bits=width==32?((bits&0x807fffff)|((1u+i%254)<<23)):((bits&UINT64_C(0x800fffffffffffff))|((uint64_t)(925+i%300)<<52));
        memcpy(b.b,&bits,width/8);out=a;uint32_t saved,csr=0x1f80|(i&63),after;uint64_t flags=0x202|(random64()&0x8d5),ff;
        if(i%31==0)csr|=0x2000;if(i%47==0)csr|=0x40;if(i%53==0)csr|=0x8000;
        __asm__ volatile("stmxcsr %0":"=m"(saved));
#define RUN(op) __asm__ volatile("ldmxcsr %[csr];movdqu %[a],%%xmm4;movdqu %[b],%%xmm5;pushq %[fl];popfq;" op " %%xmm5,%%xmm4;pushfq;popq %[ff];stmxcsr %[after];movdqu %%xmm4,%[out]" \
        :[out]"=m"(out),[ff]"=&r"(ff),[after]"=m"(after):[csr]"m"(csr),[a]"m"(a),[b]"m"(b),[fl]"r"(flags):"xmm4","xmm5","cc","memory")
        if(width==32){RUN("cvtss2sd");}else {RUN("cvtsd2ss");}
#undef RUN
        __asm__ volatile("ldmxcsr %0"::"m"(saved));
        printf("%s{\"width\":%u,\"initialCSR\":%u,\"csr\":%u,\"initialFlags\":%u,\"flags\":%u,\"a\":\"",count?",":"",width,csr,after,(unsigned)flags,(unsigned)ff);
        print(a);printf("\",\"b\":\"");print(b);printf("\",\"value\":\"");print(out);printf("\"}");count++;
    }
    printf("]}\n");return 0;
}

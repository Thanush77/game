/* Owned inputs and exact original Intel opcodes, separate from game execution. */
#include "PreparedPE.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <xmmintrin.h>
#endif
static unsigned stopped;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;assert(target==0);stopped=status;return 0;
}
#include "PackedFloatIntForms.inc"
static uint64_t random_word(uint64_t *state) {
    *state^=*state<<13;*state^=*state>>7;*state^=*state<<17;return *state;
}
static void compare(const JNPreparedCPU *a,const JNPreparedCPU *b) {
    assert(!memcmp(a->reg,b->reg,sizeof(a->reg)) && !memcmp(a->xmm,b->xmm,sizeof(a->xmm)));
    assert(a->ip==b->ip && a->flags==b->flags && a->mxcsr==b->mxcsr && a->gs_base==b->gs_base);
    assert(a->x87_control==b->x87_control && a->context==b->context && a->data==b->data && a->aux==b->aux);
    assert(a->data_address==b->data_address && a->aux_address==b->aux_address);
    assert(a->data_bytes==b->data_bytes && a->aux_bytes==b->aux_bytes && a->completed==b->completed);
}
int main(void) {
    uint64_t seed=UINT64_C(0x82ba741dc035196e);unsigned conversions=0,shifts=0,rejections=0;
    const uint32_t edges[]={0,0x80000000U,1,0x80000001U,0x007fffffU,0x807fffffU,
        0x00800000U,0x80800000U,0x3f000000U,0xbf000000U,0x3f7fffffU,0xbf7fffffU,
        0x3f800000U,0xbf800000U,0x3fc00000U,0xbfc00000U,0x4effffffU,0xceffffffU,
        0x4f000000U,0xcf000000U,0x4f000001U,0xcf000001U,0x7f7fffffU,0xff7fffffU,
        0x7f800000U,0xff800000U,0x7fc00000U,0xffc00000U,0x7f800001U,0xff800001U};
    for(unsigned sticky=0;sticky<64;sticky++)for(unsigned n=0;n<1024;n++) {
        JNPreparedCPU cpu={0},expected;
        for(unsigned i=0;i<16;i++) {
            cpu.reg[i]=random_word(&seed);
            for(unsigned j=0;j<16;j++)cpu.xmm[i][j]=(uint8_t)random_word(&seed);
        }
        uint32_t input[4];unsigned edge_count=sizeof(edges)/sizeof(*edges);
        for(unsigned lane=0;lane<4;lane++) {
            if(n<edge_count)input[lane]=edges[(n+lane)%edge_count];
            else if(n<edge_count+512) {
                /* Both signs and every exponent, with varied significands. */
                unsigned e=n-edge_count;
                input[lane]=((e&1U)<<31)|((e>>1)<<23)|((uint32_t)random_word(&seed)&0x7fffffU);
            } else input[lane]=(uint32_t)random_word(&seed);
        }
        memcpy(cpu.xmm[0],input,16);cpu.mxcsr=0x1f80U|sticky;
        cpu.flags=(unsigned)random_word(&seed);cpu.ip=UINT64_C(0x141959042);cpu.x87_control=0x37f;
        expected=cpu;
#if defined(__x86_64__)
        unsigned saved=_mm_getcsr(),csr;uint8_t hardware[16];uint64_t before,after;
        _mm_setcsr(cpu.mxcsr);
        __asm__ volatile("movdqu %3,%%xmm0;pushfq;popq %0;.byte 0xf3,0x0f,0x5b,0xc8;"
                         "pushfq;popq %1;movdqu %%xmm1,%2;stmxcsr %4"
            : "=&r"(before),"=&r"(after),"=m"(hardware),"+m"(input),"=m"(csr)
            : : "xmm0","xmm1","memory","cc");
        assert(before==after);memcpy(expected.xmm[1],hardware,16);expected.mxcsr=csr;
        unsigned host=0x1f80U|((n&3U)<<13)|((n&1U)?0x8040U:0U)|((n>>2)&63U);
        _mm_setcsr(host);stopped=0;assert(convert(&cpu) && !stopped);
        assert(_mm_getcsr()==host);_mm_setcsr(saved);compare(&cpu,&expected);
#else
        stopped=0;assert(convert(&cpu) && !stopped);(void)expected;
#endif
        conversions++;
    }
    for(unsigned which=0;which<3;which++)for(unsigned n=0;n<512;n++) {
        JNPreparedCPU cpu={0},expected;
        for(unsigned i=0;i<16;i++)for(unsigned j=0;j<16;j++)
            cpu.xmm[i][j]=(n<16 ? (j==n ? 255:0):(uint8_t)random_word(&seed));
        cpu.flags=(unsigned)random_word(&seed);cpu.mxcsr=(unsigned)random_word(&seed);expected=cpu;
#if defined(__x86_64__)
        uint8_t input[16],hardware[16];unsigned destination=which==2 ? 1:0;
        memcpy(input,cpu.xmm[destination],16);
        if(which==0)__asm__ volatile("movdqu %1,%%xmm0;.byte 0x66,0x0f,0x73,0xd8,4;movdqu %%xmm0,%0":"=m"(hardware):"m"(input):"xmm0","memory");
        else if(which==1)__asm__ volatile("movdqu %1,%%xmm0;.byte 0x66,0x0f,0x73,0xd8,12;movdqu %%xmm0,%0":"=m"(hardware):"m"(input):"xmm0","memory");
        else __asm__ volatile("movdqu %1,%%xmm1;.byte 0x66,0x0f,0x73,0xd9,8;movdqu %%xmm1,%0":"=m"(hardware):"m"(input):"xmm1","memory");
        memcpy(expected.xmm[destination],hardware,16);
#endif
        stopped=0;assert((which==0?shift4(&cpu):which==1?shift12(&cpu):shift8(&cpu)) && !stopped);
#if defined(__x86_64__)
        compare(&cpu,&expected);
#else
        (void)expected;
#endif
        shifts++;
    }
    const unsigned controls[]={0x1fc0U,0x9f80U,0x3f80U,0x5f80U,0x7f80U,0xf80U,0x1f00U,0x11f80U};
    for(unsigned i=0;i<sizeof(controls)/sizeof(*controls);i++) {
        JNPreparedCPU cpu={0};memset(cpu.xmm,0xa3,sizeof(cpu.xmm));cpu.mxcsr=controls[i];
        JNPreparedCPU before=cpu;stopped=0;assert(!convert(&cpu) && stopped==JN_PREPARED_UNSUPPORTED);
        compare(&cpu,&before);rejections++;
    }
    printf("{\"conversionCases\":%u,\"shiftCases\":%u,\"controlRejections\":%u,\"gameplay\":false}\n",conversions,shifts,rejections);
}

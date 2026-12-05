/* Owned vectors and physical Intel SQRTPS; not original game execution. */
#include "PreparedPE.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <xmmintrin.h>
#endif

static unsigned stopped;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;assert(!target);stopped=status;return 0;
}
#include "PackedSqrtForm.inc"

static uint64_t random_word(uint64_t *state) {
    *state^=*state<<13;*state^=*state>>7;*state^=*state<<17;return *state;
}
static void initialize(JNPreparedCPU *cpu,uint64_t *seed,unsigned sticky,uint8_t *external) {
    memset(cpu,0,sizeof(*cpu));
    for(unsigned r=0;r<16;r++) {
        cpu->reg[r]=random_word(seed);
        for(unsigned byte=0;byte<16;byte++)cpu->xmm[r][byte]=(uint8_t)random_word(seed);
    }
    cpu->ip=UINT64_C(0x14196c448);cpu->mxcsr=0x1f80U|sticky;
    cpu->flags=(uint32_t)random_word(seed);cpu->gs_base=UINT64_C(0x7ffa0000);
    cpu->x87_control=0x37f;cpu->data_address=UINT64_C(0x72001230);cpu->aux_address=UINT64_C(0x72004560);
    cpu->data=external;cpu->aux=external+64;cpu->data_bytes=32;cpu->aux_bytes=40;
    cpu->completed=(uint32_t)random_word(seed);cpu->context=(JNPreparedContext *)(void *)external;
}
#if defined(__x86_64__)
static unsigned oracle(const uint8_t source[16],const uint8_t destination[16],uint8_t output[16]) {
    uint64_t before,after;unsigned csr;
    __asm__ volatile("movdqu %4,%%xmm0;movdqu %5,%%xmm1;pushfq;popq %0;"
                     ".byte 0x0f,0x51,0xc8;pushfq;popq %1;movdqu %%xmm1,%2;stmxcsr %3"
        : "=&r"(before),"=&r"(after),"=m"(*(uint8_t (*)[16])output),"=m"(csr)
        : "m"(*(const uint8_t (*)[16])source),"m"(*(const uint8_t (*)[16])destination)
        : "xmm0","xmm1","memory","cc");
    assert(before==after);return csr;
}
#endif
static void compare_one(JNPreparedCPU *cpu,unsigned n,uint8_t *external) {
    uint8_t untouched[128];memcpy(untouched,external,sizeof(untouched));
#if defined(__x86_64__)
    JNPreparedCPU expected=*cpu;unsigned saved=_mm_getcsr();uint8_t hardware[16];
    _mm_setcsr(cpu->mxcsr);expected.mxcsr=oracle(cpu->xmm[0],cpu->xmm[1],hardware);
    memcpy(expected.xmm[1],hardware,16);
    unsigned host=0x1f80U|((n&3U)<<13)|((n&1U)?0x8040U:0U)|((n>>2)&63U);
    _mm_setcsr(host);stopped=0;assert(square_root(cpu) && !stopped);
    assert(_mm_getcsr()==host);_mm_setcsr(saved);
    assert(!memcmp(cpu,&expected,sizeof(expected)));
#else
    (void)n;stopped=0;assert(square_root(cpu) && !stopped);
#endif
    assert(!memcmp(untouched,external,sizeof(untouched)));
}

int main(void) {
    uint64_t seed=UINT64_C(0x83b96fd42d85f791);unsigned compared=0,rejected=0;
    const uint32_t fractions[]={0,1,2,0x1fffff,0x3fffff,0x400000,0x7ffffd,0x7ffffe,0x7fffff};
    _Alignas(16) uint8_t external[128];memset(external,0xa5,sizeof(external));
    /* Every normal exponent, exact powers and their neighbors, all sticky
     * combinations, randomized mantissas, zeros and the actual captured value. */
    for(unsigned sticky=0;sticky<64;sticky++)for(unsigned n=0;n<4096;n++) {
        JNPreparedCPU cpu;initialize(&cpu,&seed,sticky,external);uint32_t words[4];
        for(unsigned lane=0;lane<4;lane++) {
            uint32_t random=(uint32_t)random_word(&seed);
            words[lane]=((1U+(random%254U))<<23)|(random&0x7fffffU);
        }
        if(n<254*9)for(unsigned lane=0;lane<4;lane++)
            words[lane]=((1U+n/9)<<23)|fractions[(n+lane)%9];
        if(n==4092) { words[0]=0;words[1]=0x80000000U;words[2]=0;words[3]=0x80000000U; }
        if(n==4093) { words[0]=0x3f800000U;words[1]=0x40800000U;words[2]=0x41100000U;words[3]=0x41800000U; }
        if(n==4094) { words[0]=0x426b70a4U;words[1]=words[2]=words[3]=0; }
        if(n==4095) { words[0]=0x00800000U;words[1]=0x7f7fffffU;words[2]=0x00800001U;words[3]=0x7f7ffffeU; }
        memcpy(cpu.xmm[0],words,16);compare_one(&cpu,n,external);compared++;
    }
    const uint32_t invalid[]={1,0x7fffffU,0x80000001U,0x807fffffU,0xbf800000U,
        0x80800000U,0xff7fffffU,0x7f800000U,0xff800000U,0x7fc00000U,0x7f800001U,0xffc00000U};
    for(unsigned sticky=0;sticky<64;sticky++)for(unsigned lane=0;lane<4;lane++)
        for(unsigned i=0;i<sizeof(invalid)/sizeof(*invalid);i++) {
            JNPreparedCPU cpu;initialize(&cpu,&seed,sticky,external);
            uint32_t words[4]={0x40000000U,0x40800000U,0x41100000U,0x41800000U};
            words[lane]=invalid[i];memcpy(cpu.xmm[0],words,16);
            JNPreparedCPU before=cpu;stopped=0;
            assert(!square_root(&cpu) && stopped==JN_PREPARED_UNSUPPORTED);
            assert(!memcmp(&cpu,&before,sizeof(before)));rejected++;
        }
    const unsigned controls[]={0x1fc0U,0x9f80U,0x3f80U,0x5f80U,0x7f80U,0xf80U,0x1f00U,0x11f80U};
    for(unsigned sticky=0;sticky<64;sticky++)for(unsigned i=0;i<sizeof(controls)/sizeof(*controls);i++) {
        JNPreparedCPU cpu;initialize(&cpu,&seed,sticky,external);cpu.mxcsr=controls[i]|sticky;
        JNPreparedCPU before=cpu;stopped=0;
        assert(!square_root(&cpu) && stopped==JN_PREPARED_UNSUPPORTED);
        assert(!memcmp(&cpu,&before,sizeof(before)));rejected++;
    }
    printf("{\"intelVectors\":%u,\"atomicRejections\":%u,\"allStickyFlagCombinations\":64,"
           "\"allNormalExponentFields\":true,\"capturedVector\":true,\"signedZeros\":true,"
           "\"fullCPUCompared\":true,\"hostMXCSRUnchanged\":true,\"gameplay\":false}\n",compared,rejected);
}

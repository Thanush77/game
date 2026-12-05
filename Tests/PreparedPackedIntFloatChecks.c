/* Exact packed conversion against Intel. Owned inputs, not GTA execution. */
#include "PreparedPE.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <xmmintrin.h>
#endif

static unsigned stopped;
static uint64_t stopped_target;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;stopped=status;stopped_target=target;return 0;
}
#include "PackedIntFloatForm.inc"

static uint64_t random_word(uint64_t *state) {
    *state^=*state<<13;*state^=*state>>7;*state^=*state<<17;return *state;
}

static void compare_state(const JNPreparedCPU *a,const JNPreparedCPU *b) {
    assert(!memcmp(a->reg,b->reg,sizeof(a->reg)));
    assert(!memcmp(a->xmm,b->xmm,sizeof(a->xmm)));
    assert(a->ip==b->ip && a->gs_base==b->gs_base && a->flags==b->flags && a->mxcsr==b->mxcsr && a->x87_control==b->x87_control);
    assert(a->context==b->context && a->data==b->data && a->aux==b->aux);
    assert(a->data_address==b->data_address && a->aux_address==b->aux_address);
    assert(a->data_bytes==b->data_bytes && a->aux_bytes==b->aux_bytes && a->completed==b->completed);
}

int main(void) {
    const uint32_t edges[]={0,1,0xffffffffU,0x80000000U,0x7fffffffU,
        0xffffffU,0x1000000U,0x1000001U,0x1000002U,0x1000003U,
        0x1000005U,0x1ffffffU,0x2000001U,0x2000002U,0x2000006U,
        0x3fffffffU,0x40000040U,0x7fffff80U,0x7fffff7fU,
        0xfeffffffU,0xfefffffdU,0xfefffffbU,0x80000001U,0x80000040U};
    uint64_t seed=UINT64_C(0xc75dc293fa185a01);unsigned cases=0,rejected=0;
    const unsigned edge_count=sizeof(edges)/sizeof(*edges);
    for(unsigned sticky=0;sticky<64;sticky++)for(unsigned n=0;n<512;n++) {
        JNPreparedCPU cpu={0},expected;
        _Alignas(16) uint8_t external[128];uint8_t old_external[128];memset(external,0xa5,sizeof(external));memcpy(old_external,external,sizeof(external));
        for(unsigned r=0;r<16;r++) {
            cpu.reg[r]=random_word(&seed);
            for(unsigned lane=0;lane<4;lane++) {
                uint32_t v=(uint32_t)random_word(&seed);memcpy(cpu.xmm[r]+lane*4,&v,4);
            }
        }
        uint32_t input[4];
        for(unsigned lane=0;lane<4;lane++) {
            if(n<edge_count)input[lane]=edges[(n+lane)%edge_count];
            else if(n<edge_count+224) {
                unsigned index=n-edge_count,shift=1+index/32,pattern=(index+7*lane)%32;
                const uint32_t leading[]={0x800000,0x800001,0xfffffe,0xffffff};
                uint32_t half=1U<<(shift-1),mask=(1U<<shift)-1;
                const uint32_t tails[]={0,half-1,half,mask};
                uint32_t magnitude=(leading[(pattern>>2)&3]<<shift)|tails[pattern&3];
                input[lane]=(pattern&16) ? (~magnitude+1U):magnitude;
            } else input[lane]=(uint32_t)random_word(&seed);
        }
        memcpy(cpu.xmm[0],input,16);cpu.flags=(uint32_t)random_word(&seed);
        cpu.ip=UINT64_C(0x140da65bf);cpu.mxcsr=0x1f80U|sticky;cpu.x87_control=0x37f;
        cpu.gs_base=UINT64_C(0x7ffa0000);cpu.data_address=UINT64_C(0x72001230);cpu.aux_address=UINT64_C(0x72004560);
        cpu.data=external;cpu.aux=external+64;cpu.data_bytes=32;cpu.aux_bytes=40;cpu.completed=n+1;
        cpu.context=(JNPreparedContext *)(void *)external;
        expected=cpu;
#if defined(__x86_64__)
        unsigned saved=_mm_getcsr(),oracle_csr;uint8_t hardware[16];uint64_t before,after;
        _mm_setcsr(cpu.mxcsr);
        __asm__ volatile("movdqu %3,%%xmm0;pushfq;popq %0;.byte 0x0f,0x5b,0xc0;"
                         "pushfq;popq %1;movdqu %%xmm0,%2;stmxcsr %4"
            : "=&r"(before),"=&r"(after),"=m"(hardware),"+m"(input),"=m"(oracle_csr)
            : : "xmm0","memory","cc");
        assert(before==after);
        memcpy(expected.xmm[0],hardware,16);expected.mxcsr=oracle_csr;
        /* Deliberately unrelated host rounding, FTZ/DAZ and sticky flags. */
        unsigned host=0x1f80U|((n&3U)<<13)|((n&1U)?0x8040U:0U)|((n>>2)&63U);
        _mm_setcsr(host);stopped=0;assert(packed_int_float(&cpu));assert(!stopped);
        assert(_mm_getcsr()==host);_mm_setcsr(saved);
        compare_state(&cpu,&expected);
#else
        stopped=0;assert(packed_int_float(&cpu));assert(!stopped);
        (void)expected;
#endif
        assert(!memcmp(external,old_external,sizeof(external)));
        cases++;
    }
    /* Nondefault controls are rejected atomically, not treated as delivered
     * unmasked exceptions. They may be valid x86 modes but are not supported. */
    const unsigned controls[]={0x1f80U|0x40U,0x1f80U|0x8000U,0x1f80U|0x2000U,
        0x1f80U|0x4000U,0x1f80U|0x6000U,0x0f80U,0x1f00U,0x10000U|0x1f80U};
    for(unsigned i=0;i<sizeof(controls)/sizeof(*controls);i++) {
        JNPreparedCPU cpu={0},old;memset(cpu.xmm,0x81,sizeof(cpu.xmm));
        cpu.mxcsr=controls[i];cpu.ip=UINT64_C(0x140da65bf);cpu.flags=0xed7;old=cpu;
        stopped=0;stopped_target=UINT64_MAX;
        assert(!packed_int_float(&cpu));assert(stopped==JN_PREPARED_UNSUPPORTED && stopped_target==0);
        compare_state(&cpu,&old);rejected++;
    }
    printf("{\"stateCases\":%u,\"controlRejections\":%u,\"allFourLanes\":true,"
           "\"allStickyFlagCombinations\":64,\"hostMxcsrUnchanged\":true,\"intelHardwareOracle\":%s,\"gameplay\":false}\n",
           cases,rejected,
#if defined(__x86_64__)
           "true"
#else
           "false"
#endif
    );
    return 0;
}

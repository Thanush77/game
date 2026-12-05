/* Owned Intel comparison for one memory-interleave effect. No title execution. */
#include "PreparedPE.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <xmmintrin.h>
#endif

static uint8_t *memory_source;
static unsigned readable,requests,stopped;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;assert(!target);stopped=status;return 0;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t address,size_t bytes,int write) {
    (void)cpu;assert(address==UINT64_C(0x1419f5f80) && bytes==16 && !write);
    requests++;
    if(!readable) { stopped=JN_PREPARED_ACCESS;return NULL; }
    return memory_source;
}
#include "UnpackMemoryForms.inc"

static uint64_t random_word(uint64_t *value) {
    *value^=*value<<13;*value^=*value>>7;*value^=*value<<17;return *value;
}
#if defined(__x86_64__)
static void oracle(const uint8_t source[16],const uint8_t destination[16],uint8_t output[16]) {
    uint64_t before,after;
    __asm__ volatile("movdqu %[destination],%%xmm2;pushfq;popq %[before];"
                     ".byte 0x0f,0x14,0x12;pushfq;popq %[after];movdqu %%xmm2,%[output]"
        : [before]"=&r"(before),[after]"=&r"(after),[output]"=m"(*(uint8_t (*)[16])output)
        : "d"(source),[destination]"m"(*(const uint8_t (*)[16])destination)
        : "xmm2","memory","cc");
    assert(before==after);
}
#endif

int main(void) {
    uint64_t seed=UINT64_C(0xa9722cb4580df321);unsigned cases=0,aliases=0,rejections=0;
    const uint32_t edges[]={0,0x80000000U,1,0x007fffffU,0x00800000U,0x7f800000U,
        0xff800000U,0x7f800001U,0x7fc00000U,0xffffffffU,0x3f800000U};
    _Alignas(16) uint8_t source[16],before_source[16],hardware_source[16],hardware[16];
    for(unsigned n=0;n<16384;n++) {
        JNPreparedCPU cpu;memset(&cpu,0,sizeof(cpu));
        for(unsigned r=0;r<16;r++) {
            cpu.reg[r]=random_word(&seed);
            for(unsigned b=0;b<16;b++)cpu.xmm[r][b]=(uint8_t)random_word(&seed);
        }
        for(unsigned b=0;b<16;b++)source[b]=(uint8_t)random_word(&seed);
        cpu.flags=(uint32_t)random_word(&seed);cpu.mxcsr=0x1f80U|(n&63U)|((n&3U)<<13);
        cpu.ip=UINT64_C(0x14196aa2f);cpu.completed=n;cpu.x87_control=0x37f;
        if(n<sizeof(edges)/sizeof(*edges)) {
            uint32_t words[4]={edges[n],edges[(n+1)%(sizeof(edges)/sizeof(*edges))],0xaabbccddU,0x12345678U};
            memcpy(source,words,16);memcpy(cpu.xmm[2],words,16);
        }
        memory_source=(n%4==0) ? cpu.xmm[2]:source;
        if(memory_source==cpu.xmm[2])aliases++;
        memcpy(hardware_source,memory_source,16);memcpy(before_source,source,16);
        JNPreparedCPU expected=cpu;
#if defined(__x86_64__)
        unsigned host=_mm_getcsr();oracle(hardware_source,cpu.xmm[2],hardware);
        assert(_mm_getcsr()==host);memcpy(expected.xmm[2],hardware,16);
#else
        memcpy(hardware,cpu.xmm[2],4);memcpy(hardware+4,hardware_source,4);
        memcpy(hardware+8,cpu.xmm[2]+4,4);memcpy(hardware+12,hardware_source+4,4);
        memcpy(expected.xmm[2],hardware,16);
#endif
        readable=1;requests=0;stopped=0;
        assert(unpack_aligned(&cpu) && requests==1 && !stopped);
        assert(!memcmp(&cpu,&expected,sizeof(cpu)) && !memcmp(source,before_source,16));cases++;
        cpu=expected;JNPreparedCPU before=cpu;readable=0;requests=0;stopped=0;
        assert(!unpack_aligned(&cpu) && requests==1 && stopped==JN_PREPARED_ACCESS);
        assert(!memcmp(&cpu,&before,sizeof(cpu)));rejections++;
        requests=0;stopped=0;
        assert(!unpack_unaligned(&cpu) && !requests && stopped==JN_PREPARED_UNSUPPORTED);
        assert(!memcmp(&cpu,&before,sizeof(cpu)));rejections++;
    }
    printf("{\"intelCases\":%u,\"sourceAliasCases\":%u,\"rejections\":%u,"
           "\"fullCPUCompared\":true,\"m128ReadableSubset\":true,\"intelHardwareOracle\":%s,\"gameplay\":false}\n",
           cases,aliases,rejections,
#if defined(__x86_64__)
           "true"
#else
           "false"
#endif
    );
}

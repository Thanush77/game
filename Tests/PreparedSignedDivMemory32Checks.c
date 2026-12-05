/* Owned exact IDIV dword [RBX+36] effect qualification, not a game trace.
 * Arithmetic flags are undefined by IDIV: the model preserves them, and this
 * fixture does not compare those flags against Intel's undefined outputs.
 * Alias cases deliberately overlap the synthetic CPU struct and source; real
 * PreparedPE guest mappings never expose that CPU struct to guest memory. */
#include "PreparedPE.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

static uint8_t *operand;
static uint64_t expected_address,stop_target;
static unsigned readable,requests,stops,stop_status;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;stops++;stop_status=status;stop_target=target;return 0;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t address,size_t bytes,int write) {
    (void)cpu;assert(address==expected_address && bytes==4 && !write);requests++;
    if(!readable) { stop_status=JN_PREPARED_ACCESS;stop_target=address;return NULL; }
    return operand;
}
#include "SignedDivMemory32.inc"

static uint64_t random_word(uint64_t *seed) {
    *seed^=*seed<<13;*seed^=*seed>>7;*seed^=*seed<<17;return *seed;
}
static int32_t signed_word(uint32_t bits) { int32_t value;memcpy(&value,&bits,4);return value; }
static __int128 dividend_value(uint32_t high,uint32_t low) {
    return (__int128)signed_word(high)*((__int128)1<<32)+low;
}
static int classify(uint32_t divisor,uint32_t high,uint32_t low,__int128 *q,__int128 *r) {
    int32_t d=signed_word(divisor);if(!d)return 0;
    __int128 value=dividend_value(high,low);*q=value/d;*r=value%d;
    return *q>=INT32_MIN && *q<=INT32_MAX;
}
#if defined(__x86_64__)
static void intel_memory_idiv(uint32_t high,uint32_t low,uint32_t divisor,unsigned offset,
                              uint64_t *quotient,uint64_t *remainder) {
    uint8_t storage[64]={0};memcpy(storage+36+offset,&divisor,4);
    uint64_t ax=UINT64_C(0xa1b2c3d400000000)|low,dx=UINT64_C(0x7766554400000000)|high;
    const uint8_t *base=storage+offset;
    /* This is the exact reached memory operand encoding, not register IDIV. */
    __asm__ volatile(".byte 0xf7,0x7b,0x24" : "+a"(ax),"+d"(dx) : "b"(base) : "cc","memory");
    *quotient=ax;*remainder=dx;
}
#endif
static JNPreparedCPU state(uint64_t *seed,unsigned serial,uint32_t high,uint32_t low) {
    JNPreparedCPU cpu;memset(&cpu,0,sizeof(cpu));
    for(unsigned r=0;r<16;r++) {
        cpu.reg[r]=random_word(seed);
        for(unsigned b=0;b<16;b++)cpu.xmm[r][b]=(uint8_t)random_word(seed);
    }
    cpu.ip=UINT64_C(0x14096240f);cpu.flags=(uint32_t)random_word(seed);
    cpu.completed=serial;cpu.mxcsr=0x1f80U|(serial&63U)|((serial&3U)<<13);cpu.x87_control=0x37f;
    cpu.reg[0]=(cpu.reg[0]&UINT64_C(0xffffffff00000000))|low;
    cpu.reg[2]=(cpu.reg[2]&UINT64_C(0xffffffff00000000))|high;
    /* Include unsigned effective-address wrap in the synthetic memory model. */
    if(!(serial&31))cpu.reg[3]=UINT64_MAX-16;
    return cpu;
}
static unsigned valid_cases,alias_cases,fault_cases,read_cases;
static void one_valid(uint64_t *seed,unsigned serial,uint32_t divisor,uint32_t high,uint32_t low,int alias) {
    __int128 q=0,r=0;assert(classify(divisor,high,low,&q,&r));
    JNPreparedCPU actual=state(seed,serial,high,low),expected=actual;
    uint8_t storage[16],before[16];memset(storage,0x5a,sizeof(storage));
    memcpy(storage+(serial&3),&divisor,4);memcpy(before,storage,sizeof(before));
    operand=alias ? (uint8_t *)&actual.reg[0]:storage+(serial&3);
    assert(!alias || (uint32_t)actual.reg[0]==divisor);
    expected_address=actual.reg[3]+36;requests=stops=stop_status=0;stop_target=0;readable=1;
#if defined(__x86_64__)
    uint64_t hardware_q,hardware_r;intel_memory_idiv(high,low,divisor,serial&3,&hardware_q,&hardware_r);
    assert(hardware_q==(uint32_t)q && hardware_r==(uint32_t)r);
    expected.reg[0]=hardware_q;expected.reg[2]=hardware_r;
#else
    expected.reg[0]=(uint32_t)q;expected.reg[2]=(uint32_t)r;
#endif
    assert(jn_signed_memory32_emitted(&actual) && requests==1 && !stops && !stop_status);
    assert(!memcmp(&actual,&expected,sizeof(actual)) && !memcmp(storage,before,sizeof(before)));
    valid_cases++;if(alias)alias_cases++;
    JNPreparedCPU unchanged=actual;readable=0;requests=stops=stop_status=0;stop_target=0;
    assert(!jn_signed_memory32_emitted(&actual) && requests==1 && !stops && stop_status==JN_PREPARED_ACCESS);
    assert(stop_target==expected_address && !memcmp(&actual,&unchanged,sizeof(actual)));
    assert(!memcmp(storage,before,sizeof(before)));read_cases++;
}
static void one_fault(uint64_t *seed,unsigned serial,uint32_t divisor,uint32_t high,uint32_t low) {
    __int128 q=0,r=0;assert(!classify(divisor,high,low,&q,&r));
    JNPreparedCPU actual=state(seed,serial,high,low),before=actual;
    uint8_t storage[8];memset(storage,0x7d,sizeof(storage));memcpy(storage+1,&divisor,4);
    uint8_t original[8];memcpy(original,storage,sizeof(storage));
    operand=storage+1;expected_address=actual.reg[3]+36;requests=stops=stop_status=0;stop_target=0;readable=1;
    assert(!jn_signed_memory32_emitted(&actual) && requests==1 && stops==1 && stop_status==JN_PREPARED_UNSUPPORTED);
    assert(stop_target==actual.ip && !memcmp(&actual,&before,sizeof(actual)) && !memcmp(storage,original,sizeof(original)));
    fault_cases++;
}
int main(void) {
    uint64_t seed=UINT64_C(0x50c12e9b4af37861);
    const uint32_t edges[]={1,2,3,7,0x7fffffffU,0x80000000U,0xfffffffdU,0xffffffffU};
    for(unsigned n=0;n<65536;n++) {
        uint32_t divisor=(uint32_t)random_word(&seed);if(!divisor)divisor=1;
        uint32_t high,low;
        if(n<4096) {
            if(n<sizeof(edges)/sizeof(*edges))divisor=edges[n];
            low=divisor;high=(divisor&0x80000000U) ? UINT32_MAX:0;
        } else {
            int32_t q=signed_word((uint32_t)random_word(&seed));
            if(n<4160) { divisor=edges[n&7];q=signed_word(edges[(n>>3)&7]); }
            int32_t d=signed_word(divisor);__int128 magnitude=d<0 ? -(__int128)d:d;
            __int128 remainder=random_word(&seed)%(uint64_t)magnitude;
            __int128 value=(__int128)q*d;
            value+=(value<0 || (!value && (n&1))) ? -remainder:remainder;
            assert(value>=INT64_MIN && value<=INT64_MAX);
            uint64_t bits=(uint64_t)value;high=(uint32_t)(bits>>32);low=(uint32_t)bits;
        }
        one_valid(&seed,n,divisor,high,low,n<4096);
    }
    for(unsigned n=0;n<8192;n++) {
        one_fault(&seed,n,0,(uint32_t)random_word(&seed),(uint32_t)random_word(&seed));
        uint32_t divisor=(uint32_t)random_word(&seed);if(!divisor)divisor=1;
        __int128 q=(n&1) ? (__int128)INT32_MAX+1:(__int128)INT32_MIN-1;
        __int128 value=q*signed_word(divisor);assert(value>=INT64_MIN && value<=INT64_MAX);
        if(!n) { value=INT64_MIN;divisor=UINT32_MAX; }
        uint64_t bits=(uint64_t)value;one_fault(&seed,n,divisor,(uint32_t)(bits>>32),(uint32_t)bits);
    }
    printf("{\"intelCases\":%u,\"sourceAliasCases\":%u,\"faultRejections\":%u,\"memoryReadRejections\":%u,"
           "\"fullCPUCompared\":true,\"sourceBytesPreserved\":true,\"independentWideIntegerClassification\":true,"
           "\"undefinedArithmeticFlagsPolicy\":\"preserve-not-hardware-equivalence\",\"intelHardwareOracle\":%s,\"gameplay\":false}\n",
           valid_cases,alias_cases,fault_cases,read_cases,
#if defined(__x86_64__)
           "true"
#else
           "false"
#endif
    );
}

#include "MRU32.h"
#include <string.h>

int jn_mru32_validate(const JNMRU32Plan *p, uint32_t divisor, uint32_t post_shift) {
    if (!p || p->abi!=1 || p->operation!=1 || !divisor || post_shift>31 ||
        p->divisor!=divisor || p->post_shift!=post_shift || !p->magic ||
        p->shift<32 || p->shift>63) return JN_MRU_INVALID_PLAN;
    const uint64_t base=UINT64_C(1)<<p->shift;
    const uint64_t expected=(base-1)/divisor+1;
    if (p->magic!=expected) return JN_MRU_INVALID_PLAN;
    /* uint32 * uint32 fits uint64, including this coefficient check. */
    const uint64_t product=(uint64_t)p->magic*divisor;
    if (product<base || (product-base)*UINT32_MAX>=base) return JN_MRU_INVALID_PLAN;
    return JN_MRU_OK;
}

int jn_mru32_run(const JNMRU32Plan *source, uint32_t divisor, uint32_t post_shift,
                const uint32_t *input, size_t count, uint32_t *output, size_t capacity) {
    if (!source) return JN_MRU_INVALID_PLAN;
    /* Trusted native callers must not concurrently mutate buffers/descriptors.
       The snapshot prevents ordinary same-thread descriptor/output aliasing. */
    JNMRU32Plan plan; memcpy(&plan,source,sizeof plan);
    if (jn_mru32_validate(&plan,divisor,post_shift)) return JN_MRU_INVALID_PLAN;
    if (!input || !output || !count || count>262144 || count!=capacity)
        return JN_MRU_BAD_BUFFER;
    const size_t bytes=count*sizeof(uint32_t);
    const uintptr_t a=(uintptr_t)input,b=(uintptr_t)output;
    if (a>UINTPTR_MAX-bytes || b>UINTPTR_MAX-bytes ||
        (a!=b && a<b+bytes && b<a+bytes)) return JN_MRU_BAD_BUFFER;
    for (size_t i=0;i<count;++i) {
        const uint32_t x=input[i];
        const uint32_t q=(uint32_t)(((uint64_t)x*plan.magic)>>plan.shift);
        output[i]=(x-q*divisor)<<post_shift;
    }
    return JN_MRU_OK;
}

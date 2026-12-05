#ifndef JSNOW_MRU32_H
#define JSNOW_MRU32_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct {
    uint32_t abi, operation, divisor, post_shift, magic, shift;
} JNMRU32Plan;
enum { JN_MRU_OK=0, JN_MRU_INVALID_PLAN=1, JN_MRU_BAD_BUFFER=2 };
/* Pure integer region only. Caller's binding must originate in the verified
   source region. This interface cannot authenticate a title or enable Play. */
int jn_mru32_validate(const JNMRU32Plan *plan, uint32_t required_divisor,
                      uint32_t required_post_shift);
int jn_mru32_run(const JNMRU32Plan *plan, uint32_t required_divisor,
                uint32_t required_post_shift, const uint32_t *input, size_t input_count,
                uint32_t *output, size_t output_count);
#ifdef __cplusplus
}
#endif
#endif

/* SPDX-License-Identifier: GPL-2.0-or-later
 * Exact binary64/binary80 register encodings for the experimental Blink adapter.
 * These helpers do not implement x87 arithmetic or rounding. Raw binary80 state
 * may be retained independently; a binary64 operation must reject conversions
 * that would discard precision, exponent range, or a NaN payload.
 */
#ifndef PC_BLINK_FLOAT80_H
#define PC_BLINK_FLOAT80_H
#include <stdint.h>

static inline uint64_t pc_blink_f80_u64(const uint8_t *p) {
    uint64_t value=0;
    for(unsigned i=0;i<8;i++)value|=(uint64_t)p[i]<<(i*8);
    return value;
}
static inline void pc_blink_f80_put_u64(uint8_t *p,uint64_t value) {
    for(unsigned i=0;i<8;i++)p[i]=(uint8_t)(value>>(i*8));
}

/* All 64-bit patterns, including signed zeros and signaling NaNs, are encoded
 * without performing a host floating-point operation. Bytes are little endian.
 */
static inline void pc_blink_f64_bits_to_f80(const uint8_t input[8],uint8_t output[10]) {
    uint64_t bits=pc_blink_f80_u64(input);
    uint64_t fraction=bits&UINT64_C(0x000fffffffffffff),significand=0;
    unsigned exponent=(unsigned)((bits>>52)&0x7ff),extended_exponent=0;
    if(exponent==0x7ff) {
        extended_exponent=0x7fff;
        significand=UINT64_C(0x8000000000000000)|(fraction<<11);
    } else if(exponent) {
        extended_exponent=exponent+0x3c00;
        significand=UINT64_C(0x8000000000000000)|(fraction<<11);
    } else if(fraction) {
        unsigned highest=0;
        for(uint64_t rest=fraction;rest>>=1;)highest++;
        extended_exponent=0x3bcd+highest; /* 16383 - 1074 + highest */
        significand=fraction<<(63-highest);
    }
    pc_blink_f80_put_u64(output,significand);
    extended_exponent|=(unsigned)((bits>>63)<<15);
    output[8]=(uint8_t)extended_exponent;
    output[9]=(uint8_t)(extended_exponent>>8);
}

/* Returns zero before touching output if no exact canonical binary64 encoding
 * exists. True binary80 denormals, pseudo-denormals, unnormals and extra low
 * significand/payload bits are deliberately unsupported, rather than rounded.
 */
static inline int pc_blink_f80_to_f64_bits(const uint8_t input[10],uint8_t output[8]) {
    uint64_t significand=pc_blink_f80_u64(input),bits=(uint64_t)(input[9]>>7)<<63;
    unsigned exponent=((unsigned)input[8]|(unsigned)input[9]<<8)&0x7fff;
    if(!exponent) {
        if(significand)return 0;
    } else if(!(significand&UINT64_C(0x8000000000000000))) {
        return 0; /* Explicit integer bit must be set for canonical normals. */
    } else if(exponent==0x7fff) {
        if(significand&0x7ff)return 0;
        bits|=UINT64_C(0x7ff0000000000000)|
            ((significand&UINT64_C(0x7fffffffffffffff))>>11);
    } else if(exponent>=0x3c01 && exponent<=0x43fe) {
        if(significand&0x7ff)return 0;
        bits|=(uint64_t)(exponent-0x3c00)<<52|
            ((significand&UINT64_C(0x7fffffffffffffff))>>11);
    } else if(exponent>=0x3bcd && exponent<=0x3c00) {
        unsigned shift=63-(exponent-0x3bcd);
        if(significand&((UINT64_C(1)<<shift)-1))return 0;
        bits|=significand>>shift;
    } else {
        return 0;
    }
    pc_blink_f80_put_u64(output,bits);
    return 1;
}

/* Full x87 tag classification for a NONEMPTY raw register. Emptiness belongs
 * to the separate architectural tag word and must be supplied by the caller.
 */
static inline unsigned pc_blink_f80_tag(const uint8_t input[10]) {
    uint64_t significand=pc_blink_f80_u64(input);
    unsigned exponent=((unsigned)input[8]|(unsigned)input[9]<<8)&0x7fff;
    if(!exponent && !significand)return 1;
    if(!exponent || exponent==0x7fff ||
       !(significand&UINT64_C(0x8000000000000000)))return 2;
    return 0;
}
#endif

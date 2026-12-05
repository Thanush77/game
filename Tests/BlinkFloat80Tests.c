// SPDX-License-Identifier: GPL-2.0-or-later
#include "BlinkFloat80.h"
#include <float.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static unsigned checks;
static void check(int yes,const char *label) {
    if(!yes) { fprintf(stderr,"FAILED: %s\n",label);exit(1); }
    ++checks;
}
static void known(uint64_t bits,uint64_t mantissa,unsigned exponent,unsigned tag) {
    uint8_t in[8],extended[10],out[8]={0};
    pc_blink_f80_put_u64(in,bits);
    pc_blink_f64_bits_to_f80(in,extended);
    check(pc_blink_f80_u64(extended)==mantissa,"independent significand");
    check(((unsigned)extended[8]|(unsigned)extended[9]<<8)==exponent,"independent exponent/sign");
    check(pc_blink_f80_tag(extended)==tag,"architectural classification");
    check(pc_blink_f80_to_f64_bits(extended,out) && !memcmp(out,in,8),"exact known roundtrip");
}
static void rejected(uint64_t mantissa,unsigned exponent) {
    uint8_t raw[10],out[8],prior[8];
    pc_blink_f80_put_u64(raw,mantissa);raw[8]=(uint8_t)exponent;raw[9]=(uint8_t)(exponent>>8);
    memset(out,0xa5,sizeof(out));memcpy(prior,out,sizeof(out));
    check(!pc_blink_f80_to_f64_bits(raw,out),"unsupported raw80 rejected");
    check(!memcmp(out,prior,sizeof(out)),"rejection leaves output untouched");
}
int main(void) {
    known(0,0,0,1);known(0x8000000000000000ULL,0,0x8000,1);
    known(0x3ff0000000000000ULL,0x8000000000000000ULL,0x3fff,0);
    known(0xc00c000000000000ULL,0xe000000000000000ULL,0xc000,0);
    known(1,0x8000000000000000ULL,0x3bcd,0);
    known(0x000fffffffffffffULL,0xfffffffffffff000ULL,0x3c00,0);
    known(0x0010000000000000ULL,0x8000000000000000ULL,0x3c01,0);
    known(0x7fefffffffffffffULL,0xfffffffffffff800ULL,0x43fe,0);
    known(0x7ff0000000000000ULL,0x8000000000000000ULL,0x7fff,2);
    known(0xfff0000000000000ULL,0x8000000000000000ULL,0xffff,2);
    known(0x7ff8000000000000ULL,0xc000000000000000ULL,0x7fff,2);
    known(0x7ff0000000000001ULL,0x8000000000000800ULL,0x7fff,2);
    rejected(0x8000000000000001ULL,0x3fff); // Precision beyond binary64.
    rejected(0x8000000000000000ULL,0x43ff); // Range beyond binary64.
    rejected(0x8000000000000000ULL,0x3bcc); // Below minimum binary64 subnormal.
    rejected(0x8000000000000001ULL,0x7fff); // Unrepresentable NaN payload.
    rejected(0x0000000000000001ULL,0x3fff); // Unnormal.
    rejected(0x0000000000000000ULL,0x7fff); // Pseudo infinity.
    rejected(0x8000000000000000ULL,0); // Pseudo denormal.
    rejected(1,0); // True binary80 denormal.
    uint64_t random=0xa683134827829badULL;
    for(unsigned i=0;i<4096;i++) {
        random^=random<<13;random^=random>>7;random^=random<<17;
        uint8_t in[8],raw[10],back[8];pc_blink_f80_put_u64(in,random);
        pc_blink_f64_bits_to_f80(in,raw);
        check(pc_blink_f80_to_f64_bits(raw,back) && !memcmp(in,back,8),"random bit identity including NaNs");
#if defined(__x86_64__) && LDBL_MANT_DIG == 64
        // Independent native x87 conversion oracle on the Intel Mac. Signaling
        // NaNs are skipped here because a native conversion may quiet them.
        if(((random>>52)&0x7ff)!=0x7ff) {
            double d;memcpy(&d,&random,8);long double native=(long double)d;
            check(!memcmp(&native,raw,10),"independent native extended conversion");
        }
#endif
    }
    printf("%u exact binary80 encoding checks passed\n",checks);
    return 0;
}

#include <stdint.h>
#include <stdio.h>
#include <emmintrin.h>
#ifndef __x86_64__
#error Run this reference on Intel x64
#endif
static __m128i shift(__m128i a,unsigned left,unsigned count) {
    __m128i result=a;
#define CASE(n) case n: if(left){__asm__ volatile("pslldq $%c1,%0":"+x"(result):"i"(n));}else{__asm__ volatile("psrldq $%c1,%0":"+x"(result):"i"(n));}break;
#define BLOCK(n) CASE(n) CASE(n+1) CASE(n+2) CASE(n+3) CASE(n+4) CASE(n+5) CASE(n+6) CASE(n+7) CASE(n+8) CASE(n+9) CASE(n+10) CASE(n+11) CASE(n+12) CASE(n+13) CASE(n+14) CASE(n+15)
    switch(count) {
        BLOCK(0) BLOCK(16) BLOCK(32) BLOCK(48) BLOCK(64) BLOCK(80) BLOCK(96) BLOCK(112)
        BLOCK(128) BLOCK(144) BLOCK(160) BLOCK(176) BLOCK(192) BLOCK(208) BLOCK(224) BLOCK(240)
        default:result=a;break;
    }
    return result;
}
static void hex(const unsigned char *v){for(unsigned i=0;i<16;i++)printf("%02x",v[i]);}
int main(void) {
    uint32_t rng=0x52c31f29;unsigned cases=0;
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native PSRLDQ PSLLDQ\",\"cases\":[");
    for(unsigned left=0;left<2;left++)for(unsigned count=0;count<256;count++)for(unsigned pattern=0;pattern<4;pattern++) {
        unsigned char input[16],output[16];
        for(unsigned i=0;i<16;i++){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;input[i]=pattern==0?i+1:pattern==1?255:pattern==2?0:rng;}
        _mm_storeu_si128((__m128i *)output,shift(_mm_loadu_si128((const __m128i *)input),left,count));
        printf("%s{\"left\":%s,\"count\":%u,\"input\":\"",cases++?",\n":"",left?"true":"false",count);
        hex(input);printf("\",\"output\":\"");hex(output);printf("\"}");
    }
    printf("],\"caseCount\":%u}\n",cases);return 0;
}

#include <stdint.h>
#include <stdio.h>
#ifndef __x86_64__
#error Native reference requires Intel x64
#endif
static void hex(const uint32_t *p) {
    const unsigned char *b=(const unsigned char *)p;
    for(unsigned i=0;i<16;i++)printf("%02x",b[i]);
}
int main(void) {
    uint32_t saved,rng=0xc7415e23;unsigned count=0;
    __asm__ volatile("stmxcsr %0":"=m"(saved));
    const uint32_t edge[]={0,0x80000000,1,0x80000001,0x007fffff,0x807fffff,
        0x00800000,0x80800000,0x00800001,0x3f7fffff,0x3f800000,0x3f800001,
        0x3f000000,0xbf000000,0x7f7fffff,0xff7fffff,0x7f800000,0xff800000,
        0x7fc12345,0xffc54321,0x7f812345,0xff854321,0x0010000a,0x43c98000};
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native masked nearest-even ADD SUB MUL DIV binary32\",\"cases\":[");
    const char *ops[]={"add","subtract","multiply","divide"};
    for(unsigned op=0;op<4;op++)for(unsigned scalar=0;scalar<2;scalar++)for(unsigned mode=0;mode<4;mode++)
    for(unsigned i=0;i<24*24+514;i++) {
        uint32_t a[4],b[4],out[4],after,csr=0x1f80|((mode&1)?0x40:0)|((mode&2)?0x8000:0)|(i&1?4:0);
        for(unsigned l=0;l<4;l++) {
            rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;a[l]=rng;
            rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;b[l]=rng;
            if(i<24*24){a[l]=edge[(i/24+l)%24];b[l]=edge[(i%24+l*3)%24];}
            if(i==24*24+512) {
                const uint32_t captured[]={0x43c98000,0x439c0000,0,0x3f800000};
                a[l]=captured[l];b[l]=0x0010000a;csr|=0x22;
            }
            if(i==24*24+513) {
                const uint32_t ca[]={0x0349807e,0x031c0062,0,0},cb[]={0,0x831c80b0,0,0};
                a[l]=ca[l];b[l]=cb[l];csr=(csr&~0x3fU)|0x32;
            }
        }
#define EXEC(insn) __asm__ volatile("ldmxcsr %2;movdqu %3,%%xmm0;movdqu %4,%%xmm1;" insn " %%xmm1,%%xmm0;movdqu %%xmm0,%0;stmxcsr %1":"=m"(out),"=m"(after):"m"(csr),"m"(a),"m"(b):"xmm0","xmm1","cc","memory")
        if(op==0){if(scalar){EXEC("addss");}else{EXEC("addps");}}
        else if(op==1){if(scalar){EXEC("subss");}else{EXEC("subps");}}
        else if(op==2){if(scalar){EXEC("mulss");}else{EXEC("mulps");}}
        else {if(scalar){EXEC("divss");}else{EXEC("divps");}}
        printf("%s{\"op\":\"%s\",\"scalar\":%u,\"initialCSR\":%u,\"csr\":%u,\"a\":\"",count++?",\n":"",ops[op],scalar,csr,after);
        hex(a);printf("\",\"b\":\"");hex(b);printf("\",\"output\":\"");hex(out);printf("\"}");
    }
    __asm__ volatile("ldmxcsr %0"::"m"(saved));
    printf("],\"caseCount\":%u}\n",count);return 0;
}

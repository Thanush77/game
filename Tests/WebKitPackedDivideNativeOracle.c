#include <stdint.h>
#include <stdio.h>
#ifndef __x86_64__
#error Run this reference on Intel x64
#endif
static void hex(const uint32_t *p) {
    const unsigned char *b=(const unsigned char *)p;
    for (unsigned i=0;i<16;i++) printf("%02x",b[i]);
}
int main(void) {
    uint32_t saved,rng=0x178396ab;unsigned count=0;
    __asm__ volatile("stmxcsr %0":"=m"(saved));
    const uint32_t edge[]={0,0x80000000,0x3f800000,0xbf800000,0x3fc00000,0x3faaaaab,
        0x3f800001,0x7f7fffff,0xff7fffff,0x00800000,0x00800001,0x007fffff,1,0x80000001,
        0x7f800000,0xff800000,0x7fc12345,0xffc54321,0x7f812345,0xff854321,0x3f000000};
    const char *names[]={"divide"};
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native DIVPS\",\"cases\":[");
    for(unsigned op=0;op<1;op++)for(unsigned mode=0;mode<16;mode++)for(unsigned i=0;i<128;i++) {
        uint32_t a[4],b[4],output[4],after,csr=0x1f80|((mode&3)<<13)|((mode&4)?0x40:0)|((mode&8)?0x8000:0)|(i&1?4:0);
        for(unsigned lane=0;lane<4;lane++) {
            rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;a[lane]=rng;
            rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;b[lane]=rng;
            if(i<84) {a[lane]=edge[(i/4+lane)%21];b[lane]=edge[(i+lane*3)%21];}
            else if(i<112) {a[lane]=(a[lane]&0x807fffff)|((110+i%30)<<23);b[lane]=(b[lane]&0x807fffff)|((110+i%30)<<23);}
        }
if(i==0){a[0]=0;a[1]=0x3f800000;a[2]=0x40000000;a[3]=0x40400000;for(unsigned lane=0;lane<4;lane++)b[lane]=0x447fc000;csr|=0x20;}
#define EXEC(insn) __asm__ volatile("ldmxcsr %2;movdqu %3,%%xmm0;movdqu %4,%%xmm1;" insn " %%xmm1,%%xmm0;movdqu %%xmm0,%0;stmxcsr %1" :"=m"(output),"=m"(after):"m"(csr),"m"(a),"m"(b):"xmm0","xmm1","cc","memory")
        EXEC("divps");
        printf("%s{\"op\":\"%s\",\"initialCSR\":%u,\"csr\":%u,\"a\":\"",count++?",\n":"",names[op],csr,after);
        hex(a);printf("\",\"b\":\"");hex(b);printf("\",\"output\":\"");hex(output);printf("\"}");
    }
    __asm__ volatile("ldmxcsr %0"::"m"(saved));
    printf("],\"caseCount\":%u}\n",count);return 0;
}

#include <stdint.h>
#include <stdio.h>
#ifndef __x86_64__
#error Intel x64 reference required
#endif
static void hex(const void*p){const unsigned char*b=p;for(unsigned i=0;i<16;i++)printf("%02x",b[i]);}
int main(void){
 uint32_t saved,rng=0x4792ba13;unsigned cases=0;__asm__ volatile("stmxcsr %0":"=m"(saved));
 const uint32_t edge[]={0,0x80000000,1,0x80000001,0x007fffff,0x807fffff,0x00800000,0x80800000,0x3f800000,0xbf800000,0x40000000,0x40800000,0x7f7fffff,0xff7fffff,0x7f800000,0xff800000,0x7fc12345,0x7f812345,0xffc12345,0xff812345};
 puts("{\"architecture\":\"x86_64\",\"reference\":\"native RSQRTPS RSQRTSS\",\"cases\":[");
 for(unsigned scalar=0;scalar<2;scalar++)for(unsigned mode=0;mode<32;mode++)for(unsigned i=0;i<128;i++){
  uint32_t input[4],output[4],after,csr=((mode&16)?0x1f80:0)|((mode&3)<<13)|((mode&4)?0x40:0)|((mode&8)?0x8000:0)|((i&1)?0x3f:0);
  for(unsigned lane=0;lane<4;lane++){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;input[lane]=i<80?edge[(i+lane)%20]:rng;}
#define EXEC(insn) __asm__ volatile("ldmxcsr %2;movdqu %3,%%xmm0;" insn " %%xmm0,%%xmm0;movdqu %%xmm0,%0;stmxcsr %1":"=m"(output),"=m"(after):"m"(csr),"m"(input):"xmm0","cc","memory")
  if(scalar){EXEC("rsqrtss");}else{EXEC("rsqrtps");}
  printf("%s{\"scalar\":%s,\"initialCSR\":%u,\"csr\":%u,\"input\":\"",cases++?",\n":"",scalar?"true":"false",csr,after);hex(input);printf("\",\"output\":\"");hex(output);printf("\"}");
 }
 __asm__ volatile("ldmxcsr %0"::"m"(saved));printf("],\"caseCount\":%u}\n",cases);return 0;
}

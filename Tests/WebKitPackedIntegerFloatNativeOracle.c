#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifndef __x86_64__
#error Execute this independent reference on Intel x64
#endif
static void hex(const void *p){const unsigned char*b=p;for(unsigned i=0;i<16;i++)printf("%02x",b[i]);}
int main(void){
 uint32_t saved;__asm__ volatile("stmxcsr %0":"=m"(saved));unsigned count=0;
 const int32_t edge[]={0,1,-1,16777215,16777216,16777217,16777219,-16777217,-16777219,2147483647,(-2147483647-1),2147483583,-2147483583};
 uint32_t rng=0x76b18ac3;
 puts("{\"architecture\":\"x86_64\",\"reference\":\"native CVTDQ2PS\",\"cases\":[");
 for(unsigned mode=0;mode<4;mode++)for(unsigned i=0;i<128;i++){
  int32_t input[4];uint32_t output[4],csr=0x1f80|(mode<<13)|(i%2?5:0),after;
  for(unsigned j=0;j<4;j++){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;input[j]=i<26?edge[(i+j)%13]:(int32_t)rng;}
  __asm__ volatile("ldmxcsr %2;movdqu %3,%%xmm1;cvtdq2ps %%xmm1,%%xmm0;movdqu %%xmm0,%0;stmxcsr %1":"=m"(output),"=m"(after):"m"(csr),"m"(input):"xmm0","xmm1","cc","memory");
  printf("%s{\"initialCSR\":%u,\"csr\":%u,\"input\":\"",count++?",\n":"",csr,after);hex(input);printf("\",\"output\":\"");hex(output);printf("\"}");
 }
 __asm__ volatile("ldmxcsr %0"::"m"(saved));puts("],\"caseCount\":512}");return 0;
}

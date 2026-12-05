#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifndef __x86_64__
#error Intel x64 required for independent reference
#endif
#define STR1(x) #x
#define STR(x) STR1(x)
#define EXEC(OP,K) __asm__ volatile("ldmxcsr %[csr];movdqu %[a],%%xmm0;movdqu %[b],%%xmm1;pushq %[flags];popfq;" OP " $" STR(K) ",%%xmm1,%%xmm0;pushfq;popq %[outflags];movdqu %%xmm0,%[out];stmxcsr %[after];cld" :[out]"=m"(out),[after]"=m"(after),[outflags]"=&r"(outflags):[a]"m"(a),[b]"m"(b),[csr]"m"(csr),[flags]"r"(flags):"xmm0","xmm1","cc","memory")
#define ONE(OP,K) case K:EXEC(OP,K);break;
#define EIGHT(OP,B) ONE(OP,B+0) ONE(OP,B+1) ONE(OP,B+2) ONE(OP,B+3) ONE(OP,B+4) ONE(OP,B+5) ONE(OP,B+6) ONE(OP,B+7)
#define SELECT(OP) switch(imm){EIGHT(OP,0) EIGHT(OP,8) EIGHT(OP,128) EIGHT(OP,248)}
static void hex(const unsigned char *p){for(unsigned i=0;i<16;i++)printf("%02x",p[i]);}
int main(void) {
 uint32_t saved;unsigned count=0;__asm__ volatile("stmxcsr %0":"=m"(saved));
 const uint64_t singles[]={0,0x80000000,1,0x80000001,0x7fffff,0x807fffff,0x800000,0x80800000,
  0x3f800000,0xbf800000,0x7f800000,0xff800000,0x7fc12345,0xffc54321,0x7f812345,0xff854321},
 doubles[]={0,UINT64_C(0x8000000000000000),1,UINT64_C(0x8000000000000001),
  UINT64_C(0xfffffffffffff),UINT64_C(0x800fffffffffffff),UINT64_C(0x10000000000000),UINT64_C(0x8010000000000000),
  UINT64_C(0x3ff0000000000000),UINT64_C(0xbff0000000000000),UINT64_C(0x7ff0000000000000),UINT64_C(0xfff0000000000000),
  UINT64_C(0x7ff8123456789abc),UINT64_C(0xfff8abcdef012345),UINT64_C(0x7ff0123456789abc),UINT64_C(0xfff023456789abcd)};
 const unsigned high[]={0,8,128,248},sticky[]={0,0x25,0x32,0x3f};
 puts("{\"architecture\":\"x86_64\",\"reference\":\"native CMPPS CMPPD CMPSS CMPSD\",\"cases\":[");
 for(unsigned width=32;width<=64;width*=2)for(unsigned scalar=0;scalar<2;scalar++)for(unsigned pred=0;pred<8;pred++)
 for(unsigned mode=0;mode<4;mode++)for(unsigned i=0;i<16;i++)for(unsigned j=0;j<16;j++) {
  unsigned char a[16],b[16],out[16];uint64_t flags=0xad7,outflags;
  unsigned imm=pred|high[(i+j)&3];uint32_t csr=0x1f80|((mode&1)?0x40:0)|((mode&2)?0x8000:0)|(((i^j)&3)<<13)|sticky[(i+j)&3],after;
  for(unsigned lane=0;lane<128/width;lane++) {
   uint64_t av=width==32?singles[(i+lane)%16]:doubles[(i+lane)%16],bv=width==32?singles[(j+lane*3)%16]:doubles[(j+lane*3)%16];
   memcpy(a+lane*(width/8),&av,width/8);memcpy(b+lane*(width/8),&bv,width/8);
  }
  if(width==32){if(scalar){SELECT("cmpss");}else{SELECT("cmpps");}}
  else{if(scalar){SELECT("cmpsd");}else{SELECT("cmppd");}}
  printf("%s{\"width\":%u,\"scalar\":%u,\"imm\":%u,\"initialCSR\":%u,\"csr\":%u,\"initialFlags\":%u,\"flags\":%u,\"a\":\"",count++?",\n":"",width,scalar,imm,csr,after,(unsigned)flags,(unsigned)outflags);
  hex(a);printf("\",\"b\":\"");hex(b);printf("\",\"output\":\"");hex(out);printf("\"}");
 }
 __asm__ volatile("ldmxcsr %0"::"m"(saved));printf("],\"caseCount\":%u}\n",count);return 0;
}

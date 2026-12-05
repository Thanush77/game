#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifndef __x86_64__
#error Native Intel x64 reference required
#endif
static void hex(const unsigned char *p,unsigned n){for(unsigned i=0;i<n;i++)printf("%02x",p[i]);}
#define DUP(N) case N:__asm__ volatile(".byte 0xd9," #N "+0xc0":::"st","memory");break
#define POP(N) case N:__asm__ volatile(".byte 0xdd," #N "+0xd8":::"st","memory");break
int main(void){
 uint16_t old;__asm__ volatile("fnstcw %0":"=m"(old));
 const uint64_t small[]={0,0x80000000,1,0x80000001,0x7fffff,0x800000,0x3f800000,0xbf800000,0x7f7fffff,0x7f800000,0xff800000,0x7fc12345,0x7f812345},
 large[]={0,UINT64_C(0x8000000000000000),1,UINT64_C(0x8000000000000001),UINT64_C(0xfffffffffffff),UINT64_C(0x10000000000000),UINT64_C(0x3ff0000000000000),UINT64_C(0xbff0000000000000),UINT64_C(0x7fefffffffffffff),UINT64_C(0x7ff0000000000000),UINT64_C(0xfff0000000000000),UINT64_C(0x7ff8123456789abc),UINT64_C(0x7ff0123456789abc)};
 unsigned count=0;uint64_t random=UINT64_C(0xa732bd49c69132fd);
 puts("{\"architecture\":\"x86_64\",\"reference\":\"native FLD and FSTP80 with FXSAVE64\",\"cases\":[");
 for(unsigned bits=32;bits<=80;bits=bits==32?64:bits==64?80:81)for(unsigned mode=0;mode<4;mode++)for(unsigned i=0;i<141;i++){
  unsigned char input[16]={0},out[16]={0},before[512] __attribute__((aligned(16))),after[512] __attribute__((aligned(16)));
  uint16_t cw=(uint16_t)(0x37f|(mode<<10));uint64_t raw;
  if(i<13)raw=bits==32?small[i]:large[i];else{random^=random<<13;random^=random>>7;random^=random<<17;raw=random;}
  memcpy(input,&raw,bits==32?4:8);
  if(bits==80){uint16_t se=(uint16_t)(i<13?(i==0?0:i==1?0x8000:i==2?1:i==3?0x8001:i>=9?0x7fff:0x3fff):random>>48);memcpy(input+8,&se,2);}
  memset(before,0xa5,sizeof(before));memset(after,0xa5,sizeof(after));
  if(bits==32)__asm__ volatile("fninit;fldcw %[cw];flds %[in];fxsave64 %[before];fstpt %[out];fxsave64 %[after];fninit"
   :[out]"=m"(out),[before]"=m"(before),[after]"=m"(after):[in]"m"(input),[cw]"m"(cw):"memory","st");
  else if(bits==64)__asm__ volatile("fninit;fldcw %[cw];fldl %[in];fxsave64 %[before];fstpt %[out];fxsave64 %[after];fninit"
   :[out]"=m"(out),[before]"=m"(before),[after]"=m"(after):[in]"m"(input),[cw]"m"(cw):"memory","st");
  else __asm__ volatile("fninit;fldcw %[cw];fldt %[in];fxsave64 %[before];fstpt %[out];fxsave64 %[after];fninit"
   :[out]"=m"(out),[before]"=m"(before),[after]"=m"(after):[in]"m"(input),[cw]"m"(cw):"memory","st");
  printf("%s{\"bits\":%u,\"cw\":%u,\"input\":\"",count++?",\n":"",bits,cw);hex(input,bits/8);printf("\",\"output\":\"");hex(out,10);
  printf("\",\"before\":\"");hex(before,160);printf("\",\"after\":\"");hex(after,160);printf("\"}");
 }
 printf("],\"caseCount\":%u,\"stackCases\":[",count);
 const double values[]={1,2,3,4};unsigned stackCount=0;
 for(unsigned duplicate=0;duplicate<4;duplicate++)for(unsigned pop=0;pop<8;pop++){
  unsigned char before[512] __attribute__((aligned(16))),after[512] __attribute__((aligned(16)));
  memset(before,0xa5,sizeof(before));memset(after,0xa5,sizeof(after));
  __asm__ volatile("fninit;fldl 0(%0);fldl 8(%0);fldl 16(%0);fldl 24(%0)"::"r"(values):"st","memory");
  switch(duplicate){DUP(0);DUP(1);DUP(2);DUP(3);}
  __asm__ volatile("fxsave64 %0":"=m"(before)::"memory");
  switch(pop){POP(0);POP(1);POP(2);POP(3);POP(4);POP(5);POP(6);POP(7);}
  __asm__ volatile("fxsave64 %0;fninit":"=m"(after)::"st","memory");
  printf("%s{\"duplicate\":%u,\"pop\":%u,\"before\":\"",stackCount++?",\n":"",duplicate,pop);hex(before,160);printf("\",\"after\":\"");hex(after,160);printf("\"}");
 }
 __asm__ volatile("fldcw %0"::"m"(old));printf("],\"stackCaseCount\":%u}\n",stackCount);return 0;
}

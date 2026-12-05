// Independent Intel PUSHFQ, segment reads, POP memory and reset-x87 FXSAVE.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Native Intel context reference required
#endif
#define XLOAD(n) "movdqu " #n "*16(%[vec]),%%xmm" #n ";"
#define CLOBBERS "memory","cc","xmm0","xmm1","xmm2","xmm3","xmm4","xmm5","xmm6","xmm7","xmm8","xmm9","xmm10","xmm11","xmm12","xmm13","xmm14","xmm15"
int main(void) {
 uint16_t seg[6];
 __asm__ volatile("movw %%es,%0;movw %%cs,%1;movw %%ss,%2;movw %%ds,%3;movw %%fs,%4;movw %%gs,%5"
  :"=m"(seg[0]),"=m"(seg[1]),"=m"(seg[2]),"=m"(seg[3]),"=m"(seg[4]),"=m"(seg[5]));
 printf("{\"architecture\":\"x86_64\",\"segments\":[%u,%u,%u,%u,%u,%u],\"flags\":[",seg[0],seg[1],seg[2],seg[3],seg[4],seg[5]);
 for(unsigned i=0;i<256;i++) {
  uint64_t input=0x202|(i*37&0x8d5)|(i&1?0x400:0),image,after;
  __asm__ volatile("pushq %[in];popfq;pushfq;popq %[out];pushfq;popq %[after];cld"
   :[out]"=&r"(image),[after]"=&r"(after):[in]"r"(input):"cc","memory");
  printf("%s{\"input\":%" PRIu64 ",\"image\":%" PRIu64 ",\"after\":%" PRIu64 "}",i?",":"",input,image,after);
 }
 printf("],\"fxsave\":[");
 for(unsigned i=0;i<8;i++) {
  uint8_t frame[512] __attribute__((aligned(16))),saved[512] __attribute__((aligned(16))),vec[256];
  uint32_t mxcsr=0x1f80|(i&1?0x40:0)|(i&2?0x8000:0)|(i&4?0x20:0);
  for(unsigned j=0;j<256;j++)vec[j]=(uint8_t)(j*37+i*19);memset(frame,0xa5,512);
  if(i&1) {
   __asm__ volatile("fxsave64 (%[old]);fninit;ldmxcsr %[csr];"
    XLOAD(0) XLOAD(1) XLOAD(2) XLOAD(3) XLOAD(4) XLOAD(5) XLOAD(6) XLOAD(7)
    XLOAD(8) XLOAD(9) XLOAD(10) XLOAD(11) XLOAD(12) XLOAD(13) XLOAD(14) XLOAD(15)
    "fxsave64 (%[out]);fxrstor64 (%[old])"::[old]"r"(saved),[csr]"m"(mxcsr),[vec]"r"(vec),[out]"r"(frame):CLOBBERS);
  } else {
   __asm__ volatile("fxsave64 (%[old]);fninit;ldmxcsr %[csr];"
    XLOAD(0) XLOAD(1) XLOAD(2) XLOAD(3) XLOAD(4) XLOAD(5) XLOAD(6) XLOAD(7)
    XLOAD(8) XLOAD(9) XLOAD(10) XLOAD(11) XLOAD(12) XLOAD(13) XLOAD(14) XLOAD(15)
    "fxsave (%[out]);fxrstor64 (%[old])"::[old]"r"(saved),[csr]"m"(mxcsr),[vec]"r"(vec),[out]"r"(frame):CLOBBERS);
  }
  printf("%s{\"wide\":%s,\"mxcsr\":%u,\"xmm\":[",i?",":"",i&1?"true":"false",mxcsr);
  for(unsigned j=0;j<256;j++)printf("%s%u",j?",":"",vec[j]);printf("],\"image\":[");
  for(unsigned j=0;j<512;j++)printf("%s%u",j?",":"",frame[j]);printf("]}");
 }
 printf("],\"popMemory\":[");
 for(unsigned wide=0;wide<2;wide++)for(unsigned form=0;form<3;form++) {
  uint8_t bytes[96];memset(bytes,0xa5,sizeof(bytes));
  uint64_t value=0xfedcba9876543210ULL;memcpy(bytes+32,&value,8);
  uintptr_t previous,after;uint8_t *stack=bytes+32;
#define POP_CASE(ins) __asm__ volatile("movq %%rsp,%[old];movq %[stack],%%rsp;" ins ";movq %%rsp,%[after];movq %[old],%%rsp" \
 :[old]"=&r"(previous),[after]"=&r"(after):[stack]"r"(stack):"memory")
  if(wide) {if(form==0){POP_CASE("popq (%%rsp)");}else if(form==1){POP_CASE("popq -8(%%rsp)");}else{POP_CASE("popq 8(%%rsp)");}}
  else {if(form==0){POP_CASE("popw (%%rsp)");}else if(form==1){POP_CASE("popw -2(%%rsp)");}else{POP_CASE("popw 8(%%rsp)");}}
  printf("%s{\"wide\":%s,\"displacement\":%d,\"stackOffset\":%" PRIuPTR ",\"image\":[",wide||form?",":"",wide?"true":"false",form==0?0:form==1?-(wide?8:2):8,after-(uintptr_t)bytes);
  for(unsigned j=0;j<96;j++)printf("%s%u",j?",":"",bytes[j]);printf("]}");
 }
 puts("]}");return 0;
}

/* Independent CPL3 Intel POPFQ/POPF oracle. Host flags, including DF, are
 * restored within each assembly block before any C code executes again. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#ifndef __x86_64__
#error Execute this independent reference on Intel x64.
#endif
static uint64_t random_state=UINT64_C(0xb96f431a72d805ec);
static uint64_t random64(void){random_state^=random_state<<13;random_state^=random_state>>7;random_state^=random_state<<17;return random_state;}
static void native(unsigned width,uint64_t initial,uint64_t image,uint64_t *before,uint64_t *after,uint64_t *delta){
 uint64_t saved,first,last,a,b;
 /* Protect the compiler's red zone while temporarily pushing stack images.
  * All operands use registers, so the adjusted RSP never rebases an operand. */
#define RUN(push,pop) __asm__ volatile( \
 "leaq -128(%%rsp),%%rsp;pushfq;popq %[saved];pushq %[initial];popfq;pushfq;popq %[before];" \
 push ";movq %%rsp,%[first];" pop ";movq %%rsp,%[last];pushfq;popq %[after];pushq %[saved];popfq;leaq 128(%%rsp),%%rsp" \
 :[saved]"=&r"(saved),[before]"=&r"(a),[after]"=&r"(b),[first]"=&r"(first),[last]"=&r"(last) \
 :[initial]"r"(initial),[image]"r"(image):"cc","memory")
 if(width==16){RUN("pushw %w[image]","popfw");}else{RUN("pushq %[image]","popfq");}
#undef RUN
 *before=a;*after=b;*delta=last-first;
}
static uint64_t rex_operand_probe(void){
 uint64_t saved,first,last;const uint64_t image=UINT64_C(0x246);
 __asm__ volatile("leaq -128(%%rsp),%%rsp;pushfq;popq %[saved];pushq %[image];movq %%rsp,%[first];"
  ".byte 0x66,0x48,0x9d;movq %%rsp,%[last];leaq 8(%[first]),%%rsp;pushq %[saved];popfq;leaq 128(%%rsp),%%rsp"
  :[saved]"=&r"(saved),[first]"=&r"(first),[last]"=&r"(last):[image]"r"(image):"cc","memory");
 return last-first;
}
int main(void){
 uint64_t baseline;__asm__ volatile("pushfq;popq %0":"=r"(baseline)::"memory");unsigned count=0;
 const uint64_t safe=UINT64_C(0x200cd5),banned=UINT64_C(0x44100),
  images[]={0,2,UINT64_C(0x246),UINT64_C(0x200cd5),UINT64_C(0x200000),UINT64_C(0x200),UINT64_C(0x3000),
   UINT64_C(0x10000),UINT64_C(0x20000),UINT64_C(0x80000),UINT64_C(0x100000),UINT64_C(0x1b3200),
   UINT64_C(0xffffffffffffffff)&~UINT64_C(0x44100),UINT64_C(0x8000000000000000),UINT64_C(0x8028),UINT64_C(0x8d5)};
 printf("{\"architecture\":\"x86_64\",\"reference\":\"native CPL3 POPFQ and POPF\",\"hostBaseline\":%" PRIu64
  ",\"rexOperandStackDelta\":%" PRIu64 ",\"cases\":[",baseline,rex_operand_probe());
 for(unsigned width=16;width<=64;width+=48)for(unsigned i=0;i<128;i++){
  uint64_t initial=(baseline&~safe)|(random64()&safe),image=(i<32?images[i%16]:random64())&~banned,
   before,after,delta;
  native(width,initial,image,&before,&after,&delta);
  printf("%s{\"width\":%u,\"image\":\"%016" PRIx64 "\",\"beforeFlags\":%" PRIu64
   ",\"afterFlags\":%" PRIu64 ",\"stackDelta\":%" PRIu64 "}",count++?",\n":"",width,image,before,after,delta);
 }
 printf("],\"caseCount\":%u}\n",count);return 0;
}

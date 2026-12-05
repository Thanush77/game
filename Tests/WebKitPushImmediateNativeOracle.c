#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Native Intel PUSH reference required
#endif
#define RUN(bytes,load) __asm__ volatile("movq %%rsp,%%r10;pushq %[fl];popfq;" bytes ";pushfq;popq %%rdx;" load " (%%rsp),%%rax;movq %%rsp,%%rcx;movq %%r10,%%rsp;subq %%r10,%%rcx" \
 :"=&a"(value),"=&d"(after),"=&c"(delta):[fl]"r"(flags):"r10","cc","memory")
int main(void){unsigned cases=0;puts("{\"architecture\":\"x86_64\",\"reference\":\"native immediate PUSH\",\"cases\":[");
for(unsigned encoding=0;encoding<4;encoding++)for(unsigned i=0;i<8;i++){
 uint64_t value,after,delta,flags=0x202|(i*37&0x8d5);unsigned width=encoding<2?64:16,bits=encoding%2?width==16?16:32:8;uint32_t immediate;
 if(bits==8){immediate=(uint32_t[]){0,1,16,127,128,129,254,255}[i];
  if(width==64)switch(i){case 0:RUN(".byte 0x6a,0x00","movq");break;case 1:RUN(".byte 0x6a,0x01","movq");break;case 2:RUN(".byte 0x6a,0x10","movq");break;case 3:RUN(".byte 0x6a,0x7f","movq");break;case 4:RUN(".byte 0x6a,0x80","movq");break;case 5:RUN(".byte 0x6a,0x81","movq");break;case 6:RUN(".byte 0x6a,0xfe","movq");break;default:RUN(".byte 0x6a,0xff","movq");}
  else switch(i){case 0:RUN(".byte 0x66,0x6a,0x00","movzwq");break;case 1:RUN(".byte 0x66,0x6a,0x01","movzwq");break;case 2:RUN(".byte 0x66,0x6a,0x10","movzwq");break;case 3:RUN(".byte 0x66,0x6a,0x7f","movzwq");break;case 4:RUN(".byte 0x66,0x6a,0x80","movzwq");break;case 5:RUN(".byte 0x66,0x6a,0x81","movzwq");break;case 6:RUN(".byte 0x66,0x6a,0xfe","movzwq");break;default:RUN(".byte 0x66,0x6a,0xff","movzwq");}
 }else if(bits==32){immediate=(uint32_t[]){0,1,16,0x7fffffff,0x80000000,0x80000001,0xfffffffe,0xffffffff}[i];
  switch(i){case 0:RUN(".byte 0x68;.long 0","movq");break;case 1:RUN(".byte 0x68;.long 1","movq");break;case 2:RUN(".byte 0x68;.long 16","movq");break;case 3:RUN(".byte 0x68;.long 0x7fffffff","movq");break;case 4:RUN(".byte 0x68;.long 0x80000000","movq");break;case 5:RUN(".byte 0x68;.long 0x80000001","movq");break;case 6:RUN(".byte 0x68;.long 0xfffffffe","movq");break;default:RUN(".byte 0x68;.long 0xffffffff","movq");}
 }else{immediate=(uint32_t[]){0,1,16,0x7fff,0x8000,0x8001,0xfffe,0xffff}[i];
  switch(i){case 0:RUN(".byte 0x66,0x68;.short 0","movzwq");break;case 1:RUN(".byte 0x66,0x68;.short 1","movzwq");break;case 2:RUN(".byte 0x66,0x68;.short 16","movzwq");break;case 3:RUN(".byte 0x66,0x68;.short 0x7fff","movzwq");break;case 4:RUN(".byte 0x66,0x68;.short 0x8000","movzwq");break;case 5:RUN(".byte 0x66,0x68;.short 0x8001","movzwq");break;case 6:RUN(".byte 0x66,0x68;.short 0xfffe","movzwq");break;default:RUN(".byte 0x66,0x68;.short 0xffff","movzwq");}
 }
 printf("%s{\"width\":%u,\"immediateBits\":%u,\"immediate\":%u,\"flags\":%" PRIu64 ",\"afterFlags\":%" PRIu64 ",\"stackDelta\":%" PRId64 ",\"value\":\"%016" PRIx64 "\"}",cases++?",":"",width,bits,immediate,flags,after,(int64_t)delta,value);
}printf("],\"caseCount\":%u}\n",cases);return 0;}

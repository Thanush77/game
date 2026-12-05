// Independent Intel memory BTS/BTR/BTC imm8 results; no game inputs.
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Native Intel reference required
#endif
#define OP(prefix,n) __asm__ volatile(prefix " $" #n ",%1;setc %0":"=q"(carry),"+m"(value)::"cc")
#define CASE(prefix,n) case n: OP(prefix,n);break
#define RUN(prefix) switch(immediate){CASE(prefix,0);CASE(prefix,1);CASE(prefix,2);CASE(prefix,15);CASE(prefix,16);CASE(prefix,31);CASE(prefix,32);CASE(prefix,63);CASE(prefix,127);CASE(prefix,255);}
int main(void){puts("{\"architecture\":\"x86_64\",\"reference\":\"native BTS BTR BTC memory imm8\",\"cases\":[");unsigned index=0;
 for(unsigned op=0;op<3;op++)for(unsigned width=16;width<=64;width*=2)for(unsigned i=0;i<80;i++){
  unsigned immediate=(unsigned[]){0,1,2,15,16,31,32,63,127,255}[i%10];
  uint64_t value=UINT64_C(0x98adfeb189d74a31)*(i+1),before=value;unsigned char carry=0;
  if(op==0){if(width==16){RUN("btsw");}else if(width==32){RUN("btsl");}else{RUN("btsq");}}
  else if(op==1){if(width==16){RUN("btrw");}else if(width==32){RUN("btrl");}else{RUN("btrq");}}
  else{if(width==16){RUN("btcw");}else if(width==32){RUN("btcl");}else{RUN("btcq");}}
  printf("%s{\"operation\":\"%s\",\"width\":%u,\"immediate\":%u,\"value\":\"%016" PRIx64 "\",\"after\":\"%016" PRIx64 "\",\"carry\":%u}",index++?",\n":"",(const char*[]){"bts","btr","btc"}[op],width,immediate,before,value,carry);
 }
 puts("],\"caseCount\":720}");return 0;
}

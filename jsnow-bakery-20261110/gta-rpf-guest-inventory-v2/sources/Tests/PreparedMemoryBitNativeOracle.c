// Intel hardware oracle: immediate memory BT, including ignored high bits.
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifndef __x86_64__
#error This reference requires Intel hardware
#endif
#define OP(prefix,n) __asm__ volatile("pushfq;popq %0;" prefix " $" #n ",%2;pushfq;popq %1" \
    : "=&r"(before_flags),"=&r"(after_flags) : "m"(value) : "cc","memory")
#define CASE(prefix,n) case n: OP(prefix,n);break
#define RUN(prefix) switch(immediate){CASE(prefix,0);CASE(prefix,1);CASE(prefix,2);CASE(prefix,15);CASE(prefix,16);CASE(prefix,31);CASE(prefix,32);CASE(prefix,63);CASE(prefix,127);CASE(prefix,255);}
int main(void) {
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native BT memory imm8\",\"cases\":[");
    unsigned index=0;
    for(unsigned width=16;width<=64;width*=2)for(unsigned i=0;i<80;i++) {
        unsigned immediate=(unsigned[]){0,1,2,15,16,31,32,63,127,255}[i%10];
        uint64_t value=UINT64_C(0x98adfeb189d74a31)*(i+1),before=value,before_flags,after_flags;
        if(width==16){RUN("btw");}else if(width==32){RUN("btl");}else {RUN("btq");}
        printf("%s{\"width\":%u,\"immediate\":%u,\"value\":\"%016" PRIx64
            "\",\"after\":\"%016" PRIx64 "\",\"carry\":%u,\"zeroBefore\":%u,\"zeroAfter\":%u}",
            index++?",\n":"",width,immediate,before,value,(unsigned)(after_flags&1),
            (unsigned)((before_flags>>6)&1),(unsigned)((after_flags>>6)&1));
    }
    puts("],\"caseCount\":240}");return 0;
}

// Independent native Intel LEA address/operand widths, flags and aliasing.
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Native Intel reference required
#endif
#define RUN(code) __asm__ volatile("movq %[base],%%rcx;movq %[index],%%rdx;" \
    "movq %%rcx,%%r8;movq %%rdx,%%r9;movq %[initial],%%rax;" \
    "pushq %[flags];popfq;" code "1:pushfq;popq %%r11;movq %%r11,%[after];leaq 1b(%%rip),%%r11;movq %%r11,%[next]" \
    :"=a"(result),[after]"=m"(after),[next]"=m"(next) \
    :[base]"m"(base),[index]"m"(index),[initial]"m"(initial),[flags]"m"(flags) \
    :"rcx","rdx","r8","r9","r11","cc","memory")
int main(void){uint64_t seed=0x9e3779b97f4a7c15ULL;unsigned count=0;
    const char *bytes[]={"678d0411","67488d0411","66678d0411","678d4481f9","67488d848134120080",
        "674b8d448803","678d0425ffffffff","678d0580ffffff","668d0411","488d0411"};
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native LEA address and operand widths\",\"cases\":[");
    for(unsigned form=0;form<10;form++)for(unsigned i=0;i<64;i++){
        seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;
        uint64_t base=i<8?(uint64_t[]){0,1,0xffffffff,0x80000000,0x7fffffff,UINT64_MAX,0xabc00000ffffffffULL,0xdef0123400000001ULL}[i]:seed;
        seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;
        uint64_t index=i<8?(uint64_t[]){0,UINT64_MAX,1,0x80000000,1,1,0xfffffffe,0xffffffffffffffffULL}[i]:seed;
        uint64_t initial=seed^0xfedcba9876543210ULL,flags=0x202|(i*37&0x8d5),result,after,next;
        switch(form){
            case 0:RUN(".byte 0x67,0x8d,0x04,0x11;");break;
            case 1:RUN(".byte 0x67,0x48,0x8d,0x04,0x11;");break;
            case 2:RUN(".byte 0x66,0x67,0x8d,0x04,0x11;");break;
            case 3:RUN(".byte 0x67,0x8d,0x44,0x81,0xf9;");break;
            case 4:RUN(".byte 0x67,0x48,0x8d,0x84,0x81,0x34,0x12,0x00,0x80;");break;
            case 5:RUN(".byte 0x67,0x4b,0x8d,0x44,0x88,0x03;");break;
            case 6:RUN(".byte 0x67,0x8d,0x04,0x25,0xff,0xff,0xff,0xff;");break;
            case 7:RUN(".byte 0x67,0x8d,0x05,0x80,0xff,0xff,0xff;");break;
            case 8:RUN(".byte 0x66,0x8d,0x04,0x11;");break;
            default:RUN(".byte 0x48,0x8d,0x04,0x11;");break;
        }
        printf("%s{\"bytes\":\"%s\",\"base\":\"%016" PRIx64 "\",\"index\":\"%016" PRIx64 "\",\"initial\":\"%016" PRIx64 "\",\"result\":\"%016" PRIx64 "\",\"flags\":%" PRIu64 ",\"afterFlags\":%" PRIu64 ",\"nativeNextIP\":\"%016" PRIx64 "\",\"relative\":%s}",
            count++?",\n":"",bytes[form],base,index,initial,result,flags,after,next,form==7?"true":"false");
    }puts("],\"caseCount\":640}");return 0;}

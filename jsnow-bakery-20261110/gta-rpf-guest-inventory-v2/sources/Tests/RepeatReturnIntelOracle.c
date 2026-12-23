#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
__asm__(".text\n.globl _jn_plain_return\n_jn_plain_return:\n.byte 0xc3\n.globl _jn_repeat_return\n_jn_repeat_return:\n.byte 0xf3,0xc3\n");
extern void jn_plain_return(void),jn_repeat_return(void);
typedef struct {uint64_t before_flags,after_flags,before_rsp,after_rsp,r10,r11;uint8_t xmm[16];} Sample;
static void sample(void(*target)(void),uint64_t seed,const uint8_t vector[16],Sample*out){
    __asm__ volatile("movq %%rcx,%%r10\naddq %%rcx,%%r10\nmovabsq $0x1122334455667788,%%r11\nmovdqu (%%rsi),%%xmm0\nmovq %%rsp,16(%%rdi)\npushfq\npopq 0(%%rdi)\ncallq *%%rax\npushfq\npopq 8(%%rdi)\nmovq %%rsp,24(%%rdi)\nmovq %%r10,32(%%rdi)\nmovq %%r11,40(%%rdi)\nmovdqu %%xmm0,48(%%rdi)"
        : "+a"(target):"c"(seed),"S"(vector),"D"(out):"r10","r11","xmm0","memory","cc");
}
int main(void){unsigned cases=0;uint8_t vector[16];
    for(unsigned i=0;i<64;i++)for(unsigned mode=0;mode<2;mode++){
        uint64_t seed=(UINT64_C(0x9e3779b97f4a7c15)*(i+1))^(UINT64_C(1)<<(i&63));for(unsigned j=0;j<16;j++)vector[j]=(uint8_t)(i*13+j);
        Sample s;memset(&s,0,sizeof(s));sample(mode?jn_repeat_return:jn_plain_return,seed,vector,&s);
        assert(s.before_flags==s.after_flags&&s.before_rsp==s.after_rsp&&s.r10==seed+seed&&s.r11==UINT64_C(0x1122334455667788)&&!memcmp(s.xmm,vector,16));cases++;
    }
    printf("{\"intelCases\":%u,\"plainAndRepeatReturnPreserveFlagsStackAndSampledState\":true,\"gameExecuted\":false}\n",cases);
}

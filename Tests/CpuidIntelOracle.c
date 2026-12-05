#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct {
    uint64_t words[4],before_flags,after_flags,r10,r11;
    uint8_t xmm[16];
    uint64_t saved_flags,before_rsp,after_rsp;
} Sample;
static void sample(uint64_t leaf,uint64_t subleaf,uint64_t flags,const uint8_t vector[16],Sample *out) {
    uint64_t a=leaf,b=UINT64_MAX,c=subleaf,d=UINT64_MAX;
    __asm__ volatile(
        "pushfq\npopq 80(%%rdi)\n"
        "pushq %[flags]\npopfq\n"
        "movabsq $0x1122334455667788,%%r10\nmovabsq $0x8877665544332211,%%r11\n"
        "movdqu (%%rsi),%%xmm0\nmovq %%rsp,88(%%rdi)\n"
        "pushfq\npopq 32(%%rdi)\ncpuid\npushfq\npopq 40(%%rdi)\n"
        "movq %%rax,0(%%rdi)\nmovq %%rbx,8(%%rdi)\nmovq %%rcx,16(%%rdi)\nmovq %%rdx,24(%%rdi)\n"
        "movq %%r10,48(%%rdi)\nmovq %%r11,56(%%rdi)\nmovdqu %%xmm0,64(%%rdi)\n"
        "movq %%rsp,96(%%rdi)\npushq 80(%%rdi)\npopfq"
        : "+a"(a),"+b"(b),"+c"(c),"+d"(d)
        : [flags]"r"(flags),"D"(out),"S"(vector)
        : "r10","r11","xmm0","memory","cc");
}
int main(void) {
    Sample reference[3];uint8_t vector[16];memset(vector,0x5a,sizeof(vector));
    const uint32_t leafs[3]={0,1,7};unsigned cases=0;
    for(unsigned i=0;i<3;i++)sample(leafs[i],0,0x202,vector,reference+i);
    assert(reference[0].words[0]>=7 && reference[2].words[0]<=UINT32_MAX);
    for(unsigned i=0;i<64;i++)for(unsigned query=0;query<5;query++) {
        unsigned index=query<3 ? query:query-3;
        uint64_t flags=0x202;const uint32_t bits[6]={1,4,16,64,128,2048};
        for(unsigned j=0;j<6;j++)if(i&(1U<<j))flags|=bits[j];
        uint64_t subleaf=query>=3 ? UINT64_C(0xfedcba9876543210):0;
        for(unsigned j=0;j<16;j++)vector[j]=(uint8_t)(i+j*7);
        Sample s={0};sample(UINT64_C(0xabcdef0000000000)|leafs[index],subleaf,flags,vector,&s);
        assert(s.before_flags==s.after_flags && s.before_rsp==s.after_rsp);
        assert(s.r10==UINT64_C(0x1122334455667788) && s.r11==UINT64_C(0x8877665544332211));
        assert(!memcmp(s.xmm,vector,16));
        for(unsigned j=0;j<4;j++) {
            assert(s.words[j]<=UINT32_MAX);
            /* APIC ID can change when the Mac schedules us on another CPU. */
            uint32_t mask=index==1 && j==1 ? 0xffffff:UINT32_MAX;
            assert((s.words[j]&mask)==(reference[index].words[j]&mask));
        }
        cases++;
    }
    printf("{\"intelCases\":%u,\"flagsAndSampledStatePreserved\":true,\"lowDwordInputsAndZeroExtendedOutputs\":true,\"captured\":[",cases);
    for(unsigned i=0;i<3;i++) {
        if(i)printf(",");printf("[");
        for(unsigned j=0;j<4;j++){if(j)printf(",");printf("%llu",(unsigned long long)reference[i].words[j]);}
        printf("]");
    }
    printf("],\"fullInstructionFamilyCoverageQualified\":false,\"phoneProfileQualified\":false,\"gameExecuted\":false}\n");
}

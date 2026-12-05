#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Real Intel x64 reference required
#endif
int main(void){const unsigned counts[]={0,1,2,7,31};unsigned cases=0;puts("{\"architecture\":\"x86_64\",\"cases\":[");
for(unsigned width=8;width<=64;width*=2)for(unsigned repeat=0;repeat<2;repeat++)for(unsigned dir=0;dir<2;dir++)for(unsigned i=0;i<5;i++){
    uint8_t data[512];memset(data,0x55,sizeof(data));uint8_t *p=data+256;uint64_t count=counts[i],value=UINT64_C(0x12345678a1b2c3d4),flags=0xad7|(dir?0x400:0),ff;
#define RUN(op) __asm__ volatile("pushq %[fl];popfq;" op ";pushfq;popq %[ff];cld" \
    :"+D"(p),"+c"(count),[ff]"=&r"(ff):"a"(value),[fl]"r"(flags):"cc","memory")
    if(repeat){if(width==8){RUN("rep stosb");}else if(width==16){RUN("rep stosw");}else if(width==32){RUN("rep stosl");}else {RUN("rep stosq");}}
    else {if(width==8){RUN("stosb");}else if(width==16){RUN("stosw");}else if(width==32){RUN("stosl");}else {RUN("stosq");}}
#undef RUN
    printf("%s{\"width\":%u,\"repeat\":%u,\"direction\":%u,\"count\":%u,\"remaining\":%" PRIu64 ",\"offset\":%ld,\"initialFlags\":%u,\"flags\":%u,\"value\":\"%016" PRIx64 "\",\"bytes\":\"",cases?",":"",width,repeat,dir,counts[i],count,(long)(p-data),(unsigned)flags,(unsigned)ff,value);
    for(unsigned j=0;j<512;j++)printf("%02x",data[j]);puts("\"}");cases++;
}printf("],\"caseCount\":%u}\n",cases);return 0;}

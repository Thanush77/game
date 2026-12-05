#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Real Intel x64 reference required
#endif
int main(void) {
    const unsigned counts[]={0,1,2,7,30};const int overlaps[]={-16,-8,0,8,16,256};unsigned cases=0;
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native MOVS REP MOVS\",\"cases\":[");
    for(unsigned width=8;width<=64;width*=2)for(unsigned repeat=0;repeat<2;repeat++)for(unsigned dir=0;dir<2;dir++)for(unsigned i=0;i<5;i++)for(unsigned overlap=0;overlap<6;overlap++) {
        uint8_t data[1024];for(unsigned j=0;j<1024;j++)data[j]=(j*13+17)&255;
        uint8_t *src=data+384,*dst=src+overlaps[overlap];uint64_t count=counts[i],flags=0xad7|(dir?0x400:0),ff;
#define RUN(op) __asm__ volatile("pushq %[fl];popfq;" op ";pushfq;popq %[ff];cld" :"+S"(src),"+D"(dst),"+c"(count),[ff]"=&r"(ff):[fl]"r"(flags):"cc","memory")
        if(repeat){if(width==8){RUN("rep movsb");}else if(width==16){RUN("rep movsw");}else if(width==32){RUN("rep movsl");}else{RUN("rep movsq");}}
        else{if(width==8){RUN("movsb");}else if(width==16){RUN("movsw");}else if(width==32){RUN("movsl");}else{RUN("movsq");}}
#undef RUN
        printf("%s{\"width\":%u,\"repeat\":%u,\"direction\":%u,\"count\":%u,\"overlap\":%d,\"remaining\":%" PRIu64 ",\"sourceOffset\":%ld,\"destinationOffset\":%ld,\"initialFlags\":%u,\"flags\":%u,\"bytes\":\"",cases++?",\n":"",width,repeat,dir,counts[i],overlaps[overlap],count,(long)(src-data),(long)(dst-data),(unsigned)flags,(unsigned)ff);
        for(unsigned j=0;j<1024;j++)printf("%02x",data[j]);printf("\"}");
    }
    printf("],\"caseCount\":%u}\n",cases);return 0;
}

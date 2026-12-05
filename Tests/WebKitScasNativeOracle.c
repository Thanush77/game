#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Native Intel SCAS reference required
#endif
int main(void){const unsigned counts[]={0,1,2,7,31};unsigned cases=0;puts("{\"architecture\":\"x86_64\",\"reference\":\"native SCAS/REPE/REPNE\",\"cases\":[");
for(unsigned width=8;width<=64;width*=2)for(unsigned repeat=0;repeat<3;repeat++)for(unsigned dir=0;dir<2;dir++)for(unsigned i=0;i<5;i++)for(unsigned pattern=0;pattern<3;pattern++){
 uint8_t data[512];memset(data,0x55,sizeof(data));uint8_t *p=data+256;uint64_t count=counts[i],value=pattern==1?UINT64_C(0x12345678a1b2c3d4):UINT64_C(0x5555555555555555),flags=0xad7|(dir?0x400:0),ff;
 if(pattern==2){uint64_t mismatch=UINT64_C(0x12345678a1b2c3d4);memcpy(p+(dir?-3:3)*(int)(width/8),&mismatch,width/8);}
#define RUN(op) __asm__ volatile("pushq %[fl];popfq;" op ";pushfq;popq %[ff];cld" :"+D"(p),"+c"(count),[ff]"=&r"(ff):"a"(value),[fl]"r"(flags):"cc","memory")
 if(repeat==2){if(width==8){RUN("repne scasb");}else if(width==16){RUN("repne scasw");}else if(width==32){RUN("repne scasl");}else{RUN("repne scasq");}}
 else if(repeat==1){if(width==8){RUN("repe scasb");}else if(width==16){RUN("repe scasw");}else if(width==32){RUN("repe scasl");}else{RUN("repe scasq");}}
 else{if(width==8){RUN("scasb");}else if(width==16){RUN("scasw");}else if(width==32){RUN("scasl");}else{RUN("scasq");}}
#undef RUN
 printf("%s{\"width\":%u,\"repeat\":%u,\"direction\":%u,\"count\":%u,\"remaining\":%" PRIu64 ",\"offset\":%ld,\"initialFlags\":%u,\"flags\":%u,\"value\":\"%016" PRIx64 "\",\"bytes\":\"",cases?",":"",width,repeat,dir,counts[i],count,(long)(p-data),(unsigned)flags,(unsigned)ff,value);
 for(unsigned j=0;j<512;j++)printf("%02x",data[j]);puts("\"}");cases++;
}printf("],\"caseCount\":%u}\n",cases);return 0;}

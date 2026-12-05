/* Actual generated captured copy cases, with an owned bounded-memory backend.
 * This isolates instruction/data behavior; it is not a GTA or real-core run.
 * Real runtime permission/stack guards are unchanged, separately qualified.
 */
#include "PreparedPE.h"
#include "CapturedCopyInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int prepared_group_118(JNPreparedCPU *);
static uint64_t source,destination;
static size_t read_limit,write_limit;
static unsigned reason,done,readable,writable,executable,budget_ok;
static uint64_t units;
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_instruction_guard(JNPreparedCPU *c,uint64_t at,unsigned n){(void)n;return jn_prepared_stop(c,JN_PREPARED_UNSUPPORTED,at);}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(at<CODE_ADDRESS||at-CODE_ADDRESS>sizeof(code_bytes)||n>sizeof(code_bytes)-(size_t)(at-CODE_ADDRESS)||memcmp(code_bytes+(size_t)(at-CODE_ADDRESS),expected,n))
        return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint64_t start=write?destination:source;size_t limit=write?write_limit:read_limit;
    if(!(write?writable:readable)||at<start||at-start>limit||n>limit-(size_t)(at-start)){
        (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
    }
    return (uint8_t *)(uintptr_t)at;
}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){(void)n;return budget_ok?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;units+=n;return 1;}
int jn_prepared_stack_return(JNPreparedCPU *c){c->reg[4]+=8;c->ip=UINT64_C(0x7ffd00000000);done=1;return 1;}

static JNPreparedCPU cpu_for(unsigned n,uint8_t *src,uint8_t *dst,uint64_t returned,uint32_t flags){
    JNPreparedCPU c;memset(&c,0,sizeof(c));
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0x1234500000000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j);}
    c.reg[1]=(uintptr_t)dst;c.reg[2]=(uintptr_t)src;c.reg[4]=UINT64_C(0x7000000080);
    c.reg[8]=n;c.reg[9]=UINT64_C(0x140000000);c.reg[10]=(uintptr_t)dst;c.reg[11]=returned;
    c.ip=targets[n];c.flags=flags;c.mxcsr=0x1f80;c.x87_control=0x37f;
    source=(uintptr_t)src;destination=(uintptr_t)dst;read_limit=write_limit=n;
    reason=done=0;readable=writable=executable=budget_ok=1;units=0;return c;
}
static void verify_return(const JNPreparedCPU *before,const JNPreparedCPU *after,unsigned n,const uint8_t *copied){
    static const unsigned preserved[]={3,5,6,7,12,13,14,15};
    assert(after->reg[0]==before->reg[11]&&after->reg[4]==before->reg[4]+8&&after->ip==UINT64_C(0x7ffd00000000));
    for(unsigned i=0;i<sizeof(preserved)/sizeof(preserved[0]);i++)assert(after->reg[preserved[i]]==before->reg[preserved[i]]);
    assert(after->flags==before->flags&&after->mxcsr==before->mxcsr&&after->x87_control==before->x87_control);
    uint8_t expected_xmm[16][16];memcpy(expected_xmm,before->xmm,sizeof(expected_xmm));
    if(n==16){memcpy(expected_xmm[0],copied,16);} /* Captured MOVDQU XMM0,[RDX]. */
    assert(!memcmp(expected_xmm,after->xmm,sizeof(expected_xmm))&&done&&!reason);
}
static void fill(uint8_t *p,size_t n,unsigned salt){for(size_t i=0;i<n;i++)p[i]=(uint8_t)(i*37+salt);}
int main(void){
    unsigned positives=0,overlaps=0,rejections=0;uint8_t src[128],dst[128],expected[128],saved[128],copy[16];
    const uint32_t seeds[]={0x202,0x247,0xa83};
    for(unsigned n=0;n<=16;n++)for(unsigned sa=0;sa<4;sa++)for(unsigned da=0;da<4;da++)for(unsigned f=0;f<3;f++){
        fill(src,sizeof(src),19);fill(dst,sizeof(dst),83);memcpy(saved,src,sizeof(src));memcpy(expected,dst,sizeof(dst));
        for(unsigned j=0;j<n;j++)copy[j]=src[32+sa+j];
        for(unsigned j=0;j<n;j++)expected[32+da+j]=copy[j];
        JNPreparedCPU c=cpu_for(n,src+32+sa,dst+32+da,(uintptr_t)(dst+9),seeds[f]),before=c;
        assert(prepared_group_118(&c)==1);verify_return(&before,&c,n,copy);
        assert(!memcmp(dst,expected,sizeof(dst))&&!memcmp(src,saved,sizeof(src)));positives++;
    }
    for(unsigned n=0;n<=16;n++)for(int delta=-16;delta<=16;delta++){
        fill(dst,sizeof(dst),7);memcpy(expected,dst,sizeof(dst));
        for(unsigned j=0;j<n;j++)copy[j]=dst[48+j];
        for(unsigned j=0;j<n;j++)expected[48+delta+(int)j]=copy[j];
        JNPreparedCPU c=cpu_for(n,dst+48,dst+48+delta,(uintptr_t)(dst+3),0x246),before=c;
        assert(prepared_group_118(&c)==1);verify_return(&before,&c,n,copy);assert(!memcmp(dst,expected,sizeof(dst)));overlaps++;
    }
    JNPreparedCPU zero=cpu_for(0,NULL,NULL,UINT64_C(0x1234),0x202),initial=zero;
    assert(prepared_group_118(&zero)==1);verify_return(&initial,&zero,0,NULL);positives++;
    for(unsigned n=0;n<=16;n++)for(unsigned failure=0;failure<8;failure++){
        if(!n&&failure<5)continue;
        fill(src,sizeof(src),19);fill(dst,sizeof(dst),83);memcpy(saved,dst,sizeof(dst));
        JNPreparedCPU c=cpu_for(n,src+32,dst+32,(uintptr_t)(dst+9),0x246);unsigned want=JN_PREPARED_ACCESS;
        if(failure==0)read_limit=n-1;
        if(failure==1)write_limit=n-1;
        if(failure==2)writable=0;
        if(failure==3)c.reg[2]=0;
        if(failure==4)c.reg[10]=c.reg[1]=0;
        if(failure==5)executable=0;
        size_t changed=(size_t)(targets[n]-CODE_ADDRESS);
        if(failure==6){code_bytes[changed]^=1;want=JN_PREPARED_CODE_CHANGED;}
        if(failure==7){budget_ok=0;want=JN_PREPARED_BUDGET;}
        assert(prepared_group_118(&c)==0&&reason==want&&!done);
        if(failure==6)code_bytes[changed]^=1;
        for(unsigned j=0;j<sizeof(dst);j++)if(j<32||j>=32+write_limit)assert(dst[j]==saved[j]);
        if(failure>=2){assert(!memcmp(dst,saved,sizeof(dst)));}
        rejections++;
    }
    printf("{\"positiveCases\":%u,\"overlapCases\":%u,\"rejectedCases\":%u,\"ownedMemoryAndReturnBackend\":true,\"generatedCapturedCasesExecuted\":true,\"gameplay\":false}\n",positives,overlaps,rejections);
    return 0;
}

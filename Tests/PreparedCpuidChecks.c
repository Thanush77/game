#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#include "reference-profile.h"
static uint8_t *ptr(JNPreparedSession *s,uint64_t a,size_t n,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,a,n,write);assert(p);return p;
}
static JNPreparedSession *make(JNPreparedWin32 **owner) {
    *owner=jn_prepared_win32_create();assert(*owner);
    JNPreparedBackend backend=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    assert(s && status==0);return s;
}
static void done(JNPreparedSession *s,JNPreparedWin32 *owner) {
    jn_prepared_session_destroy(s);jn_prepared_win32_destroy(owner);
}
static void setup(JNPreparedSession *s,unsigned i,uint64_t leaf,uint64_t subleaf) {
    for(unsigned j=0;j<16;j++)if(j!=4)s->cpu.reg[j]=UINT64_C(0xdeadbeef12340000)+i*31+j;
    s->cpu.ip=CPU_INSTRUCTION;s->cpu.reg[0]=leaf;s->cpu.reg[1]=subleaf;
    s->cpu.flags=0x202;const uint32_t bits[6]={1,4,16,64,128,2048};
    for(unsigned j=0;j<6;j++)if(i&(1U<<j))s->cpu.flags|=bits[j];
    memset(s->cpu.xmm,(int)(i+3),sizeof(s->cpu.xmm));
}
static void one(JNPreparedSession *s,const JNPreparedCPUProfile *profile,unsigned i,uint64_t leaf,uint64_t subleaf) {
    setup(s,i,leaf,subleaf);JNPreparedCPU expected=s->cpu;
    const uint32_t *words=(uint32_t)leaf==0 ? profile->leaf0:(uint32_t)leaf==1 ? profile->leaf1:profile->leaf7;
    expected.reg[0]=words[0];expected.reg[3]=words[1];expected.reg[1]=words[2];expected.reg[2]=words[3];expected.ip+=2;
    uint8_t stack[32];memcpy(stack,ptr(s,s->cpu.reg[4]-16,32,0),32);
    JNPreparedResult r;int status=jn_prepared_session_step(s,1,&r);
    assert(status==JN_PREPARED_BUDGET && r.native_instructions==1 && !r.api_calls && !r.interpreter_instructions);
    assert(!memcmp(&s->cpu,&expected,sizeof(expected)) && !memcmp(stack,ptr(s,s->cpu.reg[4]-16,32,0),32));
}
int main(void) {
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);JNPreparedResult result;int status;
    assert(jn_prepared_session_configure_cpu(s,&reference_profile)==0);
    do{status=jn_prepared_session_step(s,1000,&result);}while(status==JN_PREPARED_BUDGET);
    assert(!status && result.exited && !result.exit_code && !result.interpreter_instructions);
    uint32_t reached;memcpy(&reached,ptr(s,CPU_REACHED,4,0),4);assert(reached==2);
    uint16_t level,revision;assert(jn_prepared_cpu_version(&s->cpu,&level,&revision));
    assert(!memcmp(ptr(s,CPU_SYSTEM_INFO+44,2,0),&level,2));
    assert(!memcmp(ptr(s,CPU_SYSTEM_INFO+46,2,0),&revision,2));done(s,owner);
    unsigned accepted=0,rejected=0;
    for(unsigned i=0;i<64;i++)for(unsigned q=0;q<5;q++) {
        s=make(&owner);JNPreparedCPUProfile copy=reference_profile;
        assert(!jn_prepared_session_configure_cpu(s,&copy));memset(&copy,0,sizeof(copy));
        uint64_t leaf=q==2 ? 7:q==1||q==4 ? 1:0;
        uint64_t subleaf=q>=3 ? UINT64_C(0xfedcba9876543210):0;
        one(s,&reference_profile,i,UINT64_C(0xabcdef0000000000)|leaf,subleaf);accepted++;done(s,owner);
    }
    for(unsigned mode=0;mode<7;mode++) {
        s=make(&owner);if(mode)assert(!jn_prepared_session_configure_cpu(s,&reference_profile));
        setup(s,3,mode==1 ? 0x80000000:mode==2 ? 2:mode==3 ? 7:1,mode==3 ? 1:0);
        uint32_t previous;
        if(mode==4)assert(!jn_prepared_protect_memory(&s->cpu,CPU_INSTRUCTION,2,2,&previous));
        if(mode==5){assert(!jn_prepared_protect_memory(&s->cpu,CPU_INSTRUCTION,2,0x40,&previous));ptr(s,CPU_INSTRUCTION,1,1)[0]=0x90;}
        if(mode==6){assert(!jn_prepared_protect_memory(&s->cpu,CPU_INSTRUCTION,2,0x40,&previous));ptr(s,CPU_INSTRUCTION,1,1)[0]=0x0f;}
        JNPreparedCPU before=s->cpu;status=jn_prepared_session_step(s,1,&result);
        int expected=mode==4 ? JN_PREPARED_ACCESS:mode==5 ? JN_PREPARED_CODE_CHANGED:mode==6 ? JN_PREPARED_BUDGET:JN_PREPARED_UNSUPPORTED;
        assert(status==expected && !result.api_calls && !result.interpreter_instructions);
        if(mode!=6)assert(!result.native_instructions && !memcmp(&before,&s->cpu,sizeof(before)));
        else assert(result.native_instructions==1);
        rejected+=mode!=6;accepted+=mode==6;done(s,owner);
    }
    unsigned configuration=0;
    for(unsigned mode=0;mode<5;mode++) {
        s=make(&owner);JNPreparedCPUProfile wrong=reference_profile;
        if(mode==0)wrong.version=2;
        if(mode==1)wrong.leaf0[0]=1;
        if(mode==2)wrong.leaf7[0]=1;
        if(mode==3)wrong.leaf1[1]|=1U<<24;
        if(mode==4)wrong.leaf1[3]|=1U<<28;
        assert(jn_prepared_session_configure_cpu(s,&wrong)==JN_PREPARED_INPUT);
        assert(!jn_prepared_session_configure_cpu(s,&reference_profile));
        assert(jn_prepared_session_configure_cpu(s,&reference_profile)==JN_PREPARED_INPUT);configuration+=2;done(s,owner);
    }
    /* No host passthrough/default response; configuration cannot be added after
     * a failed step or worker creation. */
    s=make(&owner);setup(s,0,1,0);assert(jn_prepared_session_step(s,1,&result)==JN_PREPARED_UNSUPPORTED);
    assert(jn_prepared_session_configure_cpu(s,&reference_profile)==JN_PREPARED_INPUT);configuration++;done(s,owner);
    int create_status;JNPreparedSession *root=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&create_status);
    assert(root && !create_status);assert(!jn_prepared_session_configure_cpu(root,&reference_profile));
    JNPreparedCallback entry={CPU_INSTRUCTION,{0}};
    JNPreparedSession *worker=jn_prepared_worker_create(root,&entry,&create_status);assert(worker && !create_status);
    assert(jn_prepared_session_configure_cpu(worker,&reference_profile)==JN_PREPARED_INPUT);configuration++;
    one(worker,&reference_profile,7,1,0);accepted++;
    assert(jn_prepared_session_configure_cpu(root,&reference_profile)==JN_PREPARED_INPUT);configuration++;
    assert(!jn_prepared_session_step(worker,10,&result) && result.worker_returned);
    assert(!jn_prepared_session_release(worker));assert(!jn_prepared_session_release(root));
    root=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&create_status);assert(root && !create_status);
    worker=jn_prepared_worker_create(root,&entry,&create_status);assert(worker && !create_status);
    jn_prepared_session_cancel(worker);
    assert(!jn_prepared_session_release(worker));
    assert(jn_prepared_session_configure_cpu(root,&reference_profile)==JN_PREPARED_INPUT);configuration++;
    assert(!jn_prepared_session_release(root));
    s=make(&owner);uint16_t l=0xaaaa,r=0xbbbb;assert(!jn_prepared_cpu_version(&s->cpu,&l,&r) && l==0xaaaa && r==0xbbbb);
    const JNPreparedImport *system_info=NULL;
    for(size_t i=0;i<jn_prepared_import_count;i++)if(!strcmp(jn_prepared_imports[i].name,"GetSystemInfo"))system_info=jn_prepared_imports+i;
    assert(system_info);JNPreparedBackend service=jn_prepared_win32_backend(owner);
    s->cpu.reg[1]=CPU_SYSTEM_INFO;assert(service.invoke(service.context,&s->cpu,IMPORT_BASE+system_info->function));
    uint16_t default_level=6,default_revision=0;
    assert(!memcmp(ptr(s,CPU_SYSTEM_INFO+44,2,0),&default_level,2));
    assert(!memcmp(ptr(s,CPU_SYSTEM_INFO+46,2,0),&default_revision,2));
    setup(s,0,1,0);assert(jn_prepared_session_step(s,1,&result)==JN_PREPARED_UNSUPPORTED);done(s,owner);rejected++;
    JNPreparedWin32 *other_owner;JNPreparedSession *other=make(&other_owner);s=make(&owner);
    JNPreparedCPUProfile independent=reference_profile;independent.leaf1[0]=0x00660f21;
    assert(!jn_prepared_session_configure_cpu(s,&reference_profile));
    assert(!jn_prepared_session_configure_cpu(other,&independent));
    assert(jn_prepared_cpu_version(&other->cpu,&l,&r) && l==21 && r==0x6201);
    one(s,&reference_profile,2,1,0);one(other,&independent,2,1,0);accepted+=2;
    done(s,owner);done(other,other_owner);
    printf("{\"sdkCases\":1,\"acceptedStateCases\":%u,\"rejectedStateCases\":%u,\"configurationCases\":%u,\"gameExecuted\":false}\n",accepted,rejected,configuration);
}

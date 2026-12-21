#include "../jsnow/Windows/PreparedPE.c"
#include <assert.h>
#include <stdio.h>

/* An explicit virtual CPU/OS model, not inherited host state. */
static const JNPreparedCPUProfile profile={1,{7,0,0,0},
    {0x606a7,0x10000,0x0c000000,0x07000001},{0,0,0,0}};
static JNPreparedSession *make(unsigned configure) {
    int status;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(s && !status);if(configure)assert(!jn_prepared_session_configure_cpu(s,&profile));return s;
}
static void setup(JNPreparedSession *s,unsigned flags,uint64_t index) {
    for(unsigned n=0;n<16;n++)if(n!=4)s->cpu.reg[n]=UINT64_C(0xdeadbeef12340000)+n;
    s->cpu.reg[1]=index;s->cpu.ip=jn_prepared_entry;s->cpu.flags=0x202;
    const uint32_t bits[]={1,4,16,64,128,2048};
    for(unsigned n=0;n<6;n++)if(flags&(1U<<n))s->cpu.flags|=bits[n];
    memset(s->cpu.xmm,0xa5,sizeof(s->cpu.xmm));s->cpu.mxcsr=0x1f80;s->cpu.x87_control=0x37f;
}
static void check_one(JNPreparedSession *s,unsigned flags,uint64_t index,int accepted) {
    setup(s,flags,index);JNPreparedCPU before=s->cpu,expected=before;
    uint8_t stack[64];uint8_t *p=jn_prepared_memory(&s->cpu,s->cpu.reg[4]-32,sizeof(stack),0);assert(p);memcpy(stack,p,sizeof(stack));
    if(accepted){expected.reg[0]=3;expected.reg[2]=0;expected.ip+=3;}
    JNPreparedResult result;int status=jn_prepared_session_step(s,1,&result);
    assert(status==(accepted ? JN_PREPARED_BUDGET:JN_PREPARED_UNSUPPORTED));
    assert(result.native_instructions==(unsigned)accepted && !result.api_calls && !result.interpreter_instructions);
    assert(!memcmp(&s->cpu,&expected,sizeof(expected)) && !memcmp(stack,p,sizeof(stack)));
}
int main(void) {
    unsigned accepted=0,rejected=0,configuration=0;
    for(unsigned f=0;f<64;f++)for(unsigned high=0;high<2;high++) {
        JNPreparedSession *s=make(1);assert(!jn_prepared_session_configure_xcr0(s,3));
        check_one(s,f,high ? UINT64_C(0xabcdef0000000000):0,1);accepted++;
        assert(jn_prepared_session_configure_xcr0(s,3)==JN_PREPARED_INPUT);configuration++;
        assert(!jn_prepared_session_release(s));
    }
    for(unsigned mode=0;mode<6;mode++) {
        JNPreparedSession *s=make(mode!=0);
        if(mode>=2)assert(!jn_prepared_session_configure_xcr0(s,3));
        check_one(s,63,mode>=2 ? mode==2 ? 1:mode==3 ? 2:mode==4 ? UINT32_MAX:UINT64_C(0xabcdef0000000001):0,0);
        assert(jn_prepared_session_configure_xcr0(s,3)==JN_PREPARED_INPUT);configuration++;rejected++;
        assert(!jn_prepared_session_release(s));
    }
    const uint64_t masks[]={0,1,2,7,UINT64_MAX};
    for(unsigned n=0;n<sizeof(masks)/sizeof(*masks);n++) {
        JNPreparedSession *s=make(1);assert(jn_prepared_session_configure_xcr0(s,masks[n])==JN_PREPARED_INPUT);
        assert(!jn_prepared_session_configure_xcr0(s,3));check_one(s,17,0,1);accepted++;configuration++;
        assert(!jn_prepared_session_release(s));
    }
    for(unsigned bit=26;bit<=27;bit++) {
        JNPreparedSession *s=make(0);JNPreparedCPUProfile disabled=profile;disabled.leaf1[2]&=~(1U<<bit);
        assert(!jn_prepared_session_configure_cpu(s,&disabled));assert(jn_prepared_session_configure_xcr0(s,3)==JN_PREPARED_INPUT);
        check_one(s,5,0,0);rejected++;configuration++;assert(!jn_prepared_session_release(s));
    }
    JNPreparedSession *s=make(0);assert(jn_prepared_session_configure_xcr0(s,3)==JN_PREPARED_INPUT);configuration++;
    assert(!jn_prepared_session_configure_cpu(s,&profile));
    atomic_store(&s->context.process->executing,true);
    assert(jn_prepared_session_configure_xcr0(s,3)==JN_PREPARED_BUSY);
    atomic_store(&s->context.process->executing,false);configuration++;
    assert(!jn_prepared_session_configure_xcr0(s,3));
    JNPreparedCallback entry={jn_prepared_entry,{0}};int error;
    JNPreparedSession *worker=jn_prepared_worker_create(s,&entry,&error);assert(worker && !error);
    assert(jn_prepared_session_configure_xcr0(worker,3)==JN_PREPARED_INPUT);
    assert(jn_prepared_session_configure_xcr0(s,3)==JN_PREPARED_INPUT);configuration+=2;
    check_one(worker,37,0,1);accepted++;
    JNPreparedResult result;assert(!jn_prepared_session_step(worker,10,&result) && result.worker_returned);
    assert(!jn_prepared_session_release(worker));assert(!jn_prepared_session_release(s));
    s=make(1);worker=jn_prepared_worker_create(s,&entry,&error);assert(worker && !error);
    assert(jn_prepared_session_configure_xcr0(s,3)==JN_PREPARED_INPUT);configuration++;
    jn_prepared_session_cancel(worker);assert(!jn_prepared_session_release(worker));assert(!jn_prepared_session_release(s));
    s=make(1);assert(!jn_prepared_session_configure_xcr0(s,3));
    JNPreparedSession *other=make(1);check_one(other,11,0,0);check_one(s,11,0,1);accepted++;rejected++;
    assert(!jn_prepared_session_release(other));assert(!jn_prepared_session_release(s));
    assert(jn_prepared_session_configure_xcr0(NULL,3)==JN_PREPARED_INPUT);configuration++;
    printf("{\"acceptedStates\":%u,\"rejectedStates\":%u,\"configurationChecks\":%u,\"xcr0\":3,\"hostXcr0Used\":false,\"gameExecuted\":false}\n",accepted,rejected,configuration);
}

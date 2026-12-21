/* Actual generated F2 JNE rel8, with explicit inactive MPX OS state. */
#include "../jsnow/Windows/PreparedPE.c"
#include <assert.h>
#include <stdio.h>
static const JNPreparedCPUProfile profile={1,{7,0,0,0},
    {0x606a7,0x10000,0x0c000000,0x07000001},{0,0,0,0}};
static JNPreparedSession *make(unsigned mode) {
    int error;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&error);
    assert(s && !error);
    if(mode) {
        JNPreparedCPUProfile p=profile;if(mode==3)p.leaf7[1]|=1U<<14;
        assert(!jn_prepared_session_configure_cpu(s,&p));
        if(mode>=2)assert(!jn_prepared_session_configure_xcr0(s,3));
    }
    return s;
}
static void setup(JNPreparedSession *s,unsigned f) {
    const uint32_t bits[]={1,4,16,64,128,2048};s->cpu.flags=0x202;
    for(unsigned n=0;n<6;n++)if(f&(1U<<n))s->cpu.flags|=bits[n];
    for(unsigned n=0;n<16;n++)if(n!=4)s->cpu.reg[n]=UINT64_C(0xdeadbeef12340000)+n;
    s->cpu.ip=jn_prepared_entry;memset(s->cpu.xmm,0xa5,sizeof(s->cpu.xmm));
}
static void check(JNPreparedSession *s,unsigned flags,int accepted) {
    setup(s,flags);JNPreparedCPU before=s->cpu,expected=before;
    uint8_t stack[64];const uint8_t *p=jn_prepared_memory(&s->cpu,s->cpu.reg[4]-32,sizeof(stack),0);assert(p);memcpy(stack,p,sizeof(stack));
    if(accepted) { expected.ip+=flags&8 ? 3:21;expected.completed=1; }
    JNPreparedResult result;int status=jn_prepared_session_step(s,1,&result);
    assert(status==(accepted ? JN_PREPARED_BUDGET:JN_PREPARED_UNSUPPORTED));
    assert(result.native_instructions==(unsigned)accepted && !result.api_calls && !result.interpreter_instructions);
    assert(!memcmp(&s->cpu,&expected,sizeof(expected)) && !memcmp(stack,p,sizeof(stack)));
}
int main(void) {
    unsigned accepted=0,rejected=0;
    for(unsigned f=0;f<64;f++)for(unsigned mode=2;mode<=3;mode++) {
        JNPreparedSession *s=make(mode);check(s,f,1);accepted++;assert(!jn_prepared_session_release(s));
    }
    for(unsigned mode=0;mode<2;mode++) {
        JNPreparedSession *s=make(mode);check(s,63,0);rejected++;assert(!jn_prepared_session_release(s));
    }
    JNPreparedSession *unsupported=make(3);
    /* Private fault injection: reject any future/invalid enabled bounds state. */
    unsupported->context.process->xcr0=0x1b;check(unsupported,0,0);rejected++;
    assert(!jn_prepared_session_release(unsupported));
    JNPreparedSession *s=make(2),*other=make(1);check(other,0,0);rejected++;check(s,0,1);accepted++;
    assert(!jn_prepared_session_release(other));assert(!jn_prepared_session_release(s));
    for(unsigned mode=0;mode<2;mode++) {
        s=make(2);setup(s,0);uint32_t old;
        assert(!jn_prepared_protect_memory(&s->cpu,jn_prepared_entry,3,mode ? 2:0x40,&old));
        if(!mode) { uint8_t *p=jn_prepared_memory(&s->cpu,jn_prepared_entry,3,1);assert(p);p[2]^=1; }
        JNPreparedCPU before=s->cpu;JNPreparedResult result;
        assert(jn_prepared_session_step(s,1,&result)==(mode ? JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED));
        assert(!result.native_instructions && !memcmp(&before,&s->cpu,sizeof(before)));rejected++;
        assert(!jn_prepared_session_release(s));
    }
    s=make(3);JNPreparedCallback entry={jn_prepared_entry,{0}};int error;
    JNPreparedSession *worker=jn_prepared_worker_create(s,&entry,&error);assert(worker && !error);
    check(worker,63,1);accepted++;jn_prepared_session_cancel(worker);
    assert(!jn_prepared_session_release(worker));assert(!jn_prepared_session_release(s));
    assert(!jn_prepared_inactive_mpx_branch(NULL));
    printf("{\"acceptedStates\":%u,\"rejectedStates\":%u,\"exactEncoding\":\"f27512\",\"explicitXcr0\":3,\"gameplayQualified\":false}\n",accepted,rejected);
}

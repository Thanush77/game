#include "../jsnow/Windows/PreparedPE.c"
#include <assert.h>
#include <stdio.h>
static const JNPreparedCPUProfile profile={1,{7,0,0,0},
    {0x606a7,0x10000,0x0c000000,0x07000001},{0,0,0,0}};
static JNPreparedSession *make(unsigned mode) {
    int error;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&error);assert(s && !error);
    if(mode)assert(!jn_prepared_session_configure_cpu(s,&profile));
    if(mode>=2)assert(!jn_prepared_session_configure_xcr0(s,3));return s;
}
static void check(JNPreparedSession *s,unsigned f,unsigned mode) {
    const uint32_t bits[]={1,4,16,64,128,2048};s->cpu.flags=0x202;
    for(unsigned n=0;n<6;n++)if(f&(1U<<n))s->cpu.flags|=bits[n];
    for(unsigned n=0;n<16;n++)if(n!=4)s->cpu.reg[n]=UINT64_C(0xdeadbeef12340000)+n;
    s->cpu.ip=jn_prepared_entry;memset(s->cpu.xmm,0xa5,sizeof(s->cpu.xmm));uint32_t old;
    if(mode==2) {uint8_t *p=jn_prepared_memory(&s->cpu,s->cpu.reg[4],8,1);assert(p);uint64_t invalid=0x12345678;memcpy(p,&invalid,8);}
    if(mode==3)s->cpu.reg[4]=JN_PREPARED_STACK_BASE-8;
    if(mode==4 || mode==5) {
        assert(!jn_prepared_protect_memory(&s->cpu,jn_prepared_entry,2,mode==4 ? 0x40:2,&old));
        if(mode==4) {uint8_t *p=jn_prepared_memory(&s->cpu,jn_prepared_entry,2,1);assert(p);p[0]=0xf3;}
    }
    JNPreparedCPU before=s->cpu,expected=before;
    if(!mode) {const uint8_t *p=jn_prepared_memory(&s->cpu,s->cpu.reg[4],8,0);assert(p);memcpy(&expected.ip,p,8);expected.reg[4]+=8;}
    const int statuses[]={JN_PREPARED_OK,JN_PREPARED_UNSUPPORTED,JN_PREPARED_ABI,JN_PREPARED_ACCESS,JN_PREPARED_CODE_CHANGED,JN_PREPARED_ACCESS};
    JNPreparedResult result;assert(jn_prepared_session_step(s,1,&result)==statuses[mode]);
    assert(result.native_instructions==(unsigned)!mode && !result.api_calls && !result.interpreter_instructions);
    if(!mode)assert(s->context.worker ? result.worker_returned:result.exited);
    assert(!memcmp(&s->cpu,&expected,sizeof(expected)));
}
int main(void) {
    unsigned accepted=0,rejected=0;
    for(unsigned f=0;f<64;f++) {JNPreparedSession *s=make(2);check(s,f,0);accepted++;assert(!jn_prepared_session_release(s));}
    for(unsigned mode=0;mode<2;mode++) {JNPreparedSession *s=make(mode);check(s,63,1);rejected++;assert(!jn_prepared_session_release(s));}
    for(unsigned mode=2;mode<=5;mode++) {JNPreparedSession *s=make(2);check(s,63,mode);rejected++;assert(!jn_prepared_session_release(s));}
    JNPreparedSession *s=make(2);JNPreparedCallback entry={jn_prepared_entry,{0}};int error;
    JNPreparedSession *worker=jn_prepared_worker_create(s,&entry,&error);assert(worker && !error);check(worker,63,0);accepted++;
    JNPreparedResult r;assert(!jn_prepared_session_step(worker,10,&r) && r.worker_returned);
    assert(!jn_prepared_session_release(worker));assert(!jn_prepared_session_release(s));
    printf("{\"acceptedStates\":%u,\"rejectedStates\":%u,\"originalReturnFrameAndGuardsPreserved\":true,\"gameplayQualified\":false}\n",accepted,rejected);
}

/* All direct probes inspect owned fixture state. No original title injection. */
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#ifndef TOPOLOGY_RECORDS
#error Owned fixture symbols required
#endif
static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static uint64_t get64(JNPreparedSession *s,uint64_t address) {
    uint64_t v;memcpy(&v,checked(s,address,8,0),8);return v;
}
static void advance(JNPreparedSession *s,int done) {
    for(unsigned n=0;n<1000;n++) {
        JNPreparedResult r={0};int status=jn_prepared_session_step(s,32,&r);
        if(status!=JN_PREPARED_OK && status!=JN_PREPARED_BUDGET)
            fprintf(stderr,"topology fixture stop status=%d ip=0x%llx target=0x%llx\n",status,
                (unsigned long long)r.stop_address,(unsigned long long)r.stop_target);
        assert((status==JN_PREPARED_OK || status==JN_PREPARED_BUDGET) && !r.interpreter_instructions);
        if(done ? r.exited:get64(s,TOPOLOGY_HEARTBEAT)!=0) {
            assert(get64(s,done ? TOPOLOGY_DONE:TOPOLOGY_READY));
            if(done)assert(!r.exit_code);
            return;
        }
    }
    assert(0);
}
static JNPreparedSession *make(JNPreparedWin32 **state) {
    *state=jn_prepared_win32_create();assert(*state);JNPreparedBackend b=jn_prepared_win32_backend(*state);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);
    assert(s && !status);advance(s,0);return s;
}
static void finish(JNPreparedSession *s,JNPreparedWin32 *state) {
    uint64_t one=1;memcpy(checked(s,TOPOLOGY_RELEASE,8,1),&one,8);advance(s,1);
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(state);
}
static void ask(JNPreparedSession *s,JNPreparedBackend b,uint64_t output,uint64_t length,int supported,uint64_t result) {
    JNPreparedCPU saved=s->cpu;
    s->cpu.reg[0]=UINT64_MAX;s->cpu.reg[1]=output;s->cpu.reg[2]=length;s->cpu.flags=0x246;
    JNPreparedCPU before=s->cpu;
    assert(b.invoke(b.context,&s->cpu,JN_PREPARED_KERNEL32_BASE+0x1350)==supported);
    if(supported) { assert(s->cpu.reg[0]==result);s->cpu.reg[0]=before.reg[0]; }
    assert(!memcmp(&before,&s->cpu,sizeof(before)));
    s->cpu=saved;
}
int main(int argc,char **argv) {
    assert(argc==2);
    JNPreparedWin32 *state,*foreign_state;JNPreparedSession *s=make(&state),*foreign=make(&foreign_state);
    JNPreparedBackend b=jn_prepared_win32_backend(state);
    uint64_t scratch=JN_PREPARED_STACK_BASE+1024,length=scratch+256;
    uint8_t baseline[128];memset(baseline,0xa5,sizeof(baseline));
    uint32_t *error=(uint32_t *)checked(s,s->cpu.gs_base+0x68,4,1);
    for(uint32_t capacity=0;capacity<96;capacity++) {
        memcpy(checked(s,scratch,128,1),baseline,128);memcpy(checked(s,length,4,1),&capacity,4);*error=0x4321;
        ask(s,b,scratch,length,1,0);
        uint32_t size;memcpy(&size,checked(s,length,4,0),4);
        assert(size==96 && *error==122 && !memcmp(checked(s,scratch,128,0),baseline,128));
    }
    uint32_t capacity=96;memcpy(checked(s,length,4,1),&capacity,4);*error=0x4321;
    ask(s,b,scratch+1,length,1,1);assert(*error==0x4321);
    assert(!memcmp(checked(s,scratch+1,96,0),checked(s,TOPOLOGY_RECORDS,96,0),96));
    assert(*checked(s,scratch,1,0)==0xa5 && *checked(s,scratch+97,1,0)==0xa5);
    /* Validate only the actual returned length, even for a huge advertised size. */
    capacity=UINT32_MAX;memcpy(checked(s,length,4,1),&capacity,4);ask(s,b,scratch,length,1,1);
    uint32_t size;memcpy(&size,checked(s,length,4,0),4);assert(size==96);
    uint8_t before[128];memcpy(before,checked(s,scratch,128,0),128);*error=0x4321;
    ask(s,b,scratch,0,0,0);assert(*error==0x4321 && !memcmp(before,checked(s,scratch,128,0),128));
    ask(s,b,scratch,jn_prepared_entry,0,0);assert(*error==0x4321); /* Length is executable/read-only. */
    capacity=96;memcpy(checked(s,length,4,1),&capacity,4);
    ask(s,b,0,length,0,0);ask(s,b,jn_prepared_entry,length,0,0);
    memcpy(&size,checked(s,length,4,0),4);assert(size==96 && *error==0x4321);
    ask(s,b,UINT64_MAX-8,length,0,0);assert(!memcmp(before,checked(s,scratch,128,0),128));
    /* Aliased length/data is outside this subset: no partial copy or false success. */
    memcpy(checked(s,scratch,4,1),&capacity,4);memcpy(before,checked(s,scratch,128,0),128);
    ask(s,b,scratch,scratch,0,0);assert(*error==0x4321 && !memcmp(before,checked(s,scratch,128,0),128));
    ask(foreign,b,scratch,length,0,0);
    const uint8_t *module=b.memory(b.context,JN_PREPARED_KERNEL32_BASE,JN_PREPARED_KERNEL32_BYTES,0);assert(module);
    FILE *file=fopen(argv[1],"wb");assert(file);
    assert(fwrite(module,1,JN_PREPARED_KERNEL32_BYTES,file)==JN_PREPARED_KERNEL32_BYTES && !fclose(file));
    finish(s,state);finish(foreign,foreign_state);
    printf("{\"singleVirtualCoreNodePackage\":true,\"sdkAndResolvedNativeCalls\":true,\"insufficientBufferSizesChecked\":96,\"unalignedAndLargeCapacity\":true,\"exactCopyAndLastErrorPreserved\":true,\"invalidReadonlyOverflowAliasForeignRejected\":true,\"physicalCacheSizesInvented\":false,\"gameExecuted\":false}\n");
}

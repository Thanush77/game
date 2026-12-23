/* Inspect only owned source-built fixtures, never rewrite original GTA state. */
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#ifndef PROCESSOR_WORKER
#error Owned fixture symbols required
#endif
typedef struct {
    uint64_t ready,release,heartbeat,direct,named,native;
    uint64_t error_direct,error_named,error_native,tid,pid,done,final;
} Record;
static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t count,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,count,write);assert(p);return p;
}
static Record row(JNPreparedSession *s,unsigned i) {
    Record r;memcpy(&r,checked(s,PROCESSOR_RECORDS+i*sizeof(r),sizeof(r),0),sizeof(r));return r;
}
static void release_row(JNPreparedSession *s,unsigned i) {
    uint64_t one=1;memcpy(checked(s,PROCESSOR_RECORDS+i*sizeof(Record)+8,8,1),&one,8);
}
static void until(JNPreparedSession *s,unsigned i,int done) {
    for(unsigned n=0;n<1000;n++) {
        JNPreparedResult result={0};int status=jn_prepared_session_step(s,32,&result);
        if(status!=JN_PREPARED_OK && status!=JN_PREPARED_BUDGET)
            fprintf(stderr,"unexpected fixture stop row=%u status=%d ip=0x%llx target=0x%llx\n",i,status,
                (unsigned long long)result.stop_address,(unsigned long long)result.stop_target);
        assert((status==JN_PREPARED_OK || status==JN_PREPARED_BUDGET) && !result.interpreter_instructions);
        Record r=row(s,i);
        if(done ? (result.worker_returned || result.exited):r.heartbeat!=0) {
            assert(done ? r.done:r.ready);
            if(done)assert(!r.final);
            return;
        }
    }
    assert(0);
}
static JNPreparedSession *make_root(JNPreparedWin32 **state) {
    *state=jn_prepared_win32_create();assert(*state);
    JNPreparedBackend b=jn_prepared_win32_backend(*state);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);
    assert(s && !status);until(s,3,0);return s;
}
static uint64_t entry(void) {
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)
        if(!strcmp(kernel_exports[i].name,"GetCurrentProcessorNumber"))return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(0);return 0;
}
static void raw_call(JNPreparedSession *s,JNPreparedBackend b,uint64_t token,int accepted) {
    JNPreparedCPU saved=s->cpu;
    s->cpu.reg[0]=UINT64_MAX;s->cpu.flags=0x246;
    /* A parameterless API must ignore garbage in the four argument slots. */
    s->cpu.reg[1]=s->cpu.reg[2]=s->cpu.reg[8]=s->cpu.reg[9]=UINT64_MAX;
    JNPreparedCPU before=s->cpu;
    uint32_t last_error;memcpy(&last_error,checked(s,s->cpu.gs_base+0x68,4,0),4);
    assert(b.invoke(b.context,&s->cpu,token)==accepted);
    if(accepted) { assert(!s->cpu.reg[0]);s->cpu.reg[0]=before.reg[0]; }
    assert(!memcmp(&before,&s->cpu,sizeof(before)));
    assert(!memcmp(&last_error,checked(s,s->cpu.gs_base+0x68,4,0),4));
    s->cpu=saved; /* Direct probes only; never suppress a guest execution error. */
}
static void reject_builtin_ordinal(JNPreparedSession *s,JNPreparedBackend b) {
    JNPreparedCPU saved=s->cpu;
    s->cpu.reg[0]=UINT64_MAX;s->cpu.reg[1]=JN_PREPARED_KERNEL32_BASE;s->cpu.reg[2]=53;
    JNPreparedCPU before=s->cpu;uint32_t error;
    memcpy(&error,checked(s,s->cpu.gs_base+0x68,4,0),4);
    assert(!b.invoke(b.context,&s->cpu,JN_PREPARED_KERNEL32_BASE+0x10a0));
    assert(!memcmp(&before,&s->cpu,sizeof(before)));
    assert(!memcmp(&error,checked(s,s->cpu.gs_base+0x68,4,0),4));
    s->cpu=saved;
}
int main(int argc,char **argv) {
    assert(argc==2);
    JNPreparedWin32 *state,*other_state;JNPreparedSession *parent=make_root(&state),*other=make_root(&other_state);
    JNPreparedBackend b=jn_prepared_win32_backend(state);JNPreparedWorkerServices services;
    assert(jn_prepared_win32_worker_services(state,&services));
    JNPreparedSession *workers[3];uint64_t ids[4]={parent->context.thread_id,0,0,0};
    for(unsigned i=0;i<3;i++) {
        JNPreparedCallback call={PROCESSOR_WORKER,{PROCESSOR_RECORDS+i*sizeof(Record),0x2000+i,0,0}};int status;
        workers[i]=jn_prepared_worker_create_with_services(parent,&call,&services,&status);assert(workers[i] && !status);
        until(workers[i],i,0);Record r=row(parent,i);
        assert(!r.direct && !r.named && !r.native);
        assert(r.error_direct==0x2000+i && r.error_named==r.error_direct && r.error_native==r.error_direct);
        assert(r.pid==parent->context.process_id && r.tid==workers[i]->context.thread_id);
        for(unsigned j=0;j<=i;j++)assert(ids[j]!=r.tid);
        ids[i+1]=r.tid;
        raw_call(workers[i],services.backend,entry(),1);
    }
    Record root=row(parent,3);assert(!root.direct && !root.named && !root.native);
    assert(root.error_direct==0x1234 && root.error_named==0x1234 && root.error_native==0x1234);
    assert(root.tid==parent->context.thread_id && root.pid==parent->context.process_id);
    uint64_t count,mask;memcpy(&count,checked(parent,PROCESSOR_COUNT,8,0),8);memcpy(&mask,checked(parent,PROCESSOR_MASK,8,0),8);
    assert(count==1 && mask==1);
    assert(entry()==JN_PREPARED_KERNEL32_BASE+0x1340 && b.accepts(b.context,entry()));
    raw_call(parent,b,entry(),1);
    reject_builtin_ordinal(parent,b);reject_builtin_ordinal(workers[0],services.backend);
    assert(!b.accepts(b.context,entry()+1));raw_call(parent,b,entry()+1,0);
    raw_call(other,b,entry(),0);
    const uint8_t *module=b.memory(b.context,JN_PREPARED_KERNEL32_BASE,JN_PREPARED_KERNEL32_BYTES,0);assert(module);
    FILE *file=fopen(argv[1],"wb");assert(file);
    assert(fwrite(module,1,JN_PREPARED_KERNEL32_BYTES,file)==JN_PREPARED_KERNEL32_BYTES && !fclose(file));
    for(unsigned i=0;i<3;i++) { release_row(parent,i);until(workers[i],i,1);assert(!jn_prepared_session_release(workers[i])); }
    release_row(parent,3);until(parent,3,1);assert(!jn_prepared_session_release(parent));jn_prepared_win32_destroy(state);
    release_row(other,3);until(other,3,1);assert(!jn_prepared_session_release(other));jn_prepared_win32_destroy(other_state);
    printf("{\"guestProcessors\":1,\"mainAndThreeRealWorkers\":true,\"sdkImportNamedAndNativeCalls\":true,\"systemInfoConsistent\":true,\"dwordZeroExtended\":true,\"registersFlagsLastErrorPreserved\":true,\"foreignBackendAndUnalignedEntryRejected\":true,\"builtinOrdinalLookupStillRejected\":true,\"gameExecuted\":false}\n");
}

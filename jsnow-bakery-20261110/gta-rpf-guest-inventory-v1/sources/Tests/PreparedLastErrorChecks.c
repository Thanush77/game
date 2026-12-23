#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static uint8_t *ptr(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static uint32_t error_value(JNPreparedSession *s) {
    uint32_t value;memcpy(&value,ptr(s,s->cpu.gs_base+0x68,4,0),4);return value;
}
static uint64_t setter(void) {
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,"SetLastError"))
        return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(0);return 0;
}
static JNPreparedSession *make(JNPreparedWin32 **owner) {
    *owner=jn_prepared_win32_create();assert(*owner);JNPreparedBackend backend=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s&&!status);return s;
}
static void done(JNPreparedSession *s,JNPreparedWin32 *owner) { jn_prepared_session_destroy(s);jn_prepared_win32_destroy(owner); }
int main(void) {
    const uint32_t values[]={0,1,6,87,0x12345678,0x80000000,0xffffffff};unsigned sdk=0,direct=0,rejected=0;
    for(unsigned i=0;i<sizeof(values)/sizeof(values[0]);i++) {
        JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
        memcpy(ptr(s,ERROR_INPUT,4,1),values+i,4);
        JNPreparedResult result={0};int status;unsigned slices=0;
        do{status=jn_prepared_session_step(s,73,&result);assert(++slices<200);}while(status==JN_PREPARED_BUDGET&&!result.exited);
        assert(!status&&result.exited&&!result.exit_code&&!result.interpreter_instructions);
        uint32_t first,second,finished;memcpy(&first,ptr(s,ERROR_FIRST,4,0),4);memcpy(&second,ptr(s,ERROR_SECOND,4,0),4);memcpy(&finished,ptr(s,ERROR_DONE,4,0),4);
        assert(first==values[i]&&second==(values[i]^0x12345678)&&finished==1);sdk++;done(s,owner);
    }
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);uint64_t api=setter();assert(accepts(owner,api));
    for(unsigned i=0;i<sizeof(values)/sizeof(values[0]);i++) {
        for(unsigned r=0;r<16;r++)s->cpu.reg[r]=UINT64_C(0x1234567800000000)+r;
        memset(s->cpu.xmm,0x5a,sizeof(s->cpu.xmm));s->cpu.flags=0x246;
        s->cpu.reg[1]=UINT64_C(0xabcdef1200000000)|values[i];JNPreparedCPU before=s->cpu;
        uint8_t neighbors[12];memcpy(neighbors,ptr(s,s->cpu.gs_base+0x64,12,0),12);
        assert(invoke(owner,&s->cpu,api)&&!memcmp(&before,&s->cpu,sizeof(before))&&error_value(s)==values[i]);
        assert(!memcmp(neighbors,ptr(s,s->cpu.gs_base+0x64,4,0),4)&&!memcmp(neighbors+8,ptr(s,s->cpu.gs_base+0x6c,4,0),4));direct++;
    }
    uint64_t actual_gs=s->cpu.gs_base;uint32_t prior_error=error_value(s);
    const uint64_t invalid[]={0,UINT64_MAX,UINT64_MAX-0x67,UINT64_C(0x70010000)-0x68};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
        s->cpu.gs_base=invalid[i];JNPreparedCPU before=s->cpu;
        assert(!invoke(owner,&s->cpu,api)&&!memcmp(&before,&s->cpu,sizeof(before)));s->cpu.gs_base=actual_gs;
        assert(error_value(s)==prior_error);rejected++;
    }
    uint32_t previous_protection;
    assert(!jn_prepared_protect_memory(&s->cpu,actual_gs,1,2,&previous_protection));
    JNPreparedCPU protected_cpu=s->cpu;
    assert(!invoke(owner,&s->cpu,api)&&!memcmp(&protected_cpu,&s->cpu,sizeof(protected_cpu))&&error_value(s)==prior_error);rejected++;
    assert(!jn_prepared_protect_memory(&s->cpu,actual_gs,1,previous_protection,&previous_protection));
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(owner,&services));
    JNPreparedCallback callback={jn_prepared_entry,{0}};int status;
    JNPreparedSession *worker=jn_prepared_worker_create_with_services(s,&callback,&services,&status);assert(worker&&!status);
    assert(worker->cpu.gs_base!=s->cpu.gs_base);worker->cpu.reg[1]=0x1234;JNPreparedCPU before=worker->cpu;
    assert(services.backend.accepts(services.backend.context,api)&&services.backend.invoke(services.backend.context,&worker->cpu,api));
    assert(!memcmp(&before,&worker->cpu,sizeof(before))&&error_value(worker)==0x1234&&error_value(s)==prior_error);direct++;
    s->cpu.reg[1]=42;assert(invoke(owner,&s->cpu,api)&&error_value(s)==42&&error_value(worker)==0x1234);direct++;
    jn_prepared_session_cancel(worker);assert(!jn_prepared_session_release(worker));done(s,owner);
    printf("{\"sdkCases\":%u,\"directCases\":%u,\"rejectedCases\":%u,\"callingThreadIsolation\":true,\"voidPreservesCPU\":true,\"actualGameRun\":false}\n",sdk,direct,rejected);
    return 0;
}

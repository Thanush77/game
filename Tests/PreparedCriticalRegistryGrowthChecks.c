/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "../jsnow/Windows/PreparedPE.c"
static unsigned fail_next_growth,failed_growth_allocations,tracked_frees;
static void *tracked_registry;
static void *controlled_registry_calloc(size_t n,size_t size) {
    if(fail_next_growth) { fail_next_growth=0;failed_growth_allocations++;return NULL; }
    return calloc(n,size);
}
static void controlled_registry_free(void *p) {
    if(p && p==tracked_registry)tracked_frees++;
    free(p);
}
#define calloc controlled_registry_calloc
#define free controlled_registry_free
#include "../jsnow/Windows/PreparedWin32.c"
#undef calloc
#undef free
#include <assert.h>
#include <stdio.h>
static unsigned cases,worker_cases;
static void *checked(JNPreparedSession *s,uint64_t a,size_t n,int w) { void *p=jn_prepared_memory(&s->cpu,a,n,w);assert(p);return p; }
static void put(JNPreparedSession *s,uint64_t a,uint64_t v) { memcpy(checked(s,a,8,1),&v,8); }
static uint64_t get(JNPreparedSession *s,uint64_t a) { uint64_t v;memcpy(&v,checked(s,a,8,0),8);return v; }
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<200000;i++) { JNPreparedResult r;int status=jn_prepared_session_step(s,127,&r);assert(!r.interpreter_instructions);
        if(status!=JN_PREPARED_OK&&status!=JN_PREPARED_BUDGET)return status;if(r.exited||r.worker_returned)return status;
    }assert(0);return -1;
}
static JNPreparedSession *make(JNPreparedWin32 **owner,int profile,unsigned mode) {
    *owner=jn_prepared_win32_create();assert(*owner);
    if(profile)assert(jn_prepared_win32_configure_modern_critical_sections(*owner));
    JNPreparedBackend b=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);assert(s&&!status);
    memset(checked(s,SPIN_DATA,8192,1),0xa5,8192);put(s,SPIN_RESOLVE,mode);put(s,SPIN_POINTER,SPIN_DATA);
    put(s,SPIN_COUNT,4000);put(s,SPIN_STRIDE,40);put(s,SPIN_LOOP_COUNT,1);
    uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);return s;
}
static void finish(JNPreparedSession *s,JNPreparedWin32 *w,unsigned status,unsigned initialized,size_t readable) {
    int actual=run(s);
    if(actual!=(int)status)fprintf(stderr,"spin status=%d expected=%u ip=%llx target=%llx\n",actual,status,(unsigned long long)s->cpu.ip,(unsigned long long)s->result.stop_target);
    assert(actual==(int)status && w->critical_count==initialized);
    uint32_t error;memcpy(&error,checked(s,s->cpu.gs_base+0x68,4,0),4);assert(error==0x12345678);
    for(unsigned i=0;i<initialized;i++) {
        uint8_t *record=checked(s,SPIN_DATA+i*40,40,0);uint64_t debug,owner,spin;int32_t lock;uint32_t recursion;
        memcpy(&debug,record,8);memcpy(&lock,record+8,4);memcpy(&recursion,record+12,4);memcpy(&owner,record+16,8);memcpy(&spin,record+32,8);
        assert(debug==UINT64_MAX && lock==-1 && !recursion && !owner && !spin);
    }
    for(size_t i=initialized*40;i<readable;i++)assert(((uint8_t *)checked(s,SPIN_DATA,readable,0))[i]==0xa5);
    if(!status)assert(s->result.exited&&!s->result.exit_code&&get(s,SPIN_DONE)&&get(s,SPIN_RESULT)==initialized&&get(s,SPIN_AFTER)==error);
    else assert(!s->result.exited&&!get(s,SPIN_DONE));
    assert(!jn_prepared_win32_configure_modern_critical_sections(w));
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(w);cases++;
}
/* An explicitly restricted internal worker service admits only the lock trio.
 * This does not expand the production TLS/FLS worker service or CreateThread. */
static int spin_worker_accepts(void *context,uint64_t token) {
    const JNPreparedImport *entry=identify(token);return context && entry &&
        (!strcmp(entry->name,"EnterCriticalSection")||!strcmp(entry->name,"LeaveCriticalSection")||!strcmp(entry->name,"DeleteCriticalSection"));
}
static uint64_t token(const char *name) { for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,name))return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;assert(0);return 0; }
static int direct(JNPreparedSession *s,JNPreparedWin32 *w,const char *name) { s->cpu.reg[1]=SPIN_DATA;s->cpu.reg[2]=4000;return invoke(w,&s->cpu,token(name)); }

static unsigned growth_cases,failure_cases,legacy_cases,isolation_cases;
static int at(JNPreparedSession *s,JNPreparedWin32 *w,const char *name,unsigned index) {
    s->cpu.reg[1]=SPIN_DATA+40*index;s->cpu.reg[2]=4000;
    if(!strcmp(name,"InitializeCriticalSectionEx"))s->cpu.reg[8]=0x01000000;
    return invoke(w,&s->cpu,token(name));
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *w) {
    unsigned expected=w->critical!=w->critical_inline;
    tracked_registry=expected?w->critical:NULL;tracked_frees=0;
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));
    jn_prepared_win32_destroy(w);assert(tracked_frees==expected);tracked_registry=NULL;
}
static void growth_checks(void) {
    for(unsigned n=65;n<=193;n+=64) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,1,0);
        for(unsigned i=0;i<n;i++)assert(at(s,w,"InitializeCriticalSectionAndSpinCount",i)&&s->cpu.reg[0]==1);
        assert(w->critical_count==n&&w->critical_capacity==(n==65?128:256));
        for(unsigned i=0;i<n;i++) {
            uint8_t *p=checked(s,SPIN_DATA+40*i,40,0);
            assert(get(s,SPIN_DATA+40*i)==UINT64_MAX&&p[8]==0xff&&p[12]==0);
            assert(at(s,w,"EnterCriticalSection",i)&&at(s,w,"LeaveCriticalSection",i));
        }
        CriticalSection *base=w->critical;size_t cap=w->critical_capacity;
        assert(at(s,w,"DeleteCriticalSection",32)&&w->critical_count==n-1);
        fail_next_growth=1;unsigned failed=failed_growth_allocations;
        assert(at(s,w,"InitializeCriticalSectionAndSpinCount",n)&&s->cpu.reg[0]==1);
        assert(fail_next_growth==1&&failed_growth_allocations==failed);fail_next_growth=0;
        assert(w->critical==base&&w->critical_capacity==cap&&w->critical_count==n);
        dispose(s,w);growth_cases++;
    }
    for(unsigned kind=0;kind<3;kind++) {
        unsigned n=kind==1?128:64;JNPreparedWin32 *w;JNPreparedSession *s=make(&w,1,0);
        for(unsigned i=0;i<n;i++)assert(at(s,w,"InitializeCriticalSectionAndSpinCount",i));
        uint8_t guest_before[8192];memcpy(guest_before,checked(s,SPIN_DATA,8192,0),8192);
        CriticalSection records[128];memcpy(records,w->critical,n*sizeof(*records));
        CriticalSection *base=w->critical;size_t cap=w->critical_capacity;
        if(kind==2) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,SPIN_DATA+40*n,40,2,&old)); }
        fail_next_growth=1;unsigned failed=failed_growth_allocations;
        assert(!at(s,w,"InitializeCriticalSectionAndSpinCount",n));
        assert(s->result.status==(kind==2?JN_PREPARED_ACCESS:JN_PREPARED_MEMORY));
        assert(w->critical==base&&w->critical_capacity==cap&&w->critical_count==n);
        assert(!memcmp(records,w->critical,n*sizeof(*records)));
        assert(!memcmp(guest_before,checked(s,SPIN_DATA,8192,0),8192));
        assert(failed_growth_allocations==failed+(kind!=2));
        assert(fail_next_growth==(kind==2));fail_next_growth=0;
        uint32_t error;memcpy(&error,checked(s,s->cpu.gs_base+0x68,4,0),4);assert(error==0x12345678);
        dispose(s,w);failure_cases++;
    }
    JNPreparedWin32 *w;JNPreparedSession *s=make(&w,0,0);
    for(unsigned i=0;i<32;i++)assert(at(s,w,"InitializeCriticalSectionEx",i)&&s->cpu.reg[0]==1);
    fail_next_growth=1;unsigned failed=failed_growth_allocations;
    assert(at(s,w,"InitializeCriticalSectionEx",32)&&s->cpu.reg[0]==0&&w->critical_count==32);
    assert(fail_next_growth==1&&failed_growth_allocations==failed);fail_next_growth=0;
    assert(get(s,SPIN_DATA+32*40)==UINT64_C(0xa5a5a5a5a5a5a5a5));
    uint32_t error;memcpy(&error,checked(s,s->cpu.gs_base+0x68,4,0),4);assert(error==8);
    dispose(s,w);legacy_cases++;
    JNPreparedWin32 *a,*b;JNPreparedSession *sa=make(&a,1,0),*sb=make(&b,1,0);
    for(unsigned i=0;i<65;i++)assert(at(sa,a,"InitializeCriticalSectionAndSpinCount",i));
    assert(a->critical_count==65&&!b->critical_count&&b->critical==b->critical_inline);
    assert(at(sb,b,"InitializeCriticalSectionAndSpinCount",0)&&b->critical_count==1&&a->critical_count==65);
    assert(at(sa,a,"DeleteCriticalSection",0)&&a->critical_count==64&&b->critical_count==1);
    dispose(sa,a);dispose(sb,b);isolation_cases+=2;
}

int main(int argc,char **argv) {
    assert(argc==2&&!jn_prepared_win32_configure_modern_critical_sections(NULL));
    for(unsigned mode=0;mode<2;mode++) {
        for(unsigned kind=0;kind<12;kind++) {
            JNPreparedWin32 *w;JNPreparedSession *s=make(&w,kind!=4,mode);unsigned status=0,n=1;size_t readable=8192;uint32_t old;
            if(kind==0)put(s,SPIN_COUNT,0);
            if(kind==1)put(s,SPIN_COUNT,UINT64_MAX);
            if(kind==2) { put(s,SPIN_LOOP_COUNT,36);n=36; }
            if(kind==3) { put(s,SPIN_LOOP_COUNT,64);n=64; }
            if(kind==4) { status=JN_PREPARED_UNSUPPORTED;n=0; }
            if(kind==5) { put(s,SPIN_LOOP_COUNT,65);n=65; }
            if(kind==6) { put(s,SPIN_POINTER,0);status=JN_PREPARED_ACCESS;n=0; }
            if(kind==7) { put(s,SPIN_POINTER,UINT64_MAX-8);status=JN_PREPARED_ACCESS;n=0; }
            if(kind==8) { assert(!jn_prepared_protect_memory(&s->cpu,SPIN_DATA,40,2,&old));status=JN_PREPARED_ACCESS;n=0; }
            if(kind==9) { put(s,SPIN_POINTER,SPIN_DATA+4090);assert(!jn_prepared_protect_memory(&s->cpu,SPIN_DATA+4096,1,1,&old));status=JN_PREPARED_ACCESS;n=0;readable=4096; }
            if(kind==10) { put(s,SPIN_LOOP_COUNT,129);n=129; }
            if(kind==11) { put(s,SPIN_LOOP_COUNT,193);n=193; }
            finish(s,w,status,n,readable);
        }
    }
    for(unsigned kind=0;kind<3;kind++) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,1,0);
        assert(direct(s,w,"InitializeCriticalSectionAndSpinCount")&&s->cpu.reg[0]==1);
        if(kind!=2)assert(direct(s,w,"EnterCriticalSection"));
        JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(w,&services));
        services.backend.accepts=spin_worker_accepts;services.backend.invoke=invoke;
        JNPreparedCallback call={SPIN_WORKER,{SPIN_DATA,0,0,0}};int error;
        JNPreparedSession *worker=jn_prepared_worker_create_with_services(s,&call,&services,&error);assert(worker&&!error);
        uint8_t before[40];memcpy(before,checked(s,SPIN_DATA,40,0),40);
        if(kind==0) { assert(run(worker)==JN_PREPARED_UNSUPPORTED&&!get(s,SPIN_WORKER_READY));assert(!memcmp(before,checked(s,SPIN_DATA,40,0),40)); }
        if(kind==1) { assert(!direct(worker,w,"LeaveCriticalSection")&&worker->result.status==JN_PREPARED_UNSUPPORTED);assert(!memcmp(before,checked(s,SPIN_DATA,40,0),40)); }
        if(kind==2)assert(!run(worker)&&worker->result.worker_returned&&get(s,SPIN_WORKER_READY)&&get(s,SPIN_WORKER_DONE));
        jn_prepared_session_cancel(worker);assert(!jn_prepared_session_release(worker));
        if(kind!=2)assert(direct(s,w,"LeaveCriticalSection"));
        assert(direct(s,w,"DeleteCriticalSection")&&!w->critical_count);
        jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(w);worker_cases++;
    }
    growth_checks();
    JNPreparedWin32 *w=jn_prepared_win32_create();assert(w);FILE *f=fopen(argv[1],"wb");assert(f&&fwrite(w->kernel32_image,1,JN_PREPARED_KERNEL32_BYTES,f)==JN_PREPARED_KERNEL32_BYTES&&!fclose(f));jn_prepared_win32_destroy(w);
    assert(growth_cases==3&&failure_cases==3&&legacy_cases==1&&isolation_cases==2);
    printf("{\"sdkImportedAndResolvedCases\":%u,\"realRestrictedWorkerCases\":%u,\"actual65thAndLaterInitializationCovered\":true,\"allocationFailureExplicitRuntimeStop\":true,\"spinZeroForSingleVirtualProcessor\":true,\"noFalseContendedOwnership\":true,\"gameplay\":false,\"phoneUsed\":false,\"windowsOracleExecuted\":false,\"growReuseAndCleanupCases\":3,\"failureAtomicityCases\":3,\"legacy32CapacityPreserved\":true,\"sessionIsolationCases\":2}\n",cases,worker_cases);
}

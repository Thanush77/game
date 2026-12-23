#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static unsigned sdk_cases,guard_cases;
static uint8_t *checked(JNPreparedSession *s,uint64_t a,size_t n,int write) { uint8_t *p=jn_prepared_memory(&s->cpu,a,n,write);assert(p);return p; }
static void put(JNPreparedSession *s,uint64_t a,uint64_t v) { memcpy(checked(s,a,8,1),&v,8); }
static uint64_t get(JNPreparedSession *s,uint64_t a) { uint64_t v;memcpy(&v,checked(s,a,8,0),8);return v; }
static JNPreparedSession *make(JNPreparedWin32 **state,int configured,unsigned resolve,unsigned mode) {
    *state=jn_prepared_win32_create();assert(*state);
    if(configured)assert(jn_prepared_win32_configure_primary_fls(*state));
    JNPreparedBackend b=jn_prepared_win32_backend(*state);int error;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&error);assert(s&&!error);
    put(s,FLS_RESOLVE,resolve);put(s,FLS_MODE,mode);return s;
}
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<10000;i++) { JNPreparedResult r;int status=jn_prepared_session_step(s,31,&r);assert(!r.interpreter_instructions);
        if(status!=JN_PREPARED_OK&&status!=JN_PREPARED_BUDGET)return status;
        if(r.exited||r.worker_returned)return status;
    }assert(0);return -1;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *state) { jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(state); }
static uint64_t pending(void *context,const JNPreparedCPU *cpu) { (void)cpu;return *(uint64_t *)context; }
static uint64_t other_pending(void *context,const JNPreparedCPU *cpu) { return pending(context,cpu); }
int main(void) {
    assert(!jn_prepared_win32_configure_primary_fls(NULL));
    for(unsigned resolve=0;resolve<2;resolve++)for(unsigned mode=0;mode<9;mode++) {
        JNPreparedWin32 *state;JNPreparedSession *s=make(&state,mode!=8,resolve,mode==8?1:mode);
        int expected=(mode==2||mode==3||mode==7||mode==8)?JN_PREPARED_UNSUPPORTED:0;
        assert(run(s)==expected&&!get(s,FLS_CALLBACK_CALLS));
        assert(!jn_prepared_win32_configure_primary_fls(state));
        if(mode==8)assert(!get(s,FLS_AFTER_ALLOC)&&get(s,FLS_INDEX)==UINT32_MAX&&!state->fls_active[1]);
        else {
            assert(get(s,FLS_AFTER_ALLOC)&&!get(s,FLS_INITIAL)&&get(s,FLS_INDEX)==1);
            if(mode!=1&&mode!=6)assert(get(s,FLS_READBACK)==UINT64_C(0x1234567887654321));
            if(expected) {
                assert(!s->result.exited && state->fls_active[1] && state->fls_callbacks[1]==FLS_CLEANUP);
                ThreadValues *row=find_thread_values(state,jn_prepared_thread_id(&s->cpu),0);assert(row&&row->fls[1]==UINT64_C(0x1234567887654321));
                assert(s->result.stop_target==FLS_CLEANUP);
                assert(get(s,FLS_DONE)==(mode==2?0:1));
            }else assert(s->result.exited&&!s->result.exit_code&&get(s,FLS_DONE));
        }
        dispose(s,state);sdk_cases++;
    }
    /* Invalid/unqualified callback addresses stop before allocation or guard
     * installation; this is a subset rejection, not a fabricated Win32 error. */
    for(unsigned kind=0;kind<4;kind++) {
        JNPreparedWin32 *state;JNPreparedSession *s=make(&state,1,0,1);uint32_t old;
        uint64_t address=kind==0?UINT64_MAX:kind==1?UINT64_C(0x12345678):kind==2?FLS_VALUE:FLS_CLEANUP;
        if(kind==3)assert(!jn_prepared_protect_memory(&s->cpu,FLS_CLEANUP,1,4,&old));
        put(s,FLS_CALLBACK_OVERRIDE,address);assert(run(s)==JN_PREPARED_UNSUPPORTED);
        assert(!get(s,FLS_AFTER_ALLOC)&&!state->fls_active[1]&&!s->context.process->pending_exit);
        dispose(s,state);sdk_cases++;
    }
    /* Core guard ownership, worker barriers, exit ordering and unchanged
     * state on rejected raw returns are checked against the actual core. */
    for(unsigned kind=0;kind<4;kind++) {
        JNPreparedWin32 *state;JNPreparedSession *s=make(&state,0,0,0);uint64_t blocked=FLS_CLEANUP,second=0;
        assert(!jn_prepared_primary_exit_guard(NULL,pending,&blocked));
        assert(!jn_prepared_primary_exit_guard(&s->cpu,NULL,&blocked));
        assert(!jn_prepared_primary_exit_guard(&s->cpu,pending,NULL));
        if(kind==3) {
            JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(state,&services));
            JNPreparedCallback entry={FLS_CLEANUP,{0}};int error;JNPreparedSession *w=jn_prepared_worker_create_with_services(s,&entry,&services,&error);assert(w&&!error);
            assert(!jn_prepared_primary_exit_guard(&s->cpu,pending,&blocked)&&!jn_prepared_primary_exit_guard(&w->cpu,pending,&blocked));
            jn_prepared_session_cancel(w);assert(!jn_prepared_session_release(w));
        }
        assert(jn_prepared_primary_exit_guard(&s->cpu,pending,&blocked));
        assert(jn_prepared_primary_exit_guard(&s->cpu,pending,&blocked));
        assert(!jn_prepared_primary_exit_guard(&s->cpu,other_pending,&blocked)&&!jn_prepared_primary_exit_guard(&s->cpu,pending,&second));
        JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(state,&services));
        JNPreparedCallback entry={FLS_CLEANUP,{0}};int error;
        assert(!jn_prepared_worker_create_with_services(s,&entry,&services,&error)&&error==JN_PREPARED_UNSUPPORTED);
        if(kind==0) { jn_prepared_exit(&s->cpu,7);assert(s->result.status==JN_PREPARED_UNSUPPORTED&&!s->result.exited&&!s->context.process->terminating_thread); }
        if(kind==1) {
            s->context.process->loader_enabled=s->context.process->loader_initialized=1;
            jn_prepared_exit(&s->cpu,7);assert(s->result.status==JN_PREPARED_UNSUPPORTED&&!s->context.process->terminating_thread);
        }
        if(kind==2) {
            blocked=0;s->context.process->loader_enabled=s->context.process->loader_initialized=1;
            jn_prepared_exit(&s->cpu,7);assert(!s->result.exited&&s->context.process->terminating_thread);
            blocked=FLS_CLEANUP;process_exit_now(&s->cpu,7);assert(s->result.status==JN_PREPARED_UNSUPPORTED&&!s->result.exited);
        }
        dispose(s,state);guard_cases++;
    }
    printf("{\"sdkCases\":%u,\"coreGuardCases\":%u,\"callbackValuesRetainedOnRejectedCleanup\":true,\"callbackBodiesExecuted\":0,\"primaryOnlyModeExplicit\":true,\"actualFlsCleanupImplemented\":false,\"gameplayQualified\":false,\"phoneUsed\":false}\n",sdk_cases,guard_cases);
}

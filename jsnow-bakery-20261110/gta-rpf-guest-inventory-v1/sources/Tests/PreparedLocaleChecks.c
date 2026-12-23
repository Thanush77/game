#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#include "ExpectedLocales.h"
#ifndef LOCALE_FLAGS
#error Owned fixture symbols required
#endif
static uint8_t *checked(JNPreparedSession *s,uint64_t a,size_t n,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,a,n,write);assert(p);return p;
}
static void put(JNPreparedSession *s,uint64_t a,uint64_t v) { memcpy(checked(s,a,8,1),&v,8); }
static uint64_t get(JNPreparedSession *s,uint64_t a) { uint64_t v;memcpy(&v,checked(s,a,8,0),8);return v; }
static unsigned buffers(JNPreparedWin32 *win) {
    unsigned n=0;for(unsigned i=0;i<256;i++)n+=win->allocations[i].active && win->allocations[i].kind==ALLOCATION_LOCALE_ENUM;return n;
}
static JNPreparedSession *make(JNPreparedWin32 **win) {
    *win=jn_prepared_win32_create();assert(*win);JNPreparedBackend b=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);assert(s && !status);return s;
}
static int advance(JNPreparedSession *s,int until_ready) {
    for(unsigned i=0;i<250000;i++) {
        JNPreparedResult result={0};int status=jn_prepared_session_step(s,31,&result);assert(!result.interpreter_instructions);
        if(status!=JN_PREPARED_OK && status!=JN_PREPARED_BUDGET)return status;
        if(result.exited)return status;
        if(until_ready && get(s,LOCALE_READY))return status;
    }
    assert(0);return -1;
}
static void dispose_session(JNPreparedSession *s,JNPreparedWin32 *win) {
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));assert(!buffers(win));jn_prepared_win32_destroy(win);
}
static void success(unsigned mode,uint32_t flags,uint64_t stop,uint64_t count,uint64_t hash) {
    JNPreparedWin32 *win;JNPreparedSession *s=make(&win);
    put(s,LOCALE_MODE,mode);put(s,LOCALE_FLAGS,flags);put(s,LOCALE_STOP,stop);
    int status=advance(s,0);
    if(status || s->result.exit_code || !get(s,LOCALE_DONE))
        fprintf(stderr,"locale fixture status=%d exit=%u ip=%llx target=%llx mode=%u flags=%x\n",status,s->result.exit_code,
            (unsigned long long)s->cpu.ip,(unsigned long long)s->result.stop_target,mode,flags);
    assert(!status && s->result.exited && !s->result.exit_code && get(s,LOCALE_DONE));
    assert(get(s,LOCALE_COUNT)==count && get(s,LOCALE_HASH)==hash && !buffers(win));
    if(mode==2) {
        assert(get(s,LOCALE_NESTED_COUNT)==EXPECTED_NEUTRAL_COUNT && get(s,LOCALE_NESTED_HASH)==EXPECTED_NEUTRAL_HASH);
        assert(get(s,LOCALE_OUTER_BUFFER)!=get(s,LOCALE_INNER_BUFFER));
    }
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
}
typedef struct {
    JNPreparedWin32 *win;JNPreparedBackend base;
    unsigned next_calls,produced,end_after,dispose_calls;
    int fail_at,invalid,complete;
    size_t limit;
} Producer;
static int produce(void *opaque,JNPreparedCPU *cpu,uint64_t arguments[4]) {
    (void)cpu;(void)arguments;Producer *p=opaque;p->next_calls++;
    if(p->invalid)return 2;
    if(p->fail_at && p->next_calls==(unsigned)p->fail_at)return -1;
    if(p->produced==p->end_after)return 0;
    p->produced++;return 1;
}
static void producer_dispose(void *opaque,int complete) { Producer *p=opaque;p->dispose_calls++;p->complete=complete; }
static uint8_t *proxy_memory(void *opaque,uint64_t a,size_t n,int write) {
    Producer *p=opaque;return p->base.memory(p->base.context,a,n,write);
}
static int proxy_accepts(void *opaque,uint64_t token) { Producer *p=opaque;return p->base.accepts(p->base.context,token); }
static int proxy_invoke(void *opaque,JNPreparedCPU *cpu,uint64_t token) {
    Producer *p=opaque;const JNPreparedImport *entry=identify(token);
    if(entry && !strcmp(entry->name,"EnumSystemLocalesEx") && cpu->reg[1] && !cpu->reg[2] && !cpu->reg[9]) {
        JNPreparedBoolEnumerator hooks={p,produce,producer_dispose};
        int handled=jn_prepared_enumerate_callbacks(cpu,cpu->reg[1],p->limit,&hooks);if(handled)cpu->reg[0]=1;return handled;
    }
    return p->base.invoke(p->base.context,cpu,token);
}
static void producer_case(unsigned mode,unsigned end,int fail,int invalid,size_t limit,int expected_status,unsigned expected_count,unsigned expected_next,int completed) {
    Producer p={0};p.win=jn_prepared_win32_create();assert(p.win);p.base=jn_prepared_win32_backend(p.win);
    p.end_after=end;p.fail_at=fail;p.invalid=invalid;p.limit=limit;
    JNPreparedBackend b={&p,proxy_memory,proxy_accepts,proxy_invoke};int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);assert(s && !status);
    put(s,LOCALE_MODE,mode);status=advance(s,0);assert(status==expected_status);
    assert(get(s,LOCALE_COUNT)==expected_count && p.next_calls==expected_next);
    if(completed)assert(p.dispose_calls==1 && p.complete==1 && s->result.exited && !s->result.exit_code);
    else assert(!p.dispose_calls);
    dispose_session(s,p.win);
    if(completed)assert(p.dispose_calls==1);
    else if(expected_count)assert(p.dispose_calls==1 && !p.complete);
    else assert(!p.dispose_calls); /* A rejected producer was never consumed. */
}
int main(int argc,char **argv) {
    assert(argc==2);assert(JN_LOCALE_COUNT==1001);
    for(unsigned i=0;i<sizeof(expected_locales)/sizeof(*expected_locales);i++) {
        const ExpectedLocale *e=expected_locales+i;success(0,e->flags,e->stop,e->count,e->hash);
    }
    success(1,0,0,1001,EXPECTED_ALL_HASH);
    success(2,0,3,3,EXPECTED_FIRST_THREE_HASH);
    success(3,0,0,1,UINT64_C(14695981039346656037)); /* RAX upper half !=0, BOOL low half FALSE. */
    producer_case(9,0,0,0,1,JN_PREPARED_OK,0,1,1);
    producer_case(9,3,0,0,3,JN_PREPARED_OK,3,4,1);
    producer_case(3,99,0,0,100,JN_PREPARED_OK,1,1,1);
    producer_case(9,99,0,0,2,JN_PREPARED_CONTROL,2,3,0);
    producer_case(9,99,2,0,2,JN_PREPARED_UNSUPPORTED,1,2,0);
    producer_case(9,99,1,0,2,JN_PREPARED_UNSUPPORTED,0,1,0);
    producer_case(9,99,0,1,2,JN_PREPARED_UNSUPPORTED,0,1,0);
    producer_case(9,99,0,0,0,JN_PREPARED_CONTROL,0,0,0);
    producer_case(9,99,0,0,4097,JN_PREPARED_CONTROL,0,0,0);
    for(unsigned mode=6;mode<=8;mode++) {
        JNPreparedWin32 *win;JNPreparedSession *s=make(&win);put(s,LOCALE_MODE,mode);
        int status=advance(s,0);
        if(mode==8)assert(!status && s->result.exited && s->result.exit_code==27 && buffers(win)==1);
        else assert(status==JN_PREPARED_CONTROL && buffers(win)==(mode==7 ? 8U:0U));
        dispose_session(s,win);
    }
    for(unsigned action=0;action<3;action++) {
        JNPreparedWin32 *win;JNPreparedSession *s=make(&win);put(s,LOCALE_MODE,4);
        assert(advance(s,1)==JN_PREPARED_BUDGET && buffers(win)==1 && !get(s,LOCALE_DONE));
        if(action==1) {
            uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,LOCALE_PROC,1,0x40,&old));
            *checked(s,LOCALE_PROC,1,1)^=1;put(s,LOCALE_RELEASE,1);
            assert(advance(s,0)==JN_PREPARED_CODE_CHANGED && get(s,LOCALE_COUNT)==1);
        } else if(action==2) {
            uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.ip,1,4,&old));
            assert(advance(s,0)==JN_PREPARED_ACCESS);
        }
        dispose_session(s,win);
    }
    /* Accepted but not-yet-entered callback owns its buffer until cancellation. */
    JNPreparedWin32 *win;JNPreparedSession *s=make(&win);JNPreparedBackend b=jn_prepared_win32_backend(win);
    s->cpu.reg[1]=LOCALE_PROC;s->cpu.reg[2]=0;s->cpu.reg[8]=0;s->cpu.reg[9]=0;
    assert(b.invoke(b.context,&s->cpu,JN_PREPARED_KERNEL32_BASE+0x1380) && s->context.callbacks_queued && buffers(win)==1);
    JNPreparedWin32 *other;JNPreparedSession *foreign=make(&other);
    assert(!b.invoke(b.context,&foreign->cpu,JN_PREPARED_KERNEL32_BASE+0x1380) && buffers(win)==1 && !buffers(other));
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(win,&services));
    assert(!services.backend.accepts(services.backend.context,JN_PREPARED_KERNEL32_BASE+0x1380));
    const void *image=b.memory(b.context,JN_PREPARED_KERNEL32_BASE,JN_PREPARED_KERNEL32_BYTES,0);assert(image);
    FILE *file=fopen(argv[1],"wb");assert(file && fwrite(image,1,JN_PREPARED_KERNEL32_BYTES,file)==JN_PREPARED_KERNEL32_BYTES && !fclose(file));
    dispose_session(s,win);dispose_session(foreign,other);
    printf("{\"sdkFlagAndEarlyStopCases\":%zu,\"full1001NamesFlagsAndOrderMatchIndependentDigest\":true,\"importedAndResolvedCalls\":true,\"nestedMutableBufferIsolation\":true,\"lowDwordFalseStops\":true,\"producerLimitsAndFailures\":true,\"cancelQueuedAndActiveCleanup\":true,\"realGuestExitAndNestedLimitCleanup\":true,\"changedAndNxCodeRejected\":true,\"foreignBackendAndWorkerRejected\":true,\"liveTelegram\":false,\"phoneUsed\":false,\"gameplay\":false}\n",sizeof(expected_locales)/sizeof(*expected_locales));
}

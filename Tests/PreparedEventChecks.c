#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static unsigned rejected,cases;
static JNPreparedSession *make(JNPreparedWin32 **owner) {
    *owner=jn_prepared_win32_create();assert(*owner);
    JNPreparedBackend backend=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    assert(s && !status);return s;
}
static uint32_t *last_error(JNPreparedSession *s) {
    uint8_t *p=jn_prepared_memory(&s->cpu,s->cpu.gs_base+0x68,4,1);assert(p);return (uint32_t *)p;
}
static int call(JNPreparedSession *s,JNPreparedWin32 *owner,const char *name,uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    uint64_t token=0;assert(!jn_prepared_win32_resolve_import(owner,"kernel32.dll",name,&token));
    s->cpu.reg[0]=0xfacefeed;s->cpu.reg[1]=a;s->cpu.reg[2]=b;s->cpu.reg[8]=c;s->cpu.reg[9]=d;
    return invoke(owner,&s->cpu,token);
}
static uint64_t ok(JNPreparedSession *s,JNPreparedWin32 *o,const char *name,uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    assert(call(s,o,name,a,b,c,d));cases++;return s->cpu.reg[0];
}
static void reject(JNPreparedSession *s,JNPreparedWin32 *o,const char *name,uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    uint64_t token=0;assert(!jn_prepared_win32_resolve_import(o,"kernel32.dll",name,&token));
    s->cpu.reg[0]=0xfacefeed;s->cpu.reg[1]=a;s->cpu.reg[2]=b;s->cpu.reg[8]=c;s->cpu.reg[9]=d;
    JNPreparedCPU saved=s->cpu;Event events[32];memcpy(events,o->events,sizeof(events));
    uint32_t serial=o->event_serial,error;const uint8_t *ep=jn_prepared_memory(&s->cpu,s->cpu.gs_base+0x68,4,0);assert(ep);memcpy(&error,ep,4);
    assert(!invoke(o,&s->cpu,token));assert(!memcmp(&saved,&s->cpu,sizeof(saved)));
    assert(o->event_serial==serial && !memcmp(events,o->events,sizeof(events)) && !memcmp(ep,&error,4));rejected++;
}
int main(void) {
    JNPreparedWin32 *o;JNPreparedSession *s=make(&o);
    JNPreparedResult result={0};int status;
    do { status=jn_prepared_session_step(s,1000,&result); }while(status==JN_PREPARED_BUDGET);
    assert(!status && result.exited && !result.exit_code);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(o);
    s=make(&o);*last_error(s)=0x1234;
    uint64_t h=ok(s,o,"CreateEventExW",0,0,UINT64_C(0x123400000002),UINT64_C(0x5678001f0003));
    assert(h && !*last_error(s));*last_error(s)=0x1234;
    assert(!ok(s,o,"WaitForSingleObject",h,UINT32_MAX,0,0) && *last_error(s)==0x1234);
    assert(ok(s,o,"WaitForSingleObject",h,0,0,0)==258);
    reject(s,o,"WaitForSingleObject",h,1,0,0);reject(s,o,"WaitForSingleObject",h,UINT32_MAX,0,0);
    assert(ok(s,o,"SetEvent",h,0,0,0));reject(s,o,"WaitForSingleObjectEx",h,0,1,0);
    assert(!ok(s,o,"WaitForSingleObjectEx",h,0,UINT64_C(0x123400000000),0));
    assert(ok(s,o,"WaitForSingleObject",h,UINT64_C(0x123400000000),0,0)==258);
    reject(s,o,"CreateEventExW",1,0,0,0x1f0003);reject(s,o,"CreateEventExW",0,1,0,0x1f0003);
    reject(s,o,"CreateEventExW",0,0,4,0x1f0003);reject(s,o,"CreateEventExW",0,0,0,0x10000000);
    reject(s,o,"CreateEventExW",0,0,0,1);
    uint64_t stale=h;assert(ok(s,o,"CloseHandle",h,0,0,0));
    reject(s,o,"SetEvent",stale,0,0,0);reject(s,o,"ResetEvent",stale,0,0,0);reject(s,o,"CloseHandle",stale,0,0,0);
    const uint32_t access[]={0,2,0x100000,0x100002,0x1f0003};
    for(unsigned i=0;i<5;i++) {
        h=ok(s,o,"CreateEventExW",0,0,3,access[i]);assert(h && h!=stale);
        if(access[i]&2) { assert(ok(s,o,"ResetEvent",h,0,0,0));assert(ok(s,o,"SetEvent",h,0,0,0)); }
        else { assert(!ok(s,o,"ResetEvent",h,0,0,0) && *last_error(s)==5);assert(!ok(s,o,"SetEvent",h,0,0,0) && *last_error(s)==5); }
        if(access[i]&0x100000) { assert(!ok(s,o,"WaitForSingleObject",h,0,0,0));assert(!ok(s,o,"WaitForSingleObject",h,0,0,0)); }
        else assert(ok(s,o,"WaitForSingleObject",h,0,0,0)==UINT32_MAX && *last_error(s)==5);
        assert(ok(s,o,"CloseHandle",h,0,0,0));
    }
    /* Four-argument creation must never read a nonexistent stack argument. */
    uint64_t rsp=s->cpu.reg[4];s->cpu.reg[4]=STACK_BASE+STACK_SIZE-8;
    h=ok(s,o,"CreateEventExW",0,0,0,0x1f0003);assert(h && ok(s,o,"CloseHandle",h,0,0,0));s->cpu.reg[4]=rsp;
    uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.gs_base+0x68,4,2,&old));
    reject(s,o,"CreateEventExW",0,0,0,0x1f0003);
    assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.gs_base+0x68,4,old,&old));
    uint64_t handles[32];for(unsigned i=0;i<32;i++) { handles[i]=ok(s,o,"CreateEventExW",0,0,i%4,0x1f0003);assert(handles[i]); }
    assert(!ok(s,o,"CreateEventExW",0,0,0,0x1f0003) && *last_error(s)==8);
    for(unsigned i=0;i<32;i++)assert(ok(s,o,"CloseHandle",handles[i],0,0,0));
    JNPreparedWin32 *foreign;JNPreparedSession *other=make(&foreign);
    h=ok(s,o,"CreateEventExW",0,0,2,0x1f0003);
    reject(other,foreign,"WaitForSingleObject",h,0,0,0);
    assert(!ok(s,o,"WaitForSingleObject",h,0,0,0));assert(ok(s,o,"CloseHandle",h,0,0,0));
    /* Owned final fault injection verifies saturation without wrapping IDs. */
    o->event_serial=65535;assert(!ok(s,o,"CreateEventExW",0,0,0,0x1f0003) && *last_error(s)==8 && o->event_serial==65535);
    assert(!jn_prepared_session_release(other));jn_prepared_win32_destroy(foreign);
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(o);
    printf("{\"sdkEventProgramExitedNormally\":true,\"actualAutoManualResetAndAccess\":true,\"semaphoreCoexistence\":true,\"handledCases\":%u,\"rejectedWithoutEventMutation\":%u,\"blockingWaitImplemented\":false,\"originalGamePlayed\":false}\n",cases,rejected);
}

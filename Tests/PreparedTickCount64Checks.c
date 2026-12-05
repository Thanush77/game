#include "../jsnow/Windows/PreparedPE.c"
#include <time.h>
static unsigned clock_mode;
static int controlled_clock(clockid_t id,struct timespec *out) {
    if(!clock_mode)return clock_gettime(id,out);
    if(clock_mode==1)return -1;
    *out=(struct timespec){4294967,296000000};
    if(clock_mode==2)out->tv_nsec=-1;
    if(clock_mode==3)out->tv_sec=-1;
    if(clock_mode==4)out->tv_sec=INT64_MAX;
    return 0;
}
#define clock_gettime controlled_clock
#include "../jsnow/Windows/PreparedWin32.c"
#undef clock_gettime
#include <assert.h>
#include <stdio.h>
static uint64_t host_ms(void) {
    struct timespec t;assert(!clock_gettime(CLOCK_MONOTONIC_RAW,&t));return (uint64_t)t.tv_sec*1000+(uint64_t)t.tv_nsec/1000000;
}
int main(void) {
    JNPreparedWin32 *o=jn_prepared_win32_create();assert(o);JNPreparedBackend backend=jn_prepared_win32_backend(o);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);
    JNPreparedResult result={0};do { status=jn_prepared_session_step(s,1000,&result); }while(status==JN_PREPARED_BUDGET);
    assert(!status && result.exited && !result.exit_code);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(o);
    o=jn_prepared_win32_create();backend=jn_prepared_win32_backend(o);
    s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);
    uint64_t token=0;assert(!jn_prepared_win32_resolve_import(o,"kernel32.dll","GetTickCount64",&token));
    uint8_t *ep=jn_prepared_memory(&s->cpu,s->cpu.gs_base+0x68,4,1);assert(ep);uint32_t error=0x87654321;memcpy(ep,&error,4);
    for(unsigned i=0;i<16;i++)s->cpu.reg[i]=0x1234567800000000+i;
    JNPreparedCPU before=s->cpu;uint64_t low=host_ms();assert(invoke(o,&s->cpu,token));uint64_t high=host_ms();
    assert(s->cpu.reg[0]>=low && s->cpu.reg[0]<=high);uint64_t answer=s->cpu.reg[0];
    s->cpu.reg[0]=before.reg[0];assert(!memcmp(&before,&s->cpu,sizeof(before)));s->cpu.reg[0]=answer;
    assert(!memcmp(ep,&error,4));
    const struct timespec cases[]={{0,0},{0,999999999},{1,0},{4294967,295000000},{4294967,296000000},
        {INT64_C(18446744073709551),615000000}};
    const uint64_t expected[]={0,999,1000,UINT64_C(4294967295),UINT64_C(4294967296),UINT64_MAX};
    for(unsigned i=0;i<sizeof(cases)/sizeof(cases[0]);i++) {
        uint64_t value=0;assert(boot_milliseconds64(cases+i,&value) && value==expected[i]);
    }
    const struct timespec bad[]={{-1,0},{0,-1},{0,1000000000},{INT64_MAX,0},{INT64_C(18446744073709551),616000000}};
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++) {
        uint64_t value=0xfeed;assert(!boot_milliseconds64(bad+i,&value) && value==0xfeed);
    }
    clock_mode=5;s->cpu.reg[0]=UINT64_MAX;assert(invoke(o,&s->cpu,token) && s->cpu.reg[0]==UINT64_C(4294967296));
    for(clock_mode=1;clock_mode<=4;clock_mode++) {
        s->cpu.reg[0]=0xfacefeed;before=s->cpu;assert(!invoke(o,&s->cpu,token));
        assert(!memcmp(&before,&s->cpu,sizeof(before)) && s->result.status==JN_PREPARED_UNSUPPORTED && s->result.stop_target==token);
        assert(!memcmp(ep,&error,4));(void)jn_prepared_stop(&s->cpu,JN_PREPARED_OK,0); /* Owned terminal fixture only. */
    }
    clock_mode=0;assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(o);
    puts("{\"sdkProgramDirectAndResolvedClockExecuted\":true,\"actualBootClockBracketed\":true,\"full64BitsAnd32BitRollover\":true,\"conversionBoundaryCases\":6,\"conversionRejections\":5,\"clockFailureRejections\":4,\"registersFlagsLastErrorPreserved\":true,\"gameplay\":false}");
}

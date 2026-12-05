#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static uint32_t host_ms(void){struct timespec t;uint32_t v;assert(!clock_gettime(CLOCK_MONOTONIC_RAW,&t));assert(multimedia_milliseconds(&t,&v));return v;}
static uint64_t timer_token(void){
    for(size_t i=0;i<jn_prepared_import_count;i++)
        if(!strcmp(jn_prepared_imports[i].library,"winmm.dll")&&!strcmp(jn_prepared_imports[i].name,"timeGetTime"))return UINT64_C(0x7fff00000000)+jn_prepared_imports[i].function;
    assert(0);return 0;
}
int main(void){
    unsigned converted=0,invalid=0;const uint64_t values[]={0,999999,1000000,UINT64_C(4294967295)*1000000,UINT64_C(4294967296)*1000000,UINT64_C(4294967297)*1000000,UINT64_MAX};
    for(unsigned i=0;i<sizeof(values)/sizeof(values[0]);i++){
        struct timespec t={(time_t)(values[i]/1000000000),(long)(values[i]%1000000000)};uint32_t v=123;
        assert(multimedia_milliseconds(&t,&v)&&v==(uint32_t)(values[i]/1000000));converted++;
    }
    const struct timespec bad[]={{-1,0},{0,-1},{0,1000000000}};
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++){uint32_t v=123;assert(!multimedia_milliseconds(&bad[i],&v)&&v==123);invalid++;}
    uint32_t prior=0;
    for(unsigned pass=0;pass<2;pass++){
        JNPreparedWin32 *w=jn_prepared_win32_create();assert(w);JNPreparedBackend backend=jn_prepared_win32_backend(w);int status;
        JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s&&!status);
        uint32_t error=0x12345678;uint8_t *ep=jn_prepared_memory(&s->cpu,s->cpu.gs_base+0x68,4,1);assert(ep);memcpy(ep,&error,4);
        uint32_t begin=host_ms();JNPreparedResult result={0};
        for(unsigned step=0;step<1000;step++){
            status=jn_prepared_session_step(s,127,&result);assert(!result.interpreter_instructions);
            if(result.exited)break;assert(status==JN_PREPARED_OK||status==JN_PREPARED_BUDGET);
        }
        assert(!status&&result.exited&&!result.exit_code);
        uint32_t finish=host_ms(),a,b;
        uint8_t *ap=jn_prepared_memory(&s->cpu,CLOCK_BEFORE,4,0),*bp=jn_prepared_memory(&s->cpu,CLOCK_AFTER,4,0);assert(ap&&bp);memcpy(&a,ap,4);memcpy(&b,bp,4);
        assert((uint32_t)(a-begin)<=(uint32_t)(b-begin)&&(uint32_t)(b-begin)<=(uint32_t)(finish-begin));
        if(pass)assert((uint32_t)(a-prior)<10000);prior=b;
        uint64_t token=timer_token();assert(backend.accepts(backend.context,token));
        JNPreparedCPU *c=&s->cpu;c->reg[0]=UINT64_MAX;c->reg[1]=UINT64_MAX;c->reg[2]=1;c->reg[8]=2;c->reg[9]=3;
        uint64_t registers[16];memcpy(registers,c->reg,sizeof(registers));uint32_t flags=c->flags;
        begin=host_ms();assert(backend.invoke(backend.context,c,token));finish=host_ms();
        assert(c->reg[0]<=UINT32_MAX&&(uint32_t)(c->reg[0]-begin)<=(uint32_t)(finish-begin));
        for(unsigned j=1;j<16;j++)assert(c->reg[j]==registers[j]);assert(c->flags==flags);
        uint32_t after_error;memcpy(&after_error,ep,4);assert(after_error==error);
        assert(!backend.accepts(backend.context,UINT64_C(0xdeadbeef)));
        uint64_t saved=c->reg[0];assert(!backend.invoke(backend.context,c,UINT64_C(0xdeadbeef))&&c->reg[0]==saved);
        jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(w);
    }
    printf("{\"conversionCases\":%u,\"invalidTimespecCases\":%u,\"sdkImportedSessions\":2,\"realClockBracketChecked\":true,\"uint32WrapChecked\":true,\"registersFlagsLastErrorPreserved\":true,\"gameplay\":false}\n",converted,invalid);
}

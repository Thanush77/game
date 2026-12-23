#define JN_DATE_ALLOC jn_test_date_alloc
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static unsigned allocations,fail_allocation,clock_calls,clock_mode;
void *jn_test_date_alloc(size_t n) { allocations++;return fail_allocation==allocations?NULL:malloc(n); }
static int clock_source(void *opaque,uint16_t f[8]) {
    assert(opaque==&clock_calls);clock_calls++;
    uint16_t actual[8]={2002,10,65535,23,65535,65535,65535,65535};memcpy(f,actual,sizeof(actual));
    if(clock_mode==1)return 0;if(clock_mode==2)f[0]=0;return 1;
}
static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static void put(JNPreparedSession *s,uint64_t address,uint64_t value) { memcpy(checked(s,address,8,1),&value,8); }
static uint64_t get(JNPreparedSession *s,uint64_t address) { uint64_t value;memcpy(&value,checked(s,address,8,0),8);return value; }
static size_t ulen(const uint16_t *s) { size_t n=0;while(s[n])n++;return n; }
static void text(JNPreparedSession *s,uint64_t address,const uint16_t *str) { memcpy(checked(s,address,(ulen(str)+1)*2,1),str,(ulen(str)+1)*2); }
static JNPreparedSession *make(JNPreparedWin32 **win,int environment,int defaults) {
    allocations=fail_allocation=clock_calls=clock_mode=0;
    *win=jn_prepared_win32_create();assert(*win);
    if(environment)assert(jn_prepared_win32_configure_date_environment(*win,environment==1?clock_source:NULL,environment==1?&clock_calls:NULL));
    if(defaults)assert(jn_prepared_win32_configure_locales(*win,"en-US","en-GB"));
    JNPreparedBackend backend=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s&&!status);
    put(s,DATE_LOCALE,DATE_NAME);put(s,DATE_SUPPLIED,DATE_FIELDS);put(s,DATE_PICTURE,DATE_FORMAT);
    put(s,DATE_OUTPUT_POINTER,DATE_OUTPUT);put(s,DATE_CAPACITY,256);
    text(s,DATE_NAME,u"en-US");text(s,DATE_FORMAT,u"yyyy-MM-dd");
    uint16_t f[8]={2002,10,65535,23,65535,65535,65535,65535};memcpy(checked(s,DATE_FIELDS,16,1),f,16);
    uint16_t *out=(uint16_t *)checked(s,DATE_OUTPUT,512,1);for(unsigned i=0;i<256;i++)out[i]=0x55aa;
    uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);return s;
}
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<20000;i++) { JNPreparedResult r;int status=jn_prepared_session_step(s,127,&r);
        assert(!r.interpreter_instructions);if(status!=JN_PREPARED_OK&&status!=JN_PREPARED_BUDGET)return status;
        if(r.exited)return status;
    }assert(0);return -1;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *win) { jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win); }
static void verify(JNPreparedSession *s,JNPreparedWin32 *win,unsigned expected,uint32_t error,const uint16_t *output) {
    int status=run(s);
    if(status)fprintf(stderr,"date SDK status=%d ip=%llx target=%llx\n",status,(unsigned long long)s->cpu.ip,(unsigned long long)s->result.stop_target);
    assert(!status&&s->result.exited&&!s->result.exit_code&&get(s,DATE_DONE));
    assert(get(s,DATE_BEFORE)==0x12345678&&get(s,DATE_RESULT)==expected&&get(s,DATE_AFTER)==error);
    if(output) { size_t n=ulen(output)+1;assert(!memcmp(checked(s,DATE_OUTPUT,n*2,0),output,n*2));
        assert(*(uint16_t *)checked(s,DATE_OUTPUT+n*2,2,0)==0x55aa); }
    else if(!expected)for(unsigned i=0;i<256;i++)assert(*(uint16_t *)checked(s,DATE_OUTPUT+2*i,2,0)==0x55aa);
    assert(!jn_prepared_win32_configure_date_environment(win,NULL,NULL));
    assert(!jn_prepared_win32_configure_locales(win,"en-US","en-US"));
}
int main(int argc,char **argv) {
    assert(argc==2);unsigned sdk=0;
    for(unsigned mode=0;mode<2;mode++)for(unsigned kind=0;kind<17;kind++) {
        JNPreparedWin32 *win;JNPreparedSession *s=make(&win,1,1);put(s,DATE_MODE,mode);
        unsigned expected=11;uint32_t error=0x12345678;const uint16_t *wanted=u"2002-10-23";
        if(kind==1) { text(s,DATE_NAME,u"en-GB");put(s,DATE_PICTURE,0);wanted=u"23/10/2002"; }
        if(kind==2) { put(s,DATE_LOCALE,0);put(s,DATE_PICTURE,0);wanted=u"10/23/2002"; }
        if(kind==3) { text(s,DATE_NAME,u"!X-SYS-DEFAULT-LOCALE");put(s,DATE_PICTURE,0);wanted=u"23/10/2002"; }
        if(kind==4) { put(s,DATE_CAPACITY,0);put(s,DATE_OUTPUT_POINTER,0x12345);wanted=NULL; }
        if(kind==5) { put(s,DATE_CAPACITY,10);expected=0;error=122;wanted=NULL; }
        if(kind==6) { put(s,DATE_CALENDAR,UINT64_C(1)<<40);expected=0;error=87;wanted=NULL; }
        if(kind==7) { put(s,DATE_CAPACITY,UINT64_MAX);expected=0;error=87;wanted=NULL; }
        if(kind==8) { put(s,DATE_FLAGS,0x100);expected=0;error=1004;wanted=NULL; }
        if(kind==9) { put(s,DATE_FLAGS,2);expected=0;error=1004;wanted=NULL; }
        if(kind==10) { text(s,DATE_NAME,u"not-a-locale");expected=0;error=87;wanted=NULL; }
        if(kind==11) { uint16_t year=1600;memcpy(checked(s,DATE_FIELDS,2,1),&year,2);expected=0;error=87;wanted=NULL; }
        if(kind==12) { put(s,DATE_SUPPLIED,0); }
        if(kind==13) { put(s,DATE_CAPACITY,11); }
        if(kind==14) { text(s,DATE_FORMAT,u"dddd d MMMM yyyy");expected=26;wanted=u"Wednesday 23 October 2002"; }
        if(kind==15) { text(s,DATE_NAME,u"ru-RU");text(s,DATE_FORMAT,u"d MMMM yyyy");wanted=u"23 октября 2002";expected=(unsigned)ulen(wanted)+1; }
        if(kind==16) { put(s,DATE_PICTURE,0);put(s,DATE_FLAGS,0x80000002);wanted=u"Wednesday, October 23, 2002";expected=(unsigned)ulen(wanted)+1; }
        verify(s,win,expected,error,wanted);assert(clock_calls==(kind==12));
        uint16_t *f=(uint16_t *)checked(s,DATE_FIELDS,16,0);assert(f[2]==65535&&f[4]==65535&&f[7]==65535);
        dispose(s,win);sdk++;
    }
    for(unsigned fail=1;fail<=2;fail++) { JNPreparedWin32 *win;JNPreparedSession *s=make(&win,1,1);
        fail_allocation=fail;verify(s,win,0,8,NULL);assert(allocations==fail);dispose(s,win);sdk++; }
    { JNPreparedWin32 *win;JNPreparedSession *s=make(&win,0,0);put(s,DATE_FLAGS,0x80000000);put(s,DATE_PICTURE,0);
        verify(s,win,11,0x12345678,u"10/23/2002");dispose(s,win);sdk++; }
    unsigned stops=0;
    for(unsigned kind=0;kind<14;kind++) {
        int environment=kind==0?0:kind==3?2:1,defaults=kind==1?0:1;
        JNPreparedWin32 *win;JNPreparedSession *s=make(&win,environment,defaults);int expected=JN_PREPARED_UNSUPPORTED;
        if(kind==1)put(s,DATE_LOCALE,0);
        if(kind==2)text(s,DATE_FORMAT,u"y");
        if(kind==3)put(s,DATE_SUPPLIED,0);
        if(kind==4)text(s,DATE_NAME,u"th-TH");
        if(kind==5) { put(s,DATE_SUPPLIED,0);clock_mode=1; }
        if(kind==6) { put(s,DATE_SUPPLIED,0);clock_mode=2; }
        if(kind==7) { put(s,DATE_PICTURE,0x12345);expected=JN_PREPARED_ACCESS; }
        if(kind==8) { put(s,DATE_SUPPLIED,UINT64_MAX-7);expected=JN_PREPARED_ACCESS; }
        if(kind==9) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,DATE_OUTPUT,1,2,&old));expected=JN_PREPARED_ACCESS; }
        if(kind==10) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,DATE_OUTPUT+4096,1,1,&old));put(s,DATE_OUTPUT_POINTER,DATE_OUTPUT+4092);expected=JN_PREPARED_ACCESS; }
        if(kind==11) { uint16_t *p=(uint16_t *)checked(s,DATE_FORMAT,(JN_DATE_MAX_PICTURE+1)*2,1);
            for(unsigned i=0;i<=JN_DATE_MAX_PICTURE;i++)p[i]='z'; }
        if(kind==12) { put(s,DATE_PICTURE,0);put(s,DATE_FLAGS,4); }
        if(kind==13) { text(s,DATE_FORMAT,u"g"); }
        assert(run(s)==expected&&!get(s,DATE_DONE));
        if(kind!=9)assert(*(uint16_t *)checked(s,DATE_OUTPUT,2,0)==0x55aa);
        dispose(s,win);stops++;
    }
    JNPreparedWin32 *state=jn_prepared_win32_create();assert(state);
    assert(sizeof(jnd_locale_names)/sizeof(*jnd_locale_names)==sizeof(jn_sort_names)/sizeof(*jn_sort_names));
    for(size_t i=0;i<sizeof(jnd_locale_names)/sizeof(*jnd_locale_names);i++) {
        assert(!strcmp(jnd_locale_names[i].name,jn_sort_names[i].name));
        assert(jn_prepared_win32_configure_locales(state,jnd_locale_names[i].name,jnd_locale_names[i].name));
        assert(state->nls.user_locale==jnd_locale_names[i].row&&state->nls.user==jn_sort_names[i].sort);
    }
    assert(jn_prepared_win32_configure_locales(state,"en-US","en-GB"));
    assert(state->nls.user==state->nls.system&&state->nls.user_locale!=state->nls.system_locale);
    unsigned before=state->nls.user_locale;assert(!jn_prepared_win32_configure_locales(state,"en-GB","bad-locale")&&state->nls.user_locale==before);
    assert(jn_prepared_win32_configure_date_environment(state,clock_source,&clock_calls));
    assert(!jn_prepared_win32_configure_date_environment(state,NULL,&clock_calls)&&state->date.clock==clock_source);
    FILE *f=fopen(argv[1],"wb");assert(f&&fwrite(state->kernel32_image,1,JN_PREPARED_KERNEL32_BYTES,f)==JN_PREPARED_KERNEL32_BYTES&&!fclose(f));jn_prepared_win32_destroy(state);
    printf("{\"sdkImportedAndResolvedCases\":%u,\"explicitRejectedCases\":%u,\"all1127LocaleMappingsPreserved\":true,\"actualLocaleDistinctFromSharedSort\":true,\"sevenArgumentsAndFullReservedPointer\":true,\"clockSnapshotAndMissingPolicyStops\":true,\"allocationFailureAndOutputGuards\":true,\"configurationAtomicAndImmutableAfterCalls\":true,\"gameplay\":false,\"phoneUsed\":false}\n",sdk,stops);
}

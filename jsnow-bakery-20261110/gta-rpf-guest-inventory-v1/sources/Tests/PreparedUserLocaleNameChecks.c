#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include "UserLocaleOracle.h"
#include <assert.h>
#include <stdio.h>
static const char *current_profile;
static uint8_t *checked(JNPreparedSession *s,uint64_t a,size_t n,int w) {
    uint8_t *p=jn_prepared_memory(&s->cpu,a,n,w);assert(p);return p;
}
static void put(JNPreparedSession *s,uint64_t a,uint64_t v) { memcpy(checked(s,a,8,1),&v,8); }
static uint64_t get(JNPreparedSession *s,uint64_t a) { uint64_t v;memcpy(&v,checked(s,a,8,0),8);return v; }
static JNPreparedSession *make(JNPreparedWin32 **win,const char *name,unsigned mode) {
    current_profile=name;
    *win=jn_prepared_win32_create();assert(*win);
    if(name) {
        assert(jn_prepared_win32_configure_locales(*win,name,"tr-TR"));
        unsigned row=(*win)->nls.user_locale;int canonical=(*win)->user_locale_name_canonical;
        assert(!jn_prepared_win32_configure_locales(*win,"not-a-locale","en-US"));
        assert(!jn_prepared_win32_configure_locales(*win,"en-US","not-a-locale"));
        assert((*win)->nls.user_locale==row&&(*win)->user_locale_name_canonical==canonical);
    }
    JNPreparedBackend b=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);assert(s&&!status);
    put(s,USER_NAME_MODE,mode);put(s,USER_NAME_OUTPUT_POINTER,USER_NAME_OUTPUT);put(s,USER_NAME_CAPACITY,85);
    uint16_t *out=(uint16_t *)checked(s,USER_NAME_OUTPUT,8192,1);for(unsigned i=0;i<4096;i++)out[i]=0x55aa;
    uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);return s;
}
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<20000;i++) { JNPreparedResult r;int status=jn_prepared_session_step(s,127,&r);assert(!r.interpreter_instructions);
        if(status!=JN_PREPARED_OK&&status!=JN_PREPARED_BUDGET)return status;if(r.exited)return status;
    }assert(0);return -1;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *w) {
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(w);
}
static void unchanged(JNPreparedSession *s) {
    const uint16_t *out=(const uint16_t *)checked(s,USER_NAME_OUTPUT,4096,0);
    for(unsigned i=0;i<2048;i++)assert(out[i]==0x55aa);
}
static void verify(JNPreparedSession *s,JNPreparedWin32 *w,unsigned count,unsigned error,const uint16_t *wanted) {
    int status=run(s);if(status)fprintf(stderr,"user-name SDK profile=%s row=%u canonical=%d status=%d ip=%llx target=%llx capacity=%llu\n",current_profile?current_profile:"<unconfigured>",w->nls.user_locale,w->user_locale_name_canonical,status,(unsigned long long)s->cpu.ip,(unsigned long long)s->result.stop_target,(unsigned long long)get(s,USER_NAME_CAPACITY));
    assert(!status&&s->result.exited&&!s->result.exit_code&&get(s,USER_NAME_DONE));
    assert(get(s,USER_NAME_BEFORE)==0x12345678&&get(s,USER_NAME_RESULT)==count&&get(s,USER_NAME_AFTER)==error);
    if(count) { assert(!memcmp(checked(s,USER_NAME_OUTPUT,count*2,0),wanted,count*2));
        for(unsigned i=count;i<2048;i++)assert(*(uint16_t *)checked(s,USER_NAME_OUTPUT+2*i,2,0)==0x55aa);
    } else unchanged(s);
    assert(!jn_prepared_win32_configure_locales(w,"en-GB","en-US"));
}
static int rejection(JNPreparedSession *s,unsigned kind) {
    int expected=JN_PREPARED_UNSUPPORTED;
    if(kind==1)put(s,USER_NAME_CAPACITY,0);
    if(kind==2)put(s,USER_NAME_CAPACITY,UINT64_MAX);
    if(kind==3) { put(s,USER_NAME_CAPACITY,UINT64_C(0x1234567880000000));put(s,USER_NAME_OUTPUT_POINTER,0); }
    if(kind==6) { put(s,USER_NAME_OUTPUT_POINTER,UINT64_C(0x100000000)+USER_NAME_OUTPUT);expected=JN_PREPARED_ACCESS; }
    if(kind==7) { put(s,USER_NAME_OUTPUT_POINTER,UINT64_MAX-3);expected=JN_PREPARED_ACCESS; }
    if(kind==8) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,USER_NAME_OUTPUT,1,2,&old));expected=JN_PREPARED_ACCESS; }
    if(kind==9) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,USER_NAME_OUTPUT+4096,1,1,&old));put(s,USER_NAME_OUTPUT_POINTER,USER_NAME_OUTPUT+4092);expected=JN_PREPARED_ACCESS; }
    return expected;
}
int main(int argc,char **argv) {
    assert(argc==2);unsigned sdk=0,rows=0,stops=0;
    /* Independent raw NLS canonical names, not generated runtime records. Each
     * row goes through both imported and real GetProcAddress-resolved SDK calls. */
    for(size_t i=0;i<sizeof(user_locale_oracle)/sizeof(user_locale_oracle[0]);i++) {
        const struct user_locale_case *v=user_locale_oracle+i;
        for(unsigned mode=0;mode<2;mode++) {
            JNPreparedWin32 *w;JNPreparedSession *s=make(&w,v->name,mode);
            put(s,USER_NAME_CAPACITY,v->units);verify(s,w,v->units,0x12345678,v->value);dispose(s,w);sdk++;
        }rows++;
    }
    for(unsigned mode=0;mode<2;mode++)for(unsigned kind=0;kind<8;kind++) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,kind==0?"EN_us":"en-GB",mode);
        unsigned count=6,error=0x12345678;const uint16_t *wanted=kind==0?u"en-US":u"en-GB";
        if(kind==1)put(s,USER_NAME_CAPACITY,UINT64_C(0x1234567800000006));
        if(kind==2)put(s,USER_NAME_CAPACITY,0x7fffffff);
        if(kind==3) { put(s,USER_NAME_CAPACITY,5);count=0;error=122;wanted=NULL; }
        if(kind==4) { put(s,USER_NAME_OUTPUT_POINTER,0);count=0;error=122;wanted=NULL; }
        if(kind==5) { assert(jn_prepared_win32_configure_locales(w,"tr-TR","en-US"));wanted=u"tr-TR"; }
        if(kind==6) { assert(jn_prepared_win32_configure_locales(w,"en","en-US"));wanted=u"en";count=3; }
        if(kind==7) { assert(jn_prepared_win32_configure_locales(w,"","en-US"));wanted=u"";count=1; }
        verify(s,w,count,error,wanted);dispose(s,w);sdk++;
    }
    for(unsigned mode=0;mode<2;mode++)for(unsigned kind=0;kind<10;kind++) {
        const char *name=kind==0?NULL:kind==4?"de-DE_phoneb":kind==5?"zh-Hans-CN":"en-US";
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,name,mode);int expected=rejection(s,kind);
        /* Independently check the adapter's precise failure, without continuing
         * that failed session. Both imported and resolved routes must preserve
         * the same precise terminal classification. */
        assert(!jnln_get(w,&s->cpu,get(s,USER_NAME_OUTPUT_POINTER),get(s,USER_NAME_CAPACITY))&&s->result.status==(uint32_t)expected);
        unchanged(s);dispose(s,w);s=make(&w,name,mode);assert(rejection(s,kind)==expected);
        int observed=run(s);
        if(observed!=expected)fprintf(stderr,"user-name rejected kind=%u mode=%u expected=%d actual=%d ip=%llx target=%llx\n",kind,mode,expected,observed,(unsigned long long)s->cpu.ip,(unsigned long long)s->result.stop_target);
        assert(observed==expected&&!get(s,USER_NAME_DONE));unchanged(s);
        uint32_t error;memcpy(&error,checked(s,s->cpu.gs_base+0x68,4,0),4);assert(error==0x12345678);
        dispose(s,w);stops++;
    }
    JNPreparedWin32 *w=jn_prepared_win32_create();assert(w);
    FILE *f=fopen(argv[1],"wb");assert(f&&fwrite(w->kernel32_image,1,JN_PREPARED_KERNEL32_BYTES,f)==JN_PREPARED_KERNEL32_BYTES&&!fclose(f));jn_prepared_win32_destroy(w);
    printf("{\"independentCanonicalProfiles\":%u,\"sdkImportedAndResolvedCases\":%u,\"explicitRejectedCases\":%u,\"actualUserRowNotSharedSort\":true,\"signedCapacityFullPointersAtomicOutput\":true,\"unqualifiedAliasesAndEdgeModesStop\":true,\"directAdapterRejectionsChecked\":20,\"preciseNativeEntryFailuresPreserved\":true,\"gameplay\":false,\"phoneUsed\":false}\n",rows,sdk,stops);
}

#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#include "LocaleInfoOracle.h"
static uint8_t *checked(JNPreparedSession *s,uint64_t a,size_t n,int w) { uint8_t *p=jn_prepared_memory(&s->cpu,a,n,w);assert(p);return p; }
static void put(JNPreparedSession *s,uint64_t a,uint64_t v) { memcpy(checked(s,a,8,1),&v,8); }
static uint64_t get(JNPreparedSession *s,uint64_t a) { uint64_t v;memcpy(&v,checked(s,a,8,0),8);return v; }
static size_t length(const uint16_t *s) { size_t n=0;while(s[n])n++;return n; }
static void text(JNPreparedSession *s,const uint16_t *t) { memcpy(checked(s,INFO_NAME,(length(t)+1)*2,1),t,(length(t)+1)*2); }
static JNPreparedSession *make(JNPreparedWin32 **win,int defaults) {
    *win=jn_prepared_win32_create();assert(*win);
    if(defaults)assert(jn_prepared_win32_configure_locales(*win,"en-US","en-GB"));
    JNPreparedBackend b=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);assert(s&&!status);
    put(s,INFO_LOCALE,INFO_NAME);put(s,INFO_TYPE,0x5c);put(s,INFO_OUTPUT_POINTER,INFO_OUTPUT);put(s,INFO_CAPACITY,256);
    text(s,u"en-US");uint16_t *p=(uint16_t *)checked(s,INFO_OUTPUT,512,1);for(size_t i=0;i<256;i++)p[i]=0x55aa;
    uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);return s;
}
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<20000;i++) { JNPreparedResult r;int status=jn_prepared_session_step(s,127,&r);assert(!r.interpreter_instructions);
        if(status!=JN_PREPARED_OK&&status!=JN_PREPARED_BUDGET)return status;if(r.exited)return status;
    }assert(0);return -1;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *w) { jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(w); }
static void verify(JNPreparedSession *s,unsigned count,unsigned error,const uint16_t *wanted,int query) {
    int status=run(s);if(status)fprintf(stderr,"locale-info status=%d ip=%llx target=%llx\n",status,(unsigned long long)s->cpu.ip,(unsigned long long)s->result.stop_target);
    assert(!status&&s->result.exited&&!s->result.exit_code&&get(s,INFO_DONE));
    assert(get(s,INFO_BEFORE)==0x12345678&&get(s,INFO_RESULT)==count&&get(s,INFO_AFTER)==error);
    if(count&&wanted&&!query) { assert(!memcmp(checked(s,INFO_OUTPUT,count*2,0),wanted,count*2));assert(*(uint16_t *)checked(s,INFO_OUTPUT+count*2,2,0)==0x55aa); }
    else for(unsigned i=0;i<256;i++)assert(*(uint16_t *)checked(s,INFO_OUTPUT+2*i,2,0)==0x55aa);
}
int main(int argc,char **argv) {
    assert(argc==2);unsigned oracle=0;
    /* Independent Python-built expected bytes; no runtime-record access in oracle. */
    for(size_t i=0;i<sizeof(info_oracle)/sizeof(*info_oracle);i++) {
        const struct info_case *c=info_oracle+i;uint16_t out[JN_LI_MAX_UNITS];for(size_t j=0;j<JN_LI_MAX_UNITS;j++)out[j]=0x55aa;
        size_t n=999;assert(!jn_locale_info(c->row,c->type,NULL,0,&n)&&n==c->units);
        assert(!jn_locale_info(c->row,c->type,out,n,&n)&&n==c->units&&!memcmp(out,c->data,n*2)&&out[n]==0x55aa);
        if(n>1) { size_t sentinel=999;out[0]=0x55aa;assert(jn_locale_info(c->row,c->type,out,n-1,&sentinel)==122&&out[0]==0x55aa&&sentinel==999); }
        oracle++;
    }
    /* Native invalid/rejected requests never mutate output/count. */
    const uint32_t rejected[]={0,0x2000005c,0x20000058,0x10000038,0x0800005c,0x0001005c,0x02,0x0e,0x11};
    const unsigned errors[]={1004,1004,1004,50,1004,1004,50,50,50};
    for(size_t i=0;i<sizeof(rejected)/sizeof(*rejected);i++) { uint16_t out[16]={0x55aa};size_t n=999;
        assert(jn_locale_info(273,rejected[i],out,16,&n)==errors[i]&&n==999&&out[0]==0x55aa); }
    { size_t n=999;uint16_t out=0x55aa;assert(jn_locale_info(987,0x5c,&out,1,&n)==87&&n==999&&out==0x55aa);
      assert(jn_locale_info(273,0x5c,NULL,1,&n)==87&&n==999);assert(jn_locale_info(273,0x5c,&out,1,NULL)==87&&out==0x55aa); }
    unsigned sdk=0;
    for(unsigned mode=0;mode<2;mode++)for(unsigned kind=0;kind<31;kind++) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,1);put(s,INFO_MODE,mode);
        unsigned count=6,error=0x12345678;const uint16_t *wanted=u"en-US";int query=0;
        if(kind==1) { text(s,u"en");wanted=u"en";count=3; }
        if(kind==2) { put(s,INFO_TYPE,0x6d);wanted=u"en";count=3; }
        if(kind==3) { text(s,u"en");put(s,INFO_TYPE,0x6d);wanted=u"";count=1; }
        if(kind==4) { text(s,u"en");put(s,INFO_TYPE,0x07);wanted=u"USA";count=4; }
        if(kind==5) { text(s,u"en");put(s,INFO_TYPE,0x03);wanted=u"ENU";count=4; }
        if(kind==6) { text(s,u"en");put(s,INFO_TYPE,1);wanted=u"0409";count=5; }
        if(kind==7) { text(s,u"en");put(s,INFO_TYPE,0x20000001);wanted=u"\x409";count=2; }
        if(kind==8) { text(s,u"en");put(s,INFO_TYPE,0x20000071);wanted=u"\x01";count=2; }
        if(kind==9) { put(s,INFO_LOCALE,0); }
        if(kind==10) { text(s,u"!X-SYS-DEFAULT-LOCALE");wanted=u"en-GB"; }
        if(kind==11) { text(s,u"EN_us"); }
        if(kind==12) { text(s,u"");wanted=u"";count=1; }
        if(kind==13) { put(s,INFO_CAPACITY,0);put(s,INFO_OUTPUT_POINTER,UINT64_MAX);query=1; }
        if(kind==14) { put(s,INFO_CAPACITY,5);count=0;error=122;wanted=NULL; }
        if(kind==15) { put(s,INFO_CAPACITY,UINT64_MAX);count=0;error=87;wanted=NULL; }
        if(kind==16) { put(s,INFO_OUTPUT_POINTER,0);count=0;error=87;wanted=NULL; }
        if(kind==17) { put(s,INFO_TYPE,0x0800005c);count=0;error=1004;wanted=NULL; }
        if(kind==18) { put(s,INFO_TYPE,0x2000005c);count=0;error=1004;wanted=NULL; }
        if(kind==19) { put(s,INFO_TYPE,0x20000058);count=0;error=1004;wanted=NULL; }
        if(kind==20) { text(s,u"dummy");count=0;error=87;wanted=NULL; }
        if(kind==21) { put(s,INFO_TYPE,0x8000000e);wanted=u".";count=2; }
        if(kind==22) { text(s,u"en-GB");put(s,INFO_TYPE,0x80000014);wanted=u"£";count=2; }
        if(kind==23) { put(s,INFO_TYPE,0x8000100c);wanted=u"6";count=2; }
        if(kind==24) { text(s,u"en-GB");put(s,INFO_TYPE,0xa000100c);wanted=u"\0";count=2; }
        if(kind==25) { text(s,u"hi-IN");put(s,INFO_TYPE,0x1004);wanted=u"0";count=2; }
        if(kind==26) { text(s,u"hi-IN");put(s,INFO_TYPE,0x0b);wanted=u"1";count=2; }
        if(kind==27) { text(s,u"hi-IN");put(s,INFO_TYPE,0x1011);wanted=u"2";count=2; }
        if(kind==28) { put(s,INFO_TYPE,0x1012);wanted=u"037";count=4; }
        if(kind==29) { put(s,INFO_TYPE,0x20001004);put(s,INFO_CAPACITY,UINT64_C(0x1234567800000002));wanted=u"\x4e4";count=2; }
        if(kind==30) { put(s,INFO_TYPE,0xc000005c); }
        verify(s,count,error,wanted,query);assert(!jn_prepared_win32_configure_locales(w,"en","en"));dispose(s,w);sdk++;
    }
    for(unsigned mode=0;mode<2;mode++) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,1);put(s,INFO_MODE,mode);put(s,INFO_TYPE,0x58);put(s,INFO_CAPACITY,16);
        const uint16_t font[]={3,0,0,0,0,0,0,0x8000,1,0,0,0x8000,0x19f,0,0,0xdfd7};
        verify(s,16,0x12345678,font,0);dispose(s,w);sdk++;
        s=make(&w,1);put(s,INFO_MODE,mode);put(s,INFO_TYPE,0x20000001);put(s,INFO_CAPACITY,1);verify(s,0,122,NULL,0);dispose(s,w);sdk++;
        s=make(&w,1);put(s,INFO_MODE,mode);put(s,INFO_TYPE,0x58);put(s,INFO_CAPACITY,15);verify(s,0,122,NULL,0);dispose(s,w);sdk++;
    }
    unsigned stops=0;
    for(unsigned kind=0;kind<12;kind++) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,kind!=0);int expected=JN_PREPARED_UNSUPPORTED;
        if(kind==0)put(s,INFO_LOCALE,0);
        if(kind==1)put(s,INFO_TYPE,0x02); /* valid UI-localized display name */
        if(kind==2)put(s,INFO_TYPE,0x0e); /* no generic override profile */
        if(kind==3)put(s,INFO_TYPE,0x10000038);
        if(kind==4)text(s,u"de-DE_phoneb");
        if(kind==5) { put(s,INFO_LOCALE,UINT64_MAX-1);expected=JN_PREPARED_ACCESS; }
        if(kind==6) { put(s,INFO_OUTPUT_POINTER,0x12345);expected=JN_PREPARED_ACCESS; }
        if(kind==7) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,INFO_OUTPUT,1,2,&old));expected=JN_PREPARED_ACCESS; }
        if(kind==8) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,INFO_OUTPUT+4096,1,1,&old));put(s,INFO_OUTPUT_POINTER,INFO_OUTPUT+4092);expected=JN_PREPARED_ACCESS; }
        if(kind==9) { put(s,INFO_TYPE,0x20000001);put(s,INFO_OUTPUT_POINTER,INFO_OUTPUT+4094);uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,INFO_OUTPUT+4096,1,1,&old));expected=JN_PREPARED_ACCESS; }
        if(kind==10) { put(s,INFO_TYPE,0x58);put(s,INFO_OUTPUT_POINTER,INFO_OUTPUT+4080);uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,INFO_OUTPUT+4096,1,1,&old));expected=JN_PREPARED_ACCESS; }
        if(kind==11) { put(s,INFO_TYPE,0x7b); } /* sort-locale selection unqualified */
        assert(run(s)==expected&&!get(s,INFO_DONE));
        assert(*(uint16_t *)checked(s,INFO_OUTPUT,2,0)==0x55aa);
        if(kind>=8&&kind<=10)for(unsigned i=0;i<8;i++)assert(*(uint16_t *)checked(s,INFO_OUTPUT+4080+2*i,2,0)==(uint16_t)0);
        dispose(s,w);stops++;
    }
    JNPreparedWin32 *w=jn_prepared_win32_create();assert(w);FILE *f=fopen(argv[1],"wb");assert(f&&fwrite(w->kernel32_image,1,JN_PREPARED_KERNEL32_BYTES,f)==JN_PREPARED_KERNEL32_BYTES&&!fclose(f));jn_prepared_win32_destroy(w);
    printf("{\"independentPinnedPayloadCases\":%u,\"sdkImportedAndResolvedCases\":%u,\"explicitRejectedCases\":%u,\"nativeErrorsLeaveOutputsUntouched\":true,\"textNumberBlobCountsAndExactBytes\":true,\"neutralAndUnicodeOnlyTransformations\":true,\"signedCapacityAndIgnoredQueryPointer\":true,\"guardedAtomicWrites\":true,\"gameplay\":false,\"phoneUsed\":false}\n",oracle,sdk,stops);
}

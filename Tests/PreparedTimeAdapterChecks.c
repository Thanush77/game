#define JN_TIME_ALLOC jn_test_time_alloc
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static unsigned allocations,fail_allocation,clock_calls,clock_mode;
void *jn_test_time_alloc(size_t n) { allocations++;return fail_allocation==allocations?NULL:malloc(n); }
static int clock_source(void *opaque,uint16_t f[8]) {
    assert(opaque==&clock_calls);clock_calls++;
    uint16_t reference[8]={65535,65535,65535,65535,13,5,3,22};memcpy(f,reference,sizeof(reference));
    if(clock_mode==1)return 0;if(clock_mode==2)f[4]=24;return 1;
}
static uint8_t *checked(JNPreparedSession *s,uint64_t a,size_t bytes,int w) { uint8_t *p=jn_prepared_memory(&s->cpu,a,bytes,w);assert(p);return p; }
static void put(JNPreparedSession *s,uint64_t a,uint64_t v) { memcpy(checked(s,a,8,1),&v,8); }
static uint64_t get(JNPreparedSession *s,uint64_t a) { uint64_t v;memcpy(&v,checked(s,a,8,0),8);return v; }
static size_t length(const uint16_t *s) { size_t n=0;while(s[n])n++;return n; }
static void text(JNPreparedSession *s,uint64_t a,const uint16_t *v) { memcpy(checked(s,a,(length(v)+1)*2,1),v,(length(v)+1)*2); }
static JNPreparedSession *make(JNPreparedWin32 **win,int environment,int defaults) {
    allocations=fail_allocation=clock_calls=clock_mode=0;*win=jn_prepared_win32_create();assert(*win);
    if(environment)assert(jn_prepared_win32_configure_time_environment(*win,environment==1?clock_source:NULL,environment==1?&clock_calls:NULL));
    if(defaults)assert(jn_prepared_win32_configure_locales(*win,"en-US","en-GB"));
    JNPreparedBackend b=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);assert(s&&!status);
    put(s,TIME_LOCALE,TIME_NAME);put(s,TIME_SUPPLIED,TIME_FIELDS);put(s,TIME_PICTURE,TIME_FORMAT);put(s,TIME_OUTPUT_POINTER,TIME_OUTPUT);put(s,TIME_CAPACITY,256);
    text(s,TIME_NAME,u"en-US");text(s,TIME_FORMAT,u"HH:mm:ss");
    uint16_t f[8]={65535,65535,65535,65535,13,5,3,22};memcpy(checked(s,TIME_FIELDS,16,1),f,16);
    uint16_t *out=(uint16_t *)checked(s,TIME_OUTPUT,512,1);for(unsigned i=0;i<256;i++)out[i]=0x55aa;
    uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);return s;
}
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<20000;i++) { JNPreparedResult r;int status=jn_prepared_session_step(s,127,&r);assert(!r.interpreter_instructions);
        if(status!=JN_PREPARED_OK&&status!=JN_PREPARED_BUDGET)return status;if(r.exited)return status;
    }assert(0);return -1;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *w) { jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(w); }
static void verify(JNPreparedSession *s,JNPreparedWin32 *w,unsigned count,unsigned error,const uint16_t *wanted,int query) {
    int status=run(s);if(status)fprintf(stderr,"time SDK status=%d ip=%llx target=%llx\n",status,(unsigned long long)s->cpu.ip,(unsigned long long)s->result.stop_target);
    assert(!status&&s->result.exited&&!s->result.exit_code&&get(s,TIME_DONE));
    assert(get(s,TIME_BEFORE)==0x12345678&&get(s,TIME_RESULT)==count&&get(s,TIME_AFTER)==error);
    if(count&&wanted&&!query) { assert(!memcmp(checked(s,TIME_OUTPUT,count*2,0),wanted,count*2));assert(*(uint16_t *)checked(s,TIME_OUTPUT+count*2,2,0)==0x55aa); }
    else for(unsigned i=0;i<256;i++)assert(*(uint16_t *)checked(s,TIME_OUTPUT+2*i,2,0)==0x55aa);
    assert(!jn_prepared_win32_configure_time_environment(w,NULL,NULL));
}
int main(int argc,char **argv) {
    assert(argc==2);unsigned sdk=0;
    for(unsigned mode=0;mode<2;mode++)for(unsigned kind=0;kind<29;kind++) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,1,1);put(s,TIME_MODE,mode);
        unsigned count=9,error=0x12345678;const uint16_t *wanted=u"13:05:03";int query=0;
        if(kind==1) { put(s,TIME_PICTURE,0);wanted=u"1:05:03 PM"; }
        if(kind==2) { text(s,TIME_NAME,u"en-GB");put(s,TIME_PICTURE,0); }
        if(kind==3) { put(s,TIME_LOCALE,0);put(s,TIME_PICTURE,0);wanted=u"1:05:03 PM"; }
        if(kind==4) { text(s,TIME_NAME,u"!X-SYS-DEFAULT-LOCALE");put(s,TIME_PICTURE,0); }
        if(kind==5) { put(s,TIME_SUPPLIED,0); }
        if(kind==6) { put(s,TIME_CAPACITY,0);put(s,TIME_OUTPUT_POINTER,UINT64_MAX);query=1; }
        if(kind==7) { put(s,TIME_CAPACITY,8);count=0;error=122;wanted=NULL; }
        if(kind==8) { put(s,TIME_CAPACITY,UINT64_MAX);count=0;error=87;wanted=NULL; }
        if(kind==9) { put(s,TIME_FLAGS,0x10);count=0;error=1004;wanted=NULL; }
        if(kind==10) { put(s,TIME_FLAGS,0x80000000);count=0;error=1004;wanted=NULL; }
        if(kind==11) { text(s,TIME_NAME,u"bad-locale");count=0;error=87;wanted=NULL; }
        if(kind>=12&&kind<=15) { uint16_t invalid=kind==12?24:kind==15?1000:60;memcpy(checked(s,TIME_FIELDS+8+2*(kind-12),2,1),&invalid,2);
            text(s,TIME_FORMAT,u"");put(s,TIME_FLAGS,7);count=0;error=87;wanted=NULL; }
        if(kind==16) { put(s,TIME_CAPACITY,9); }
        if(kind==17) { put(s,TIME_CAPACITY,UINT64_C(0x1234567800000009)); }
        if(kind==18) { text(s,TIME_FORMAT,u"h:m:s tt");put(s,TIME_FLAGS,8);wanted=u"13:5:3 PM"; }
        if(kind==19) { text(s,TIME_FORMAT,u"h:m:s tt");put(s,TIME_FLAGS,2);wanted=u"1:5 PM"; }
        if(kind==20) { text(s,TIME_FORMAT,u"h1t2tt3m");put(s,TIME_FLAGS,4);wanted=u"15"; }
        if(kind==21) { text(s,TIME_NAME,u"ja-JP");text(s,TIME_FORMAT,u"t/tt");wanted=u"午/午後"; }
        if(kind==22) { text(s,TIME_FORMAT,u"'abc''bar' HH");wanted=u"abc'bar 13"; }
        if(kind==23) { text(s,TIME_FORMAT,u"");wanted=u""; }
        if(kind==24) { uint16_t *p=(uint16_t *)checked(s,TIME_FORMAT,JN_TIME_MAX_PICTURE*2+2,1);
            for(unsigned i=0;i<JN_TIME_MAX_PICTURE-2;i++)p[i]='z';p[JN_TIME_MAX_PICTURE-2]='t';p[JN_TIME_MAX_PICTURE-1]='t';p[JN_TIME_MAX_PICTURE]=0;
            put(s,TIME_FLAGS,4);put(s,TIME_CAPACITY,1);wanted=u""; }
        if(kind==25) { put(s,TIME_OUTPUT_POINTER,0);count=0;error=87;wanted=NULL; }
        if(kind==26) { put(s,TIME_FLAGS,0x40000000); }
        if(kind==27) { put(s,TIME_PICTURE,0);put(s,TIME_FLAGS,0x80000002);wanted=u"1:05 PM"; }
        if(kind==28) { put(s,TIME_PICTURE,0);put(s,TIME_FLAGS,0x80000009);wanted=u"13 PM"; }
        if(wanted)count=(unsigned)length(wanted)+1;
        verify(s,w,count,error,wanted,query);assert(clock_calls==(kind==5));
        const uint16_t *fields=(const uint16_t *)checked(s,TIME_FIELDS,16,0);assert(fields[0]==65535&&fields[1]==65535&&fields[2]==65535&&fields[3]==65535);
        dispose(s,w);sdk++;
    }
    for(unsigned fail=1;fail<=2;fail++) { JNPreparedWin32 *w;JNPreparedSession *s=make(&w,1,1);fail_allocation=fail;verify(s,w,0,8,NULL,0);assert(allocations==fail);dispose(s,w);sdk++; }
    { JNPreparedWin32 *w;JNPreparedSession *s=make(&w,0,0);put(s,TIME_FLAGS,0x80000000);put(s,TIME_PICTURE,0);verify(s,w,11,0x12345678,u"1:05:03 PM",0);dispose(s,w);sdk++; }
    /* Guest input/output overlap is safe because fields/picture are copied. */
    for(unsigned target=0;target<2;target++) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,1,1);uint64_t at=target?TIME_FIELDS:TIME_FORMAT;put(s,TIME_OUTPUT_POINTER,at);put(s,TIME_CAPACITY,9);
        assert(!run(s)&&get(s,TIME_RESULT)==9&&get(s,TIME_DONE)&&get(s,TIME_AFTER)==0x12345678);
        assert(!memcmp(checked(s,at,18,0),u"13:05:03",18));dispose(s,w);sdk++;
    }
    unsigned stops=0;
    for(unsigned kind=0;kind<13;kind++) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,kind==0||kind==12?0:kind==3?2:1,kind!=1);int expected=JN_PREPARED_UNSUPPORTED;
        if(kind==1)put(s,TIME_LOCALE,0);
        if(kind==2) { put(s,TIME_PICTURE,0);put(s,TIME_SUPPLIED,0);clock_mode=1; }
        if(kind==3)put(s,TIME_SUPPLIED,0);
        if(kind==4) { put(s,TIME_SUPPLIED,0);clock_mode=2; }
        if(kind==5) { put(s,TIME_PICTURE,UINT64_C(0x1000012345));expected=JN_PREPARED_ACCESS; }
        if(kind==6) { put(s,TIME_SUPPLIED,UINT64_MAX-7);expected=JN_PREPARED_ACCESS; }
        if(kind==7) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,TIME_OUTPUT,1,2,&old));expected=JN_PREPARED_ACCESS; }
        if(kind==8) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,TIME_OUTPUT+4096,1,1,&old));put(s,TIME_OUTPUT_POINTER,TIME_OUTPUT+4092);expected=JN_PREPARED_ACCESS; }
        if(kind==9) { uint16_t *p=(uint16_t *)checked(s,TIME_FORMAT,(JN_TIME_MAX_PICTURE+1)*2,1);for(unsigned i=0;i<=JN_TIME_MAX_PICTURE;i++)p[i]='z'; }
        if(kind==10) { put(s,TIME_LOCALE,UINT64_MAX-1);expected=JN_PREPARED_ACCESS; }
        if(kind==11) { put(s,TIME_OUTPUT_POINTER,UINT64_C(0x1000012345));expected=JN_PREPARED_ACCESS; }
        if(kind==12) { /* Configuring dates alone must not enable time policy. */
            assert(jn_prepared_win32_configure_date_environment(w,NULL,NULL)); }
        assert(run(s)==expected&&!get(s,TIME_DONE));assert(*(uint16_t *)checked(s,TIME_OUTPUT,2,0)==0x55aa);
        if(kind==8)for(unsigned i=0;i<8;i++)assert(!*(uint16_t *)checked(s,TIME_OUTPUT+4080+2*i,2,0));
        dispose(s,w);stops++;
    }
    JNPreparedWin32 *w=jn_prepared_win32_create();assert(w);
    assert(jn_prepared_win32_configure_time_environment(w,clock_source,&clock_calls));
    assert(!jn_prepared_win32_configure_time_environment(w,NULL,&clock_calls)&&w->time_environment.clock==clock_source&&w->time_environment.context==&clock_calls);
    assert(!w->date.configured);
    FILE *f=fopen(argv[1],"wb");assert(f&&fwrite(w->kernel32_image,1,JN_PREPARED_KERNEL32_BYTES,f)==JN_PREPARED_KERNEL32_BYTES&&!fclose(f));jn_prepared_win32_destroy(w);
    printf("{\"sdkImportedAndResolvedCases\":%u,\"explicitRejectedCases\":%u,\"sixArgumentsAndSignedCapacity\":true,\"clockSnapshotAndIndependentTimeProfile\":true,\"allocationFailuresAndAtomicGuardedOutput\":true,\"overlappingGuestInputOutputCopied\":true,\"gameplay\":false,\"phoneUsed\":false}\n",sdk,stops);
}

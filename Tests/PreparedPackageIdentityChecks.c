#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static unsigned cases;
static void *checked(JNPreparedSession *s,uint64_t a,size_t n,int w) { void *p=jn_prepared_memory(&s->cpu,a,n,w);assert(p);return p; }
static void put(JNPreparedSession *s,uint64_t a,uint64_t v) { memcpy(checked(s,a,8,1),&v,8); }
static uint64_t get(JNPreparedSession *s,uint64_t a) { uint64_t v;memcpy(&v,checked(s,a,8,0),8);return v; }
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<20000;i++) { JNPreparedResult r;int status=jn_prepared_session_step(s,127,&r);assert(!r.interpreter_instructions);
        if(status!=JN_PREPARED_OK&&status!=JN_PREPARED_BUDGET)return status;if(r.exited)return status;
    }assert(0);return -1;
}
static JNPreparedSession *make(JNPreparedWin32 **owner,unsigned mode,int profile) {
    *owner=jn_prepared_win32_create();assert(*owner);
    if(profile)assert(jn_prepared_win32_configure_unpacked_process(*owner));
    JNPreparedBackend b=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);assert(s&&!status);
    memset(checked(s,PACKAGE_DATA,8192,1),0xa5,8192);uint32_t zero=0,error=0x12345678;
    memcpy(checked(s,PACKAGE_DATA,4,1),&zero,4);memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
    put(s,PACKAGE_MODE,mode);put(s,PACKAGE_LENGTH,PACKAGE_DATA);put(s,PACKAGE_BUFFER,0);return s;
}
static void finish(JNPreparedSession *s,JNPreparedWin32 *w,unsigned expected,size_t readable) {
    unsigned char before[8192];memcpy(before,checked(s,PACKAGE_DATA,readable,0),readable);
    uint64_t prior=s->cpu.reg[0];int status=run(s);uint32_t error;
    if(status!=(int)expected)fprintf(stderr,"package status=%d expected=%u target=%llx\n",status,expected,(unsigned long long)s->result.stop_target);
    assert(status==(int)expected);memcpy(&error,checked(s,s->cpu.gs_base+0x68,4,0),4);assert(error==0x12345678);
    assert(!memcmp(before,checked(s,PACKAGE_DATA,readable,0),readable));
    if(!expected)assert(s->result.exited&&!s->result.exit_code&&get(s,PACKAGE_DONE)&&get(s,PACKAGE_RESULT)==15700&&get(s,PACKAGE_BEFORE)==error&&get(s,PACKAGE_AFTER)==error);
    else { (void)prior;assert(!s->result.exited&&!get(s,PACKAGE_DONE)); }
    assert(!jn_prepared_win32_configure_unpacked_process(w));
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(w);cases++;
}
int main(int argc,char **argv) {
    assert(argc==2);assert(!jn_prepared_win32_configure_unpacked_process(NULL));
    for(unsigned mode=0;mode<2;mode++)for(unsigned kind=0;kind<12;kind++) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,mode,kind!=1);unsigned expected=0;size_t readable=8192;uint32_t old;
        if(kind==1)expected=JN_PREPARED_UNSUPPORTED;
        if(kind==2) { put(s,PACKAGE_BUFFER,PACKAGE_DATA+32);expected=JN_PREPARED_UNSUPPORTED; }
        if(kind==3) { uint32_t n=4;memcpy(checked(s,PACKAGE_DATA,4,1),&n,4);expected=JN_PREPARED_UNSUPPORTED; }
        if(kind==4) { put(s,PACKAGE_LENGTH,0);expected=JN_PREPARED_ACCESS; }
        if(kind==5) { put(s,PACKAGE_LENGTH,UINT64_MAX-1);expected=JN_PREPARED_ACCESS; }
        if(kind==6) { put(s,PACKAGE_LENGTH,UINT64_C(0x100000000)+PACKAGE_DATA);expected=JN_PREPARED_ACCESS; }
        if(kind==7) { assert(!jn_prepared_protect_memory(&s->cpu,PACKAGE_DATA,4,2,&old));expected=JN_PREPARED_ACCESS; }
        if(kind==8) { put(s,PACKAGE_LENGTH,PACKAGE_DATA+4094);assert(!jn_prepared_protect_memory(&s->cpu,PACKAGE_DATA+4096,4,1,&old));readable=4096;expected=JN_PREPARED_ACCESS; }
        if(kind==9) { uint32_t zero=0;memcpy(checked(s,PACKAGE_DATA+1,4,1),&zero,4);put(s,PACKAGE_LENGTH,PACKAGE_DATA+1); }
        if(kind==10) { assert(jn_prepared_win32_configure_unpacked_process(w)); }
        if(kind==11) { put(s,PACKAGE_BUFFER,UINT64_C(1)<<40);expected=JN_PREPARED_UNSUPPORTED; }
        finish(s,w,expected,readable);
    }
    JNPreparedWin32 *w=jn_prepared_win32_create();assert(w);FILE *f=fopen(argv[1],"wb");
    assert(f&&fwrite(w->kernel32_image,1,JN_PREPARED_KERNEL32_BYTES,f)==JN_PREPARED_KERNEL32_BYTES&&!fclose(f));jn_prepared_win32_destroy(w);
    printf("{\"sdkImportedAndResolvedCases\":%u,\"explicitOwnerIdentityRequired\":true,\"noWritesOrLastErrorChanges\":true,\"errorNotSuccess\":15700,\"unqualifiedModesStop\":true,\"windowsOracleExecuted\":false,\"gameplay\":false,\"phoneUsed\":false}\n",cases);
}

#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
typedef int INT;
#define CSTR_LESS_THAN 1
#define CSTR_EQUAL 2
#define CSTR_GREATER_THAN 3
#define NORM_IGNORECASE 1
#define NORM_LINGUISTIC_CASING 0x08000000
#define LINGUISTIC_IGNORECASE 16
#include "ComparisonReferenceVectors.h"
#ifndef COMPARISON_DONE
#error Owned SDK fixture symbols required
#endif
static uint8_t *checked(JNPreparedSession *s,uint64_t a,size_t n,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,a,n,write);assert(p);return p;
}
static void put(JNPreparedSession *s,uint64_t a,uint64_t value) { memcpy(checked(s,a,8,1),&value,8); }
static uint64_t get(JNPreparedSession *s,uint64_t a) { uint64_t value;memcpy(&value,checked(s,a,8,0),8);return value; }
static void name(JNPreparedSession *s,const char *value) {
    uint16_t text[85]={0};size_t n=strlen(value);assert(n<85);for(size_t i=0;i<n;i++)text[i]=(unsigned char)value[i];
    memcpy(checked(s,COMPARISON_NAME,sizeof(text),1),text,sizeof(text));
}
static JNPreparedSession *make(JNPreparedWin32 **win,int defaults) {
    *win=jn_prepared_win32_create();assert(*win);
    if(defaults)assert(jn_prepared_win32_configure_locales(*win,"tr-TR","en-US"));
    JNPreparedBackend backend=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s&&!status);
    put(s,COMPARISON_LOCALE,COMPARISON_NAME);put(s,COMPARISON_FIRST,COMPARISON_A);put(s,COMPARISON_SECOND,COMPARISON_B);
    put(s,COMPARISON_LENGTH1,UINT64_MAX);put(s,COMPARISON_LENGTH2,UINT64_MAX);
    uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);name(s,"en-US");return s;
}
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<10000;i++) {
        JNPreparedResult r;int status=jn_prepared_session_step(s,127,&r);assert(!r.interpreter_instructions);
        if(status!=JN_PREPARED_OK&&status!=JN_PREPARED_BUDGET)return status;
        if(r.exited)return status;
    }assert(0);return -1;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *win) {
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
}
static void verify(JNPreparedSession *s,int expected,uint32_t error) {
    int status=run(s);
    if(status||s->result.exit_code||!get(s,COMPARISON_DONE))fprintf(stderr,"SDK compare status=%d ip=%llx target=%llx exit=%u\n",status,(unsigned long long)s->cpu.ip,(unsigned long long)s->result.stop_target,s->result.exit_code);
    assert(!status&&s->result.exited&&!s->result.exit_code&&get(s,COMPARISON_DONE));
    assert(get(s,COMPARISON_BEFORE)==0x12345678&&get(s,COMPARISON_RESULT)==(unsigned)expected&&get(s,COMPARISON_AFTER)==error);
}
int main(int argc,char **argv) {
    assert(argc==2);unsigned sdk_cases=0;
    for(unsigned mode=0;mode<2;mode++)for(size_t i=0;i<sizeof(comparestringex_tests)/sizeof(*comparestringex_tests);i++) {
        const struct comparestringex_test *e=comparestringex_tests+i;JNPreparedWin32 *win;JNPreparedSession *s=make(&win,0);
        name(s,e->locale);put(s,COMPARISON_MODE,mode);put(s,COMPARISON_FLAGS,e->flags);
        memcpy(checked(s,COMPARISON_A,4,1),e->first,4);memcpy(checked(s,COMPARISON_B,4,1),e->second,4);
        verify(s,e->ret,0x12345678);assert(!memcmp(checked(s,COMPARISON_A,4,0),e->first,4));
        assert(!jn_prepared_win32_configure_locales(win,"en-US","en-US"));dispose(s,win);sdk_cases++;
    }
    for(unsigned mode=0;mode<2;mode++)for(unsigned kind=0;kind<7;kind++) {
        JNPreparedWin32 *win;JNPreparedSession *s=make(&win,1);put(s,COMPARISON_MODE,mode);
        uint16_t a[]={'i',0,'z',0},b[]={'I',0,'a',0};memcpy(checked(s,COMPARISON_A,8,1),a,8);memcpy(checked(s,COMPARISON_B,8,1),b,8);
        int expected=2;uint32_t error=0x12345678;put(s,COMPARISON_FLAGS,1);
        if(kind==0) { put(s,COMPARISON_LOCALE,0);put(s,COMPARISON_FLAGS,0x08000001);expected=3; }
        if(kind==1) { name(s,"!x-sys-default-locale");put(s,COMPARISON_FLAGS,0x08000001); }
        if(kind==2) { name(s,"");put(s,COMPARISON_LENGTH1,4);put(s,COMPARISON_LENGTH2,4);expected=3; }
        if(kind==3) { put(s,COMPARISON_RESERVED,UINT64_C(1)<<40);expected=0;error=87; }
        if(kind==4) { put(s,COMPARISON_PARAMETER,UINT64_C(1)<<40);expected=0;error=87; }
        if(kind==5) { put(s,COMPARISON_FLAGS,0x80000000);expected=0;error=1004; }
        if(kind==6) { put(s,COMPARISON_FIRST,0);expected=0;error=87; }
        verify(s,expected,error);dispose(s,win);sdk_cases++;
    }
    for(unsigned kind=0;kind<8;kind++) {
        JNPreparedWin32 *win;JNPreparedSession *s=make(&win,0);
        uint16_t a[]={'a',0};memcpy(checked(s,COMPARISON_A,4,1),a,4);memcpy(checked(s,COMPARISON_B,4,1),a,4);
        int expected=JN_PREPARED_UNSUPPORTED;
        if(kind==0)put(s,COMPARISON_LOCALE,0);
        if(kind==1)name(s,"!x-sys-default-locale");
        if(kind==2)put(s,COMPARISON_VERSION,COMPARISON_A);
        if(kind==3)put(s,COMPARISON_LENGTH1,65537);
        if(kind==4) { put(s,COMPARISON_FIRST,0x12345);expected=JN_PREPARED_ACCESS; }
        if(kind==5) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,COMPARISON_A,2,1,&old));expected=JN_PREPARED_ACCESS; }
        if(kind==6) {
            uint64_t region=allocate(win,(JN_COLLATION_MAX_UNITS+1)*2,ALLOCATION_CRT);assert(region);
            uint16_t *p=(uint16_t *)checked(s,region,(JN_COLLATION_MAX_UNITS+1)*2,1);
            for(unsigned i=0;i<=JN_COLLATION_MAX_UNITS;i++)p[i]='a';put(s,COMPARISON_FIRST,region);
        }
        if(kind==7) { put(s,COMPARISON_SECOND,UINT64_MAX-1);expected=JN_PREPARED_ACCESS; }
        assert(run(s)==expected&&!get(s,COMPARISON_DONE));dispose(s,win);
    }
    JNPreparedWin32 *win;JNPreparedSession *s=make(&win,1);uint64_t saved=s->cpu.reg[4];
    s->cpu.reg[4]=saved-128;
    for(unsigned i=4;i<=8;i++) { uint64_t value=UINT64_C(0xaabbccdd00000000)+i;put(s,s->cpu.reg[4]+40+8*(i-4),value);uint64_t out=0;assert(stack_argument(&s->cpu,i,&out)&&out==value); }
    uint64_t out=919;assert(!stack_argument(&s->cpu,3,&out)&&out==919);assert(!stack_argument(&s->cpu,9,&out)&&out==919);
    s->cpu.reg[4]=UINT64_MAX-72;assert(!stack_argument(&s->cpu,8,&out)&&out==919);
    s->cpu.reg[4]=JN_PREPARED_STACK_BASE+4096-76;uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,JN_PREPARED_STACK_BASE+4096,1,1,&old));
    assert(!stack_argument(&s->cpu,8,&out)&&out==919);assert(!jn_prepared_protect_memory(&s->cpu,JN_PREPARED_STACK_BASE+4096,1,old,&old));
    s->cpu.reg[4]=saved;dispose(s,win);
    win=jn_prepared_win32_create();assert(win);assert(jn_prepared_win32_configure_locales(win,"en-US","en-US"));
    unsigned before=win->nls.user;assert(!jn_prepared_win32_configure_locales(win,"not-a-locale","en-US")&&win->nls.user==before);
    jn_prepared_win32_destroy(win);
    JNPreparedWin32 *module=jn_prepared_win32_create();assert(module);FILE *f=fopen(argv[1],"wb");assert(f&&fwrite(module->kernel32_image,1,JN_PREPARED_KERNEL32_BYTES,f)==JN_PREPARED_KERNEL32_BYTES&&!fclose(f));jn_prepared_win32_destroy(module);
    printf("{\"sdkImportedAndResolvedCases\":%u,\"nineArgumentSlotsAndRejectedReads\":true,\"explicitDefaultsAndConfigurationAtomicity\":true,\"invalidArgumentsAndLastError\":true,\"versionAndMissingDefaultsStayExplicitStops\":true,\"guardedAndUnterminatedInputStops\":true,\"gameplay\":false,\"phoneUsed\":false}\n",sdk_cases);
}

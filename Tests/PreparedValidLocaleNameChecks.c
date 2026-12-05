#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include "ValidLocaleOracle.h"
#include <assert.h>
#include <stdio.h>
static uint8_t *checked(JNPreparedSession *s,uint64_t a,size_t n,int w) {
    uint8_t *p=jn_prepared_memory(&s->cpu,a,n,w);assert(p);return p;
}
static void put(JNPreparedSession *s,uint64_t a,uint64_t v) { memcpy(checked(s,a,8,1),&v,8); }
static uint64_t get(JNPreparedSession *s,uint64_t a) { uint64_t v;memcpy(&v,checked(s,a,8,0),8);return v; }
static JNPreparedSession *make(JNPreparedWin32 **w,unsigned mode) {
    *w=jn_prepared_win32_create();assert(*w);JNPreparedBackend b=jn_prepared_win32_backend(*w);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);assert(s&&!status);
    put(s,VALID_NAME_MODE,mode);put(s,VALID_NAME_POINTER,VALID_NAME_INPUT);
    memset(checked(s,VALID_NAME_INPUT,8192,1),0xa5,8192);
    uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);return s;
}
static void text(JNPreparedSession *s,const uint16_t *v,size_t n) { memcpy(checked(s,VALID_NAME_INPUT,2*n,1),v,2*n); }
static void ascii(JNPreparedSession *s,const char *v) {
    size_t n=strlen(v)+1;uint16_t u[85];assert(n<=85);
    for(size_t i=0;i<n;i++)u[i]=(unsigned char)v[i];text(s,u,n);
}
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<20000;i++) { JNPreparedResult r;int status=jn_prepared_session_step(s,127,&r);assert(!r.interpreter_instructions);
        if(status!=JN_PREPARED_OK&&status!=JN_PREPARED_BUDGET)return status;if(r.exited)return status;
    }assert(0);return -1;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *w) {
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(w);
}
static void verify(JNPreparedSession *s,unsigned expected) {
    uint8_t before[8192];memcpy(before,checked(s,VALID_NAME_INPUT,sizeof(before),0),sizeof(before));
    int status=run(s);
    if(status)fprintf(stderr,"valid-name status=%d ip=%llx target=%llx\n",status,(unsigned long long)s->cpu.ip,(unsigned long long)s->result.stop_target);
    assert(!status&&s->result.exited&&!s->result.exit_code&&get(s,VALID_NAME_DONE));
    assert(get(s,VALID_NAME_BEFORE)==0x12345678&&get(s,VALID_NAME_RESULT)==expected&&get(s,VALID_NAME_AFTER)==0x12345678);
    assert(!memcmp(before,checked(s,VALID_NAME_INPUT,sizeof(before),0),sizeof(before)));
}
int main(int argc,char **argv) {
    assert(argc==2);unsigned sdk=0,stops=0;
    /* Oracle comes from the raw pinned NLS binary, independently of runtime
     * generated name tables/lookup. Aliases are recognized, not canonicalized
     * to a possibly different user locale identity. */
    for(size_t row=0;row<sizeof(valid_locale_oracle)/sizeof(*valid_locale_oracle);row++) {
        const char *v=valid_locale_oracle[row];
        for(unsigned mode=0;mode<2;mode++)for(unsigned variant=0;variant<3;variant++) {
            JNPreparedWin32 *w;JNPreparedSession *s=make(&w,mode);char name[85];size_t n=strlen(v);assert(n<sizeof(name));
            for(size_t i=0;i<=n;i++) { unsigned c=(unsigned char)v[i];
                if(variant&&c>='a'&&c<='z')c-=32;
                if(variant==2) { if(c=='-')c='_';else if(c=='_')c='-'; }
                name[i]=(char)c;
            }
            ascii(s,name);verify(s,1);dispose(s,w);sdk++;
        }
    }
    const char *invalid[]={"zzzz","zzz-ZZZ","DE_de+phoneb","en-US-x-jsnow-uninstalled","!x-sys-default-locale"," en-US","en-US ","en--US","en-US-extra","zh-Hans-NOTREAL","de-DE_NOTREAL","de-DE_phone","en-US_notreal","de-DE_phonebook"};
    for(unsigned mode=0;mode<2;mode++) {
        for(size_t i=0;i<sizeof(invalid)/sizeof(*invalid);i++) {
            JNPreparedWin32 *w;JNPreparedSession *s=make(&w,mode);ascii(s,invalid[i]);verify(s,0);dispose(s,w);sdk++;
        }
        for(unsigned kind=0;kind<8;kind++) {
            JNPreparedWin32 *w;JNPreparedSession *s=make(&w,mode);ascii(s,"en-US");unsigned expected=1;uint32_t old;
            if(kind==0) { put(s,VALID_NAME_POINTER,0);expected=0; }
            if(kind==1) { uint16_t input[]={0xd800,0};text(s,input,2);expected=0; }
            if(kind==2) { uint16_t input[85];for(unsigned i=0;i<85;i++)input[i]='a';text(s,input,85);expected=0; }
            if(kind==3) { /* Valid NUL ends at a readable page tail; do not probe next page. */
                uint16_t input[]={'e','n','-','U','S',0};memcpy(checked(s,VALID_NAME_INPUT+4084,12,1),input,12);
                put(s,VALID_NAME_POINTER,VALID_NAME_INPUT+4084);
                assert(!jn_prepared_protect_memory(&s->cpu,VALID_NAME_INPUT+4096,1,1,&old));
                /* verify() needs a full read snapshot; use readonly next page instead
                 * for the full SDK check, then exercise NOACCESS directly below. */
                assert(jnvl_valid(&s->cpu,VALID_NAME_INPUT+4084)&&s->cpu.reg[0]==1);
                assert(!jn_prepared_protect_memory(&s->cpu,VALID_NAME_INPUT+4096,1,2,&old));
            }
            if(kind==4)assert(!jn_prepared_protect_memory(&s->cpu,VALID_NAME_INPUT,1,2,&old));
            if(kind==5) { /* Full 64-bit, unaligned input address is legal on x64. */
                uint16_t input[]={'e','n','-','U','S',0};memcpy(checked(s,VALID_NAME_INPUT+1,12,1),input,12);put(s,VALID_NAME_POINTER,VALID_NAME_INPUT+1);
            }
            if(kind==6) { assert(jn_prepared_win32_configure_locales(w,"tr-TR","en-US"));ascii(s,"de-DE_phoneb"); }
            if(kind==7) { ascii(s,""); }
            verify(s,expected);dispose(s,w);sdk++;
        }
        for(unsigned kind=0;kind<4;kind++) {
            JNPreparedWin32 *w;JNPreparedSession *s=make(&w,mode);ascii(s,"en-US");uint32_t old;
            uint64_t address=UINT64_C(0x100000000)+VALID_NAME_INPUT;
            if(kind==1)address=UINT64_MAX;
            if(kind==2) { address=VALID_NAME_INPUT;assert(!jn_prepared_protect_memory(&s->cpu,address,1,1,&old)); }
            if(kind==3) { uint16_t c='e';address=VALID_NAME_INPUT+4094;memcpy(checked(s,address,2,1),&c,2);assert(!jn_prepared_protect_memory(&s->cpu,VALID_NAME_INPUT+4096,1,1,&old)); }
            put(s,VALID_NAME_POINTER,address);
            assert(!jnvl_valid(&s->cpu,address)&&s->result.status==JN_PREPARED_ACCESS);dispose(s,w);
            s=make(&w,mode);ascii(s,"en-US");
            if(kind==2)assert(!jn_prepared_protect_memory(&s->cpu,address,1,1,&old));
            if(kind==3) { uint16_t c='e';memcpy(checked(s,address,2,1),&c,2);assert(!jn_prepared_protect_memory(&s->cpu,VALID_NAME_INPUT+4096,1,1,&old)); }
            put(s,VALID_NAME_POINTER,address);assert(run(s)==JN_PREPARED_ACCESS&&!get(s,VALID_NAME_DONE));
            uint32_t error;memcpy(&error,checked(s,s->cpu.gs_base+0x68,4,0),4);assert(error==0x12345678);dispose(s,w);stops++;
        }
    }
    JNPreparedWin32 *w=jn_prepared_win32_create();assert(w);FILE *f=fopen(argv[1],"wb");
    assert(f&&fwrite(w->kernel32_image,1,JN_PREPARED_KERNEL32_BYTES,f)==JN_PREPARED_KERNEL32_BYTES&&!fclose(f));jn_prepared_win32_destroy(w);
    printf("{\"rawNLSNames\":%zu,\"sdkImportedAndResolvedCases\":%u,\"accessRejectedCases\":%u,\"noInputWrites\":true,\"noHostLocale\":true,\"lastErrorPreservedPolicy\":true,\"preciseNativeEntryFailuresPreserved\":true,\"gameplay\":false,\"phoneUsed\":false}\n",sizeof(valid_locale_oracle)/sizeof(*valid_locale_oracle),sdk,stops);
}

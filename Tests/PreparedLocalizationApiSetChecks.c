#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
static unsigned calls,rejected;
static const uint64_t text_address=UINT64_C(0x70000100),host=UINT64_C(0x76000000);
static void text(JNPreparedCPU *cpu,uint64_t at,const char *name,int wide) {
    uint8_t *out=jn_prepared_memory(cpu,at,256,1);assert(out);memset(out,0,256);
    assert(strlen(name)<128);for(unsigned i=0;name[i];i++)out[i*(wide ? 2:1)]=(uint8_t)name[i];
}
static uint64_t gate(JNPreparedWin32 *win,const char *name) {
    uint64_t target;assert(!jn_prepared_win32_resolve_import(win,"kernel32.dll",name,&target));return target;
}
static uint64_t ask(JNPreparedBackend *b,JNPreparedCPU *cpu,uint64_t target,uint64_t a,uint64_t z,uint64_t c,int accepted) {
    cpu->reg[0]=UINT64_C(0x55ff3344abcddcba);cpu->reg[1]=a;cpu->reg[2]=z;cpu->reg[8]=c;
    uint64_t before[16];memcpy(before,cpu->reg,sizeof(before));uint32_t flags=cpu->flags;
    int handled=b->invoke(b->context,cpu,target);calls++;assert(!!handled==accepted && cpu->flags==flags);
    for(unsigned i=accepted ? 1:0;i<16;i++)assert(cpu->reg[i]==before[i]);
    if(!accepted)rejected++;return cpu->reg[0];
}
int main(void) {
    assert(!jn_prepared_win32_configure_localization_api_set(NULL));
    JNPreparedWin32 *w[3];JNPreparedSession *s[3];JNPreparedBackend b[3];
    for(unsigned i=0;i<3;i++) {
        w[i]=jn_prepared_win32_create();assert(w[i]);
        if(i) {assert(jn_prepared_win32_configure_localization_api_set(w[i]));assert(!jn_prepared_win32_configure_localization_api_set(w[i]));}
        if(i==2) {assert(jn_prepared_win32_configure_modern_critical_sections(w[i]));assert(jn_prepared_win32_configure_synch_api_set(w[i]));}
        b[i]=jn_prepared_win32_backend(w[i]);int error;s[i]=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b[i],&error);assert(s[i] && !error);
        s[i]->cpu.reg[4]=UINT64_C(0x70000808);
    }
    uint64_t load=gate(w[0],"LoadLibraryExW"),release=gate(w[0],"FreeLibrary");
    text(&s[0]->cpu,text_address,"api-ms-win-core-localization-l1-2-1",1);
    ask(&b[0],&s[0]->cpu,load,text_address,0,0x800,0);assert(!jn_prepared_win32_configure_localization_api_set(w[0]));
    JNPreparedCPU *cpu=&s[1]->cpu;
    const char *names[]={"api-ms-win-core-localization-l1-2-1","API-MS-WIN-CORE-LOCALIZATION-L1-2-1.DLL"};
    for(unsigned i=0;i<2;i++) {text(cpu,text_address,names[i],1);assert(ask(&b[1],cpu,load,text_address,0,UINT64_C(0xabcd000000000800),1)==host);}
    assert(ask(&b[1],cpu,gate(w[1],"GetModuleHandleW"),text_address,0,0,1)==host);
    text(cpu,text_address,"LCMapStringEx",0);
    uint64_t mapper=ask(&b[1],cpu,gate(w[1],"GetProcAddress"),host,text_address,0,1);assert(mapper==gate(w[1],"LCMapStringEx"));
    text(cpu,UINT64_C(0x70000400),"en-US",1);text(cpu,UINT64_C(0x70000500),"aB",1);
    uint64_t stack_args[]={UINT64_C(0x70000600),3,0,0,0};
    uint8_t *stack_out=jn_prepared_memory(cpu,cpu->reg[4]+40,sizeof(stack_args),1);assert(stack_out);memcpy(stack_out,stack_args,sizeof(stack_args));
    uint32_t *error=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);*error=0x12345678;cpu->reg[9]=UINT32_MAX;
    assert(ask(&b[1],cpu,mapper,UINT64_C(0x70000400),0x200,UINT64_C(0x70000500),1)==3);
    const uint16_t expected[]={'A','B',0};assert(!memcmp(jn_prepared_memory(cpu,UINT64_C(0x70000600),sizeof(expected),0),expected,sizeof(expected)));assert(*error==0x12345678);
    for(unsigned i=0;i<3;i++) {text(cpu,text_address,i==0 ? "LocaleNameToLCID":i==1 ? "lcmapstringex":"NoSuchExport",0);ask(&b[1],cpu,gate(w[1],"GetProcAddress"),host,text_address,0,0);}
    const char *bad[]={"api-ms-win-core-localization-l1-2-0","api-ms-win-core-localization-l1-2-2","C:\\api-ms-win-core-localization-l1-2-1.dll","api-ms-win-core-localization-l1-2-1.dll."};
    for(unsigned i=0;i<4;i++) {text(cpu,text_address,bad[i],1);ask(&b[1],cpu,load,text_address,0,0x800,0);}
    text(cpu,text_address,names[0],1);ask(&b[1],cpu,load,text_address,1,0x800,0);ask(&b[1],cpu,load,text_address,0,0,0);
    ask(&b[2],&s[2]->cpu,release,host,0,0,0);ask(&b[1],&s[2]->cpu,release,host,0,0,0);
    for(unsigned i=0;i<2;i++)assert(ask(&b[1],cpu,release,host,0,0,1)==1);
    ask(&b[1],cpu,release,host,0,0,0);
    cpu=&s[2]->cpu;
    for(unsigned i=0;i<2;i++) {text(cpu,text_address,i ? names[0]:"api-ms-win-core-synch-l1-2-0",1);assert(ask(&b[2],cpu,load,text_address,0,0x800,1)==host);}
    for(unsigned i=0;i<2;i++)assert(ask(&b[2],cpu,release,host,0,0,1)==1);
    ask(&b[2],cpu,release,host,0,0,0);
    for(unsigned i=0;i<3;i++) {jn_prepared_session_destroy(s[i]);jn_prepared_win32_destroy(w[i]);}
    printf("{\"backendCalls\":%u,\"rejections\":%u,\"actualMappedUppercase\":true,\"pairedSharedReferences\":true,\"missingLocaleNameToLCIDRemainsStop\":true,\"gameplayQualified\":false}\n",calls,rejected);
}

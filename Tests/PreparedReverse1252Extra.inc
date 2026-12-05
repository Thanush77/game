#include "Reverse1252Reference.h"
static unsigned reverse_sdk_cases,reverse_direct_cases,reverse_rejected_cases;
static void reverse1252_sdk(const uint16_t *source,const uint8_t *wanted,size_t units,
        int length,size_t count,unsigned page) {
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    if(!page)assert(jn_prepared_win32_configure_ansi_code_page(owner,1252));
    memcpy(checked(s,WC_SOURCE,units*2,1),source,units*2);
    memset(checked(s,WC_OUTPUT,4104,1),0xa5,4104);
    uint32_t capacity=4096,error=0x12345678;
    memcpy(checked(s,WC_PAGE,4,1),&page,4);memcpy(checked(s,WC_LENGTH,4,1),&length,4);
    memcpy(checked(s,WC_CAPACITY,4,1),&capacity,4);memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
    JNPreparedResult r={0};int status;unsigned slices=0;
    do { status=jn_prepared_session_step(s,73,&r);assert(++slices<2000); }while(status==JN_PREPARED_BUDGET&&!r.exited);
    assert(!status&&r.exited&&!r.exit_code&&!r.interpreter_instructions);
    assert(load(s,WC_QUERY,4)==count&&load(s,WC_WRITTEN,4)==count&&load(s,WC_RESOLVED,4)==count);
    assert(!memcmp(checked(s,WC_OUTPUT,count,0),wanted,count));
    for(size_t i=count;i<4104;i++)assert(checked(s,WC_OUTPUT+i,1,0)[0]==0xa5);
    assert(!memcmp(checked(s,WC_SOURCE,units*2,0),source,units*2));
    assert(load(s,WC_BEFORE,4)==error&&load(s,WC_AFTER,4)==error&&load(s,WC_DONE,4)==1);
    sdk_cases++;reverse_sdk_cases++;dispose(s,owner);
}
static void reverse1252_extra(void) {
    uint8_t bytes[256],maximum_bytes[4096];uint16_t maximum[4096];
    for(unsigned i=0;i<256;i++)bytes[i]=(uint8_t)i;
    for(unsigned i=0;i<4096;i++) { maximum[i]=reverse1252_words[i%256];maximum_bytes[i]=(uint8_t)i; }
    const uint16_t terminated[]={0x20ac,0xe9,0};const uint8_t terminated_bytes[]={0x80,0xe9,0};
    for(unsigned page=0;page<=1252;page+=1252) {
        reverse1252_sdk(reverse1252_words,bytes,256,256,256,page);
        reverse1252_sdk(terminated,terminated_bytes,3,3,3,page);
        reverse1252_sdk(terminated,terminated_bytes,3,-1,3,page);
        reverse1252_sdk(maximum,maximum_bytes,4096,4096,4096,page);
    }
    for(unsigned mode=0;mode<6;mode++) {
        JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
        assert(jn_prepared_win32_configure_ansi_code_page(owner,1252));setup(s);
        uint64_t source=WC_SOURCE+(mode==1),output=WC_OUTPUT+(mode==2);
        memcpy(checked(s,source,sizeof(reverse1252_words),1),reverse1252_words,sizeof(reverse1252_words));
        s->cpu.reg[8]=source;s->cpu.reg[9]=256;stack_arg(s,4,output);stack_arg(s,5,256);
        if(mode==3) { stack_arg(s,4,UINT64_MAX);stack_arg(s,5,0); }
        if(mode==4)s->cpu.reg[1]=UINT64_C(0xabcdef12000004e4);
        if(mode==5) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,source,512,2,&old)); }
        uint8_t saved[512];memcpy(saved,checked(s,source,512,0),512);
        JNPreparedCPU expected=s->cpu;expected.reg[0]=256;
        assert(invoke(owner,&s->cpu,token())&&!memcmp(&expected,&s->cpu,sizeof(expected)));
        assert(load(s,s->cpu.gs_base+0x68,4)==0x4321&&!memcmp(saved,checked(s,source,512,0),512));
        if(mode!=3) {
            assert(!memcmp(checked(s,output,256,0),bytes,256));
            assert(checked(s,output+256,1,0)[0]==0xa5);
            if(mode==2)assert(checked(s,WC_OUTPUT,1,0)[0]==0xa5);
        } else for(unsigned i=0;i<4104;i++)assert(checked(s,WC_OUTPUT+i,1,0)[0]==0xa5);
        direct_cases++;reverse_direct_cases++;dispose(s,owner);
    }
    for(unsigned mode=0;mode<3;mode++) {
        JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
        assert(jn_prepared_win32_configure_ansi_code_page(owner,1252));setup(s);
        memcpy(checked(s,WC_SOURCE,512,1),reverse1252_words,512);s->cpu.reg[9]=256;stack_arg(s,5,256);
        if(mode==0) { const uint16_t unmapped=0x80;memcpy(checked(s,WC_SOURCE+510,2,1),&unmapped,2); }
        if(mode==1)stack_arg(s,4,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-255);
        if(mode==2)s->cpu.reg[8]=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-511;
        rejected(s,owner);reverse_rejected_cases++;dispose(s,owner);
    }
    printf("{\"reverseSdkCases\":%u,\"reverseFullCpuCases\":%u,\"reverseRejectedCases\":%u,\"all256DirectMappings\":true,\"bestFitStillUnsupported\":true}\n",reverse_sdk_cases,reverse_direct_cases,reverse_rejected_cases);
}

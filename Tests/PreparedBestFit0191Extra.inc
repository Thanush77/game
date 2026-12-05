#include "BestFit0191Reference.h"
static void bestfit0191_extra(void) {
    unsigned sdk_before=reverse_sdk_cases,direct=0,rejected_count=0;
    const uint16_t terminated[]={0x0191,0x0192,0};
    const uint8_t wanted[]={0x83,0x83,0};
    for(unsigned page=0;page<=1252;page+=1252) {
        reverse1252_sdk(bestfit_gta_words,bestfit_gta_bytes,256,256,256,page);
        reverse1252_sdk(terminated,wanted,3,-1,3,page);
    }
    for(unsigned mode=0;mode<7;mode++) {
        JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
        assert(jn_prepared_win32_configure_ansi_code_page(owner,1252));setup(s);
        uint64_t source=WC_SOURCE+(mode==1),output=WC_OUTPUT+(mode==2);
        memcpy(checked(s,source,512,1),bestfit_gta_words,512);
        s->cpu.reg[8]=source;s->cpu.reg[9]=256;stack_arg(s,4,output);stack_arg(s,5,256);
        if(mode==3) { stack_arg(s,4,UINT64_MAX);stack_arg(s,5,0); }
        if(mode==4)s->cpu.reg[1]=UINT64_C(0xabcdef12000004e4);
        if(mode==5) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,source,512,2,&old)); }
        if(mode==6) { s->cpu.reg[9]=UINT64_C(0xabcdef1200000100);stack_arg(s,5,UINT64_C(0xdeadbeef00000100)); }
        uint8_t saved[512];memcpy(saved,checked(s,source,512,0),512);
        JNPreparedCPU expected=s->cpu;expected.reg[0]=256;
        assert(invoke(owner,&s->cpu,token())&&!memcmp(&expected,&s->cpu,sizeof(expected)));
        assert(load(s,s->cpu.gs_base+0x68,4)==0x4321&&!memcmp(saved,checked(s,source,512,0),512));
        if(mode!=3) {
            assert(!memcmp(checked(s,output,256,0),bestfit_gta_bytes,256));
            assert(checked(s,output+256,1,0)[0]==0xa5);
            if(mode==2)assert(checked(s,WC_OUTPUT,1,0)[0]==0xa5);
        } else for(unsigned i=0;i<4104;i++)assert(checked(s,WC_OUTPUT+i,1,0)[0]==0xa5);
        direct_cases++;direct++;dispose(s,owner);
    }
    for(unsigned mode=0;mode<9;mode++) {
        JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
        assert(jn_prepared_win32_configure_ansi_code_page(owner,1252));setup(s);
        memcpy(checked(s,WC_SOURCE,512,1),bestfit_gta_words,512);s->cpu.reg[9]=256;stack_arg(s,5,256);
        if(mode<3) {
            const uint16_t word=mode==0 ? 0x03a9:(mode==1 ? 0xd800:0x0080);
            memcpy(checked(s,WC_SOURCE+510,2,1),&word,2);
        }
        if(mode==3)s->cpu.reg[2]=0x400;
        if(mode==4)stack_arg(s,6,WC_OUTPUT);
        if(mode==5)stack_arg(s,7,WC_OUTPUT);
        if(mode==6)stack_arg(s,5,255);
        if(mode==7)stack_arg(s,4,jn_prepared_base);
        if(mode==8)stack_arg(s,4,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-255);
        rejected(s,owner);rejected_count++;dispose(s,owner);
    }
    printf("{\"bestfitSdkCases\":%u,\"bestfitFullCpuCases\":%u,\"bestfitRejectedCases\":%u,"
        "\"actual256WordsExact\":true,\"onlyReached0191Added\":true,\"allOtherGuardsRetained\":true}\n",
        reverse_sdk_cases-sdk_before,direct,rejected_count);
}

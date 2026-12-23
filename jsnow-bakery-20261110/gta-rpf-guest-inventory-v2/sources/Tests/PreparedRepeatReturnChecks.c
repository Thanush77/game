#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static uint8_t *ptr(JNPreparedSession*s,uint64_t a,size_t n,int w){uint8_t*p=jn_prepared_memory(&s->cpu,a,n,w);assert(p);return p;}
static JNPreparedSession *make(JNPreparedWin32 **o){*o=jn_prepared_win32_create();assert(*o);JNPreparedBackend b=jn_prepared_win32_backend(*o);int status;JNPreparedSession*s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);assert(s&&!status);return s;}
static void done(JNPreparedSession*s,JNPreparedWin32*o){jn_prepared_session_destroy(s);jn_prepared_win32_destroy(o);}
static void setup(JNPreparedSession*s,unsigned index){
    for(unsigned i=0;i<16;i++)s->cpu.reg[i]=UINT64_C(0x1122334455667788)+index*37+i;
    s->cpu.ip=REPEAT_RETURN;s->cpu.reg[4]=JN_PREPARED_STACK_BASE+0xff00+(index&1);
    s->cpu.flags=0x202;const uint32_t bits[]={1,4,16,64,128,2048};for(unsigned i=0;i<6;i++)if(index&(1U<<i))s->cpu.flags|=bits[i];
    memset(s->cpu.xmm,(int)(index+7),sizeof(s->cpu.xmm));uint64_t target=RETURN_TARGET;memcpy(ptr(s,s->cpu.reg[4],8,1),&target,8);
}
int main(void){unsigned direct=0,rejected=0;JNPreparedWin32*o;JNPreparedSession*s=make(&o);JNPreparedResult r={0};int status;unsigned slices=0;
    do{status=jn_prepared_session_step(s,73,&r);assert(++slices<200);}while(status==JN_PREPARED_BUDGET&&!r.exited);
    uint32_t reached;memcpy(&reached,ptr(s,RETURN_REACHED,4,0),4);assert(!status&&r.exited&&!r.exit_code&&reached==2&&!r.interpreter_instructions);done(s,o);
    for(unsigned i=0;i<64;i++){
        /* Core control transfers account through the session result, not the
         * arithmetic emitter's completed scratch field. All CPU fields other
         * than IP and RSP must stay exactly unchanged for this ordinary RET. */
        s=make(&o);setup(s,i);JNPreparedCPU expected=s->cpu;expected.ip=RETURN_TARGET;expected.reg[4]+=8;
        uint8_t stack[32];uint64_t saved=s->cpu.reg[4];memcpy(stack,ptr(s,saved,32,0),32);
        memset(&r,0,sizeof(r));status=jn_prepared_session_step(s,1,&r);
        assert(status==JN_PREPARED_BUDGET&&r.native_instructions==1&&!r.interpreter_instructions&&!r.exited);
        assert(!memcmp(&expected,&s->cpu,sizeof(expected))&&!memcmp(stack,ptr(s,saved,32,0),32));direct++;done(s,o);
    }
    for(unsigned mode=0;mode<7;mode++){
        s=make(&o);setup(s,0);uint32_t old;
        if(mode==0)s->cpu.reg[4]=UINT64_MAX;
        if(mode==1)s->cpu.reg[4]=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-7;
        if(mode==2){uint64_t target=0xdeadbeef;memcpy(ptr(s,s->cpu.reg[4],8,1),&target,8);}
        if(mode==3){uint64_t target=RETURN_MAIN;memcpy(ptr(s,s->cpu.reg[4],8,1),&target,8);}
        if(mode==4)assert(!jn_prepared_protect_memory(&s->cpu,REPEAT_RETURN,2,2,&old));
        if(mode==5){assert(!jn_prepared_protect_memory(&s->cpu,REPEAT_RETURN,2,0x40,&old));ptr(s,REPEAT_RETURN,1,1)[0]=0x90;}
        if(mode==6)s->cpu.reg[4]=0;
        JNPreparedCPU before=s->cpu;memset(&r,0,sizeof(r));status=jn_prepared_session_step(s,1,&r);
        int expected=mode==2||mode==3?JN_PREPARED_ABI:mode==5?JN_PREPARED_CODE_CHANGED:JN_PREPARED_ACCESS;
        if(status!=expected || r.native_instructions || r.interpreter_instructions || r.exited)
            fprintf(stderr,"rejected mode=%u status=%d expected=%d native=%llu ip=%llx target=%llx\n",mode,status,expected,(unsigned long long)r.native_instructions,(unsigned long long)s->cpu.ip,(unsigned long long)r.stop_target);
        assert(status==expected&&!r.native_instructions&&!r.interpreter_instructions&&!r.exited);
        assert(s->cpu.reg[4]==before.reg[4]&&s->cpu.flags==before.flags&&!memcmp(s->cpu.reg,before.reg,sizeof(before.reg))&&!memcmp(s->cpu.xmm,before.xmm,sizeof(before.xmm)));rejected++;done(s,o);
    }
    printf("{\"sdkCases\":1,\"fullCpuCases\":%u,\"rejectedCases\":%u,\"stackAndCodeGuardsRetained\":true,\"gameExecuted\":false}\n",direct,rejected);
}

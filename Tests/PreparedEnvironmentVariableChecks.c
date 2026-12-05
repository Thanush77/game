#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static unsigned success_checks,rejected_checks;
static const uint16_t environment[]={
    'A','L','P','H','A','=','h','e','l','l','o',0,
    'E','M','P','T','Y','=',0,
    'R','A','D','_','N','O','_','S','E','T','_','T','H','R','E','A','D','_','N','A','M','E','S','=','1',0,
    'U','N','I','C','O','D','E','=',0xe9,0,0};
static JNPreparedSession *make(JNPreparedWin32 **owner,int configured,int page) {
    *owner=jn_prepared_win32_create();assert(*owner);
    if(configured)assert(jn_prepared_win32_configure_environment(*owner,environment,sizeof(environment)/2));
    if(page)assert(jn_prepared_win32_configure_ansi_code_page(*owner,1252));
    JNPreparedBackend backend=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    assert(s && !status);return s;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *owner) {
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(owner);
}
static uint8_t *bytes(JNPreparedSession *s,uint64_t address,size_t count,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,count,write);assert(p);return p;
}
static uint32_t error(JNPreparedSession *s) {
    uint32_t value;memcpy(&value,bytes(s,s->cpu.gs_base+0x68,4,0),4);return value;
}
static void set_error(JNPreparedSession *s,uint32_t value) { memcpy(bytes(s,s->cpu.gs_base+0x68,4,1),&value,4); }
static int query(JNPreparedSession *s,JNPreparedWin32 *owner,uint64_t name,uint64_t output,uint64_t capacity) {
    uint64_t token=0;assert(!jn_prepared_win32_resolve_import(owner,"KERNEL32.DLL","GetEnvironmentVariableA",&token));
    s->cpu.reg[0]=0xface123456789abc;s->cpu.reg[1]=name;s->cpu.reg[2]=output;s->cpu.reg[8]=capacity;
    return invoke(owner,&s->cpu,token);
}
static void reject(JNPreparedSession *s,JNPreparedWin32 *owner,uint64_t name,uint64_t output,uint64_t capacity) {
    uint8_t before[64];memcpy(before,bytes(s,0x70001000,64,0),64);uint32_t previous=error(s);
    s->cpu.reg[0]=0xface123456789abc;s->cpu.reg[1]=name;s->cpu.reg[2]=output;s->cpu.reg[8]=capacity;
    JNPreparedCPU saved=s->cpu;
    assert(!query(s,owner,name,output,capacity));assert(!memcmp(&saved,&s->cpu,sizeof(saved)));
    assert(error(s)==previous && !memcmp(before,bytes(s,0x70001000,64,0),64));
    (void)jn_prepared_stop(&s->cpu,JN_PREPARED_OK,0);rejected_checks++;
}
int main(void) {
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner,1,1);JNPreparedResult r={0};int status;unsigned slices=0;
    do { status=jn_prepared_session_step(s,17,&r);assert(++slices<1000); }while(status==JN_PREPARED_BUDGET);
    assert(!status && r.exited && !r.exit_code && !r.interpreter_instructions);dispose(s,owner);
    s=make(&owner,1,1);uint64_t name=0x70000200,output=0x70001000;
    memcpy(bytes(s,name,8,1),"aLpHa",6);memset(bytes(s,output,64,1),0xa5,64);set_error(s,0x12345678);
    for(unsigned capacity=0;capacity<=5;capacity++) {
        uint8_t saved[64];memcpy(saved,bytes(s,output,64,0),64);
        assert(query(s,owner,name,capacity?output:UINT64_MAX,UINT64_C(0x123400000000)|capacity));
        assert(s->cpu.reg[0]==6 && error(s)==0x12345678 && !memcmp(saved,bytes(s,output,64,0),64));success_checks++;
    }
    for(unsigned capacity=6;capacity<=7;capacity++) {
        memset(bytes(s,output,64,1),0xa5,64);
        assert(query(s,owner,name,output,capacity) && s->cpu.reg[0]==5 && error(s)==0x12345678);
        assert(!memcmp(bytes(s,output,6,0),"hello",6) && *bytes(s,output+6,1,0)==0xa5);success_checks++;
    }
    assert(query(s,owner,name,0x7000fffa,UINT32_MAX) && s->cpu.reg[0]==5 && !memcmp(bytes(s,0x7000fffa,6,0),"hello",6));success_checks++;
    memcpy(bytes(s,name,6,1),"ALPHA",6);
    assert(query(s,owner,name,name,6) && s->cpu.reg[0]==5 && !memcmp(bytes(s,name,6,0),"hello",6));success_checks++;
    memcpy(bytes(s,name,8,1),"MISSING",8);uint8_t saved[64];memcpy(saved,bytes(s,output,64,0),64);
    assert(query(s,owner,name,UINT64_MAX,UINT32_MAX) && s->cpu.reg[0]==0 && error(s)==203);
    assert(!memcmp(saved,bytes(s,output,64,0),64));success_checks++;
    const char *bad[]={"","EMPTY","UNICODE","bad=name","bad\x80"};
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++) {
        memcpy(bytes(s,name,strlen(bad[i])+1,1),bad[i],strlen(bad[i])+1);reject(s,owner,name,output,64);
    }
    memcpy(bytes(s,name,6,1),"ALPHA",6);
    reject(s,owner,0,output,64);reject(s,owner,UINT64_MAX,output,64);
    reject(s,owner,name,0,1);reject(s,owner,name,0,6);reject(s,owner,name,jn_prepared_base,6);
    memset(bytes(s,0x7000fffd,3,1),0xa5,3);
    reject(s,owner,name,0x7000fffd,6);
    const uint8_t tail[3]={0xa5,0xa5,0xa5};assert(!memcmp(bytes(s,0x7000fffd,3,0),tail,3));
    memset(bytes(s,0x7000ffff,1,1),'A',1);reject(s,owner,0x7000ffff,output,64);
    memcpy(bytes(s,name,8,1),"MISSING",8);uint32_t old,ignored;
    assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.gs_base+0x68,4,2,&old));
    reject(s,owner,name,output,64);
    assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.gs_base+0x68,4,old,&ignored));
    assert(!jn_prepared_win32_configure_environment(owner,environment,sizeof(environment)/2));success_checks++;
    dispose(s,owner);
    for(unsigned mode=0;mode<2;mode++) {
        s=make(&owner,mode==1,mode==0);memset(bytes(s,output,64,1),0xa5,64);
        memcpy(bytes(s,name,6,1),"ALPHA",6);set_error(s,0x98765432);reject(s,owner,name,output,64);dispose(s,owner);
    }
    printf("{\"sdkExecutableCorrect\":true,\"successfulQueryCases\":%u,\"rejectedBeforeOutputMutation\":%u,\"hostEnvironmentInherited\":false}\n",success_checks,rejected_checks);
}

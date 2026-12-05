#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static const uint8_t expected_info[18]={1,0,0,0,63,0,0,0,0,0,0,0,0,0,0,0,0,0};
static uint8_t *ptr(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static uint32_t value(JNPreparedSession *s,uint64_t address) {
    uint32_t v;memcpy(&v,ptr(s,address,4,0),4);return v;
}
static void store(JNPreparedSession *s,uint64_t address,uint32_t value) { memcpy(ptr(s,address,4,1),&value,4); }
static uint64_t query(void) {
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,"GetCPInfo"))
        return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(0);return 0;
}
static JNPreparedSession *make(JNPreparedWin32 **owner,unsigned configured) {
    *owner=jn_prepared_win32_create();assert(*owner);
    if(configured)assert(jn_prepared_win32_configure_ansi_code_page(*owner,1252));
    JNPreparedBackend backend=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s&&!status);return s;
}
static void done(JNPreparedSession *s,JNPreparedWin32 *owner) { jn_prepared_session_destroy(s);jn_prepared_win32_destroy(owner); }
static void reject(JNPreparedSession *s,JNPreparedWin32 *owner,uint64_t api) {
    JNPreparedCPU before=s->cpu;uint8_t saved[24];memcpy(saved,ptr(s,INFO_FIRST,24,0),24);
    uint64_t gs=s->cpu.gs_base;s->cpu.gs_base=JN_PREPARED_THREAD_BASE;
    uint32_t error=value(s,s->cpu.gs_base+0x68);s->cpu.gs_base=gs;
    assert(!invoke(owner,&s->cpu,api)&&!memcmp(&before,&s->cpu,sizeof(before)));
    assert(!memcmp(saved,ptr(s,INFO_FIRST,24,0),24));s->cpu.gs_base=JN_PREPARED_THREAD_BASE;
    assert(value(s,s->cpu.gs_base+0x68)==error);s->cpu.gs_base=gs;
}
int main(void) {
    unsigned sdk=0,direct=0,rejected=0;uint64_t api=query();
    uint8_t observed[20]={0};
    for(unsigned mode=0;mode<3;mode++) {
        JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner,1);
        store(s,INFO_PAGE,mode ? 1252:0);store(s,INFO_NULL,mode==2);
        memset(ptr(s,INFO_FIRST,20,1),0xa5,20);memset(ptr(s,INFO_SECOND,20,1),0xa5,20);
        JNPreparedResult result={0};int status;unsigned slices=0;
        do{status=jn_prepared_session_step(s,73,&result);assert(++slices<200);}while(status==JN_PREPARED_BUDGET&&!result.exited);
        assert(!status&&result.exited&&!result.exit_code&&!result.interpreter_instructions);
        assert(value(s,INFO_IMPORTED_OK)==(mode!=2)&&value(s,INFO_RESOLVED_OK)==(mode!=2));
        for(unsigned i=0;i<2;i++) {
            uint8_t *bytes=ptr(s,i ? INFO_SECOND:INFO_FIRST,20,0);
            if(mode!=2)assert(!memcmp(bytes,expected_info,18));
            else for(unsigned n=0;n<18;n++)assert(bytes[n]==0xa5);
            assert(bytes[18]==0xa5&&bytes[19]==0xa5);
        }
        assert(value(s,INFO_AFTER)==(mode==2 ? 87:0x12345678)&&value(s,INFO_DONE)==1);
        if(mode==0)memcpy(observed,ptr(s,INFO_FIRST,sizeof(observed),0),sizeof(observed));
        sdk++;done(s,owner);
    }
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner,1);assert(accepts(owner,api));
    for(unsigned i=0;i<3;i++) {
        for(unsigned r=0;r<16;r++)s->cpu.reg[r]=UINT64_C(0xabcdef1200000000)+r;
        s->cpu.reg[1]=i==0 ? 0:i==1 ? 1252:UINT64_C(0xdeadbeef000004e4);
        s->cpu.reg[2]=INFO_FIRST+(i==2);s->cpu.flags=0x246;memset(s->cpu.xmm,0x5a,sizeof(s->cpu.xmm));
        store(s,s->cpu.gs_base+0x68,0x4321);memset(ptr(s,INFO_FIRST,24,1),0xa5,24);
        JNPreparedCPU expected=s->cpu;expected.reg[0]=1;
        assert(invoke(owner,&s->cpu,api)&&!memcmp(&expected,&s->cpu,sizeof(expected)));
        unsigned offset=i==2;uint8_t *bytes=ptr(s,INFO_FIRST,24,0);
        assert(!memcmp(bytes+offset,expected_info,18));
        for(unsigned j=0;j<24;j++)if(j<offset||j>=offset+18)assert(bytes[j]==0xa5);
        assert(value(s,s->cpu.gs_base+0x68)==0x4321);direct++;
    }
    const uint32_t unknown[]={1,437,65001,UINT32_MAX};
    for(unsigned i=0;i<4;i++){s->cpu.reg[1]=unknown[i];reject(s,owner,api);rejected++;}
    const uint64_t invalid[]={UINT64_MAX,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-17,UINT64_C(0x140000000),UINT64_C(0x90000000)};
    s->cpu.reg[1]=1252;
    for(unsigned i=0;i<4;i++){s->cpu.reg[2]=invalid[i];reject(s,owner,api);rejected++;}
    s->cpu.reg[2]=0;JNPreparedCPU expected=s->cpu;expected.reg[0]=0;
    assert(invoke(owner,&s->cpu,api)&&!memcmp(&expected,&s->cpu,sizeof(expected))&&value(s,s->cpu.gs_base+0x68)==87);direct++;
    s->cpu.gs_base=jn_prepared_base-0x68;reject(s,owner,api);rejected++;
    s->cpu.gs_base=JN_PREPARED_THREAD_BASE;s->cpu.reg[2]=INFO_FIRST;assert(invoke(owner,&s->cpu,api));
    JNPreparedWin32 *other;JNPreparedSession *foreign=make(&other,1);
    foreign->cpu.reg[1]=1252;foreign->cpu.reg[2]=INFO_FIRST;reject(foreign,owner,api);rejected++;
    done(foreign,other);done(s,owner);
    s=make(&owner,0);s->cpu.reg[1]=1252;s->cpu.reg[2]=INFO_FIRST;reject(s,owner,api);rejected++;done(s,owner);
    printf("{\"sdkCases\":%u,\"directCases\":%u,\"rejectedCases\":%u,\"definedFieldsExact\":true,\"paddingAndNeighborsPreserved\":true,\"nullOutputError87\":true,\"unknownPagesStop\":true,\"actualGameRun\":false,\"observedCPInfoHex\":\"",sdk,direct,rejected);
    for(unsigned i=0;i<sizeof(observed);i++)printf("%02x",observed[i]);
    printf("\"}\n");
}

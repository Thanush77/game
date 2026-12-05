#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static unsigned sdk_cases,configuration_cases,direct_cases;
static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static uint64_t load(JNPreparedSession *s,uint64_t address,size_t bytes) {
    uint64_t value=0;memcpy(&value,checked(s,address,bytes,0),bytes);return value;
}
static uint64_t token(const char *name) {
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,name))
        return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(0);return 0;
}
static JNPreparedSession *make(JNPreparedWin32 **owner) {
    *owner=jn_prepared_win32_create();assert(*owner);
    JNPreparedBackend backend=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    assert(s&&!status);return s;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *owner) {
    jn_prepared_session_destroy(s);jn_prepared_win32_destroy(owner);
}
static size_t block_ascii(uint16_t *out,const char *raw,size_t bytes) {
    for(size_t i=0;i<bytes;i++)out[i]=(unsigned char)raw[i];return bytes;
}
static void run_sdk(const uint16_t *block,size_t units) {
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    uint16_t source[JN_PREPARED_ENVIRONMENT_UNITS];memcpy(source,block,units*2);
    assert(jn_prepared_win32_configure_environment(owner,source,units));memset(source,0xcc,units*2);
    uint32_t count=(uint32_t)units,error=0x12345678;
    memcpy(checked(s,ENV_UNITS,4,1),&count,4);memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
    JNPreparedResult result={0};int status;unsigned slices=0;
    do { status=jn_prepared_session_step(s,73,&result);assert(++slices<2000); }while(status==JN_PREPARED_BUDGET&&!result.exited);
    assert(!status&&result.exited&&!result.exit_code&&!result.interpreter_instructions);
    uint64_t first=load(s,ENV_FIRST,8),second=load(s,ENV_SECOND,8),resolved=load(s,ENV_RESOLVED,8);
    assert(first&&second&&resolved&&first!=second&&first!=resolved&&second!=resolved);
    assert(!jn_prepared_memory(&s->cpu,first,1,0)&&!jn_prepared_memory(&s->cpu,second,1,0));
    assert(!memcmp(checked(s,resolved,units*2,0),block,units*2));
    assert(!memcmp(checked(s,ENV_COPY,units*2,0),block,units*2));
    assert(!jn_prepared_memory(&s->cpu,resolved,units*2,1));
    assert(load(s,ENV_FREE_FIRST,4)==1&&load(s,ENV_FREE_SECOND,4)==1);
    assert(load(s,ENV_BEFORE,4)==error&&load(s,ENV_AFTER,4)==error&&load(s,ENV_DONE,4)==1);
    assert(!jn_prepared_win32_configure_environment(owner,block,units));
    sdk_cases++;dispose(s,owner);
}
static void rejected_config(JNPreparedWin32 *owner,const uint16_t *block,size_t units) {
    uint16_t before[JN_PREPARED_ENVIRONMENT_UNITS];memcpy(before,owner->environment,sizeof(before));
    size_t count=owner->environment_units;
    assert(!jn_prepared_win32_configure_environment(owner,block,units));
    assert(count==owner->environment_units&&!memcmp(before,owner->environment,sizeof(before)));configuration_cases++;
}
static void rejected_call(JNPreparedSession *s,JNPreparedWin32 *owner,const char *name,uint64_t pointer) {
    s->cpu.reg[1]=pointer;JNPreparedCPU before=s->cpu;
    Allocation records[256];memcpy(records,owner->allocations,sizeof(records));size_t end=owner->heap_end;
    uint32_t error=(uint32_t)load(s,s->cpu.gs_base+0x68,4);
    assert(!invoke(owner,&s->cpu,token(name))&&!memcmp(&before,&s->cpu,sizeof(before)));
    assert(!memcmp(records,owner->allocations,sizeof(records))&&end==owner->heap_end);
    assert(load(s,s->cpu.gs_base+0x68,4)==error);direct_cases++;
}
int main(void) {
    static const uint16_t empty[]={0,0};
    uint16_t normal[128],several[128],unicode[128],maximum[JN_PREPARED_ENVIRONMENT_UNITS];
    const char one[]="JSNOW_RUNTIME=JSNOW\0",many[]="A=\0aB=second=part\0Z=value\0";
    size_t n=block_ascii(normal,one,sizeof(one)),m=block_ascii(several,many,sizeof(many));
    const uint16_t value[]={'A','=',0x03a9,0xd83d,0xde00,0,0};memcpy(unicode,value,sizeof(value));
    maximum[0]='A';maximum[1]='=';
    for(size_t i=2;i<JN_PREPARED_ENVIRONMENT_UNITS-2;i++)maximum[i]='x';
    maximum[JN_PREPARED_ENVIRONMENT_UNITS-2]=maximum[JN_PREPARED_ENVIRONMENT_UNITS-1]=0;
    run_sdk(empty,2);run_sdk(normal,n);run_sdk(several,m);run_sdk(unicode,sizeof(value)/2);
    run_sdk(maximum,JN_PREPARED_ENVIRONMENT_UNITS);

    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    assert(!jn_prepared_win32_configure_environment(NULL,empty,2));configuration_cases++;
    rejected_config(owner,NULL,2);rejected_config(owner,empty,0);rejected_config(owner,empty,1);
    rejected_config(owner,empty,JN_PREPARED_ENVIRONMENT_UNITS+1);
    const uint16_t no_end[]={'A','=',1,0},extra_zero[]={0,0,0},no_equal[]={'A',0,0};
    const uint16_t empty_name[]={'=','x',0,0},hidden[]={'=','C',':','=','x',0,0};
    const uint16_t non_ascii_name[]={0x03a9,'=','x',0,0},bad_name[]={'A',1,'=','x',0,0};
    const uint16_t broken_high[]={'A','=',0xd800,0,0},broken_low[]={'A','=',0xdc00,0,0};
    const uint16_t high_then_ascii[]={'A','=',0xd800,'x',0,0};
    const uint16_t duplicate[]={'A','=','1',0,'a','=','2',0,0};
    const uint16_t reverse[]={'Z','=','1',0,'A','=','2',0,0};
    const uint16_t shorter[]={'A','B','=','1',0,'A','=','2',0,0};
    const uint16_t embedded_empty[]={'A','=','1',0,0,'Z','=','2',0,0};
    struct { const uint16_t *data;size_t units; } invalid[]={
        {no_end,sizeof(no_end)/2},{extra_zero,sizeof(extra_zero)/2},{no_equal,sizeof(no_equal)/2},
        {empty_name,sizeof(empty_name)/2},{hidden,sizeof(hidden)/2},{non_ascii_name,sizeof(non_ascii_name)/2},
        {bad_name,sizeof(bad_name)/2},{broken_high,sizeof(broken_high)/2},{broken_low,sizeof(broken_low)/2},
        {high_then_ascii,sizeof(high_then_ascii)/2},{duplicate,sizeof(duplicate)/2},{reverse,sizeof(reverse)/2},
        {shorter,sizeof(shorter)/2},{embedded_empty,sizeof(embedded_empty)/2}};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0]);i++)rejected_config(owner,invalid[i].data,invalid[i].units);
    assert(jn_prepared_win32_configure_environment(owner,normal,n));
    assert(jn_prepared_win32_configure_environment(owner,owner->environment,n));configuration_cases++;
    rejected_config(owner,duplicate,sizeof(duplicate)/2);
    for(unsigned i=0;i<16;i++)if(i!=4)s->cpu.reg[i]=UINT64_C(0x1234567887654321)+i;
    s->cpu.flags=0x246;uint32_t error=0x4321;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
    JNPreparedCPU expected=s->cpu;
    assert(invoke(owner,&s->cpu,token("GetEnvironmentStringsW")));uint64_t address=s->cpu.reg[0];
    expected.reg[0]=address;assert(!memcmp(&expected,&s->cpu,sizeof(expected)));
    assert(!memcmp(checked(s,address,n*2,0),normal,n*2)&&load(s,s->cpu.gs_base+0x68,4)==error);
    assert(!jn_prepared_memory(&s->cpu,address,n*2,1)&&!jn_prepared_memory(&s->cpu,address+n*2,1,0));direct_cases++;
    rejected_config(owner,empty,2);
    uint64_t ordinary=allocate(owner,32,ALLOCATION_PROCESS);
    uint64_t crt=allocate(owner,32,ALLOCATION_CRT);
    for(unsigned i=0;i<5;i++) {
        uint64_t wrong[]={0,address+2,ordinary,crt,HEAP_BASE+COMMAND_LINE_OFFSET};
        rejected_call(s,owner,"FreeEnvironmentStringsW",wrong[i]);
    }
    /* Ordinary release domains must not consume an environment result. */
    s->cpu.reg[1]=process_heap_handle(owner);s->cpu.reg[2]=0;s->cpu.reg[8]=address;expected=s->cpu;
    assert(!invoke(owner,&s->cpu,token("HeapFree"))&&!memcmp(&expected,&s->cpu,sizeof(expected)));direct_cases++;
    assert(!release(owner,address,ALLOCATION_CRT)&&find_allocation(owner,address,ALLOCATION_ENVIRONMENT));direct_cases++;
    s->cpu.reg[1]=address;expected=s->cpu;expected.reg[0]=1;
    assert(invoke(owner,&s->cpu,token("FreeEnvironmentStringsW"))&&!memcmp(&expected,&s->cpu,sizeof(expected)));
    assert(load(s,s->cpu.gs_base+0x68,4)==error&&!jn_prepared_memory(&s->cpu,address,1,0));direct_cases++;
    rejected_call(s,owner,"FreeEnvironmentStringsW",address);
    /* Reuse is legitimate; do not claim numerical addresses detect all stale
     * pointers. A new copy must replace prior contents after slot reuse. */
    assert(invoke(owner,&s->cpu,token("GetEnvironmentStringsW"))) ;
    assert(s->cpu.reg[0]==address&&!memcmp(checked(s,address,n*2,0),normal,n*2));direct_cases++;

    JNPreparedWin32 *other;JNPreparedSession *foreign=make(&other);
    assert(jn_prepared_win32_configure_environment(other,several,m));
    assert(invoke(other,&foreign->cpu,token("GetEnvironmentStringsW")));
    uint64_t foreign_address=foreign->cpu.reg[0];
    assert(!memcmp(checked(foreign,foreign_address,m*2,0),several,m*2));
    assert(!memcmp(checked(s,address,n*2,0),normal,n*2));direct_cases++;
    foreign->cpu.reg[1]=foreign_address;expected=foreign->cpu;
    assert(!invoke(owner,&foreign->cpu,token("FreeEnvironmentStringsW"))&&!memcmp(&expected,&foreign->cpu,sizeof(expected)));direct_cases++;
    /* A bare address can equal another session's address. The process-bound
     * CPU/backend pair is the ownership boundary; no host pointer is accepted. */
    dispose(foreign,other);dispose(s,owner);
    s=make(&owner);rejected_call(s,owner,"GetEnvironmentStringsW",0);dispose(s,owner);

    /* Real capacity exhaustion: all256 allocation records are live. */
    s=make(&owner);assert(jn_prepared_win32_configure_environment(owner,normal,n));
    for(unsigned i=0;i<256;i++)assert(allocate(owner,16,ALLOCATION_PROCESS));
    Allocation records[256];memcpy(records,owner->allocations,sizeof(records));size_t end=owner->heap_end;
    expected=s->cpu;expected.reg[0]=0;
    assert(invoke(owner,&s->cpu,token("GetEnvironmentStringsW"))&&!memcmp(&expected,&s->cpu,sizeof(expected)));
    assert(load(s,s->cpu.gs_base+0x68,4)==8&&!memcmp(records,owner->allocations,sizeof(records))&&end==owner->heap_end);direct_cases++;
    JNPreparedResult ignored={0};s->cpu.gs_base=jn_prepared_base-0x68;
    expected=s->cpu;
    assert(!invoke(owner,&s->cpu,token("GetEnvironmentStringsW"))&&!memcmp(&expected,&s->cpu,sizeof(expected)));
    assert(!memcmp(records,owner->allocations,sizeof(records))&&end==owner->heap_end);direct_cases++;
    (void)ignored;dispose(s,owner);
    printf("{\"sdkCases\":%u,\"configurationCases\":%u,\"directAndRejectionCases\":%u,"
           "\"exactUtf16Snapshots\":true,\"distinctCopyLifetime\":true,\"importAndResolvedCalls\":true,"
           "\"asciiNamesSortedUnique\":true,\"unknownStateRejected\":true,\"capacityFailureAtomic\":true,"
           "\"invalidReleaseStops\":true,\"gameplayQualified\":false,\"windowsOracleExecuted\":false}\n",
           sdk_cases,configuration_cases,direct_cases);
}

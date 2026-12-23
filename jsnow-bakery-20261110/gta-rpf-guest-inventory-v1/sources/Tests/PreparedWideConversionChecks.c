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
static uint64_t token(void) {
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,"WideCharToMultiByte"))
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
static void run_sdk(const uint16_t *source,size_t units,int length,size_t expected_count,unsigned page) {
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    if(!page)assert(jn_prepared_win32_configure_ansi_code_page(owner,1252));
    memcpy(checked(s,WC_SOURCE,units*2,1),source,units*2);
    memset(checked(s,WC_OUTPUT,4104,1),0xa5,4104);
    uint32_t capacity=4096,error=0x12345678;
    memcpy(checked(s,WC_PAGE,4,1),&page,4);memcpy(checked(s,WC_LENGTH,4,1),&length,4);
    memcpy(checked(s,WC_CAPACITY,4,1),&capacity,4);memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
    JNPreparedResult result={0};int status;unsigned slices=0;
    do { status=jn_prepared_session_step(s,73,&result);assert(++slices<2000); }while(status==JN_PREPARED_BUDGET&&!result.exited);
    assert(!status&&result.exited&&!result.exit_code&&!result.interpreter_instructions);
    assert(load(s,WC_QUERY,4)==expected_count&&load(s,WC_WRITTEN,4)==expected_count&&load(s,WC_RESOLVED,4)==expected_count);
    const uint8_t *output=checked(s,WC_OUTPUT,4104,0);
    for(size_t i=0;i<expected_count;i++)assert(output[i]==source[i]);
    for(size_t i=expected_count;i<4104;i++)assert(output[i]==0xa5);
    assert(load(s,WC_BEFORE,4)==error&&load(s,WC_AFTER,4)==error&&load(s,WC_DONE,4)==1);
    sdk_cases++;dispose(s,owner);
}
static void setup(JNPreparedSession *s) {
    for(unsigned i=0;i<16;i++)s->cpu.reg[i]=UINT64_C(0x1234567887654321)+i;
    s->cpu.reg[4]=JN_PREPARED_STACK_BASE+0xff00;s->cpu.flags=0x246;
    s->cpu.reg[1]=0;s->cpu.reg[2]=0;s->cpu.reg[8]=WC_SOURCE;s->cpu.reg[9]=2;
    const uint16_t source[]={'A','B',0};memcpy(checked(s,WC_SOURCE,sizeof(source),1),source,sizeof(source));
    memset(checked(s,WC_OUTPUT,4104,1),0xa5,4104);
    uint64_t args[4]={WC_OUTPUT,2,0,0};memcpy(checked(s,s->cpu.reg[4]+40,sizeof(args),1),args,sizeof(args));
    uint32_t error=0x4321;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
}
static void stack_arg(JNPreparedSession *s,unsigned index,uint64_t value) {
    memcpy(checked(s,s->cpu.reg[4]+40+(index-4)*8,8,1),&value,8);
}
static void rejected(JNPreparedSession *s,JNPreparedWin32 *owner) {
    JNPreparedCPU before=s->cpu;uint8_t output[4104];memcpy(output,checked(s,WC_OUTPUT,sizeof(output),0),sizeof(output));
    uint32_t error=(uint32_t)load(s,s->cpu.gs_base+0x68,4);
    assert(!invoke(owner,&s->cpu,token())&&!memcmp(&before,&s->cpu,sizeof(before)));
    assert(load(s,s->cpu.gs_base+0x68,4)==error&&!memcmp(output,checked(s,WC_OUTPUT,sizeof(output),0),sizeof(output)));direct_cases++;
}
static void parameter_error(JNPreparedSession *s,JNPreparedWin32 *owner) {
    JNPreparedCPU expected=s->cpu;expected.reg[0]=0;uint8_t output[4104];memcpy(output,checked(s,WC_OUTPUT,sizeof(output),0),sizeof(output));
    assert(invoke(owner,&s->cpu,token())&&!memcmp(&expected,&s->cpu,sizeof(expected)));
    assert(load(s,s->cpu.gs_base+0x68,4)==87&&!memcmp(output,checked(s,WC_OUTPUT,sizeof(output),0),sizeof(output)));direct_cases++;
}
int main(void) {
    uint16_t environment[21];const char env[]="JSNOW_RUNTIME=JSNOW\0";
    for(unsigned i=0;i<21;i++)environment[i]=(unsigned char)env[i];
    const uint16_t exact[]={'A','B'},embedded[]={'A',0,'B',0},empty[]={0};
    uint16_t ascii[128],maximum[4096];for(unsigned i=0;i<128;i++)ascii[i]=(uint16_t)i;
    for(unsigned i=0;i<4096;i++)maximum[i]='x';
    for(unsigned page=0;page<=1252;page+=1252) {
        run_sdk(environment,21,21,21,page);run_sdk(exact,2,2,2,page);
        run_sdk(embedded,4,4,4,page);run_sdk(embedded,4,-1,2,page);
        run_sdk(empty,1,-1,1,page);run_sdk(ascii,128,128,128,page);run_sdk(maximum,4096,4096,4096,page);
    }
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    assert(!jn_prepared_win32_configure_ansi_code_page(NULL,1252));configuration_cases++;
    assert(!jn_prepared_win32_configure_ansi_code_page(owner,0)&&!owner->ansi_code_page);configuration_cases++;
    assert(!jn_prepared_win32_configure_ansi_code_page(owner,65001)&&!owner->ansi_code_page);configuration_cases++;
    setup(s);rejected(s,owner); /* unknown ACP, not silently inherited */
    assert(!jn_prepared_win32_configure_ansi_code_page(owner,1252));configuration_cases++;
    dispose(s,owner);s=make(&owner);
    assert(jn_prepared_win32_configure_ansi_code_page(owner,1252));
    assert(!jn_prepared_win32_configure_ansi_code_page(owner,437)&&owner->ansi_code_page==1252);configuration_cases++;
    assert(jn_prepared_win32_configure_ansi_code_page(owner,1252));configuration_cases++;
    setup(s);JNPreparedCPU expected=s->cpu;expected.reg[0]=2;
    assert(invoke(owner,&s->cpu,token())&&!memcmp(&expected,&s->cpu,sizeof(expected)));
    assert(!memcmp(checked(s,WC_OUTPUT,2,0),"AB",2)&&load(s,s->cpu.gs_base+0x68,4)==0x4321);direct_cases++;
    assert(!jn_prepared_win32_configure_ansi_code_page(owner,1252));configuration_cases++;
    setup(s);stack_arg(s,4,UINT64_MAX);stack_arg(s,5,0);expected=s->cpu;expected.reg[0]=2;
    assert(invoke(owner,&s->cpu,token())&&!memcmp(&expected,&s->cpu,sizeof(expected)));direct_cases++;
    setup(s);s->cpu.reg[1]=UINT64_C(0x87654321000004e4);s->cpu.reg[2]=UINT64_C(0x1234567800000000);
    s->cpu.reg[9]=UINT64_C(0xabcdef1200000002);stack_arg(s,5,UINT64_C(0xdeadbeef00000002));expected=s->cpu;expected.reg[0]=2;
    assert(invoke(owner,&s->cpu,token())&&!memcmp(&expected,&s->cpu,sizeof(expected)));direct_cases++;
    for(unsigned i=0;i<5;i++) {
        setup(s);if(i<2)s->cpu.reg[1]=i ? 437:65001;
        else if(i==2)s->cpu.reg[2]=0x400;
        else stack_arg(s,i==3 ? 6:7,WC_OUTPUT);
        rejected(s,owner);
    }
    const uint16_t unsupported[]={0x80,0x03a9,0xd800,0xdc00};
    for(unsigned i=0;i<4;i++) {
        setup(s);memcpy(checked(s,WC_SOURCE,2,1),unsupported+i,2);rejected(s,owner);
    }
    setup(s);stack_arg(s,5,1);rejected(s,owner);
    setup(s);stack_arg(s,4,0);rejected(s,owner);
    setup(s);stack_arg(s,4,WC_SOURCE+1);rejected(s,owner);
    setup(s);stack_arg(s,4,WC_SOURCE);stack_arg(s,5,0);rejected(s,owner);
    setup(s);s->cpu.reg[8]=0;rejected(s,owner);
    setup(s);s->cpu.reg[8]=UINT64_MAX;rejected(s,owner);
    setup(s);s->cpu.reg[8]=HEAP_BASE+4095;rejected(s,owner);
    setup(s);stack_arg(s,4,jn_prepared_base);rejected(s,owner);
    setup(s);s->cpu.reg[9]=4097;rejected(s,owner);
    setup(s);memcpy(checked(s,WC_SOURCE,sizeof(maximum),1),maximum,sizeof(maximum));s->cpu.reg[9]=UINT32_MAX;rejected(s,owner);
    setup(s);s->cpu.reg[9]=0;parameter_error(s,owner);
    setup(s);s->cpu.reg[9]=UINT32_C(0xfffffffe);parameter_error(s,owner);
    setup(s);stack_arg(s,5,UINT32_MAX);parameter_error(s,owner);
    setup(s);stack_arg(s,4,WC_SOURCE);parameter_error(s,owner);
    /* A read-only error output cannot be fabricated as an API failure. */
    setup(s);s->cpu.reg[9]=0;s->cpu.gs_base=jn_prepared_base-0x68;
    expected=s->cpu;assert(!invoke(owner,&s->cpu,token())&&!memcmp(&expected,&s->cpu,sizeof(expected)));direct_cases++;
    dispose(s,owner);s=make(&owner);assert(jn_prepared_win32_configure_ansi_code_page(owner,1252));
    setup(s);s->cpu.reg[4]=UINT64_MAX-8;rejected(s,owner);
    setup(s);s->cpu.reg[4]=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-8;rejected(s,owner);
    setup(s);assert(invoke(owner,&s->cpu,token()));
    JNPreparedWin32 *other;JNPreparedSession *foreign=make(&other);setup(foreign);expected=foreign->cpu;
    assert(!invoke(owner,&foreign->cpu,token())&&!memcmp(&expected,&foreign->cpu,sizeof(expected)));direct_cases++;
    dispose(foreign,other);dispose(s,owner);
    printf("{\"sdkCases\":%u,\"configurationCases\":%u,\"directAndRejectionCases\":%u,"
           "\"ascii1252BytesExact\":true,\"eightArgumentAbi\":true,\"queryAndOutput\":true,"
           "\"embeddedZerosAndTerminatedInput\":true,\"boundedOutputSentinels\":true,"
           "\"unsupportedModesStop\":true,\"unknownAcpRejected\":true,"
           "\"gameplayQualified\":false,\"windowsOracleExecuted\":false}\n",sdk_cases,configuration_cases,direct_cases);
}

#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static unsigned sdk_cases,direct_cases,rejected_cases,error_cases;
static uint16_t expected_words[256];
static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static uint32_t load(JNPreparedSession *s,uint64_t address) {
    uint32_t value;memcpy(&value,checked(s,address,4,0),4);return value;
}
static void store(JNPreparedSession *s,uint64_t address,uint32_t value) { memcpy(checked(s,address,4,1),&value,4); }
static uint64_t token(void) {
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,"MultiByteToWideChar"))
        return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(0);return 0;
}
static JNPreparedSession *make(JNPreparedWin32 **owner,unsigned configured) {
    *owner=jn_prepared_win32_create();assert(*owner);
    if(configured)assert(jn_prepared_win32_configure_ansi_code_page(*owner,1252));
    JNPreparedBackend backend=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    assert(s&&!status);return s;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *owner) { jn_prepared_session_destroy(s);jn_prepared_win32_destroy(owner); }
static void run_sdk(const uint8_t *source,size_t bytes,int length,size_t count,unsigned page,unsigned flags) {
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner,1);
    memcpy(checked(s,MB_SOURCE,bytes,1),source,bytes);memset(checked(s,MB_OUTPUT,8208,1),0xa5,8208);
    store(s,MB_PAGE,page);store(s,MB_FLAGS,flags);store(s,MB_LENGTH,(uint32_t)length);store(s,MB_CAPACITY,(uint32_t)count);
    JNPreparedResult result={0};int status;unsigned slices=0;
    do {status=jn_prepared_session_step(s,73,&result);assert(++slices<2000);}while(status==JN_PREPARED_BUDGET&&!result.exited);
    assert(!status&&result.exited&&!result.exit_code&&!result.interpreter_instructions);
    assert(load(s,MB_QUERY)==count&&load(s,MB_WRITTEN)==count&&load(s,MB_RESOLVED)==count);
    const uint8_t *output=checked(s,MB_OUTPUT,8208,0);
    for(size_t i=0;i<count;i++) {uint16_t actual;memcpy(&actual,output+i*2,2);assert(actual==expected_words[source[i]]);}
    for(size_t i=count*2;i<8208;i++)assert(output[i]==0xa5);
    assert(load(s,MB_BEFORE)==0x12345678&&load(s,MB_AFTER)==0x12345678&&load(s,MB_DONE)==1);
    sdk_cases++;dispose(s,owner);
}
static void arg(JNPreparedSession *s,unsigned index,uint64_t value) { memcpy(checked(s,s->cpu.reg[4]+40+(index-4)*8,8,1),&value,8); }
static void setup(JNPreparedSession *s) {
    for(unsigned i=0;i<16;i++)s->cpu.reg[i]=UINT64_C(0x1234567887654321)+i;
    s->cpu.reg[4]=JN_PREPARED_STACK_BASE+0xff00;s->cpu.flags=0x246;memset(s->cpu.xmm,0x5a,sizeof(s->cpu.xmm));
    s->cpu.reg[1]=1252;s->cpu.reg[2]=1;s->cpu.reg[8]=MB_SOURCE;s->cpu.reg[9]=2;
    const uint8_t input[]={0x80,0x81,0};memcpy(checked(s,MB_SOURCE,sizeof(input),1),input,sizeof(input));
    memset(checked(s,MB_OUTPUT,8208,1),0xa5,8208);arg(s,4,MB_OUTPUT);arg(s,5,2);store(s,JN_PREPARED_THREAD_BASE+0x68,0x4321);
}
static void reject(JNPreparedSession *s,JNPreparedWin32 *owner) {
    JNPreparedCPU before=s->cpu;uint8_t output[8208];memcpy(output,checked(s,MB_OUTPUT,sizeof(output),0),sizeof(output));
    assert(!invoke(owner,&s->cpu,token())&&!memcmp(&before,&s->cpu,sizeof(before)));
    assert(load(s,JN_PREPARED_THREAD_BASE+0x68)==0x4321&&!memcmp(output,checked(s,MB_OUTPUT,sizeof(output),0),sizeof(output)));
    rejected_cases++;
}
static void parameter_error(JNPreparedSession *s,JNPreparedWin32 *owner) {
    JNPreparedCPU expected=s->cpu;expected.reg[0]=0;
    assert(invoke(owner,&s->cpu,token())&&!memcmp(&expected,&s->cpu,sizeof(expected)));
    assert(load(s,s->cpu.gs_base+0x68)==87);const uint8_t *p=checked(s,MB_OUTPUT,8208,0);
    for(unsigned i=0;i<8208;i++)assert(p[i]==0xa5);error_cases++;
}
int main(int argc,char **argv) {
    assert(argc==2);FILE *table=fopen(argv[1],"rb");assert(table);
    assert(fread(expected_words,1,sizeof(expected_words),table)==sizeof(expected_words)&&fgetc(table)==EOF);fclose(table);
    const uint8_t exact[]={'A','B'},embedded[]={'A',0,0x80,0},empty[]={0};
    uint8_t all[256],maximum[4096];for(unsigned i=0;i<256;i++)all[i]=(uint8_t)i;memset(maximum,0xe9,sizeof(maximum));
    for(unsigned mode=0;mode<4;mode++) {
        unsigned page=mode<2 ? 0:1252,flags=mode&1;
        run_sdk(exact,2,2,2,page,flags);run_sdk(embedded,4,4,4,page,flags);run_sdk(embedded,4,-1,2,page,flags);
        run_sdk(empty,1,-1,1,page,flags);run_sdk(all,256,256,256,page,flags);
        run_sdk(maximum,sizeof(maximum),4096,4096,page,flags);maximum[4095]=0;
        run_sdk(maximum,sizeof(maximum),-1,4096,page,flags);maximum[4095]=0xe9;
    }
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner,1);
    for(unsigned mode=0;mode<5;mode++) {
        setup(s);uint64_t output=MB_OUTPUT;
        if(mode==0){arg(s,4,UINT64_MAX);arg(s,5,0);}
        if(mode==1){arg(s,4,MB_SOURCE);arg(s,5,0);}
        if(mode==2){output++;arg(s,4,output);}
        if(mode==3){s->cpu.reg[1]=UINT64_C(0xdeadbeef000004e4);s->cpu.reg[2]=UINT64_C(0xabcdef1200000001);s->cpu.reg[9]=UINT64_C(0x1122334400000002);arg(s,5,UINT64_C(0xdeadbeef00000002));}
        if(mode==4){s->cpu.reg[8]=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-2;uint8_t *tail=checked(s,s->cpu.reg[8],2,1);tail[0]=0x8d;tail[1]=0; s->cpu.reg[9]=UINT32_MAX;}
        JNPreparedCPU expected=s->cpu;expected.reg[0]=2;assert(invoke(owner,&s->cpu,token())&&!memcmp(&expected,&s->cpu,sizeof(expected)));
        assert(load(s,s->cpu.gs_base+0x68)==0x4321);
        const uint8_t *p=checked(s,MB_OUTPUT,8208,0);
        if(mode<2)for(unsigned i=0;i<8208;i++)assert(p[i]==0xa5);
        else {uint16_t a,b;memcpy(&a,checked(s,output,4,0),2);memcpy(&b,checked(s,output+2,2,0),2);
            assert(a==expected_words[mode==4 ? 0x8d:0x80]&&b==expected_words[mode==4 ? 0:0x81]);
            for(unsigned i=0;i<8208;i++)if(i<output-MB_OUTPUT||i>=output-MB_OUTPUT+4)assert(p[i]==0xa5);}
        direct_cases++;
    }
    const uint32_t pages[]={1,437,65001,UINT32_MAX},flags[]={2,3,4,8,0x400,UINT32_MAX};
    for(unsigned i=0;i<4;i++){setup(s);s->cpu.reg[1]=pages[i];reject(s,owner);}
    for(unsigned i=0;i<6;i++){setup(s);s->cpu.reg[2]=flags[i];reject(s,owner);}
    setup(s);arg(s,5,1);reject(s,owner);setup(s);arg(s,4,0);reject(s,owner);
    setup(s);arg(s,4,MB_SOURCE+1);reject(s,owner);setup(s);arg(s,4,MB_SOURCE-1);reject(s,owner);
    setup(s);arg(s,4,jn_prepared_base);reject(s,owner);setup(s);arg(s,4,UINT64_MAX);reject(s,owner);
    const uint64_t sources[]={0,UINT64_MAX,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-1,UINT64_C(0x90000000)};
    for(unsigned i=0;i<4;i++){setup(s);s->cpu.reg[8]=sources[i];reject(s,owner);}
    setup(s);s->cpu.reg[9]=4097;reject(s,owner);
    setup(s);memcpy(checked(s,MB_SOURCE,sizeof(maximum),1),maximum,sizeof(maximum));s->cpu.reg[9]=UINT32_MAX;reject(s,owner);
    setup(s);s->cpu.reg[9]=0;parameter_error(s,owner);setup(s);s->cpu.reg[9]=UINT32_C(0xfffffffe);parameter_error(s,owner);
    setup(s);arg(s,5,UINT32_MAX);parameter_error(s,owner);setup(s);arg(s,4,MB_SOURCE);parameter_error(s,owner);
    setup(s);s->cpu.reg[9]=0;s->cpu.gs_base=jn_prepared_base-0x68;reject(s,owner);s->cpu.gs_base=JN_PREPARED_THREAD_BASE;
    setup(s);s->cpu.reg[4]=UINT64_MAX-8;reject(s,owner);setup(s);s->cpu.reg[4]=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-8;reject(s,owner);
    setup(s);assert(invoke(owner,&s->cpu,token()));
    JNPreparedWin32 *other;JNPreparedSession *foreign=make(&other,1);setup(foreign);reject(foreign,owner);dispose(foreign,other);dispose(s,owner);
    s=make(&owner,0);setup(s);reject(s,owner);dispose(s,owner);
    printf("{\"sdkCases\":%u,\"directCases\":%u,\"rejectedCases\":%u,\"parameterErrors\":%u,\"mappingEntries\":256,\"queryAndOutput\":true,\"sixArgumentAbi\":true,\"paddingPreserved\":true,\"windowsOracleExecuted\":false,\"gameplayQualified\":false}\n",sdk_cases,direct_cases,rejected_cases,error_cases);
}

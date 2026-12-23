#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static uint16_t table[256][2];
static unsigned sdk_cases,direct_cases,rejected_cases,error_cases;
static uint8_t *ptr(JNPreparedSession *s,uint64_t a,size_t n,int w){uint8_t*p=jn_prepared_memory(&s->cpu,a,n,w);assert(p);return p;}
static uint32_t value(JNPreparedSession *s,uint64_t a){uint32_t v;memcpy(&v,ptr(s,a,4,0),4);return v;}
static void store(JNPreparedSession *s,uint64_t a,uint32_t v){memcpy(ptr(s,a,4,1),&v,4);}
static uint16_t expected(uint16_t w){for(unsigned i=0;i<256;i++)if(table[i][0]==w)return table[i][1];assert(0);return 0;}
static uint64_t api(void){for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,"GetStringTypeW"))return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;assert(0);return 0;}
static JNPreparedSession *make(JNPreparedWin32 **o){*o=jn_prepared_win32_create();assert(*o);JNPreparedBackend b=jn_prepared_win32_backend(*o);int status;JNPreparedSession*s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);assert(s&&!status);return s;}
static void done(JNPreparedSession*s,JNPreparedWin32*o){jn_prepared_session_destroy(s);jn_prepared_win32_destroy(o);}
static void sdk(const uint16_t *source,size_t units,int length,size_t count){
    JNPreparedWin32*o;JNPreparedSession*s=make(&o);memcpy(ptr(s,TYPE_SOURCE,units*2,1),source,units*2);
    memset(ptr(s,TYPE_FIRST,8208,1),0xa5,8208);memset(ptr(s,TYPE_SECOND,8208,1),0xa5,8208);store(s,TYPE_SELECTOR,1);store(s,TYPE_LENGTH,(uint32_t)length);
    JNPreparedResult r={0};int status;unsigned slices=0;do{status=jn_prepared_session_step(s,73,&r);assert(++slices<2000);}while(status==JN_PREPARED_BUDGET&&!r.exited);
    assert(!status&&r.exited&&!r.exit_code&&!r.interpreter_instructions&&value(s,TYPE_IMPORTED_OK)==1&&value(s,TYPE_RESOLVED_OK)==1);
    for(unsigned buffer=0;buffer<2;buffer++){
        const uint8_t*p=ptr(s,buffer?TYPE_SECOND:TYPE_FIRST,8208,0);
        for(size_t i=0;i<count;i++){uint16_t v;memcpy(&v,p+i*2,2);assert(v==expected(source[i]));}
        for(size_t i=count*2;i<8208;i++)assert(p[i]==0xa5);
    }
    assert(value(s,TYPE_AFTER)==0x12345678&&value(s,TYPE_DONE)==1);sdk_cases++;done(s,o);
}
static void setup(JNPreparedSession*s){
    for(unsigned i=0;i<16;i++)s->cpu.reg[i]=UINT64_C(0xdeadbeef12345678)+i;
    s->cpu.reg[4]=JN_PREPARED_STACK_BASE+0xff00;s->cpu.reg[1]=1;s->cpu.reg[2]=TYPE_SOURCE;s->cpu.reg[8]=2;s->cpu.reg[9]=TYPE_FIRST;s->cpu.flags=0x246;memset(s->cpu.xmm,0x5a,sizeof(s->cpu.xmm));
    const uint16_t source[]={'A','0',0};memcpy(ptr(s,TYPE_SOURCE,sizeof(source),1),source,sizeof(source));memset(ptr(s,TYPE_FIRST,8208,1),0xa5,8208);store(s,JN_PREPARED_THREAD_BASE+0x68,0x4321);
}
static void reject(JNPreparedSession*s,JNPreparedWin32*o){
    JNPreparedCPU before=s->cpu;uint8_t output[8208];memcpy(output,ptr(s,TYPE_FIRST,sizeof(output),0),sizeof(output));
    assert(!invoke(o,&s->cpu,api())&&!memcmp(&before,&s->cpu,sizeof(before)));assert(value(s,JN_PREPARED_THREAD_BASE+0x68)==0x4321&&!memcmp(output,ptr(s,TYPE_FIRST,sizeof(output),0),sizeof(output)));rejected_cases++;
}
static void error(JNPreparedSession*s,JNPreparedWin32*o){JNPreparedCPU v=s->cpu;v.reg[0]=0;assert(invoke(o,&s->cpu,api())&&!memcmp(&v,&s->cpu,sizeof(v)));assert(value(s,s->cpu.gs_base+0x68)==87);const uint8_t*p=ptr(s,TYPE_FIRST,8208,0);for(unsigned i=0;i<8208;i++)assert(p[i]==0xa5);error_cases++;}
int main(int argc,char**argv){
    assert(argc==2);FILE*f=fopen(argv[1],"rb");assert(f&&fread(table,1,sizeof(table),f)==sizeof(table)&&fgetc(f)==EOF);fclose(f);
    uint16_t all[256],maximum[4096];for(unsigned i=0;i<256;i++)all[i]=table[i][0];for(unsigned i=0;i<4096;i++)maximum[i]='A';
    const uint16_t exact[]={'A','0'},embedded[]={'A',0,0x20ac,0},empty[]={0};
    sdk(all,256,256,256);sdk(exact,2,2,2);sdk(embedded,4,4,4);sdk(embedded,4,-1,2);sdk(embedded,4,-2,2);sdk(empty,1,-1,1);sdk(maximum,4096,4096,4096);maximum[4095]=0;sdk(maximum,4096,-1,4096);maximum[4095]='A';
    JNPreparedWin32*o;JNPreparedSession*s=make(&o);
    for(unsigned mode=0;mode<4;mode++){
        setup(s);uint64_t output=TYPE_FIRST;
        if(mode==0){s->cpu.reg[1]=UINT64_C(0x1234567800000001);s->cpu.reg[8]=UINT64_C(0xdeadbeef00000002);}
        if(mode==1){const uint16_t words[]={'A','0'};s->cpu.reg[2]=TYPE_SOURCE+1;memcpy(ptr(s,TYPE_SOURCE+1,4,1),words,4);output++;s->cpu.reg[9]=output;}
        if(mode==2){s->cpu.reg[2]=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-2;s->cpu.reg[8]=1;uint16_t w=0x20ac;memcpy(ptr(s,s->cpu.reg[2],2,1),&w,2);}
        if(mode==3){s->cpu.reg[9]=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-4;output=s->cpu.reg[9];}
        JNPreparedCPU v=s->cpu;v.reg[0]=1;assert(invoke(o,&s->cpu,api())&&!memcmp(&v,&s->cpu,sizeof(v)));assert(value(s,s->cpu.gs_base+0x68)==0x4321);
        unsigned n=mode==2?1:2;for(unsigned i=0;i<n;i++){uint16_t w;memcpy(&w,ptr(s,output+i*2,2,0),2);assert(w==expected(mode==2?0x20ac:i?'0':'A'));}
        if(mode!=3){const uint8_t*p=ptr(s,TYPE_FIRST,8208,0);for(unsigned i=0;i<8208;i++)if(i<output-TYPE_FIRST||i>=output-TYPE_FIRST+n*2)assert(p[i]==0xa5);}direct_cases++;
    }
    const uint32_t selectors[]={0,2,3,4,UINT32_MAX};for(unsigned i=0;i<5;i++){setup(s);s->cpu.reg[1]=selectors[i];reject(s,o);}
    setup(s);s->cpu.reg[8]=0;reject(s,o);setup(s);s->cpu.reg[8]=4097;reject(s,o);
    setup(s);memcpy(ptr(s,TYPE_SOURCE,sizeof(maximum),1),maximum,sizeof(maximum));s->cpu.reg[8]=UINT32_MAX;reject(s,o);
    const uint16_t unsupported[]={0x03a9,0x2603,0xd800,0xdc00};for(unsigned i=0;i<4;i++){setup(s);memcpy(ptr(s,TYPE_SOURCE,2,1),unsupported+i,2);reject(s,o);}
    const uint64_t sources[]={UINT64_MAX,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-1,UINT64_C(0x90000000)};
    for(unsigned i=0;i<3;i++){setup(s);s->cpu.reg[2]=sources[i];reject(s,o);}
    const uint64_t outputs[]={0,UINT64_MAX,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-3,UINT64_C(0x140000000),TYPE_SOURCE+1,TYPE_SOURCE-1};
    for(unsigned i=0;i<6;i++){setup(s);s->cpu.reg[9]=outputs[i];reject(s,o);}
    setup(s);s->cpu.reg[2]=0;error(s,o);setup(s);s->cpu.reg[9]=TYPE_SOURCE;error(s,o);
    setup(s);s->cpu.reg[2]=0;s->cpu.gs_base=jn_prepared_base-0x68;reject(s,o);s->cpu.gs_base=JN_PREPARED_THREAD_BASE;
    setup(s);assert(invoke(o,&s->cpu,api()));JNPreparedWin32*other;JNPreparedSession*foreign=make(&other);setup(foreign);reject(foreign,o);done(foreign,other);done(s,o);
    printf("{\"sdkCases\":%u,\"directCases\":%u,\"rejectedCases\":%u,\"parameterErrors\":%u,\"mappingEntries\":256,\"negativeIncludesTerminator\":true,\"windowsOracleExecuted\":false,\"gameplayQualified\":false}\n",sdk_cases,direct_cases,rejected_cases,error_cases);
}

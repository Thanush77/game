/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <stdlib.h>
static int map_payload_fail;
static unsigned map_payload_calls;
void *jn_map_check_alloc(size_t bytes) {
    map_payload_calls++;return map_payload_fail ? NULL:malloc(bytes);
}
#define JN_MAP_ALLOC jn_map_check_alloc
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#ifndef MAP_DONE
#error Owned MapString SDK fixture symbols required
#endif
#define MAP_CHECK_ERROR UINT32_C(0x12345678)
#define MAP_CHECK_BYTES 8192
static unsigned sdk_cases,rejected_cases,direct_cases;
static const char *case_name;
static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static void put(JNPreparedSession *s,uint64_t address,uint64_t value) {
    memcpy(checked(s,address,8,1),&value,8);
}
static uint64_t get(JNPreparedSession *s,uint64_t address) {
    uint64_t value;memcpy(&value,checked(s,address,8,0),8);return value;
}
static uint32_t error_value(JNPreparedSession *s) {
    uint32_t value;memcpy(&value,checked(s,s->cpu.gs_base+0x68,4,0),4);return value;
}
static void name(JNPreparedSession *s,const char *value) {
    size_t n=strlen(value);assert(n<85);uint16_t text[85]={0};
    for(size_t i=0;i<n;i++)text[i]=(unsigned char)value[i];
    memcpy(checked(s,MAP_NAME,sizeof(text),1),text,sizeof(text));
}
static JNPreparedSession *make(JNPreparedWin32 **state,unsigned mode,const char *user,const char *system) {
    *state=jn_prepared_win32_create();assert(*state);
    if(user)assert(system && jn_prepared_win32_configure_locales(*state,user,system));
    JNPreparedBackend backend=jn_prepared_win32_backend(*state);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    assert(s&&!status);put(s,MAP_MODE,mode);put(s,MAP_LOCALE,MAP_NAME);name(s,"en-US");
    put(s,MAP_FLAGS,0x200);put(s,MAP_SOURCE,MAP_INPUT);put(s,MAP_SOURCE_COUNT,UINT64_MAX);
    put(s,MAP_DESTINATION,MAP_OUTPUT);put(s,MAP_DESTINATION_COUNT,64);
    put(s,MAP_VERSION,0);put(s,MAP_RESERVED,0);put(s,MAP_SORT_HANDLE,0);
    memset(checked(s,MAP_INPUT,MAP_CHECK_BYTES,1),0xcc,MAP_CHECK_BYTES);
    memset(checked(s,MAP_OUTPUT,MAP_CHECK_BYTES,1),0xa5,MAP_CHECK_BYTES);
    const uint16_t input[]={'a','B',0};memcpy(checked(s,MAP_INPUT,sizeof(input),1),input,sizeof(input));
    uint32_t error=MAP_CHECK_ERROR;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
    map_payload_fail=0;map_payload_calls=0;return s;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *state) {
    map_payload_fail=0;jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));
    jn_prepared_win32_destroy(state);
}
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<20000;i++) {
        JNPreparedResult result;int status=jn_prepared_session_step(s,127,&result);
        assert(!result.interpreter_instructions);
        if(status!=JN_PREPARED_OK && status!=JN_PREPARED_BUDGET)return status;
        if(result.exited)return status;
    }
    assert(0);return -1;
}
/* Snapshot only readable regions; NOACCESS-tail tests choose the first page.
 * Expected writes are overlaid byte-for-byte, so prefix/tail canaries and
 * unaligned output are checked without assuming WCHAR-aligned host access. */
static void verify(JNPreparedSession *s,unsigned expected,uint32_t error,
        uint64_t destination,const uint16_t *wanted,size_t wanted_units,
        size_t input_bytes,size_t output_bytes) {
    uint8_t before_input[MAP_CHECK_BYTES],before_output[MAP_CHECK_BYTES];
    assert(input_bytes<=sizeof(before_input)&&output_bytes<=sizeof(before_output));
    if(input_bytes)memcpy(before_input,checked(s,MAP_INPUT,input_bytes,0),input_bytes);
    if(output_bytes)memcpy(before_output,checked(s,MAP_OUTPUT,output_bytes,0),output_bytes);
    if(wanted_units) {
        assert(wanted && expected==wanted_units);
        if(destination>=MAP_INPUT && destination-MAP_INPUT<=input_bytes && wanted_units*2<=input_bytes-(destination-MAP_INPUT))
            memcpy(before_input+(destination-MAP_INPUT),wanted,wanted_units*2);
        else {
            assert(destination>=MAP_OUTPUT && destination-MAP_OUTPUT<=output_bytes && wanted_units*2<=output_bytes-(destination-MAP_OUTPUT));
            memcpy(before_output+(destination-MAP_OUTPUT),wanted,wanted_units*2);
        }
    }
    int status=run(s);
    if(status || !s->result.exited || !get(s,MAP_DONE))
        fprintf(stderr,"map-string %s status=%d ip=%llx target=%llx\n",case_name?case_name:"<unnamed>",status,
            (unsigned long long)s->cpu.ip,(unsigned long long)s->result.stop_target);
    assert(!status && s->result.exited && !s->result.exit_code && get(s,MAP_DONE));
    assert(get(s,MAP_BEFORE)==MAP_CHECK_ERROR && get(s,MAP_RESULT)==expected && get(s,MAP_AFTER)==error);
    assert(error_value(s)==error);
    if(input_bytes)assert(!memcmp(before_input,checked(s,MAP_INPUT,input_bytes,0),input_bytes));
    if(output_bytes)assert(!memcmp(before_output,checked(s,MAP_OUTPUT,output_bytes,0),output_bytes));
    sdk_cases++;
}
static void stopped(JNPreparedSession *s,unsigned expected,size_t input_bytes,size_t output_bytes) {
    uint8_t before_input[MAP_CHECK_BYTES],before_output[MAP_CHECK_BYTES];
    if(input_bytes)memcpy(before_input,checked(s,MAP_INPUT,input_bytes,0),input_bytes);
    if(output_bytes)memcpy(before_output,checked(s,MAP_OUTPUT,output_bytes,0),output_bytes);
    int status=run(s);
    if(status!=(int)expected)fprintf(stderr,"map-string stop %s expected=%u actual=%d target=%llx\n",
        case_name?case_name:"<unnamed>",expected,status,(unsigned long long)s->result.stop_target);
    assert(status==(int)expected && !s->result.exited && !get(s,MAP_DONE));
    assert(error_value(s)==MAP_CHECK_ERROR);
    if(input_bytes)assert(!memcmp(before_input,checked(s,MAP_INPUT,input_bytes,0),input_bytes));
    if(output_bytes)assert(!memcmp(before_output,checked(s,MAP_OUTPUT,output_bytes,0),output_bytes));
    rejected_cases++;
}
struct MapVector {
    const char *label,*locale;
    uint32_t flags;
    int32_t count;
    uint16_t input[12],output[12];
    unsigned units;
};
/* Small, explicit pinned-model reference cases. These are NOT generated by
 * the mapper under test or a live Windows oracle. The pinned standard maps
 * intentionally differ from linguistic maps for dotless I/dotted I/final sigma.
 * Inputs, exact UTF-16 units and expected non-round-trip outcomes stay visible. */
static const struct MapVector vectors[]={
    {"ascii-upper","en-US",0x200,-1,{'A','b',' ','c','9',0},{'A','B',' ','C','9',0},6},
    {"ascii-lower","en-US",0x100,-1,{'A','b',' ','C','9',0},{'a','b',' ','c','9',0},6},
    {"positive-no-terminator","en-US",0x200,2,{'a','b','c',0},{'A','B'},2},
    {"embedded-NUL-positive","en-US",0x200,3,{'a',0,'b',0},{'A',0,'B'},3},
    {"negative-other-than-minus-one","en-US",0x100,-2,{'A','B',0},{'a','b',0},3},
    {"empty-terminated","en-US",0x200,-1,{0},{0},1},
    {"standard-Turkish-uppercase","tr-TR",0x200,-1,{'i',0x131,0},{'I',0x131,0},3},
    {"standard-Turkish-lowercase","tr-TR",0x100,-1,{'I',0x130,0},{'i',0x130,0},3},
    {"linguistic-Turkish-uppercase","tr-TR",0x01000200,-1,{'i',0x131,0},{0x130,'I',0},3},
    {"linguistic-Turkish-lowercase","tr-TR",0x01000100,-1,{'I',0x130,0},{0x131,'i',0},3},
    {"linguistic-English-uppercase","en-US",0x01000200,-1,{'i',0x131,0},{'I','I',0},3},
    {"linguistic-English-lowercase","en-US",0x01000100,-1,{'I',0x130,0},{'i','i',0},3},
    {"standard-final-sigma","el-GR",0x200,-1,{0x3c2,0x3c3,0},{0x3c2,0x3a3,0},3},
    {"linguistic-final-sigma","el-GR",0x01000200,-1,{0x3c2,0x3c3,0},{0x3a3,0x3a3,0},3},
    {"lowercase-is-not-contextual-final-sigma","el-GR",0x100,-1,{0x39f,0x3a3,0},{0x3bf,0x3c3,0},3},
    {"Deseret-upper-pair","en-US",0x200,-1,{0xd801,0xdc28,0},{0xd801,0xdc00,0},3},
    {"Deseret-lower-pair","en-US",0x01000100,-1,{0xd801,0xdc00,0},{0xd801,0xdc28,0},3},
    {"unpaired-surrogates","en-US",0x200,-1,{0xd801,'a',0xdc00,0},{0xd801,'A',0xdc00,0},4},
    {"byte-reverse-after-uppercase","en-US",0xa00,-1,{'a',0x3c3,0},{0x4100,0xa303,0},3},
    {"byte-reverse-after-lowercase","en-US",0x900,2,{'A','B',0},{0x6100,0x6200},2},
    {"invariant-without-process-profile","",0x200,-1,{'a',0},{'A',0},2},
    {"known-sort-alias","de-DE_phoneb",0x01000200,-1,{'a',0},{'A',0},2}
};
static void direct_stack(JNPreparedSession *s,uint64_t rsp) {
    s->cpu.reg[4]=rsp;
    const uint64_t values[]={MAP_OUTPUT,64,0,0,0};
    for(unsigned i=0;i<5;i++)put(s,rsp+40+i*8,values[i]);
}
int main(int argc,char **argv) {
    assert(argc==2);
    for(unsigned mode=0;mode<2;mode++) {
        for(size_t i=0;i<sizeof(vectors)/sizeof(*vectors);i++) {
            const struct MapVector *v=vectors+i;case_name=v->label;JNPreparedWin32 *state;
            JNPreparedSession *s=make(&state,mode,NULL,NULL);name(s,v->locale);
            put(s,MAP_FLAGS,v->flags);put(s,MAP_SOURCE_COUNT,(uint64_t)(int64_t)v->count);
            memcpy(checked(s,MAP_INPUT,sizeof(v->input),1),v->input,sizeof(v->input));
            verify(s,v->units,MAP_CHECK_ERROR,MAP_OUTPUT,v->output,v->units,MAP_CHECK_BYTES,MAP_CHECK_BYTES);
            assert(!jn_prepared_win32_configure_locales(state,"en-US","en-US"));dispose(s,state);
        }
        for(unsigned kind=0;kind<17;kind++) {
            case_name="API-argument-error";JNPreparedWin32 *state;JNPreparedSession *s=make(&state,mode,NULL,NULL);
            uint32_t error=87;
            if(kind==0)put(s,MAP_SOURCE,0);
            if(kind==1)put(s,MAP_SOURCE_COUNT,0);
            if(kind==2)put(s,MAP_DESTINATION_COUNT,UINT64_MAX);
            if(kind==3)put(s,MAP_RESERVED,UINT64_C(1)<<40);
            if(kind==4) { put(s,MAP_DESTINATION,0);error=122; }
            if(kind==5) { put(s,MAP_DESTINATION_COUNT,2);error=122; }
            if(kind==6) { put(s,MAP_FLAGS,0);error=1004; }
            if(kind==7) { put(s,MAP_FLAGS,0x80000200);error=1004; }
            if(kind==8) { put(s,MAP_FLAGS,0xc00000);error=1004; }
            if(kind==9)name(s,"not-a-locale");
            if(kind==10) { put(s,MAP_FLAGS,0x01000000);error=1004; }
            if(kind==11) { map_payload_fail=1;error=8; }
            if(kind==12) { put(s,MAP_FLAGS,1);error=1004; }
            if(kind==13) { put(s,MAP_FLAGS,0x204);error=1004; }
            if(kind==14) { put(s,MAP_FLAGS,0x1100);error=1004; }
            if(kind==15) { put(s,MAP_FLAGS,0x02100000);error=1004; }
            if(kind==16) { put(s,MAP_FLAGS,0x01100000);error=1004; }
            verify(s,0,error,MAP_OUTPUT,NULL,0,MAP_CHECK_BYTES,MAP_CHECK_BYTES);
            if(kind==11)assert(map_payload_calls==1);
            dispose(s,state);
        }
        for(unsigned kind=0;kind<9;kind++) {
            case_name="query-inplace-and-truncated-INT-DWORD";JNPreparedWin32 *state;
            JNPreparedSession *s=make(&state,mode,NULL,NULL);
            const uint16_t upper[]={'A','B',0};unsigned units=3;const uint16_t *wanted=upper;uint64_t destination=MAP_OUTPUT;
            if(kind==0 || kind==1) { put(s,MAP_DESTINATION_COUNT,0);put(s,MAP_DESTINATION,kind?UINT64_MAX:0);wanted=NULL;map_payload_fail=1; }
            if(kind==2) { put(s,MAP_DESTINATION,MAP_INPUT);destination=MAP_INPUT; }
            if(kind==3) { put(s,MAP_SOURCE_COUNT,UINT64_C(0xaabbccdd00000002));put(s,MAP_DESTINATION_COUNT,UINT64_C(0x1234567800000002));units=2; }
            if(kind==4)put(s,MAP_FLAGS,UINT64_C(0x1234567800000200));
            if(kind==5)put(s,MAP_SOURCE_COUNT,UINT64_C(0xaabbccddffffffff));
            if(kind==6) { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,MAP_INPUT,1,2,&old)); }
            if(kind==7) { const uint16_t value[]={'a','B',0};memcpy(checked(s,MAP_INPUT+1,sizeof(value),1),value,sizeof(value));put(s,MAP_SOURCE,MAP_INPUT+1); }
            if(kind==8) { put(s,MAP_DESTINATION,MAP_OUTPUT+1);destination=MAP_OUTPUT+1; }
            verify(s,units,MAP_CHECK_ERROR,destination,wanted,wanted?units:0,MAP_CHECK_BYTES,MAP_CHECK_BYTES);
            if(kind<2)assert(map_payload_calls==0);
            dispose(s,state);
        }
        const uint32_t unsupported_flags[]={0x300,0x400,0x40000,0x400000,0x800000,0x20000000,0x40001,0x800};
        for(size_t i=0;i<sizeof(unsupported_flags)/sizeof(*unsupported_flags);i++) {
            case_name="valid-unimplemented-transform";JNPreparedWin32 *state;JNPreparedSession *s=make(&state,mode,NULL,NULL);
            put(s,MAP_FLAGS,unsupported_flags[i]);stopped(s,JN_PREPARED_UNSUPPORTED,MAP_CHECK_BYTES,MAP_CHECK_BYTES);dispose(s,state);
        }
        for(unsigned kind=0;kind<16;kind++) {
            case_name="precise-explicit-stop";JNPreparedWin32 *state;JNPreparedSession *s=make(&state,mode,NULL,NULL);
            unsigned expected=JN_PREPARED_UNSUPPORTED;size_t input_bytes=MAP_CHECK_BYTES,output_bytes=MAP_CHECK_BYTES;uint32_t old;
            if(kind==0)put(s,MAP_VERSION,UINT64_C(1)<<40);
            if(kind==1)put(s,MAP_SORT_HANDLE,UINT64_C(1)<<40);
            if(kind==2)put(s,MAP_DESTINATION,MAP_INPUT+2);
            if(kind==3) { put(s,MAP_DESTINATION,MAP_INPUT);put(s,MAP_FLAGS,0x01000200); }
            if(kind==4)put(s,MAP_LOCALE,0);
            if(kind==5)name(s,"!x-sys-default-locale");
            if(kind==6) { put(s,MAP_SOURCE,UINT64_C(0x100000000)+MAP_INPUT);expected=JN_PREPARED_ACCESS; }
            if(kind==7) { put(s,MAP_SOURCE,UINT64_MAX-1);expected=JN_PREPARED_ACCESS; }
            if(kind==8) { put(s,MAP_DESTINATION,UINT64_MAX-1);expected=JN_PREPARED_ACCESS; }
            if(kind==9) { assert(!jn_prepared_protect_memory(&s->cpu,MAP_OUTPUT,1,2,&old));expected=JN_PREPARED_ACCESS; }
            if(kind==10) { put(s,MAP_DESTINATION,MAP_OUTPUT+4092);assert(!jn_prepared_protect_memory(&s->cpu,MAP_OUTPUT+4096,1,1,&old));output_bytes=4096;expected=JN_PREPARED_ACCESS; }
            if(kind==11) { put(s,MAP_SOURCE,MAP_INPUT+4094);uint16_t a='a';memcpy(checked(s,MAP_INPUT+4094,2,1),&a,2);assert(!jn_prepared_protect_memory(&s->cpu,MAP_INPUT+4096,1,1,&old));input_bytes=4096;expected=JN_PREPARED_ACCESS; }
            if(kind==12)put(s,MAP_SOURCE_COUNT,65537);
            if(kind==13) { put(s,MAP_DESTINATION,UINT64_C(0x100000000)+MAP_OUTPUT);expected=JN_PREPARED_ACCESS; }
            if(kind==14) { put(s,MAP_LOCALE,UINT64_MAX);expected=JN_PREPARED_ACCESS; }
            if(kind==15) { assert(!jn_prepared_protect_memory(&s->cpu,MAP_INPUT,1,1,&old));input_bytes=0;expected=JN_PREPARED_ACCESS; }
            stopped(s,expected,input_bytes,output_bytes);dispose(s,state);
        }
        for(unsigned kind=0;kind<3;kind++) {
            case_name="configured-default-system-and-invariant";JNPreparedWin32 *state;JNPreparedSession *s=make(&state,mode,"tr-TR","en-US");
            const uint16_t in[]={'i','I',0},turk[]={0x130,'I',0},standard[]={'I','I',0};
            memcpy(checked(s,MAP_INPUT,sizeof(in),1),in,sizeof(in));put(s,MAP_FLAGS,0x01000200);
            if(kind==0)put(s,MAP_LOCALE,0);
            if(kind==1)name(s,"!x-sys-default-locale");
            if(kind==2)name(s,"");
            verify(s,3,MAP_CHECK_ERROR,MAP_OUTPUT,kind?standard:turk,3,MAP_CHECK_BYTES,MAP_CHECK_BYTES);dispose(s,state);
        }
        /* The two live process profiles may not borrow each other's locale. */
        case_name="two-live-process-profiles";JNPreparedWin32 *a,*b;
        JNPreparedSession *first=make(&a,mode,"tr-TR","en-US"),*second=make(&b,mode,"en-US","tr-TR");
        const uint16_t in[]={'i',0},tr[]={0x130,0},en[]={'I',0};
        for(unsigned i=0;i<2;i++) { JNPreparedSession *s=i?second:first;
            memcpy(checked(s,MAP_INPUT,sizeof(in),1),in,sizeof(in));put(s,MAP_LOCALE,0);put(s,MAP_FLAGS,0x01000200); }
        verify(second,2,MAP_CHECK_ERROR,MAP_OUTPUT,en,2,MAP_CHECK_BYTES,MAP_CHECK_BYTES);
        verify(first,2,MAP_CHECK_ERROR,MAP_OUTPUT,tr,2,MAP_CHECK_BYTES,MAP_CHECK_BYTES);
        dispose(first,a);dispose(second,b);
        /* A NUL at the last readable WCHAR must not probe the next page. */
        case_name="terminated-readable-page-tail";JNPreparedWin32 *state;JNPreparedSession *s=make(&state,mode,NULL,NULL);uint32_t old;
        const uint16_t tail[]={'a',0},tail_out[]={'A',0};memcpy(checked(s,MAP_INPUT+4092,4,1),tail,4);
        put(s,MAP_SOURCE,MAP_INPUT+4092);assert(!jn_prepared_protect_memory(&s->cpu,MAP_INPUT+4096,1,1,&old));
        verify(s,2,MAP_CHECK_ERROR,MAP_OUTPUT,tail_out,2,4096,MAP_CHECK_BYTES);dispose(s,state);
    }
    /* Exercise all five stack-resident arguments through the actual adapter,
     * with the first unreadable slot placed exactly at a protected page. */
    for(unsigned missing=0;missing<5;missing++) {
        case_name="adapter-stack-argument-access";JNPreparedWin32 *state;JNPreparedSession *s=make(&state,0,NULL,NULL);
        direct_stack(s,JN_PREPARED_STACK_BASE+4096-40-missing*8);uint32_t old;
        assert(!jn_prepared_protect_memory(&s->cpu,JN_PREPARED_STACK_BASE+4096,1,1,&old));
        uint8_t before[MAP_CHECK_BYTES];memcpy(before,checked(s,MAP_OUTPUT,sizeof(before),0),sizeof(before));
        assert(!jnm_guest(state,&s->cpu,MAP_NAME,0x200,MAP_INPUT,-1)&&s->result.status==JN_PREPARED_ACCESS);
        assert(error_value(s)==MAP_CHECK_ERROR&&!memcmp(before,checked(s,MAP_OUTPUT,sizeof(before),0),sizeof(before)));
        dispose(s,state);direct_cases++;
    }
    { JNPreparedWin32 *state;JNPreparedSession *s=make(&state,0,NULL,NULL);s->cpu.reg[4]=UINT64_MAX-39;
      assert(!jnm_guest(state,&s->cpu,MAP_NAME,0x200,MAP_INPUT,-1)&&s->result.status==JN_PREPARED_ACCESS);
      assert(error_value(s)==MAP_CHECK_ERROR);dispose(s,state);direct_cases++; }
    /* Bound includes the terminated NUL:65,535letters+NUL is supported;
     *65,536letters+NUL remains an explicit bound stop rather than truncation. */
    for(unsigned extra=0;extra<2;extra++) {
        case_name="bounded-terminated-source";JNPreparedWin32 *state;JNPreparedSession *s=make(&state,0,NULL,NULL);
        uint64_t address=allocate(state,((size_t)JN_CASING_MAX_UNITS+1)*2,ALLOCATION_CRT);assert(address);
        uint16_t *payload=(uint16_t *)checked(s,address,((size_t)JN_CASING_MAX_UNITS+1)*2,1);
        size_t count=JN_CASING_MAX_UNITS-1+extra;for(size_t i=0;i<count;i++)payload[i]='a';payload[count]=0;
        put(s,MAP_SOURCE,address);put(s,MAP_DESTINATION_COUNT,0);put(s,MAP_DESTINATION,UINT64_MAX);
        if(extra)stopped(s,JN_PREPARED_UNSUPPORTED,MAP_CHECK_BYTES,MAP_CHECK_BYTES);
        else verify(s,JN_CASING_MAX_UNITS,MAP_CHECK_ERROR,MAP_OUTPUT,NULL,0,MAP_CHECK_BYTES,MAP_CHECK_BYTES);
        dispose(s,state);
    }
    JNPreparedWin32 *module=jn_prepared_win32_create();assert(module);FILE *f=fopen(argv[1],"wb");
    assert(f&&fwrite(module->kernel32_image,1,JN_PREPARED_KERNEL32_BYTES,f)==JN_PREPARED_KERNEL32_BYTES&&!fclose(f));
    jn_prepared_win32_destroy(module);
    printf("{\"sdkImportedAndResolvedCases\":%u,\"explicitRejectedCases\":%u,\"directAdapterStackCases\":%u,"
        "\"smallExplicitReferenceVectors\":%zu,\"nineWindowsSDKArguments\":true,\"outputAtomicAndLastErrorExact\":true,"
        "\"sourceCountNULAndSurrogates\":true,\"perProcessLocaleOwnership\":true,"
        "\"unknownTransformsExplicitlyUnsupported\":true,\"payloadFailureCovered\":true,"
        "\"liveWindowsOracle\":false,\"gameplay\":false,\"phoneUsed\":false}\n",
        sdk_cases,rejected_cases,direct_cases,sizeof(vectors)/sizeof(*vectors));
}

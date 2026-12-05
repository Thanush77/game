#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static unsigned cases;
static void *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    void *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static void put(JNPreparedSession *s,uint64_t address,uint64_t value) { memcpy(checked(s,address,8,1),&value,8); }
static uint64_t get(JNPreparedSession *s,uint64_t address) { uint64_t value;memcpy(&value,checked(s,address,8,0),8);return value; }
static uint64_t token(const char *name) {
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,name))return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(0);return 0;
}
static JNPreparedSession *make(JNPreparedWin32 **owner,int modern,unsigned resolve) {
    *owner=jn_prepared_win32_create();assert(*owner);
    if(modern)assert(jn_prepared_win32_configure_modern_critical_sections(*owner));
    JNPreparedBackend backend=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s&&!status);
    memset(checked(s,DEFAULT_DATA,8192,1),0xa5,8192);
    put(s,DEFAULT_POINTER,DEFAULT_DATA);put(s,DEFAULT_SPIN,4000);put(s,DEFAULT_FLAGS,0);put(s,DEFAULT_RESOLVE,resolve);
    uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);return s;
}
static int run(JNPreparedSession *s) {
    for(unsigned i=0;i<10000;i++) {
        JNPreparedResult result;int status=jn_prepared_session_step(s,127,&result);assert(!result.interpreter_instructions);
        if(status!=JN_PREPARED_OK&&status!=JN_PREPARED_BUDGET)return status;
        if(result.exited)return status;
    }assert(0);return -1;
}
static void destroy(JNPreparedSession *s,JNPreparedWin32 *w) {
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(w);
}
static void unlocked(JNPreparedSession *s,uint64_t address) {
    uint8_t expected[40]={0};uint64_t marker=UINT64_MAX;int32_t lock=-1;
    memcpy(expected,&marker,8);memcpy(expected+8,&lock,4);assert(!memcmp(checked(s,address,40,0),expected,40));
}
int main(void) {
    for(unsigned resolve=0;resolve<2;resolve++)for(unsigned kind=0;kind<10;kind++) {
        JNPreparedWin32 *w;JNPreparedSession *s=make(&w,kind!=4,resolve);uint32_t before;
        unsigned expected=JN_PREPARED_OK;size_t readable=8192;
        if(kind==1)put(s,DEFAULT_SPIN,0);
        if(kind==2)put(s,DEFAULT_SPIN,UINT32_MAX);
        if(kind==3)put(s,DEFAULT_FLAGS,0x01000000);
        if(kind==4)expected=JN_PREPARED_UNSUPPORTED;
        if(kind==5) { put(s,DEFAULT_FLAGS,0x10000000);expected=JN_PREPARED_UNSUPPORTED; }
        if(kind==6) { put(s,DEFAULT_POINTER,0);expected=JN_PREPARED_UNSUPPORTED; }
        if(kind==7) { put(s,DEFAULT_POINTER,UINT64_MAX-8);expected=JN_PREPARED_UNSUPPORTED; }
        if(kind==8) { assert(!jn_prepared_protect_memory(&s->cpu,DEFAULT_DATA,40,2,&before));expected=JN_PREPARED_UNSUPPORTED; }
        if(kind==9) { put(s,DEFAULT_POINTER,DEFAULT_DATA+4090);assert(!jn_prepared_protect_memory(&s->cpu,DEFAULT_DATA+4096,1,1,&before));expected=JN_PREPARED_UNSUPPORTED;readable=4096; }
        int status=run(s);if(status!=(int)expected)fprintf(stderr,"mode%u case%u status%d expected%u\n",resolve,kind,status,expected);
        assert(status==(int)expected);uint32_t error;memcpy(&error,checked(s,s->cpu.gs_base+0x68,4,0),4);assert(error==0x12345678);
        if(!expected) {
            assert(s->result.exited&&!s->result.exit_code&&get(s,DEFAULT_DONE)&&get(s,DEFAULT_RESULT)==1&&w->critical_count==1);
            unlocked(s,DEFAULT_DATA);
        } else {
            assert(!s->result.exited&&!get(s,DEFAULT_DONE)&&!w->critical_count);
            const uint8_t *bytes=checked(s,DEFAULT_DATA,readable,0);for(size_t i=0;i<readable;i++)assert(bytes[i]==0xa5);
        }
        destroy(s,w);cases++;
    }
    /* Actual initialized locks retain recursion, ownership and deletion across
     * the modern registry's first private metadata growth. */
    JNPreparedWin32 *w;JNPreparedSession *s=make(&w,1,0);
    for(unsigned i=0;i<64;i++) {
        s->cpu.reg[1]=DEFAULT_DATA+i*40;s->cpu.reg[2]=4000;s->cpu.reg[8]=0;
        assert(invoke(w,&s->cpu,token("InitializeCriticalSectionEx"))&&s->cpu.reg[0]==1);unlocked(s,DEFAULT_DATA+i*40);
    }
    assert(w->critical_count==64&&w->critical_capacity==64);s->cpu.reg[1]=DEFAULT_DATA+64*40;
    assert(invoke(w,&s->cpu,token("InitializeCriticalSectionEx"))&&s->cpu.reg[0]==1&&w->critical_count==65&&w->critical_capacity==128);
    for(unsigned i=0;i<65;i++)unlocked(s,DEFAULT_DATA+i*40);
    uint32_t error;memcpy(&error,checked(s,s->cpu.gs_base+0x68,4,0),4);assert(error==0x12345678);
    uint8_t unchanged[40];memcpy(unchanged,checked(s,DEFAULT_DATA,40,0),40);s->cpu.reg[1]=DEFAULT_DATA;
    assert(!invoke(w,&s->cpu,token("InitializeCriticalSectionEx"))&&!memcmp(unchanged,checked(s,DEFAULT_DATA,40,0),40));
    assert(invoke(w,&s->cpu,token("EnterCriticalSection")));assert(invoke(w,&s->cpu,token("EnterCriticalSection")));
    uint32_t recursion;memcpy(&recursion,(uint8_t *)checked(s,DEFAULT_DATA,40,0)+12,4);assert(recursion==2);
    assert(!invoke(w,&s->cpu,token("DeleteCriticalSection"))&&w->critical_count==65);
    assert(invoke(w,&s->cpu,token("LeaveCriticalSection"))&&invoke(w,&s->cpu,token("LeaveCriticalSection")));unlocked(s,DEFAULT_DATA);
    assert(invoke(w,&s->cpu,token("DeleteCriticalSection"))&&w->critical_count==64);
    destroy(s,w);
    printf("{\"sdkImportedAndResolvedCases\":%u,\"inline64AndGrowth65\":true,\"recursionOwnershipDeleteChecked\":true,\"unchangedDefaultRejection\":true,\"windowsOracleExecuted\":false,\"gameplay\":false}\n",cases);
}

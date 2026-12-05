#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static uint64_t get(JNPreparedSession *s,uint64_t address,size_t bytes) {
    uint64_t value=0;memcpy(&value,checked(s,address,bytes,0),bytes);return value;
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
static uint64_t native_token(void) {
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,"GetFileType"))
        return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(0);return 0;
}
int main(void) {
    const uint64_t invalid[]={0,UINT64_MAX,JN_PREPARED_STDOUT_CAPABILITY-1,JN_PREPARED_STDOUT_CAPABILITY+1,
        JN_PREPARED_STDOUT_CAPABILITY+UINT64_C(0x100000000),JN_PREPARED_HEAP_BASE,JN_PREPARED_KERNEL32_BASE,JN_PREPARED_STACK_BASE};
    unsigned sdk_cases=0,direct_cases=0;
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
        JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
        memcpy(checked(s,FILE_TYPE_INVALID,8,1),invalid+i,8);
        uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
        JNPreparedResult result={0};int status;
        do { status=jn_prepared_session_step(s,13,&result); }while(status==JN_PREPARED_BUDGET&&!result.exited);
        if(status)fprintf(stderr,"file type fixture status %d at %llx\n",status,(unsigned long long)s->cpu.ip);
        assert(!status&&result.exited&&!result.exit_code&&!result.interpreter_instructions);
        assert(get(s,FILE_TYPE_HANDLE,8)==JN_PREPARED_STDOUT_CAPABILITY);
        assert(get(s,FILE_TYPE_KIND,4)==2&&get(s,FILE_TYPE_RESOLVED_KIND,4)==2);
        assert(get(s,FILE_TYPE_PRESERVED,4)==error);
        assert(get(s,FILE_TYPE_WRITE_OK,4)==1&&get(s,FILE_TYPE_WRITTEN,4)==6);
        assert(result.output_bytes==6&&!memcmp(result.output,"JSNOW\n",6));
        assert(!get(s,FILE_TYPE_INVALID_KIND,4)&&get(s,FILE_TYPE_ERROR,4)==6);
        assert(get(s,s->cpu.gs_base+0x68,4)==6);
        sdk_cases++;dispose(s,owner);
    }
    JNPreparedWin32 *owner,*other;JNPreparedSession *s=make(&owner),*foreign=make(&other);
    const uint64_t token=native_token();assert(accepts(owner,token));
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0])+1;i++) {
        for(unsigned reg=0;reg<16;reg++)if(reg!=4)s->cpu.reg[reg]=UINT64_C(0x1234567887654321)+reg;
        s->cpu.flags=0x246;s->cpu.reg[1]=i?invalid[i-1]:JN_PREPARED_STDOUT_CAPABILITY;
        uint32_t error=0x4321;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
        JNPreparedCPU expected=s->cpu;expected.reg[0]=i?0:2;
        assert(invoke(owner,&s->cpu,token)&&!memcmp(&expected,&s->cpu,sizeof(expected)));
        assert(get(s,s->cpu.gs_base+0x68,4)==(i?6:error));direct_cases++;
    }
    JNPreparedCPU saved=foreign->cpu;uint32_t error=0x4321;
    memcpy(checked(foreign,foreign->cpu.gs_base+0x68,4,1),&error,4);
    assert(!invoke(owner,&foreign->cpu,token)&&!memcmp(&saved,&foreign->cpu,sizeof(saved)));
    assert(get(foreign,foreign->cpu.gs_base+0x68,4)==error);direct_cases++;
    /* An unavailable error output must reject without partially changing RAX. */
    s->cpu.reg[1]=0;s->cpu.reg[0]=UINT64_MAX;uint32_t previous;
    assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.gs_base+0x68,4,2,&previous));
    saved=s->cpu;uint64_t old_error=get(s,s->cpu.gs_base+0x68,4);
    assert(!invoke(owner,&s->cpu,token)&&!memcmp(&saved,&s->cpu,sizeof(saved)));
    assert(get(s,s->cpu.gs_base+0x68,4)==old_error);direct_cases++;
    assert(!accepts(owner,token+1)&&!invoke(owner,&s->cpu,token+1));direct_cases++;
    dispose(s,owner);dispose(foreign,other);
    printf("{\"sdkCases\":%u,\"directAndRejectionCases\":%u,\"importAndResolvedExport\":true,"
           "\"actualCoreOutputBytesChecked\":true,\"validLastErrorPreserved\":true,"
           "\"invalidLastError6\":true,\"foreignBackendRejected\":true,\"readOnlyErrorAtomic\":true,"
           "\"independentWindowsOracle\":false,\"gameplayQualified\":false}\n",sdk_cases,direct_cases);
}

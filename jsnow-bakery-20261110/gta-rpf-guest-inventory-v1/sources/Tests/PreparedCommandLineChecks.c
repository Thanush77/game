#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static unsigned sdk_cases,direct_cases,configuration_cases;
static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static uint64_t get(JNPreparedSession *s,uint64_t address,size_t bytes) {
    uint64_t value=0;memcpy(&value,checked(s,address,bytes,0),bytes);return value;
}
static JNPreparedSession *make(JNPreparedWin32 **owner) {
    *owner=jn_prepared_win32_create();assert(*owner);
    assert(jn_prepared_win32_program(*owner,"fixture.exe"));
    JNPreparedBackend backend=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    assert(s&&!status);return s;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *owner) {
    jn_prepared_session_destroy(s);jn_prepared_win32_destroy(owner);
}
static uint64_t token(void) {
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,"GetCommandLineA"))
        return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(0);return 0;
}
static void run_sdk(const char *line) {
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    char source[COMMAND_LINE_BYTES];size_t length=strlen(line);assert(length<sizeof(source));
    memcpy(source,line,length+1);assert(jn_prepared_win32_configure_command_line(owner,source));
    assert(!strcmp((char *)owner->heap+256,"fixture.exe"));
    /* The engine must have copied the owner data, not borrowed this buffer. */
    memset(source,0xcc,length+1);
    uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
    JNPreparedResult result={0};int status;
    do { status=jn_prepared_session_step(s,7,&result); }while(status==JN_PREPARED_BUDGET&&!result.exited);
    assert(!status&&result.exited&&!result.exit_code&&!result.interpreter_instructions);
    uint64_t address=HEAP_BASE+COMMAND_LINE_OFFSET;
    assert(get(s,CMD_FIRST,8)==address&&get(s,CMD_AGAIN,8)==address&&get(s,CMD_RESOLVED,8)==address);
    assert(!memcmp(checked(s,address,length+1,0),line,length+1));
    assert(get(s,CMD_BEFORE,4)==error&&get(s,CMD_AFTER,4)==error&&get(s,CMD_DONE,4)==1);
    assert(!jn_prepared_win32_configure_command_line(owner,"later mutation"));
    assert(!memcmp(checked(s,address,length+1,0),line,length+1));
    sdk_cases++;dispose(s,owner);
}
static void rejected_config(JNPreparedWin32 *owner,const char *input) {
    uint8_t before[4096];memcpy(before,owner->heap,sizeof(before));int configured=owner->command_line_configured;
    assert(!jn_prepared_win32_configure_command_line(owner,input));
    assert(owner->command_line_configured==configured&&!memcmp(before,owner->heap,sizeof(before)));
    configuration_cases++;
}
int main(void) {
    const char *lines[]={"","GTA5.exe","\"C:\\Games\\GTA V\\GTA5.exe\" -benchmark",
        "  \"game.exe\" \t --name=\"a b\"  ","game.exe \\"};
    for(unsigned i=0;i<sizeof(lines)/sizeof(lines[0]);i++)run_sdk(lines[i]);
    char maximum[COMMAND_LINE_BYTES];memset(maximum,'x',sizeof(maximum));maximum[sizeof(maximum)-1]=0;run_sdk(maximum);
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    assert(!jn_prepared_win32_configure_command_line(NULL,"x"));configuration_cases++;
    rejected_config(owner,NULL);rejected_config(owner,"line\nnext");rejected_config(owner,"line\rnext");
    rejected_config(owner,"\x7f");rejected_config(owner,"\x80");
    char excessive[COMMAND_LINE_BYTES+1];memset(excessive,'x',sizeof(excessive));excessive[sizeof(excessive)-1]=0;
    rejected_config(owner,excessive);
    assert(jn_prepared_win32_configure_command_line(owner,"GTA5.exe -test"));
    assert(jn_prepared_win32_configure_command_line(owner,(char *)owner->heap+COMMAND_LINE_OFFSET));configuration_cases++;
    assert(!strcmp((char *)owner->heap+COMMAND_LINE_OFFSET,"GTA5.exe -test"));
    rejected_config(owner,excessive);rejected_config(owner,"\xff");
    /* CRT argument/string cells are separate and may not redefine OS state. */
    memset(owner->heap+256,'z',10);uint64_t bogus=UINT64_MAX;memcpy(owner->heap+32,&bogus,8);
    const uint64_t target=token();assert(accepts(owner,target));
    for(unsigned i=0;i<16;i++)if(i!=4)s->cpu.reg[i]=UINT64_C(0x1234567887654321)+i;
    s->cpu.flags=0x246;uint32_t error=0x4321;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
    JNPreparedCPU expected=s->cpu;expected.reg[0]=HEAP_BASE+COMMAND_LINE_OFFSET;
    uint8_t before[4096];memcpy(before,owner->heap,sizeof(before));
    assert(invoke(owner,&s->cpu,target)&&!memcmp(&expected,&s->cpu,sizeof(expected)));
    assert(get(s,s->cpu.gs_base+0x68,4)==error&&!memcmp(before,owner->heap,sizeof(before)));direct_cases++;
    assert(!jn_prepared_win32_configure_command_line(owner,"changed"));configuration_cases++;
    /* A borrowed command-line string is not a CRT/process-heap allocation. */
    s->cpu.reg[1]=process_heap_handle(owner);s->cpu.reg[2]=0;s->cpu.reg[8]=HEAP_BASE+COMMAND_LINE_OFFSET;
    uint64_t free_token=0;for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,"HeapFree"))free_token=JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    expected=s->cpu;assert(!invoke(owner,&s->cpu,free_token)&&!memcmp(&expected,&s->cpu,sizeof(expected)));
    assert(!memcmp(before,owner->heap,sizeof(before)));direct_cases++;
    JNPreparedWin32 *other;JNPreparedSession *foreign=make(&other);
    assert(jn_prepared_win32_configure_command_line(other,"other.exe --different"));
    expected=foreign->cpu;expected.reg[0]=HEAP_BASE+COMMAND_LINE_OFFSET;
    assert(invoke(other,&foreign->cpu,target)&&!memcmp(&expected,&foreign->cpu,sizeof(expected)));
    assert(!strcmp((char *)checked(foreign,HEAP_BASE+COMMAND_LINE_OFFSET,22,0),"other.exe --different"));
    assert(!strcmp((char *)checked(s,HEAP_BASE+COMMAND_LINE_OFFSET,15,0),"GTA5.exe -test"));direct_cases++;
    expected=foreign->cpu;assert(!invoke(owner,&foreign->cpu,target)&&!memcmp(&expected,&foreign->cpu,sizeof(expected)));direct_cases++;
    dispose(s,owner);dispose(foreign,other);
    s=make(&owner);expected=s->cpu;
    assert(!invoke(owner,&s->cpu,target)&&!memcmp(&expected,&s->cpu,sizeof(expected)));
    assert(!jn_prepared_win32_configure_command_line(owner,"too late"));direct_cases++;
    dispose(s,owner);
    printf("{\"sdkCases\":%u,\"configurationCases\":%u,\"directAndRejectionCases\":%u,"
           "\"exactQuotedRawBytesPreserved\":true,\"importAndResolvedCalls\":true,"
           "\"processOwnedStableStorage\":true,\"separateFromCrtCells\":true,"
           "\"unknownLaunchStateRejected\":true,\"gameplayQualified\":false,\"windowsOracleExecuted\":false}\n",
           sdk_cases,configuration_cases,direct_cases);
}

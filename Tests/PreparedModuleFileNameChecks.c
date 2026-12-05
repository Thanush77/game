#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static unsigned sdk_cases,direct_cases,rejected_cases,configuration_cases;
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
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,"GetModuleFileNameA"))
        return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(0);return 0;
}
static void sdk(const char *path) {
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    assert(jn_prepared_win32_configure_command_line(owner,"a deliberately separate raw launch line"));
    assert(jn_prepared_win32_configure_module_path(owner,path));
    JNPreparedResult result={0};int status;
    do { status=jn_prepared_session_step(s,9,&result); }while(status==JN_PREPARED_BUDGET&&!result.exited);
    assert(!status&&result.exited&&!result.exit_code&&!result.interpreter_instructions);
    size_t length=strlen(path);
    assert(get(s,MOD_LENGTH,4)==length&&get(s,MOD_RESOLVED_LENGTH,4)==length&&get(s,MOD_ERROR,4)==0);
    assert(!memcmp(checked(s,MOD_PATH,length+1,0),path,length+1));
    assert(!memcmp(checked(s,MOD_RESOLVED,length+1,0),path,length+1));
    assert(get(s,MOD_SHORT_LENGTH,4)==8&&get(s,MOD_SHORT_ERROR,4)==122&&get(s,MOD_DONE,4)==1);
    assert(!memcmp(checked(s,MOD_SHORT,8,0),path,7)&&checked(s,MOD_SHORT,8,0)[7]==0);
    assert(!jn_prepared_win32_configure_module_path(owner,"C:\\late\\fixture.exe"));
    sdk_cases++;dispose(s,owner);
}
static void config_reject(JNPreparedWin32 *owner,const char *path) {
    char before[JN_FILES_PATH_BYTES];memcpy(before,owner->primary_module_path,sizeof(before));
    assert(!jn_prepared_win32_configure_module_path(owner,path));
    assert(!memcmp(before,owner->primary_module_path,sizeof(before)));configuration_cases++;
}
static void rejected(JNPreparedSession *s,JNPreparedWin32 *owner,uint64_t module,uint64_t address,uint64_t size) {
    s->cpu.reg[1]=module;s->cpu.reg[2]=address;s->cpu.reg[8]=size;
    JNPreparedCPU before=s->cpu;
    uint8_t memory[260];memcpy(memory,checked(s,MOD_PATH,sizeof(memory),0),sizeof(memory));
    uint32_t error=(uint32_t)get(s,s->cpu.gs_base+0x68,4);
    assert(!invoke(owner,&s->cpu,token())&&!memcmp(&before,&s->cpu,sizeof(before)));
    assert(!memcmp(memory,checked(s,MOD_PATH,sizeof(memory),0),sizeof(memory)));
    assert(get(s,s->cpu.gs_base+0x68,4)==error);rejected_cases++;
}
int main(void) {
    sdk("C:\\fixture.exe");sdk("c:\\GAMES\\FiXtUrE.exe");
    char maximum[JN_FILES_PATH_BYTES];memcpy(maximum,"C:\\",3);memset(maximum+3,'x',244);
    memcpy(maximum+247,"\\fixture.exe",13);assert(strlen(maximum)==259);sdk(maximum);
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    assert(!jn_prepared_win32_configure_module_path(NULL,"C:\\fixture.exe"));configuration_cases++;
    const char *bad[]={NULL,"","fixture.exe","C:fixture.exe","D:\\fixture.exe","/fixture.exe",
        "C:/fixture.exe","C:\\\\fixture.exe","C:\\..\\fixture.exe","C:\\.\\fixture.exe",
        "C:\\dir \\fixture.exe","C:\\x.\\fixture.exe","C:\\x:stream\\fixture.exe",
        "C:\\*.exe","C:\\different.exe","C:\\fixture.exe\\","C:\\x\n\\fixture.exe","C:\\\xff\\fixture.exe"};
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++)config_reject(owner,bad[i]);
    char excessive[261];memset(excessive,'x',260);excessive[260]=0;config_reject(owner,excessive);
    assert(jn_prepared_win32_configure_module_path(owner,"C:\\Games\\fixture.exe"));
    assert(jn_prepared_win32_configure_module_path(owner,owner->primary_module_path));configuration_cases++;
    config_reject(owner,"C:\\different.exe");
    const char *path="C:\\Games\\fixture.exe";size_t length=strlen(path);
    for(unsigned i=0;i<16;i++)if(i!=4)s->cpu.reg[i]=UINT64_C(0x1234567887654321)+i;
    s->cpu.flags=0x246;
    const uint64_t sizes[]={1,8,20,21,260,UINT64_C(0x1234567800000104),UINT32_MAX};
    for(unsigned i=0;i<sizeof(sizes)/sizeof(sizes[0]);i++)for(unsigned mode=0;mode<2;mode++) {
        uint32_t capacity=(uint32_t)sizes[i],error=0x12345678;
        s->cpu.reg[1]=mode ? jn_prepared_base:0;s->cpu.reg[2]=MOD_PATH;s->cpu.reg[8]=sizes[i];
        memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);memset(checked(s,MOD_PATH,260,1),0xcd,260);
        JNPreparedCPU expected=s->cpu;expected.reg[0]=length<capacity ? length:capacity;
        assert(invoke(owner,&s->cpu,token())&&!memcmp(&expected,&s->cpu,sizeof(expected)));
        size_t written=length<capacity ? length+1:capacity;
        assert(!memcmp(checked(s,MOD_PATH,written,0),path,written-1));
        assert(checked(s,MOD_PATH,written,0)[written-1]==0);
        assert(get(s,s->cpu.gs_base+0x68,4)==(length<capacity ? 0:122));
        for(size_t j=written;j<260;j++)assert(checked(s,MOD_PATH,260,0)[j]==0xcd);
        direct_cases++;
    }
    rejected(s,owner,JN_PREPARED_KERNEL32_BASE,MOD_PATH,260);
    rejected(s,owner,jn_prepared_base+1,MOD_PATH,260);rejected(s,owner,UINT64_MAX,MOD_PATH,260);
    rejected(s,owner,0,0,260);rejected(s,owner,0,jn_prepared_base,260);
    rejected(s,owner,0,UINT64_MAX-1,260);rejected(s,owner,0,MOD_PATH,0);
    rejected(s,owner,0,s->cpu.gs_base+0x68,1);
    uint64_t region=MOD_PATH&~UINT64_C(4095);uint32_t old;
    assert(!jn_prepared_protect_memory(&s->cpu,region,4096,2,&old));
    rejected(s,owner,0,MOD_PATH,260);assert(!jn_prepared_protect_memory(&s->cpu,region,4096,old,&old));
    /* A corrupt/unmapped LastError area must stop before touching the buffer. */
    s->cpu.reg[1]=0;s->cpu.reg[2]=MOD_PATH;s->cpu.reg[8]=260;
    uint64_t gs=s->cpu.gs_base;s->cpu.gs_base=UINT64_MAX;
    JNPreparedCPU before=s->cpu;uint8_t memory[260];memcpy(memory,checked(s,MOD_PATH,260,0),260);
    assert(!invoke(owner,&s->cpu,token())&&!memcmp(&before,&s->cpu,sizeof(before)));
    assert(!memcmp(memory,checked(s,MOD_PATH,260,0),260));s->cpu.gs_base=gs;rejected_cases++;
    assert(!jn_prepared_win32_configure_module_path(owner,path));configuration_cases++;
    JNPreparedWin32 *other;JNPreparedSession *foreign=make(&other);
    assert(jn_prepared_win32_configure_module_path(other,"C:\\OTHER\\fixture.exe"));
    assert(!strcmp(owner->primary_module_path,path));
    foreign->cpu.reg[1]=0;foreign->cpu.reg[2]=MOD_PATH;foreign->cpu.reg[8]=260;
    before=foreign->cpu;assert(!invoke(owner,&foreign->cpu,token())&&!memcmp(&before,&foreign->cpu,sizeof(before)));rejected_cases++;
    assert(invoke(other,&foreign->cpu,token()));
    assert(!strcmp((char *)checked(foreign,MOD_PATH,21,0),"C:\\OTHER\\fixture.exe"));direct_cases++;
    dispose(s,owner);dispose(foreign,other);
    s=make(&owner);rejected(s,owner,0,MOD_PATH,260);dispose(s,owner);
    printf("{\"sdkCases\":%u,\"directCases\":%u,\"rejectedCases\":%u,\"configurationCases\":%u,"
           "\"exactVirtualPathPreserved\":true,\"noHostPathInferred\":true,\"modernTruncation\":true,"
           "\"originalGameExecuted\":false,\"windowsOracleExecuted\":false}\n",
           sdk_cases,direct_cases,rejected_cases,configuration_cases);
}

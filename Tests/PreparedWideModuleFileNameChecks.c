#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static unsigned copies,rejected;
static uint64_t gate(JNPreparedWin32 *win,const char *name) {
    uint64_t target;assert(!jn_prepared_win32_resolve_import(win,"kernel32.dll",name,&target));return target;
}
static JNPreparedSession *make(JNPreparedWin32 **win,JNPreparedBackend *b,const char *path) {
    *win=jn_prepared_win32_create();assert(*win && jn_prepared_win32_program(*win,"fixture.exe"));
    if(path)assert(jn_prepared_win32_configure_module_path(*win,path));
    assert(jn_prepared_win32_configure_command_line(*win,"a separate raw command line"));
    *b=jn_prepared_win32_backend(*win);int error;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,b,&error);assert(s && !error);return s;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *win) { jn_prepared_session_destroy(s);jn_prepared_win32_destroy(win); }
static uint64_t ask(JNPreparedBackend *b,JNPreparedCPU *cpu,uint64_t target,uint64_t module,uint64_t output,uint64_t size,int handled) {
    cpu->reg[1]=module;cpu->reg[2]=output;cpu->reg[8]=size;JNPreparedCPU before=*cpu;
    assert(!!b->invoke(b->context,cpu,target)==handled);
    if(handled)before.reg[0]=cpu->reg[0];else rejected++;
    assert(!memcmp(&before,cpu,sizeof(before)));return cpu->reg[0];
}
static void rejected_call(JNPreparedBackend *b,JNPreparedCPU *cpu,uint64_t target,uint64_t module,uint64_t output,uint64_t size) {
    const uint64_t region=JN_PREPARED_STACK_BASE+0x200;
    uint8_t before[560];memcpy(before,jn_prepared_memory(cpu,region,560,0),560);
    uint32_t error;memcpy(&error,jn_prepared_memory(cpu,cpu->gs_base+0x68,4,0),4);
    ask(b,cpu,target,module,output,size,0);
    assert(!memcmp(before,jn_prepared_memory(cpu,region,560,0),560));
    assert(!memcmp(&error,jn_prepared_memory(cpu,cpu->gs_base+0x68,4,0),4));
}
static void path_case(const char *path) {
    JNPreparedWin32 *win;JNPreparedBackend b;JNPreparedSession *s=make(&win,&b,path);JNPreparedCPU *cpu=&s->cpu;
    uint64_t target=gate(win,"GetModuleFileNameW");size_t length=strlen(path);assert(length<260);
    const uint64_t region=JN_PREPARED_STACK_BASE+0x200;
    uint8_t *memory=jn_prepared_memory(cpu,region,560,1);assert(memory);
    uint8_t *last=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(last);
    const uint64_t sizes[]={1,2,length,length+1,length+2,261,UINT64_C(0xaabbccdd00000105),UINT32_MAX};
    for(unsigned n=0;n<8;n++)for(unsigned mode=0;mode<4;mode++) {
        uint64_t output=region+16+(mode&1);uint32_t size=(uint32_t)sizes[n];
        uint32_t sentinel=0x99887766;memcpy(last,&sentinel,4);memset(memory,0xcd,560);
        for(unsigned i=0;i<16;i++)if(i!=4)cpu->reg[i]=UINT64_C(0xaaaa555577771111)+i;
        cpu->flags=0x246;
        assert(ask(&b,cpu,target,(mode&2) ? jn_prepared_base:0,output,sizes[n],1)==(length<size ? length:size));
        size_t units=length<size ? length+1:size;
        for(size_t i=0;i<units;i++) { uint16_t actual;memcpy(&actual,memory+(output-region)+i*2,2);assert(actual==(i+1==units ? 0:(unsigned char)path[i])); }
        uint32_t error=length<size ? 0:122;assert(!memcmp(last,&error,4));
        for(size_t i=0;i<560;i++)if(i<output-region || i>=output-region+units*2)assert(memory[i]==0xcd);
        copies++;
    }
    /* Real export resolution, not just a private direct token. */
    char *name=(char *)jn_prepared_memory(cpu,region,19,1);assert(name);memcpy(name,"GetModuleFileNameW",19);
    cpu->reg[1]=JN_PREPARED_KERNEL32_BASE;cpu->reg[2]=region;
    assert(b.invoke(b.context,cpu,gate(win,"GetProcAddress")) && cpu->reg[0]==target);
    const uint64_t bad[]={0,UINT64_MAX,jn_prepared_base,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-2};
    for(unsigned i=0;i<4;i++)rejected_call(&b,cpu,target,0,bad[i],261);
    rejected_call(&b,cpu,target,jn_prepared_base+1,region,261);
    rejected_call(&b,cpu,target,JN_PREPARED_KERNEL32_BASE,region,261);
    rejected_call(&b,cpu,target,0,region,0);
    rejected_call(&b,cpu,target,0,cpu->gs_base+0x68,1);
    rejected_call(&b,cpu,target,0,cpu->gs_base+0x67,1);
    uint32_t old;assert(!jn_prepared_protect_memory(cpu,region,560,2,&old));
    rejected_call(&b,cpu,target,0,region,261);assert(!jn_prepared_protect_memory(cpu,region,560,4,&old));
    uint64_t allocation=allocate(win,8,ALLOCATION_PROCESS);assert(allocation);
    memset(jn_prepared_memory(cpu,allocation,8,1),0x7a,8);
    rejected_call(&b,cpu,target,0,allocation,261);
    for(unsigned i=0;i<8;i++)assert(jn_prepared_memory(cpu,allocation,8,0)[i]==0x7a);
    assert(ask(&b,cpu,target,0,allocation,4,1)==4);copies++;
    const uint16_t short_expected[]={'C',':','\\',0};
    /* The second test path deliberately preserves lowercase c. */
    uint16_t short_actual[4];memcpy(short_actual,jn_prepared_memory(cpu,allocation,8,0),8);
    assert(short_actual[0]==(unsigned char)path[0] && !memcmp(short_actual+1,short_expected+1,6));
    dispose(s,win);
}
int main(void) {
    path_case("C:\\fixture.exe");path_case("c:\\GAMES\\FiXtUrE.exe");
    char maximum[260];memcpy(maximum,"C:\\",3);memset(maximum+3,'x',244);memcpy(maximum+247,"\\fixture.exe",13);path_case(maximum);
    JNPreparedWin32 *win,*other;JNPreparedBackend b,foreign;
    JNPreparedSession *s=make(&win,&b,NULL),*t=make(&other,&foreign,"C:\\fixture.exe");
    uint64_t target=gate(win,"GetModuleFileNameW");
    rejected_call(&b,&s->cpu,target,0,JN_PREPARED_STACK_BASE+0x200,261);
    rejected_call(&b,&t->cpu,target,0,JN_PREPARED_STACK_BASE+0x200,261);
    assert(ask(&foreign,&t->cpu,target,0,JN_PREPARED_STACK_BASE+0x200,261,1)==14);copies++;
    dispose(s,win);dispose(t,other);
    printf("{\"wideCopies\":%u,\"rejectedInvocations\":%u,\"rawAsciiIdentityToUtf16\":true,\"modernTruncationAndLastError\":true,\"byteAccurateBoundsAndOwnership\":true,\"nativeWindowsOracle\":false,\"gameplayQualified\":false}\n",copies,rejected);
}

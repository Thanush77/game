/* The Unicode API returns the owner's raw launch line, not parsed CRT argv. */
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
static unsigned cases,rejections;
static uint64_t gate(JNPreparedWin32 *win,const char *name) {
    uint64_t target=0;
    assert(jn_prepared_win32_resolve_import(win,"kernel32.dll",name,&target)==JN_PREPARED_OK);
    return target;
}
static JNPreparedSession *make(JNPreparedWin32 **win,JNPreparedBackend *backend) {
    *win=jn_prepared_win32_create();assert(*win);*backend=jn_prepared_win32_backend(*win);
    int error;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,backend,&error);
    assert(s && !error);return s;
}
static void dispose(JNPreparedSession *s,JNPreparedWin32 *win) {
    jn_prepared_session_destroy(s);jn_prepared_win32_destroy(win);
}
static uint64_t ask(JNPreparedBackend *backend,JNPreparedCPU *cpu,uint64_t target,int handled) {
    JNPreparedCPU before=*cpu;
    int result=backend->invoke(backend->context,cpu,target);assert(!!result==handled);
    if(handled)before.reg[0]=cpu->reg[0];else rejections++;
    assert(!memcmp(&before,cpu,sizeof(before)));return cpu->reg[0];
}
static void line_case(const char *line) {
    JNPreparedWin32 *win;JNPreparedBackend backend;JNPreparedSession *s=make(&win,&backend);
    char source[1024];size_t count=strlen(line)+1;assert(count<=sizeof(source));memcpy(source,line,count);
    assert(jn_prepared_win32_configure_command_line(win,source));memset(source,0x7f,count);
    assert(!jn_prepared_win32_configure_command_line(win,"\x80"));
    char excessive[1025];memset(excessive,'x',1024);excessive[1024]=0;
    assert(!jn_prepared_win32_configure_command_line(win,excessive));
    /* Owner selection, not later mutation of the ANSI/CRT buffers, defines W. */
    if(count>1)win->heap[COMMAND_LINE_OFFSET]='!';
    memset(win->heap+256,'z',16);
    uint32_t last_error=0x87654321;uint8_t *error=jn_prepared_memory(&s->cpu,s->cpu.gs_base+0x68,4,1);assert(error);memcpy(error,&last_error,4);
    for(unsigned i=0;i<16;i++)if(i!=4)s->cpu.reg[i]=UINT64_C(0x123456789abcdef0)+i;
    s->cpu.flags=0x246;
    uint64_t wide=gate(win,"GetCommandLineW"),address=ask(&backend,&s->cpu,wide,1);assert(address && address!=HEAP_BASE+COMMAND_LINE_OFFSET);
    const uint8_t *bytes=jn_prepared_memory(&s->cpu,address,count*2,0);assert(bytes);
    for(size_t i=0;i<count;i++)assert(bytes[i*2]==(unsigned char)line[i] && !bytes[i*2+1]);
    assert(!jn_prepared_memory(&s->cpu,address,count*2+1,0));
    assert(!jn_prepared_memory(&s->cpu,address,1,1));
    assert(!memcmp(error,&last_error,4));assert(ask(&backend,&s->cpu,wide,1)==address);
    assert(!jn_prepared_win32_configure_command_line(win,"later"));
    /* Resolve the same implemented gate through the actual export lookup. */
    uint64_t text=UINT64_C(0x70000100);uint8_t *name=jn_prepared_memory(&s->cpu,text,16,1);assert(name);memcpy(name,"GetCommandLineW",16);
    s->cpu.reg[1]=JN_PREPARED_KERNEL32_BASE;s->cpu.reg[2]=text;
    assert(ask(&backend,&s->cpu,gate(win,"GetProcAddress"),1)==wide);
    assert(ask(&backend,&s->cpu,wide,1)==address);
    /* This system-owned string is neither a HeapFree nor HeapReAlloc input. */
    s->cpu.reg[1]=ask(&backend,&s->cpu,gate(win,"GetProcessHeap"),1);s->cpu.reg[2]=0;s->cpu.reg[8]=address;
    ask(&backend,&s->cpu,gate(win,"HeapFree"),0);
    s->cpu.reg[9]=32;ask(&backend,&s->cpu,gate(win,"HeapReAlloc"),0);
    assert(!memcmp(error,&last_error,4));
    /* The ANSI API and its stable pointer continue to work independently. */
    assert(ask(&backend,&s->cpu,gate(win,"GetCommandLineA"),1)==HEAP_BASE+COMMAND_LINE_OFFSET);
    cases++;dispose(s,win);
}
int main(void) {
    const char *lines[]={"","game.exe","  \"C:\\Game Files\\game.exe\"\t--x=\"a b\"  ","game.exe \\"};
    for(unsigned i=0;i<sizeof(lines)/sizeof(lines[0]);i++)line_case(lines[i]);
    char maximum[1024];for(unsigned i=0;i<1023;i++)maximum[i]=(char)(32+i%95);maximum[1023]=0;line_case(maximum);
    JNPreparedWin32 *win,*other;JNPreparedBackend backend,second;JNPreparedSession *s=make(&win,&backend),*t=make(&other,&second);
    assert(jn_prepared_win32_configure_command_line(other,"other.exe"));
    uint64_t wide=gate(win,"GetCommandLineW");ask(&backend,&s->cpu,wide,0);
    assert(!jn_prepared_win32_configure_command_line(win,"too late"));
    uint64_t address=ask(&second,&t->cpu,wide,1);assert(address);
    ask(&backend,&t->cpu,wide,0);dispose(s,win);dispose(t,other);
    s=make(&win,&backend);assert(jn_prepared_win32_configure_command_line(win,"tiny"));
    uint64_t heap=ask(&backend,&s->cpu,gate(win,"GetProcessHeap"),1),allocated[256];
    for(unsigned i=0;i<256;i++) {
        s->cpu.reg[1]=heap;s->cpu.reg[2]=0;s->cpu.reg[8]=16;
        allocated[i]=ask(&backend,&s->cpu,gate(win,"HeapAlloc"),1);assert(allocated[i]);
    }
    size_t end=win->heap_end;ask(&backend,&s->cpu,wide,0);assert(win->heap_end==end);
    s->cpu.reg[1]=heap;s->cpu.reg[2]=0;s->cpu.reg[8]=allocated[0];assert(ask(&backend,&s->cpu,gate(win,"HeapFree"),1));
    address=ask(&backend,&s->cpu,wide,1);assert(address==allocated[0]);
    const uint8_t *bytes=jn_prepared_memory(&s->cpu,address,10,0);assert(bytes && !memcmp(bytes,(uint8_t[]){'t',0,'i',0,'n',0,'y',0,0,0},10));
    dispose(s,win);
    printf("{\"rawAsciiCases\":%u,\"rejections\":%u,\"maximumAsciiBytes\":1023,\"stableUtf16AndLastError\":true,\"noUnicodeInputProfileClaimed\":true,\"gameplayQualified\":false}\n",cases,rejections);
}

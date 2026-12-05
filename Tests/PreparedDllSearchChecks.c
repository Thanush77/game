#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
extern const JNPreparedImageProgram jn_search_app_program,jn_search_system_program;
#ifndef SEARCH_FLAGS
#error Owned fixture addresses required
#endif
typedef struct { unsigned reads;int fail,corrupt; } Provider;
static int provider(void *context,uint32_t id,uint64_t offset,void *output,size_t count) {
    Provider *p=context;p->reads++;
    const JNPreparedImageProgram *image=id==11 ? &jn_search_app_program:&jn_search_system_program;
    assert((id==11 || id==22 || id==23) && offset<=image->original_bytes && count<=image->original_bytes-offset);
    memcpy(output,image->original+offset,count);
    if(p->corrupt && count)((uint8_t *)output)[0]^=1;
    return !p->fail;
}
static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static void put(JNPreparedSession *s,uint64_t address,uint64_t value) { memcpy(checked(s,address,8,1),&value,8); }
static uint64_t get(JNPreparedSession *s,uint64_t address) { uint64_t value;memcpy(&value,checked(s,address,8,0),8);return value; }
static JNPreparedWin32 *backend(Provider *p,int configure) {
    JNPreparedFileProvider callbacks={p,provider};JNPreparedFiles *fs=jn_prepared_files_create(&callbacks,1,0);assert(fs);
    const char *dirs[]={"c:\\game","c:\\windows","c:\\windows\\system32","c:\\unused"};
    for(unsigned i=0;i<4;i++)assert(!jn_prepared_files_directory(fs,dirs[i],i==0));
    assert(!jn_prepared_files_file(fs,"c:\\game\\choice.dll",11,jn_search_app_program.original_bytes));
    assert(!jn_prepared_files_file(fs,"c:\\windows\\system32\\choice.dll",22,jn_search_system_program.original_bytes));
    assert(!jn_prepared_files_file(fs,"c:\\windows\\system32\\system-only.dll",23,jn_search_system_program.original_bytes));
    assert(!jn_prepared_files_directory(fs,"c:\\game\\directory.dll",0));
    assert(!jn_prepared_files_seal(fs));
    JNPreparedWin32 *win=jn_prepared_win32_create();assert(win && jn_prepared_win32_install_files(win,fs));
    if(configure)assert(jn_prepared_win32_configure_dll_search(win,"C:/Game/.","c:\\windows\\system32"));return win;
}
static JNPreparedSession *session(JNPreparedWin32 *win) {
    JNPreparedBackend b=jn_prepared_win32_backend(win);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);
    assert(s && !status);return s;
}
static void advance(JNPreparedSession *s,int finish) {
    for(unsigned i=0;i<2000;i++) {
        JNPreparedResult r={0};int status=jn_prepared_session_step(s,32,&r);
        if(status!=JN_PREPARED_OK && status!=JN_PREPARED_BUDGET)
            fprintf(stderr,"DLL search fixture status=%d ip=%llx target=%llx\n",status,(unsigned long long)r.stop_address,(unsigned long long)r.stop_target);
        assert((status==JN_PREPARED_OK || status==JN_PREPARED_BUDGET) && !r.interpreter_instructions);
        if(finish ? r.exited:get(s,SEARCH_HEARTBEAT)!=0) {
            assert(get(s,finish ? SEARCH_DONE:SEARCH_READY));if(finish)assert(!r.exit_code);return;
        }
    }
    assert(0);
}
static void set(JNPreparedWin32 *win,JNPreparedSession *s,uint64_t flags,int handled,uint64_t result) {
    JNPreparedCPU saved=s->cpu;s->cpu.reg[0]=UINT64_MAX;s->cpu.reg[1]=flags;s->cpu.flags=0x246;
    JNPreparedCPU before=s->cpu;JNPreparedBackend b=jn_prepared_win32_backend(win);
    assert(b.invoke(b.context,&s->cpu,JN_PREPARED_KERNEL32_BASE+0x1370)==handled);
    if(handled) { assert(s->cpu.reg[0]==result);s->cpu.reg[0]=before.reg[0]; }
    assert(!memcmp(&before,&s->cpu,sizeof(before)));s->cpu=saved;
}
static void candidate(JNPreparedWin32 *win,const char *name,uint32_t flags,int error,uint32_t id) {
    JNPreparedDllCandidate out,saved;memset(&out,0xa5,sizeof(out));saved=out;
    assert(jn_prepared_win32_dll_candidate(win,name,flags,&out)==error);
    if(error)assert(!memcmp(&out,&saved,sizeof(out)));
    else { assert(out.file==id);assert(out.bytes==(id==11 ? jn_search_app_program.original_bytes:jn_search_system_program.original_bytes)); }
}
static void release_fixture(JNPreparedSession *s,JNPreparedWin32 *win) {
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
}
static void actual_selection(uint32_t flags,uint32_t id) {
    Provider p={0};JNPreparedWin32 *win=backend(&p,1);JNPreparedSession *s=session(win);
    /* A trusted pre-entry call establishes policy on this owned fixture's real
     * CPU. Its SDK-imported call is also executed normally below. No game state
     * or native instruction count is reset to permit loader initialization. */
    set(win,s,flags,1,1);JNPreparedDllCandidate chosen;
    assert(!jn_prepared_win32_dll_candidate(win,"CHOICE.DLL",0,&chosen) && chosen.file==id);
    const JNPreparedImageProgram *image=id==11 ? &jn_search_app_program:&jn_search_system_program;
    uint8_t *bytes=malloc((size_t)chosen.bytes);assert(bytes);size_t got=0;
    memset(bytes,0xa5,(size_t)chosen.bytes);p.fail=1;
    assert(jn_prepared_files_read(win->files,chosen.path,0,bytes,(size_t)chosen.bytes,&got)==JN_FILES_UNAVAILABLE && !got);
    for(size_t i=0;i<chosen.bytes;i++)assert(bytes[i]==0xa5);
    p.fail=0;p.corrupt=1;assert(!jn_prepared_files_read(win->files,chosen.path,0,bytes,(size_t)chosen.bytes,&got));
    assert(jn_prepared_image_map(s,image,bytes,got)==JN_PREPARED_INPUT);
    p.corrupt=0;assert(!jn_prepared_files_read(win->files,chosen.path,0,bytes,(size_t)chosen.bytes,&got));
    assert(got==image->original_bytes && !memcmp(bytes,image->original,got));
    const JNPreparedImageProgram *wrong=id==11 ? &jn_search_system_program:&jn_search_app_program;
    assert(jn_prepared_image_map(s,wrong,bytes,got)==JN_PREPARED_INPUT);
    assert(!jn_prepared_image_map(s,image,bytes,got));free(bytes);
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,win));assert(!jn_prepared_images_initialize(s));
    put(s,SEARCH_FLAGS,flags);put(s,SEARCH_EXPECTED,id);put(s,SEARCH_RELEASE,1);advance(s,1);
    assert(get(s,SEARCH_OBSERVED)==id && p.reads==3);
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
}
int main(int argc,char **argv) {
    assert(argc==2);Provider p={0},q={0};JNPreparedWin32 *win=backend(&p,0);
    candidate(win,"choice.dll",0x200,JN_FILES_UNSUPPORTED,0);
    assert(!jn_prepared_win32_configure_dll_search(win,"game","c:\\windows\\system32"));
    assert(!jn_prepared_win32_configure_dll_search(win,"c:\\absent","c:\\windows\\system32"));
    assert(!jn_prepared_win32_configure_dll_search(win,"c:\\game\\choice.dll","c:\\windows\\system32"));
    assert(!jn_prepared_win32_configure_dll_search(win,"c:\\game","c:\\windows\\system32\\choice.dll"));
    assert(jn_prepared_win32_configure_dll_search(win,"c:\\game","c:\\windows\\system32"));
    assert(!jn_prepared_win32_configure_dll_search(win,"c:\\unused","c:\\windows\\system32"));
    JNPreparedFiles *replacement=jn_prepared_files_create(NULL,1,0);assert(replacement && !jn_prepared_files_seal(replacement));
    assert(!jn_prepared_win32_install_files(win,replacement));jn_prepared_files_destroy(replacement);
    JNPreparedSession *s=session(win);candidate(win,"choice.dll",0,JN_FILES_UNSUPPORTED,0);
    candidate(win,"choice.dll",0x200,0,11);candidate(win,"choice.dll",0x800,0,22);
    put(s,SEARCH_FLAGS,0x200);advance(s,0);candidate(win,"choice.dll",0,0,11);
    JNPreparedWin32 *other=backend(&q,1);JNPreparedSession *foreign=session(other);
    candidate(other,"choice.dll",0,JN_FILES_UNSUPPORTED,0);
    uint32_t *error=(uint32_t *)checked(s,s->cpu.gs_base+0x68,4,1);
    /* Expected catalog IDs are a specification table, independent of the
     * production flag-expansion helper: APP/USER/SYS/DEFAULT bit order. */
    const uint32_t selected[15]={11,0,11,22,11,22,11,11,11,11,11,11,11,11,11};
    for(uint32_t bits=1;bits<16;bits++) {
        uint32_t flags=bits<<9;*error=0x4321;set(win,s,UINT64_C(0xabcdef1200000000)|flags,1,1);assert(*error==0x4321);
        uint32_t wanted=selected[bits-1];candidate(win,"choice.dll",0,wanted ? 0:126,wanted);
        candidate(win,"choice.dll",0x800,0,22);
    }
    const uint32_t bad[]={0,1,0x100,0x300,0x4000,0xffffffff};
    for(unsigned i=0;i<sizeof(bad)/sizeof(*bad);i++) {
        uint32_t before=win->dll_search.flags;set(win,s,bad[i],1,0);assert(*error==87 && win->dll_search.flags==before);
    }
    uint32_t before=win->dll_search.flags;*error=0x4321;set(win,foreign,0x800,0,0);assert(win->dll_search.flags==before && *error==0x4321);
    uint64_t gs=s->cpu.gs_base;s->cpu.gs_base=UINT64_MAX-0x68;set(win,s,0x800,0,0);s->cpu.gs_base=gs;
    assert(win->dll_search.flags==before);
    win->files->reading=1;set(win,s,0x800,0,0);win->files->reading=0;assert(win->dll_search.flags==before);
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(win,&services));
    assert(!services.backend.accepts(services.backend.context,JN_PREPARED_KERNEL32_BASE+0x1370));
    const char *badnames[]={NULL,"","choice","..\\choice.dll","c:\\game\\choice.dll","/choice.dll","con.dll","choice.dll.","bad*.dll","\xc3\xa9.dll"};
    for(unsigned i=0;i<sizeof(badnames)/sizeof(*badnames);i++)candidate(win,badnames[i],0,JN_FILES_UNSUPPORTED,0);
    candidate(win,"choice.dll",0x100,JN_FILES_UNSUPPORTED,0);
    candidate(win,"absent.dll",0x1000,126,0);candidate(win,"system-only.dll",0x200,126,0);
    candidate(win,"system-only.dll",0x1000,0,23);candidate(win,"directory.dll",0x1000,JN_FILES_UNSUPPORTED,0);
    assert(!jn_prepared_files_link(win->files,"c:\\game\\alias.dll","choice.dll",0));candidate(win,"alias.dll",0x200,0,11);
    assert(!jn_prepared_files_link(win->files,"c:\\game\\dangling.dll","absent.dll",0));candidate(win,"dangling.dll",0x1000,JN_FILES_UNSUPPORTED,0);
    assert(!jn_prepared_files_link(win->files,"c:\\game\\cycle.dll","cycle.dll",0));candidate(win,"cycle.dll",0x1000,JN_FILES_UNSUPPORTED,0);
    assert(!p.reads && !q.reads);
    JNPreparedBackend b=jn_prepared_win32_backend(win);assert(!b.invoke(b.context,&s->cpu,JN_PREPARED_KERNEL32_BASE+0x1371));
    const void *module=b.memory(b.context,JN_PREPARED_KERNEL32_BASE,JN_PREPARED_KERNEL32_BYTES,0);assert(module);
    FILE *file=fopen(argv[1],"wb");assert(file && fwrite(module,1,JN_PREPARED_KERNEL32_BYTES,file)==JN_PREPARED_KERNEL32_BYTES && !fclose(file));
    put(s,SEARCH_RELEASE,1);advance(s,1);assert(!jn_prepared_session_release(s));
    jn_prepared_files_cancel(win->files);candidate(win,"choice.dll",0,JN_FILES_CANCELLED,0);jn_prepared_win32_destroy(win);
    release_fixture(foreign,other);
    actual_selection(0x200,11);actual_selection(0x800,22);actual_selection(0x1000,11);
    puts("{\"sdkImportedAndResolvedCalls\":true,\"allFlagCombinationsAndInvalidStatePreservation\":true,\"orderedRealCatalogCandidates\":true,\"emptyUserDirectoriesAndExplicitOverride\":true,\"noStandardOrHostPathFallback\":true,\"actualSelectedBytesAdmittedAndDllExportExecuted\":true,\"corruptForeignAndFailedProviderRejected\":true,\"processIsolationAndCancellation\":true,\"phoneUsed\":false,\"liveTelegram\":false,\"gameplay\":false}");return 0;
}

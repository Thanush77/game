#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#ifndef LINKS_READY
#error Owned fixture symbol addresses required
#endif
static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static uint64_t get64(JNPreparedSession *s,uint64_t address) {
    uint64_t n;memcpy(&n,checked(s,address,8,0),8);return n;
}
static void put64(JNPreparedSession *s,uint64_t address,uint64_t n) { memcpy(checked(s,address,8,1),&n,8); }
static void wide(JNPreparedSession *s,uint64_t address,const char *text) {
    for(size_t i=0;;i++) { uint16_t ch=(unsigned char)text[i];memcpy(checked(s,address+2*i,2,1),&ch,2);if(!ch)break; }
}
static int provider(void *opaque,uint32_t file,uint64_t offset,void *out,size_t bytes) {
    unsigned *calls=opaque;(*calls)++;assert(file==7 && offset<=96 && bytes<=96-offset);
    for(size_t i=0;i<bytes;i++)((uint8_t *)out)[i]=(uint8_t)(offset+i)^0x6d;return 1;
}
static JNPreparedWin32 *make_backend(unsigned *calls) {
    JNPreparedFileProvider p={calls,provider};JNPreparedFiles *fs=jn_prepared_files_create(&p,1,0);assert(fs);
    assert(!jn_prepared_files_directory(fs,"c:\\Game",0));assert(!jn_prepared_files_directory(fs,"c:\\Saves",1));
    assert(!jn_prepared_files_file(fs,"c:\\Game\\asset.bin",7,96));assert(!jn_prepared_files_seal(fs));
    JNPreparedWin32 *state=jn_prepared_win32_create();assert(state);
    assert(jn_prepared_win32_install_files(state,fs));
    JNPreparedWin32 *other=jn_prepared_win32_create();assert(other);
    assert(!jn_prepared_win32_install_files(other,fs));jn_prepared_win32_destroy(other);
    jn_prepared_files_destroy(fs); /* Claimed catalog refuses premature destruction. */
    assert(jn_prepared_files_count(jn_prepared_win32_files(state))==4);return state;
}
static JNPreparedSession *session(JNPreparedWin32 *state) {
    JNPreparedBackend b=jn_prepared_win32_backend(state);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&status);
    assert(s && !status);uint32_t error=0x4321;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);return s;
}
static void advance(JNPreparedSession *s,int finish) {
    for(unsigned i=0;i<2000;i++) {
        JNPreparedResult r={0};int status=jn_prepared_session_step(s,32,&r);
        if(status!=JN_PREPARED_OK && status!=JN_PREPARED_BUDGET)
            fprintf(stderr,"link fixture stopped status=%d ip=0x%llx target=0x%llx\n",status,
                (unsigned long long)r.stop_address,(unsigned long long)r.stop_target);
        assert((status==JN_PREPARED_OK || status==JN_PREPARED_BUDGET) && !r.interpreter_instructions);
        if(finish ? r.exited:get64(s,LINKS_HEARTBEAT)!=0) {
            assert(get64(s,finish ? LINKS_DONE:LINKS_READY));if(finish)assert(!r.exit_code);return;
        }
    }
    assert(0);
}
static void probe(JNPreparedSession *s,JNPreparedBackend b,uint64_t a,uint64_t target,uint64_t flags,int handled,uint64_t result) {
    JNPreparedCPU saved=s->cpu;s->cpu.reg[0]=UINT64_MAX;s->cpu.reg[1]=a;s->cpu.reg[2]=target;s->cpu.reg[8]=flags;s->cpu.flags=0x246;
    JNPreparedCPU before=s->cpu;assert(b.invoke(b.context,&s->cpu,JN_PREPARED_KERNEL32_BASE+0x1360)==handled);
    if(handled) { assert(s->cpu.reg[0]==result);s->cpu.reg[0]=before.reg[0]; }
    assert(!memcmp(&before,&s->cpu,sizeof(before)));s->cpu=saved;
}
static void verify_read(JNPreparedFiles *fs,const char *path) {
    uint8_t bytes[40];memset(bytes,0xa5,sizeof(bytes));size_t got=0;
    assert(!jn_prepared_files_read(fs,path,7,bytes,32,&got) && got==32);
    for(unsigned i=0;i<32;i++)assert(bytes[i]==((uint8_t)(7+i)^0x6d));
    for(unsigned i=32;i<40;i++)assert(bytes[i]==0xa5);
}
int main(int argc,char **argv) {
    assert(argc==2);unsigned calls=0,foreign_calls=0;
    JNPreparedWin32 *state=make_backend(&calls),*other=make_backend(&foreign_calls);
    JNPreparedSession *s=session(state),*foreign=session(other);advance(s,0);advance(foreign,0);
    JNPreparedFiles *fs=jn_prepared_win32_files(state);JNPreparedFileInfo info;
    verify_read(fs,"c:\\saves\\guest");verify_read(fs,"c:\\saves\\second");verify_read(fs,"c:\\saves\\directory\\asset.bin");assert(calls==3);
    assert(!jn_prepared_files_info(fs,"c:\\saves\\guest",0,&info) && info.kind==JN_FILES_LINK);
    assert(jn_prepared_files_info(fs,"c:\\saves\\dangling",1,&info)==2);
    assert(!jn_prepared_files_remove_link(fs,"c:\\saves\\guest",0));
    assert(jn_prepared_files_info(fs,"c:\\saves\\guest",1,&info)==2);
    verify_read(fs,"c:\\game\\asset.bin");
    JNPreparedFiles *late=jn_prepared_files_create(NULL,1,0);assert(late && !jn_prepared_files_seal(late));
    assert(!jn_prepared_win32_install_files(state,late));jn_prepared_files_destroy(late);
    JNPreparedBackend b=jn_prepared_win32_backend(state);
    uint64_t a=JN_PREPARED_STACK_BASE+4096,target=a+1024;
    wide(s,a,"c:\\saves\\direct");wide(s,target,"..\\game\\asset.bin");
    uint32_t *error=(uint32_t *)checked(s,s->cpu.gs_base+0x68,4,1);*error=0x4321;
    probe(s,b,a,target,UINT64_C(0xfedcba9800000000),1,1);assert(*error==0x4321);verify_read(fs,"c:\\saves\\direct");
    probe(s,b,a,target,0,1,0);assert(*error==183);
    wide(s,a,"c:\\saves\\badflags");probe(s,b,a,target,4,1,0);assert(*error==87);
    size_t count=jn_prepared_files_count(fs);*error=0x4321;
    probe(s,b,0,target,0,0,0);probe(s,b,UINT64_MAX,target,0,0,0);probe(s,b,a,0,0,0,0);
    uint16_t ch=0x1234;memcpy(checked(s,a,2,1),&ch,2);probe(s,b,a,target,0,0,0);
    for(unsigned i=0;i<JN_FILES_PATH_BYTES;i++) { ch='a';memcpy(checked(s,a+2*i,2,1),&ch,2); }
    probe(s,b,a,target,0,0,0);assert(*error==0x4321 && jn_prepared_files_count(fs)==count);
    probe(foreign,b,a,target,0,0,0);
    assert(!b.invoke(b.context,&s->cpu,JN_PREPARED_KERNEL32_BASE+0x1361));
    const void *module=b.memory(b.context,JN_PREPARED_KERNEL32_BASE,JN_PREPARED_KERNEL32_BYTES,0);assert(module);
    FILE *f=fopen(argv[1],"wb");assert(f && fwrite(module,1,JN_PREPARED_KERNEL32_BYTES,f)==JN_PREPARED_KERNEL32_BYTES && !fclose(f));
    put64(s,LINKS_RELEASE,1);advance(s,1);put64(foreign,LINKS_RELEASE,1);advance(foreign,1);
    assert(!jn_prepared_session_release(s));assert(!jn_prepared_session_release(foreign));
    jn_prepared_win32_destroy(state);jn_prepared_win32_destroy(other);
    state=make_backend(&calls);s=session(state);put64(s,LINKS_MODE,1);
    JNPreparedResult result={0};int status=jn_prepared_session_step(s,1000,&result);
    assert(status==JN_PREPARED_UNSUPPORTED && !result.exited && !get64(s,LINKS_READY));
    assert(jn_prepared_files_count(jn_prepared_win32_files(state))==4);
    jn_prepared_session_destroy(s);jn_prepared_win32_destroy(state);
    printf("{\"sdkImportedAndNativeCalls\":true,\"actualLinksFollowedToProviderBytes\":true,\"removeKeepsOriginalFile\":true,\"stateAndLastErrorPreserved\":true,\"invalidWideForeignAndLateInstallRejected\":true,\"realInvalidGuestCallStops\":true,\"hostSymlinksCreated\":false,\"liveTelegram\":false,\"gameExecuted\":false}\n");
}

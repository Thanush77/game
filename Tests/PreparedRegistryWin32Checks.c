#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static unsigned sdk_cases,direct_cases,rejections,ownership_cases;
static const uint64_t marker=UINT64_C(0x123456789abcdef0);
static uint8_t *checked(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static uint64_t load(JNPreparedSession *s,uint64_t address,size_t bytes) {
    uint64_t value=0;memcpy(&value,checked(s,address,bytes,0),bytes);return value;
}
static uint64_t import_token(const char *name) {
    for(size_t i=0;i<jn_prepared_import_count;i++)if(!strcmp(jn_prepared_imports[i].name,name))
        return UINT64_C(0x7fff00000000)+jn_prepared_imports[i].function;
    assert(0);return 0;
}
static JNPreparedRegistry *snapshot(int populated) {
    JNPreparedRegistry *r=jn_prepared_registry_create();assert(r);
    if(populated) {
        assert(jn_prepared_registry_add_key(r,2,"Software",JN_REGISTRY_KEY_READ));
        assert(jn_prepared_registry_add_key(r,2,"Software\\HALLOW",JN_REGISTRY_KEY_READ));
    }
    assert(jn_prepared_registry_seal(r));return r;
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
static void sdk(int populated) {
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    assert(jn_prepared_win32_install_registry(owner,snapshot(populated)));
    uint32_t error=0x12345678;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
    JNPreparedResult result={0};int status;unsigned slices=0;
    do { status=jn_prepared_session_step(s,37,&result);assert(++slices<2000); }
    while(status==JN_PREPARED_BUDGET&&!result.exited);
    assert(!status&&result.exited&&!result.exit_code&&!result.interpreter_instructions);
    assert(load(s,REGISTRY_OPEN_STATUS,4)==(populated ? 0:2));
    assert(load(s,REGISTRY_OPENED,8)==(populated ? owner->registry->handles[0].token:0));
    assert(load(s,REGISTRY_CLOSE_STATUS,4)==(populated ? 0:6));
    assert(load(s,REGISTRY_STALE_STATUS,4)==6);
    assert(load(s,REGISTRY_MISSING_STATUS,4)==2 && load(s,REGISTRY_MISSING,8)==0);
    assert(load(s,REGISTRY_ROOT_STATUS,4)==0 && load(s,REGISTRY_ROOT,8)==jn_prepared_registry_root(1));
    assert(load(s,REGISTRY_BEFORE,4)==error && load(s,REGISTRY_AFTER,4)==error && load(s,REGISTRY_DONE,4)==1);
    JNPreparedRegistry *late=snapshot(0);assert(!jn_prepared_win32_install_registry(owner,late));
    jn_prepared_registry_destroy(late);sdk_cases++;dispose(s,owner);
}
static void setup(JNPreparedSession *s,uint64_t source,uint64_t output,unsigned options,unsigned access) {
    s->cpu.reg[0]=marker;s->cpu.reg[1]=jn_prepared_registry_root(2);s->cpu.reg[2]=source;
    s->cpu.reg[8]=UINT64_C(0x1234567800000000)|options;
    s->cpu.reg[9]=UINT64_C(0x8765432100000000)|access;
    memcpy(checked(s,s->cpu.reg[4]+40,8,1),&output,8);
}
static void rejected(JNPreparedWin32 *owner,JNPreparedSession *s) {
    JNPreparedCPU before=s->cpu;
    unsigned char registry_before[sizeof(JNPreparedRegistry)];memcpy(registry_before,owner->registry,sizeof(registry_before));
    unsigned char stack_before[256];uint64_t address=s->cpu.reg[4];memcpy(stack_before,checked(s,address,256,0),256);
    uint32_t last_error=(uint32_t)load(s,s->cpu.gs_base+0x68,4);
    assert(!invoke(owner,&s->cpu,import_token("RegOpenKeyExW")));
    assert(!memcmp(&before,&s->cpu,sizeof(before)));
    assert(!memcmp(registry_before,owner->registry,sizeof(registry_before)));
    assert(!memcmp(stack_before,checked(s,address,256,0),256));
    assert(load(s,s->cpu.gs_base+0x68,4)==last_error);rejections++;
}
int main(void) {
    sdk(0);sdk(1);
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner);
    /* Direct calls need a real home/argument area below the guest stack top. */
    s->cpu.reg[4]-=4096;
    assert(!accepts(owner,import_token("RegOpenKeyExW")));ownership_cases++;
    JNPreparedRegistry *r=jn_prepared_registry_create();assert(r);
    assert(!jn_prepared_win32_install_registry(owner,r));jn_prepared_registry_destroy(r);ownership_cases++;
    r=snapshot(1);assert(jn_prepared_win32_install_registry(owner,r));
    assert(!jn_prepared_win32_install_registry(owner,r));ownership_cases++;
    JNPreparedWin32 *other;JNPreparedSession *foreign=make(&other);
    assert(!jn_prepared_win32_install_registry(other,r));ownership_cases++;
    jn_prepared_registry_destroy(r); /* transferred object remains owner-managed */
    assert(owner->registry==r && r->owner==owner);ownership_cases++;
    uint64_t cell=s->cpu.reg[4]+128,source=s->cpu.reg[4]+256;
    const uint16_t path[]={'S','o','f','t','w','a','r','e','\\','H','A','L','L','O','W',0};
    memcpy(checked(s,source,sizeof(path),1),path,sizeof(path));
    unsigned char canaries[24];memset(canaries,0x7b,sizeof(canaries));
    memcpy(checked(s,cell-8,sizeof(canaries),1),canaries,sizeof(canaries));
    uint32_t error=0x4532;memcpy(checked(s,s->cpu.gs_base+0x68,4,1),&error,4);
    setup(s,source,cell,0,JN_REGISTRY_KEY_READ);JNPreparedCPU before=s->cpu;
    assert(invoke(owner,&s->cpu,import_token("RegOpenKeyExW")) && s->cpu.reg[0]==0);
    before.reg[0]=0;assert(!memcmp(&before,&s->cpu,sizeof(before)));
    uint64_t handle=load(s,cell,8);assert(handle && handle!=jn_prepared_registry_root(2));
    assert(!memcmp(checked(s,cell-8,8,0),canaries,8));assert(!memcmp(checked(s,cell+8,8,0),canaries,8));
    assert(load(s,s->cpu.gs_base+0x68,4)==error);direct_cases++;
    s->cpu.reg[1]=handle;assert(invoke(owner,&s->cpu,import_token("RegCloseKey")) && s->cpu.reg[0]==0);direct_cases++;
    assert(invoke(owner,&s->cpu,import_token("RegCloseKey")) && s->cpu.reg[0]==6);direct_cases++;
    /* Caller-visible Windows errors clear PHKEY and preserve LastError. */
    setup(s,source,cell,0,JN_REGISTRY_KEY_READ);s->cpu.reg[1]=0;
    assert(invoke(owner,&s->cpu,import_token("RegOpenKeyExW")) && s->cpu.reg[0]==6 && load(s,cell,8)==0);direct_cases++;
    setup(s,source,cell,0,2);
    assert(invoke(owner,&s->cpu,import_token("RegOpenKeyExW")) && s->cpu.reg[0]==5 && load(s,cell,8)==0);direct_cases++;
    assert(load(s,s->cpu.gs_base+0x68,4)==error);
    setup(s,source,0,0,JN_REGISTRY_KEY_READ);rejected(owner,s);
    setup(s,source,jn_prepared_base,0,JN_REGISTRY_KEY_READ);rejected(owner,s);
    setup(s,source,UINT64_MAX-3,0,JN_REGISTRY_KEY_READ);rejected(owner,s);
    setup(s,source,source+2,0,JN_REGISTRY_KEY_READ);rejected(owner,s);
    setup(s,1,cell,0,JN_REGISTRY_KEY_READ);rejected(owner,s);
    setup(s,UINT64_MAX-1,cell,0,JN_REGISTRY_KEY_READ);rejected(owner,s);
    setup(s,source,cell,8,JN_REGISTRY_KEY_READ);rejected(owner,s);
    setup(s,source,cell,0,JN_REGISTRY_KEY_READ|0x200);rejected(owner,s);
    setup(s,source,cell,0,0x02000000);rejected(owner,s);
    const uint16_t unicode[]={0xe9,0};memcpy(checked(s,source,sizeof(unicode),1),unicode,sizeof(unicode));
    setup(s,source,cell,0,1);rejected(owner,s);
    uint16_t long_path[JN_REGISTRY_MAX_PATH];for(unsigned i=0;i<JN_REGISTRY_MAX_PATH;i++)long_path[i]='x';
    memcpy(checked(s,source,sizeof(long_path),1),long_path,sizeof(long_path));
    setup(s,source,cell,0,1);rejected(owner,s);
    setup(s,0,cell,0,1);assert(invoke(owner,&s->cpu,import_token("RegOpenKeyExW")));
    assert(s->cpu.reg[0]==0 && load(s,cell,8)==jn_prepared_registry_root(2));direct_cases++;
    setup(s,source,cell,0,1);s->cpu.reg[1]=jn_prepared_registry_root(2);
    /* Foreign-process backend use remains rejected before API handling. */
    JNPreparedCPU saved=foreign->cpu;
    assert(!invoke(owner,&foreign->cpu,import_token("RegOpenKeyExW")) && !memcmp(&saved,&foreign->cpu,sizeof(saved)));rejections++;
    JNPreparedRegistry *late=snapshot(0);assert(!jn_prepared_win32_install_registry(owner,late));
    jn_prepared_registry_destroy(late);ownership_cases++;
    dispose(foreign,other);dispose(s,owner);
    printf("{\"sdkCases\":%u,\"directCases\":%u,\"rejections\":%u,\"ownershipCases\":%u,\"gameplay\":false}\n",
           sdk_cases,direct_cases,rejections,ownership_cases);
}

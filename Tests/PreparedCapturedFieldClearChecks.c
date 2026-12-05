/* The exact captured XOR/20 qword stores/RET versus Intel. Owned storage,
 * byte/permission and stack scaffolding do not qualify the full Win32 core. */
#include "PreparedPE.h"
#include "CapturedFieldClearInputs.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define RETURN UINT64_C(0x7ffd00000000)
#define SLOT 3072U
int captured_field_clear_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void);
_Static_assert(offsetof(JNPreparedCPU,xmm)==160 && offsetof(JNPreparedCPU,mxcsr)==416 && offsetof(JNPreparedCPU,flags)==424,"native ABI");
static _Alignas(16) uint8_t object[1024],stack_bytes[4096];
static uint8_t live_code[sizeof(original_code)],*code;
static uint64_t object_base,deny_execute_at,stop_at;
static size_t object_limit,stack_limit;
static unsigned reason,done,executed,quota,object_write,stack_read;
static uint64_t get(const void *p){uint64_t v;memcpy(&v,p,8);return v;}
static void put(void *p,uint64_t v){memcpy(p,&v,8);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t size){return at>=lo && at-lo<=size && n<=size-(size_t)(at-lo);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;reason=why;stop_at=at;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota && n<=quota-executed ? 1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota && n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(at==deny_execute_at)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(!contains(at,n,START,sizeof(original_code)) || memcmp(live_code+(size_t)(at-START),expected,n))
        return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if(write && object_write && contains(at,n,object_base,object_limit))return (uint8_t *)(uintptr_t)at;
    if(!write && stack_read && contains(at,n,(uintptr_t)stack_bytes,stack_limit))return (uint8_t *)(uintptr_t)at;
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;
    uint64_t target=get(p);if(target!=RETURN)return jn_prepared_stop(c,JN_PREPARED_ABI,target);
    c->reg[4]+=8;c->ip=target;done=1;return 1;
}
static JNPreparedCPU setup(unsigned v,unsigned align,unsigned flags){
    JNPreparedCPU c={0};const unsigned bits[]={1,4,16,64,128,2048};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xa731234500000000)+(uint64_t)v*65537+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+v);}
    for(unsigned i=0;i<sizeof(object);i++)object[i]=(uint8_t)(i*31+v);
    memset(stack_bytes,0x53,sizeof(stack_bytes));object_base=(uintptr_t)(object+64+align);
    c.reg[1]=object_base;c.reg[4]=(uintptr_t)(stack_bytes+SLOT);put(stack_bytes+SLOT,RETURN);
    c.ip=START;c.flags=0x202;for(unsigned i=0;i<6;i++)if(flags&(1U<<i))c.flags|=bits[i];
    const unsigned modes[]={0x1f80,0x3fa0,0x5fc0,0x7f80,0x9fc0,0xffbf,0,0x1f00};c.mxcsr=modes[v&7];c.x87_control=0x37f;
    reason=done=executed=0;stop_at=deny_execute_at=0;quota=INSTRUCTIONS;object_write=stack_read=1;
    object_limit=sizeof(object)-64-align;stack_limit=sizeof(stack_bytes);memcpy(live_code,original_code,sizeof(live_code));return c;
}
static void execute(JNPreparedCPU *c){for(unsigned i=0;i<INSTRUCTIONS+4 && !done && !reason;i++)(void)captured_field_clear_execute(c);assert(done||reason);}
static void same(const JNPreparedCPU *a,const JNPreparedCPU *b,unsigned after_xor){
    assert(!memcmp(a->reg,b->reg,sizeof(a->reg)) && !memcmp(a->xmm,b->xmm,sizeof(a->xmm)) &&
        ((a->flags^b->flags)&~(after_xor?16U:0U))==0 && a->mxcsr==b->mxcsr && a->x87_control==b->x87_control &&
        a->data_address==b->data_address && a->aux_address==b->aux_address && a->gs_base==b->gs_base &&
        a->data_bytes==b->data_bytes && a->aux_bytes==b->aux_bytes && a->data==b->data && a->aux==b->aux && a->context==b->context);
    /* completed is an internal projected-helper field; total completed units
     * are checked independently through the actual accounting calls. */
}
static void compare_native(JNPreparedCPU before){
    uint8_t saved_object[1024],saved_stack[4096],expected_object[1024];
    memcpy(saved_object,object,sizeof(object));memcpy(saved_stack,stack_bytes,sizeof(stack_bytes));
    memcpy(expected_object,object,sizeof(object));
    for(unsigned i=0;i<STORES;i++)put(expected_object+(size_t)(before.reg[1]-(uintptr_t)object)+store_offsets[i],0);
    put(stack_bytes+SLOT,(uintptr_t)jn_owned_initializer_return);jn_owned_native_input=before;
    memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_entry=START;jn_owned_native_kind=0;
    jn_owned_initializer_enter();assert(jn_owned_native_kind==1);
    JNPreparedCPU native=before;memcpy(native.reg,jn_owned_native_output.reg,sizeof(native.reg));memcpy(native.xmm,jn_owned_native_output.xmm,sizeof(native.xmm));native.flags=(uint32_t)jn_owned_native_flags;native.mxcsr=jn_owned_native_output.mxcsr;
    JNPreparedCPU model=before;model.reg[0]=0;model.reg[4]+=8;model.flags=(model.flags&~0x8d5U)|0x44U;same(&native,&model,1);
    put(stack_bytes+SLOT,RETURN);assert(!memcmp(stack_bytes,saved_stack,sizeof(stack_bytes)) && !memcmp(object,expected_object,sizeof(object)));
    memcpy(object,saved_object,sizeof(object));JNPreparedCPU actual=before;execute(&actual);
    assert(done && !reason && executed==INSTRUCTIONS && actual.ip==RETURN);same(&actual,&native,1);
    assert(!memcmp(stack_bytes,saved_stack,sizeof(stack_bytes)) && !memcmp(object,expected_object,sizeof(object)));
    assert(!memcmp(code,original_code,sizeof(original_code)));
}
static void rejected(JNPreparedCPU before,unsigned why,unsigned completed){
    JNPreparedCPU expected=before;uint8_t expected_object[1024],saved_stack[4096];
    memcpy(expected_object,object,sizeof(object));memcpy(saved_stack,stack_bytes,sizeof(stack_bytes));
    if(completed){expected.reg[0]=0;expected.flags=(expected.flags&~0x8d5U)|0x44U;}
    for(unsigned i=0;i<STORES && i+1<completed;i++)put(expected_object+(size_t)(before.reg[1]-(uintptr_t)object)+store_offsets[i],0);
    expected.ip=START+instruction_offsets[completed];JNPreparedCPU actual=before;execute(&actual);
    assert(reason==why && !done && executed==completed && actual.ip==expected.ip);same(&actual,&expected,completed!=0);
    assert(!memcmp(object,expected_object,sizeof(object)) && !memcmp(stack_bytes,saved_stack,sizeof(stack_bytes)));
}
int main(void){
    assert(sysconf(_SC_PAGESIZE)==4096);uint64_t page=START&~UINT64_C(4095);
    uint8_t *mapped=mmap((void *)(uintptr_t)page,4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
    assert(mapped!=MAP_FAILED && (uintptr_t)mapped==page);code=mapped+(START-page);
    assert(START-page+sizeof(original_code)<=4096);memcpy(code,original_code,sizeof(original_code));assert(!mprotect(mapped,4096,PROT_READ|PROT_EXEC));
    unsigned cases=0,rejections=0;
    for(unsigned f=0;f<64;f++)for(unsigned v=0;v<16;v++)for(unsigned o=0;o<8;o++){compare_native(setup(v,o,f));cases++;}
    JNPreparedCPU c=setup(0,0,0);memcpy(c.reg,captured_reg,sizeof(captured_reg));memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));c.flags=captured_flags;c.reg[1]=object_base;c.reg[4]=(uintptr_t)(stack_bytes+SLOT);memcpy((void *)(uintptr_t)object_base,captured_object,sizeof(captured_object));compare_native(c);cases++;
    for(unsigned i=0;i<INSTRUCTIONS;i++)for(unsigned mode=0;mode<3;mode++){
        c=setup(1,0,63);if(mode==0)quota=i;else if(mode==1)deny_execute_at=START+instruction_offsets[i];else live_code[instruction_offsets[i]]^=1;
        rejected(c,mode==0?JN_PREPARED_BUDGET:mode==1?JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED,i);rejections++;
    }
    for(unsigned i=0;i<STORES;i++){c=setup(1,0,63);object_limit=store_offsets[i]+7;rejected(c,JN_PREPARED_ACCESS,i+1);rejections++;}
    c=setup(1,0,63);object_write=0;rejected(c,JN_PREPARED_ACCESS,1);rejections++;
    c=setup(1,0,63);stack_read=0;rejected(c,JN_PREPARED_ACCESS,INSTRUCTIONS-1);rejections++;
    c=setup(1,0,63);stack_limit=SLOT+7;rejected(c,JN_PREPARED_ACCESS,INSTRUCTIONS-1);rejections++;
    c=setup(1,0,63);put(stack_bytes+SLOT,RETURN+1);rejected(c,JN_PREPARED_ABI,INSTRUCTIONS-1);rejections++;
    c=setup(1,0,63);c.reg[1]=0;rejected(c,JN_PREPARED_ACCESS,1);rejections++;
    c=setup(1,0,63);c.reg[1]=UINT64_MAX-3;rejected(c,JN_PREPARED_ACCESS,1);rejections++;
    assert(!munmap(mapped,4096));
    printf("{\"intelCases\":%u,\"rejections\":%u,\"instructions\":%u,\"stores\":%u,\"definedFlagsCompared\":true,\"gameplay\":false}\n",cases,rejections,INSTRUCTIONS,STORES);
}

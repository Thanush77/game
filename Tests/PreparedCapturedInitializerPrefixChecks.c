/* Compare exact captured prefixes with Intel, stopping before any unknown
 * callee or registry API. Only owned fixture mappings are instrumented. */
#include "PreparedPE.h"
#include "CapturedInitializerPrefixInputs.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#define SLOT 3080U
int captured_initializer_prefix_execute(JNPreparedCPU *);
uint64_t captured_prefix_boundary;
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_unknown(void);
_Static_assert(offsetof(JNPreparedCPU,xmm)==160 && offsetof(JNPreparedCPU,mxcsr)==416 &&
               offsetof(JNPreparedCPU,flags)==424,"native observation ABI");
static _Alignas(16) uint8_t object[512],stack_bytes[4096];
static const CapturedPrefix *selected;
static uint8_t live[96];
static uint64_t object_base,deny_execute_at,stop_at;
static unsigned selected_index,reason,executed,quota,object_write,stack_write,data_read;
static size_t object_limit,stack_lower,stack_limit;
static uint64_t get(const void *p){uint64_t v;memcpy(&v,p,8);return v;}
static void put(void *p,uint64_t v){memcpy(p,&v,8);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t size){
    return at>=lo && at-lo<=size && n<=size-(size_t)(at-lo);
}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){
    (void)c;reason=why;stop_at=at;return 0;
}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return 0;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){
    return executed<=quota && n<=quota-executed ? 1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);
}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){
    (void)c;assert(executed<=quota && n<=quota-executed);executed+=n;return 1;
}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(at==deny_execute_at)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(!contains(at,n,selected->start,selected->bytes) ||
       memcmp(live+(size_t)(at-selected->start),expected,n))
        return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if((!write || object_write) && contains(at,n,object_base,object_limit))
        return (uint8_t *)(uintptr_t)at;
    if((!write || stack_write) && stack_lower<=stack_limit &&
       contains(at,n,(uintptr_t)stack_bytes+stack_lower,stack_limit-stack_lower))
        return (uint8_t *)(uintptr_t)at;
    for(unsigned i=0;i<2;i++)if(!write && (data_read&(1U<<i)) &&
       contains(at,n,data_addresses[i],8))return (uint8_t *)(uintptr_t)at;
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t value){
    if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);
    uint8_t *p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;
    put(p,value);c->reg[4]-=8;return 1;
}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t returned){
    if(!jn_prepared_stack_push(c,returned))return 0;
    c->ip=target;return 1;
}
static JNPreparedCPU setup(unsigned variant,unsigned align,unsigned flags){
    JNPreparedCPU c={0};const unsigned bits[]={1,4,16,64,128,2048};
    for(unsigned i=0;i<16;i++){
        c.reg[i]=UINT64_C(0x7951234500000000)+(uint64_t)variant*65537+i;
        for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+variant);
    }
    for(unsigned i=0;i<sizeof(object);i++)object[i]=(uint8_t)(i*31+variant);
    memset(stack_bytes,0x53,sizeof(stack_bytes));object_base=(uintptr_t)(object+64+align);
    c.reg[1]=object_base;c.reg[4]=(uintptr_t)(stack_bytes+SLOT);c.ip=selected->start;
    c.flags=0x202;for(unsigned i=0;i<6;i++)if(flags&(1U<<i))c.flags|=bits[i];
    const unsigned modes[]={0x1f80,0x3fa0,0x5fc0,0x7f80,0x9fc0,0xffbf,0,0x1f00};
    c.mxcsr=modes[variant&7];c.x87_control=0x37f;
    put((void *)(uintptr_t)data_addresses[0],UINT64_C(0x13579bdf2468ace0)^(uint64_t)variant*0x10101);
    put((void *)(uintptr_t)data_addresses[1],UINT64_C(0x2478123456789000)+(uint64_t)variant*8);
    reason=executed=0;stop_at=deny_execute_at=0;quota=selected->count;
    object_write=stack_write=1;data_read=3;object_limit=sizeof(object)-64-align;
    stack_lower=0;stack_limit=sizeof(stack_bytes);memcpy(live,selected->code,selected->bytes);
    captured_prefix_boundary=selected->boundary;return c;
}
static void install_code(unsigned completed){
    static unsigned installed_scope=99,installed_count=99;
    if(installed_scope==selected_index && installed_count==completed)return;
    for(unsigned i=0;i<2;i++)assert(!mprotect((void *)(uintptr_t)code_pages[i],4096,PROT_READ|PROT_WRITE));
    memcpy((void *)(uintptr_t)selected->start,selected->code,selected->bytes);
    uint64_t gate_at=completed==selected->count ? selected->boundary:selected->start+selected->offsets[completed];
    const uint8_t jump[]={0xff,0x25,0,0,0,0};
    memcpy((void *)(uintptr_t)gate_at,jump,sizeof(jump));
    put((void *)(uintptr_t)(gate_at+6),(uintptr_t)jn_owned_initializer_unknown);
    size_t unchanged=gate_at>=selected->start && gate_at<selected->start+selected->bytes ?
                     (size_t)(gate_at-selected->start):selected->bytes;
    assert(!memcmp((void *)(uintptr_t)selected->start,selected->code,unchanged));
    for(unsigned i=0;i<2;i++)assert(!mprotect((void *)(uintptr_t)code_pages[i],4096,PROT_READ|PROT_EXEC));
    installed_scope=selected_index;installed_count=completed;
}
static JNPreparedCPU native_prefix(JNPreparedCPU before,unsigned completed){
    install_code(completed);jn_owned_native_input=before;
    memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));
    jn_owned_native_entry=selected->start;jn_owned_native_kind=0;jn_owned_initializer_enter();
    assert(jn_owned_native_kind==4);
    JNPreparedCPU result=before;
    memcpy(result.reg,jn_owned_native_output.reg,sizeof(result.reg));
    memcpy(result.xmm,jn_owned_native_output.xmm,sizeof(result.xmm));
    result.flags=(uint32_t)jn_owned_native_flags;result.mxcsr=jn_owned_native_output.mxcsr;
    return result;
}
static void same(const JNPreparedCPU *a,const JNPreparedCPU *b,unsigned completed){
    unsigned undefined_af=(selected_index==0 && completed>=6)||(selected_index==1 && completed>=4);
    assert(!memcmp(a->reg,b->reg,sizeof(a->reg)) && !memcmp(a->xmm,b->xmm,sizeof(a->xmm)) &&
           ((a->flags^b->flags)&~(undefined_af?16U:0U))==0 && a->mxcsr==b->mxcsr &&
           a->x87_control==b->x87_control && a->data==b->data && a->aux==b->aux &&
           a->data_address==b->data_address && a->aux_address==b->aux_address &&
           a->data_bytes==b->data_bytes && a->aux_bytes==b->aux_bytes &&
           a->gs_base==b->gs_base && a->context==b->context);
}
static void compare_prefix(JNPreparedCPU before,unsigned completed,unsigned expected_reason){
    uint8_t saved_object[512],saved_stack[4096],expected_object[512],expected_stack[4096];
    uint64_t words[2]={get((void *)(uintptr_t)data_addresses[0]),get((void *)(uintptr_t)data_addresses[1])};
    memcpy(saved_object,object,sizeof(object));memcpy(saved_stack,stack_bytes,sizeof(stack_bytes));
    JNPreparedCPU expected=native_prefix(before,completed);
    memcpy(expected_object,object,sizeof(object));memcpy(expected_stack,stack_bytes,sizeof(stack_bytes));
    memcpy(object,saved_object,sizeof(object));memcpy(stack_bytes,saved_stack,sizeof(stack_bytes));
    JNPreparedCPU actual=before;
    for(unsigned i=0;i<selected->count+4 && !reason;i++)(void)captured_initializer_prefix_execute(&actual);
    uint64_t boundary=completed==selected->count ? selected->boundary:selected->start+selected->offsets[completed];
    if(reason!=expected_reason || executed!=completed || actual.ip!=boundary){
        fprintf(stderr,"scope %u count %u reason %u/%u executed %u ip %llx/%llx stop %llx\n",selected_index,completed,reason,expected_reason,executed,(unsigned long long)actual.ip,(unsigned long long)boundary,(unsigned long long)stop_at);
        assert(!"incorrect stop or prefix accounting");
    }
    same(&actual,&expected,completed);
    assert(!memcmp(object,expected_object,sizeof(object)) && !memcmp(stack_bytes,expected_stack,sizeof(stack_bytes)));
    for(unsigned i=0;i<2;i++)assert(get((void *)(uintptr_t)data_addresses[i])==words[i]);
}
int main(void){
    assert(sysconf(_SC_PAGESIZE)==4096);
    uint64_t pages[4]={code_pages[0],code_pages[1],data_addresses[0]&~UINT64_C(4095),data_addresses[1]&~UINT64_C(4095)};
    for(unsigned i=0;i<4;i++){
        for(unsigned j=0;j<i;j++)assert(pages[j]!=pages[i]);
        void *p=mmap((void *)(uintptr_t)pages[i],4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
        assert(p!=MAP_FAILED && (uintptr_t)p==pages[i]);
    }
    unsigned cases=0,rejections=0;
    for(selected_index=0;selected_index<2;selected_index++){
        selected=&prefix_inputs[selected_index];assert(selected->bytes<=sizeof(live));
        for(unsigned f=0;f<64;f++)for(unsigned v=0;v<8;v++)for(unsigned a=0;a<8;a++){
            compare_prefix(setup(v,a,f),selected->count,JN_PREPARED_UNSUPPORTED);cases++;
        }
        if(!selected_index){
            JNPreparedCPU c=setup(0,0,0);memcpy(c.reg,captured_reg,sizeof(captured_reg));
            memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));c.flags=captured_flags;
            c.reg[1]=object_base;c.reg[4]=(uintptr_t)(stack_bytes+SLOT);
            memcpy((void *)(uintptr_t)object_base,captured_object,sizeof(captured_object));
            compare_prefix(c,selected->count,JN_PREPARED_UNSUPPORTED);cases++;
        }
        for(unsigned n=0;n<selected->count;n++)for(unsigned mode=0;mode<3;mode++){
            JNPreparedCPU c=setup(2,0,63);
            if(mode==0)quota=n;
            else if(mode==1)deny_execute_at=selected->start+selected->offsets[n];
            else live[selected->offsets[n]]^=1;
            compare_prefix(c,n,mode==0?JN_PREPARED_BUDGET:mode==1?JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED);rejections++;
        }
        JNPreparedCPU c=setup(2,0,63);stack_write=0;compare_prefix(c,0,JN_PREPARED_ACCESS);rejections++;
        if(!selected_index){
            c=setup(2,0,63);object_write=0;compare_prefix(c,4,JN_PREPARED_ACCESS);rejections++;
            c=setup(2,0,63);object_limit=7;compare_prefix(c,4,JN_PREPARED_ACCESS);rejections++;
            c=setup(2,0,63);object_limit=9;compare_prefix(c,6,JN_PREPARED_ACCESS);rejections++;
            c=setup(2,0,63);object_limit=10;compare_prefix(c,7,JN_PREPARED_ACCESS);rejections++;
            c=setup(2,0,63);stack_lower=SLOT-8;compare_prefix(c,8,JN_PREPARED_ACCESS);rejections++;
            c=setup(2,0,63);c.reg[1]=0;compare_prefix(c,4,JN_PREPARED_ACCESS);rejections++;
            c=setup(2,0,63);c.reg[1]=UINT64_MAX-3;compare_prefix(c,4,JN_PREPARED_ACCESS);rejections++;
        }else{
            c=setup(2,0,63);data_read=2;compare_prefix(c,2,JN_PREPARED_ACCESS);rejections++;
            c=setup(2,0,63);data_read=1;compare_prefix(c,5,JN_PREPARED_ACCESS);rejections++;
            c=setup(2,0,63);stack_lower=SLOT-8;compare_prefix(c,4,JN_PREPARED_ACCESS);rejections++;
        }
    }
    for(unsigned i=0;i<4;i++)assert(!munmap((void *)(uintptr_t)pages[i],4096));
    printf("{\"prefixes\":2,\"intelCases\":%u,\"rejections\":%u,\"instructions\":20,\"unknownCalleeOrAPIInvoked\":false,\"gameplay\":false}\n",cases,rejections);
}

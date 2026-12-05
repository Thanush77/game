/* Exact caller instructions versus Intel. The allocator is a nonreturning
 * observation gate. Suffix inputs declare an allocator return; they are not an
 * observation or implementation of the original allocator. */
#include "PreparedPE.h"
#include "CapturedAllocationCallerInputs.h"
#include <assert.h>
#include <emmintrin.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

int captured_allocation_caller_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void),jn_owned_initializer_unknown(void);
void jn_allocation_return_gate(void);
__asm__(".text\n.globl _jn_allocation_return_gate\n_jn_allocation_return_gate:\n"
        "stmxcsr _jn_owned_native_output+416(%rip)\n"
        "ldmxcsr _jn_owned_initializer_host_mxcsr(%rip)\n"
        "jmp _jn_owned_native_slot100\n");
_Static_assert(offsetof(JNPreparedCPU,xmm)==160 && offsetof(JNPreparedCPU,mxcsr)==416 &&
               offsetof(JNPreparedCPU,flags)==424,"native observation ABI");
_Static_assert(sizeof(allocation_caller_code)==83 &&
               sizeof(allocation_caller_offsets)/sizeof(*allocation_caller_offsets)==24 &&
               sizeof(allocation_caller_projected)/sizeof(*allocation_caller_projected)==24 &&
               sizeof(captured_reg)==sizeof(((JNPreparedCPU *)0)->reg) &&
               sizeof(captured_xmm)==sizeof(((JNPreparedCPU *)0)->xmm),"captured input contract");

static _Alignas(16) uint8_t stack_bytes[4096],allocation_bytes[72+64],live[83];
static uint64_t allocation_base,deny_execute_at,stop_at,restricted_at;
static unsigned reason,executed,quota,stack_read,stack_write,object_write;
static unsigned restricted_write,restricted_bytes,restrict_memory,native_exit_mask;
static size_t object_limit;
static unsigned prefix_cases,suffix_cases,rejections,null_rejections;
static uint64_t get(const void *p){uint64_t v;memcpy(&v,p,8);return v;}
static void put(void *p,uint64_t v){memcpy(p,&v,8);}
static int contains(uint64_t at,size_t n,uint64_t low,size_t size){
    return at>=low && at-low<=size && n<=size-(size_t)(at-low);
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
    if(!contains(at,n,ALLOCATION_CALLER_START,sizeof(live)) ||
       memcmp(live+(size_t)(at-ALLOCATION_CALLER_START),expected,n))
        return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if(restrict_memory && (unsigned)write==restricted_write && at==restricted_at && n>restricted_bytes)
        goto denied;
    if((write?stack_write:stack_read) && contains(at,n,(uintptr_t)stack_bytes,sizeof(stack_bytes)))
        return (uint8_t *)(uintptr_t)at;
    if(write && object_write && contains(at,n,allocation_base,object_limit))
        return (uint8_t *)(uintptr_t)at;
denied:
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
/* Owned admission/memory scaffolding, not a fresh whole-runtime qualification. */
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t value){
    uint8_t *p=c->reg[4]>=8 ? jn_prepared_memory(c,c->reg[4]-8,8,1):NULL;
    if(!p)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]-8);
    put(p,value);c->reg[4]-=8;return 1;
}
int jn_prepared_stack_pop(JNPreparedCPU *c,unsigned target){
    assert(target<16 && target!=4);
    uint8_t *p=c->reg[4]<=UINT64_MAX-8 ? jn_prepared_memory(c,c->reg[4],8,0):NULL;
    if(!p)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);
    uint64_t value=get(p);c->reg[4]+=8;c->reg[target]=value;return 1;
}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t next){
    assert(target==ALLOCATION_CALL_TARGET && next==ALLOCATION_CALL_RETURN);
    if(!jn_prepared_stack_push(c,next))return 0;
    c->ip=target;return 1;
}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=c->reg[4]<=UINT64_MAX-8 ? jn_prepared_memory(c,c->reg[4],8,0):NULL;
    if(!p)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);
    uint64_t target=get(p);
    if(target!=ALLOCATION_CALLER_RETURN)return jn_prepared_stop(c,JN_PREPARED_ABI,target);
    c->reg[4]+=8;c->ip=target;return 1;
}
static JNPreparedCPU setup(unsigned variant,unsigned align,int captured){
    JNPreparedCPU c={0};const unsigned flags[]={1,4,16,64,128,2048};
    for(unsigned i=0;i<16;i++){
        c.reg[i]=UINT64_C(0x7951234500000000)+(uint64_t)variant*65537+i;
        for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+variant);
    }
    c.flags=0x202;for(unsigned i=0;i<6;i++)if(variant&(1U<<i))c.flags|=flags[i];
    memset(stack_bytes,0x53,sizeof(stack_bytes));memset(allocation_bytes,0x6d,sizeof(allocation_bytes));
    c.reg[4]=(uintptr_t)(stack_bytes+3072+align);
    if(captured){
        uint64_t saved_rsp=captured_reg[4];
        assert(saved_rsp>=CAPTURED_STACK_ADDRESS && saved_rsp-CAPTURED_STACK_ADDRESS<sizeof(captured_stack));
        memcpy(c.reg,captured_reg,sizeof(captured_reg));memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));
        c.flags=captured_flags;c.reg[4]=(uintptr_t)(stack_bytes+3072+align);
        size_t offset=(size_t)(saved_rsp-CAPTURED_STACK_ADDRESS);
        assert(offset<=3072+align && sizeof(captured_stack)<=sizeof(stack_bytes)-(3072+align-offset));
        memcpy(stack_bytes+3072+align-offset,captured_stack,sizeof(captured_stack));
        assert(get((void *)(uintptr_t)c.reg[4])==ALLOCATION_CALLER_RETURN);
    }else put((void *)(uintptr_t)c.reg[4],ALLOCATION_CALLER_RETURN);
    /* No FP instruction executes. The retained original snapshot lacks MXCSR;
     * these masked control/sticky bits are declared fixture state. */
    c.mxcsr=0x1f80|(variant&63);c.x87_control=0x37f;c.completed=variant&1;
    c.ip=ALLOCATION_CALLER_START;allocation_base=(uintptr_t)(allocation_bytes+32);
    reason=executed=0;quota=24;deny_execute_at=stop_at=0;
    stack_read=stack_write=object_write=1;object_limit=72;restrict_memory=0;
    memcpy(live,allocation_caller_code,sizeof(live));return c;
}
/* A separately declared post-allocator continuation, never an allocator result
 * inferred from GTA. Its frame preserves the original caller's saved values. */
static JNPreparedCPU suffix_setup(unsigned variant,unsigned align,int captured,int linked){
    JNPreparedCPU c=setup(variant,align,captured);uint64_t entry_rsp=c.reg[4];
    put((void *)(uintptr_t)(entry_rsp-8),c.reg[7]);
    c.reg[4]=entry_rsp-56;
    put((void *)(uintptr_t)(c.reg[4]+32),UINT64_MAX-1);
    put((void *)(uintptr_t)(c.reg[4]+64),c.reg[3]);
    put((void *)(uintptr_t)(c.reg[4]-8),ALLOCATION_CALL_RETURN);
    c.reg[3]=linked ? UINT64_C(0x8123456787654321)+(uint64_t)variant:0;
    c.reg[7]=captured?captured_reg[8]:(variant&7)?UINT64_C(0xfedc987601234567)^(uint64_t)variant:0;
    c.reg[0]=allocation_base;c.ip=ALLOCATION_CALL_RETURN;
    return c;
}
static unsigned suffix_order(const JNPreparedCPU *c,unsigned order[16]){
    unsigned n=0;uint64_t p=c->reg[0];
    for(unsigned i=8;i<24;i++){
        if((i==11 || i==12) && c->reg[3])continue;
        if(i==15 && !p)continue;
        if(i==19 && p+8==0)continue;
        order[n++]=i;
    }
    return n;
}
static void gate(uint64_t at,void (*function)(void)){
    const uint8_t jump[]={0xff,0x25,0,0,0,0};
    memcpy((void *)(uintptr_t)at,jump,sizeof(jump));put((void *)(uintptr_t)(at+6),(uintptr_t)function);
}
static void install_code(unsigned cut){
    static unsigned installed=99;if(installed==cut)return;
    uint64_t page=ALLOCATION_CALLER_START&~UINT64_C(4095);
    assert(!mprotect((void *)(uintptr_t)page,4096,PROT_READ|PROT_WRITE));
    memset((void *)(uintptr_t)page,0xcc,4096);
    memcpy((void *)(uintptr_t)ALLOCATION_CALLER_START,allocation_caller_code,sizeof(allocation_caller_code));
    if(cut<24)gate(ALLOCATION_CALLER_START+allocation_caller_offsets[cut],jn_owned_initializer_return);
    size_t unchanged=cut<24?allocation_caller_offsets[cut]:sizeof(allocation_caller_code);
    assert(!memcmp((void *)(uintptr_t)ALLOCATION_CALLER_START,allocation_caller_code,unchanged));
    assert(!mprotect((void *)(uintptr_t)page,4096,PROT_READ|PROT_EXEC));installed=cut;
}
static void compare(JNPreparedCPU before,const unsigned *order,unsigned completed,unsigned cut,
                    unsigned expected_reason,int operand_failure,int suffix){
    uint8_t saved_stack[4096],expected_stack[4096],saved_object[sizeof(allocation_bytes)],expected_object[sizeof(allocation_bytes)];
    memcpy(saved_stack,stack_bytes,sizeof(saved_stack));memcpy(saved_object,allocation_bytes,sizeof(saved_object));
    install_code(cut);jn_owned_native_input=before;jn_owned_native_entry=before.ip;
    memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_kind=0;
    unsigned host_mxcsr=_mm_getcsr();jn_owned_initializer_enter();assert(_mm_getcsr()==host_mxcsr);
    unsigned native_exit=cut<24?1:suffix?2:4;assert(jn_owned_native_kind==native_exit);
    native_exit_mask|=1U<<native_exit;
    JNPreparedCPU expected=before;
    memcpy(expected.reg,jn_owned_native_output.reg,sizeof(expected.reg));
    memcpy(expected.xmm,jn_owned_native_output.xmm,sizeof(expected.xmm));
    expected.flags=(uint32_t)jn_owned_native_flags;expected.mxcsr=jn_owned_native_output.mxcsr;
    expected.ip=cut<24?ALLOCATION_CALLER_START+allocation_caller_offsets[cut]:suffix?ALLOCATION_CALLER_RETURN:ALLOCATION_CALL_TARGET;
    memcpy(expected_stack,stack_bytes,sizeof(expected_stack));memcpy(expected_object,allocation_bytes,sizeof(expected_object));
    memcpy(stack_bytes,saved_stack,sizeof(saved_stack));memcpy(allocation_bytes,saved_object,sizeof(saved_object));
    unsigned marker=before.completed,undefined_af=0;
    for(unsigned i=0;i<completed;i++){
        unsigned index=order[i];if(allocation_caller_projected[index])marker=1;
        if(index==1 || index==21)undefined_af=0;
        if(index==9 || index==13 || index==17)undefined_af=1;
    }
    if(operand_failure && cut<24 && allocation_caller_projected[cut])marker=0;
    expected.completed=marker;
    JNPreparedCPU actual=before;
    for(unsigned i=0;i<30 && !reason;i++)(void)captured_allocation_caller_execute(&actual);
    assert(_mm_getcsr()==host_mxcsr);
    if(reason!=expected_reason || executed!=completed || actual.ip!=expected.ip){
        fprintf(stderr,"caller suffix%u cut%u reason%u/%u count%u/%u ip%llx/%llx stop%llx\n",
                suffix,cut,reason,expected_reason,executed,completed,(unsigned long long)actual.ip,
                (unsigned long long)expected.ip,(unsigned long long)stop_at);
        assert(!"incorrect bounded caller stop");
    }
    assert(((actual.flags^expected.flags)&~(undefined_af?16U:0U))==0);actual.flags=expected.flags;
    if(memcmp(&actual,&expected,sizeof(actual))){
        fprintf(stderr,"caller state mismatch suffix%u cut%u completed%u/%u\n",suffix,cut,actual.completed,expected.completed);
        for(size_t i=0;i<sizeof(actual);i++)if(((uint8_t *)&actual)[i]!=((uint8_t *)&expected)[i])
            fprintf(stderr,"byte%zu %x/%x\n",i,((uint8_t *)&actual)[i],((uint8_t *)&expected)[i]);
        assert(!"caller state differs from Intel or accounting contract");
    }
    assert(!memcmp(stack_bytes,expected_stack,sizeof(stack_bytes)));
    assert(!memcmp(allocation_bytes,expected_object,sizeof(allocation_bytes)));
    if(cut==24 && suffix){
        uint64_t p=before.reg[0];assert(p==allocation_base);
        assert(get((void *)(uintptr_t)p)==(before.reg[3]?before.reg[3]:p));
        assert(get((void *)(uintptr_t)(p+8))==(before.reg[3]?before.reg[7]:p));
        assert(!memcmp(allocation_bytes,saved_object,32));
        assert(!memcmp(allocation_bytes+48,saved_object+48,sizeof(allocation_bytes)-48));
    }
}
static const unsigned prefix_order[]={0,1,2,3,4,5,6,7};
static void restrict_access(uint64_t at,int write,unsigned bytes){
    restrict_memory=1;restricted_at=at;restricted_write=(unsigned)write;restricted_bytes=bytes;
}
int main(void){
    assert(sysconf(_SC_PAGESIZE)==4096);
    assert(ALLOCATION_CALLER_START==UINT64_C(0x140954514) &&
           ALLOCATION_CALL_TARGET==UINT64_C(0x140001000) &&
           ALLOCATION_CALL_RETURN==UINT64_C(0x140954538) &&
           ALLOCATION_CALLER_RETURN==UINT64_C(0x1408fafcb));
    const uint64_t pages[]={ALLOCATION_CALLER_START&~UINT64_C(4095),
        ALLOCATION_CALL_TARGET&~UINT64_C(4095),ALLOCATION_CALLER_RETURN&~UINT64_C(4095)};
    for(unsigned i=0;i<3;i++){
        void *p=mmap((void *)(uintptr_t)pages[i],4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
        assert(p!=MAP_FAILED && (uintptr_t)p==pages[i]);
    }
    gate(ALLOCATION_CALL_TARGET,jn_owned_initializer_unknown);
    gate(ALLOCATION_CALLER_RETURN,jn_allocation_return_gate);
    for(unsigned i=1;i<3;i++)assert(!mprotect((void *)(uintptr_t)pages[i],4096,PROT_READ|PROT_EXEC));
    unsigned host_mxcsr=_mm_getcsr();_mm_setcsr(0x3fa0);
    for(unsigned i=0;i<4096;i++){
        JNPreparedCPU c=setup(i,i&7,0);compare(c,prefix_order,8,24,JN_PREPARED_UNSUPPORTED,0,0);prefix_cases++;
        for(unsigned linked=0;linked<2;linked++){
            c=suffix_setup(i,i&7,0,linked);unsigned order[16],n=suffix_order(&c,order);
            compare(c,order,n,24,JN_PREPARED_UNSUPPORTED,0,1);suffix_cases++;
        }
    }
    JNPreparedCPU c=setup(0,0,1);assert(c.reg[2]==0 && c.reg[8]==0);
    compare(c,prefix_order,8,24,JN_PREPARED_UNSUPPORTED,0,0);prefix_cases++;
    c=suffix_setup(0,0,1,0);unsigned order[16],n=suffix_order(&c,order);
    compare(c,order,n,24,JN_PREPARED_UNSUPPORTED,0,1);suffix_cases++;
    for(unsigned suffix=0;suffix<2;suffix++)for(unsigned at=0;at<(suffix?16U:8U);at++)for(unsigned kind=0;kind<3;kind++){
        c=suffix?suffix_setup(63,0,0,0):setup(63,0,0);
        n=suffix?suffix_order(&c,order):8;const unsigned *path=suffix?order:prefix_order;assert(at<n);
        unsigned index=path[at];
        if(kind==0)quota=at;else if(kind==1)deny_execute_at=ALLOCATION_CALLER_START+allocation_caller_offsets[index];
        else live[allocation_caller_offsets[index]]^=1;
        compare(c,path,at,index,kind==0?JN_PREPARED_BUDGET:kind==1?JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED,0,suffix);rejections++;
    }
    for(unsigned kind=0;kind<7;kind++){
        c=setup(63,0,0);uint64_t entry=c.reg[4];unsigned cut=0;
        if(kind==0)restrict_access(entry-8,1,0);
        if(kind==1){restrict_access(entry-24,1,0);cut=2;}
        if(kind==2){restrict_access(entry+8,1,0);cut=3;}
        if(kind==3 || kind==4){restrict_access(entry-64,1,kind==4?7:0);cut=7;}
        if(kind==5)c.reg[4]=0;
        if(kind==6)c.reg[4]=UINT64_MAX;
        compare(c,prefix_order,cut,cut,JN_PREPARED_ACCESS,1,0);rejections++;
    }
    for(unsigned kind=0;kind<7;kind++){
        c=suffix_setup(63,0,0,0);n=suffix_order(&c,order);unsigned cut=8,count=0,why=JN_PREPARED_ACCESS;
        if(kind==0 || kind==6)restrict_access(c.reg[4]+72,1,kind==6?7:0);
        if(kind==1){restrict_access(c.reg[4]+64,0,0);cut=20;count=12;}
        if(kind==2 || kind==5){restrict_access(c.reg[4]+48,0,kind==5?7:0);cut=22;count=14;}
        if(kind==3){restrict_access(c.reg[4]+56,0,0);cut=23;count=15;}
        if(kind==4){put((void *)(uintptr_t)(c.reg[4]+56),UINT64_C(0x140954515));cut=23;count=15;why=JN_PREPARED_ABI;}
        compare(c,order,count,cut,why,1,1);rejections++;
    }
    for(unsigned kind=0;kind<9;kind++){
        c=suffix_setup(63,0,0,kind==8);unsigned cut=15,count=7;
        if(kind==0)object_write=0;
        if(kind==1)object_limit=7;
        if(kind==2 || kind==3){object_limit=kind==2?8:15;cut=19;count=11;}
        if(kind==4 || kind==8){c.reg[0]=0;cut=19;count=kind==8?8:10;null_rejections++;}
        if(kind==5)c.reg[0]=UINT64_MAX;
        if(kind==6)c.reg[0]=UINT64_MAX-7;
        if(kind==7){c.reg[0]=allocation_base+64;cut=19;count=11;}
        n=suffix_order(&c,order);assert(count<n);
        compare(c,order,count,cut,JN_PREPARED_ACCESS,1,1);rejections++;
        if(kind==4 || kind==8)assert(stop_at==8);
    }
    _mm_setcsr(host_mxcsr);
    for(unsigned i=0;i<3;i++)assert(!munmap((void *)(uintptr_t)pages[i],4096));
    assert(prefix_cases==4097 && suffix_cases==8193 && rejections==95 && null_rejections==2 && native_exit_mask==22);
    printf("{\"instructions\":24,\"bytes\":83,\"prefixInstructions\":8,\"suffixInstructions\":16,"
           "\"prefixIntelCases\":%u,\"declaredSuffixIntelCases\":%u,\"rejections\":%u,\"nullAccessAt8Cases\":%u,"
           "\"untouchedAllocationBytes\":56,\"allocatorResultsDeclared\":true,\"unknownAllocatorExecuted\":false,"
           "\"allocatorOutcomeObserved\":false,"
           "\"capturedMXCSRObserved\":false,\"gameplay\":false}\n",prefix_cases,suffix_cases,rejections,null_rejections);
}

/* Exact captured floating-point entry prefix versus Intel. Only owned fixture
 * pages contain observation gates; none of the three unknown tails executes. */
#include "PreparedPE.h"
#include "CapturedFloatPrefixInputs.h"
#include <assert.h>
#include <emmintrin.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

int captured_float_prefix_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void),jn_owned_initializer_unknown(void);
void jn_float_class_gate(void),jn_float_large_gate(void);
/* Reuse the existing register/flags capture gates, adding only MXCSR save and
 * host restoration for the two distinct conditional destinations. */
__asm__(".text\n"
        ".globl _jn_float_class_gate\n_jn_float_class_gate:\n"
        "stmxcsr _jn_owned_native_output+416(%rip)\n"
        "ldmxcsr _jn_owned_initializer_host_mxcsr(%rip)\n"
        "jmp _jn_owned_native_slot100\n"
        ".globl _jn_float_large_gate\n_jn_float_large_gate:\n"
        "stmxcsr _jn_owned_native_output+416(%rip)\n"
        "ldmxcsr _jn_owned_initializer_host_mxcsr(%rip)\n"
        "jmp _jn_owned_native_slot50\n");
_Static_assert(offsetof(JNPreparedCPU,xmm)==160 && offsetof(JNPreparedCPU,mxcsr)==416 &&
               offsetof(JNPreparedCPU,flags)==424,"native observation ABI");
_Static_assert(sizeof(float_prefix_code)==115 &&
               sizeof(float_prefix_offsets)/sizeof(*float_prefix_offsets)==25 &&
               sizeof(float_prefix_projected)/sizeof(*float_prefix_projected)==25 &&
               sizeof(float_prefix_literal_page)==4096,"captured prefix input contract");

static _Alignas(16) uint8_t stack_bytes[4096],live[115];
static unsigned reason,executed,quota,stack_read,stack_write,literal_read;
static size_t stack_read_limit,stack_write_limit,literal_limit;
static uint64_t deny_execute_at,stop_at;
static unsigned native_exit_mask;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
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
    if(!contains(at,n,FLOAT_PREFIX_START,sizeof(live)) ||
       memcmp(live+(size_t)(at-FLOAT_PREFIX_START),expected,n))
        return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if((write?stack_write:stack_read) &&
       contains(at,n,(uintptr_t)stack_bytes,write?stack_write_limit:stack_read_limit))
        return (uint8_t *)(uintptr_t)at;
    if(!write && literal_read && contains(at,n,FLOAT_PREFIX_LITERAL_ADDRESS,literal_limit))
        return (uint8_t *)(uintptr_t)at;
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
static JNPreparedCPU setup(uint32_t bits,unsigned variant,unsigned align){
    JNPreparedCPU c={0};const unsigned flags[]={1,4,16,64,128,2048};
    for(unsigned i=0;i<16;i++){
        c.reg[i]=UINT64_C(0x7951234500000000)+(uint64_t)variant*65537+i;
        for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+variant);
    }
    memcpy(c.xmm[0],&bits,4);memset(stack_bytes,0x53,sizeof(stack_bytes));
    c.reg[4]=(uintptr_t)(stack_bytes+3072+align);c.ip=FLOAT_PREFIX_START;c.flags=0x202;
    for(unsigned i=0;i<6;i++)if(variant&(1U<<i))c.flags|=flags[i];
    c.mxcsr=0x1f80|(variant&63);c.x87_control=0x37f;c.completed=variant&1;
    reason=executed=0;stop_at=deny_execute_at=0;quota=25;
    stack_read=stack_write=literal_read=1;
    stack_read_limit=stack_write_limit=sizeof(stack_bytes);literal_limit=8;
    memcpy(live,float_prefix_code,sizeof(live));return c;
}
/* These are integer decisions already present in the exact prefix, not a
 * supplied mathematical return value. Native gates independently identify
 * which destination its real conditional branches take. */
static unsigned path_count(const JNPreparedCPU *c){
    uint32_t bits=(uint32_t)get(c->xmm[0],4),magnitude=bits&0x7fffffffU;
    if((bits&0x7f800000U)==0x7f800000U)return 7;
    /* The adjacent binary32 values straddle the exact encoded binary64 π/4. */
    return magnitude>=0x3f490fdbU ? 19:25;
}
static uint64_t path_destination(unsigned count){
    return count==7?FLOAT_PREFIX_CLASS_TARGET:count==19?FLOAT_PREFIX_LARGE_TARGET:FLOAT_PREFIX_TAIL_TARGET;
}
static void gate(uint64_t at,void (*function)(void)){
    const uint8_t jump[]={0xff,0x25,0,0,0,0};
    memcpy((void *)(uintptr_t)at,jump,sizeof(jump));put((void *)(uintptr_t)(at+6),(uintptr_t)function);
}
static void install_code(unsigned cut){
    static unsigned installed=99;if(installed==cut)return;
    uint64_t page=FLOAT_PREFIX_START&~UINT64_C(4095);
    assert(!mprotect((void *)(uintptr_t)page,4096,PROT_READ|PROT_WRITE));
    memset((void *)(uintptr_t)page,0xcc,4096);
    memcpy((void *)(uintptr_t)FLOAT_PREFIX_START,float_prefix_code,sizeof(float_prefix_code));
    gate(FLOAT_PREFIX_CLASS_TARGET,jn_float_class_gate);
    gate(FLOAT_PREFIX_LARGE_TARGET,jn_float_large_gate);
    gate(FLOAT_PREFIX_TAIL_TARGET,jn_owned_initializer_unknown);
    if(cut<25)gate(FLOAT_PREFIX_START+float_prefix_offsets[cut],jn_owned_initializer_return);
    size_t unchanged=cut<25?float_prefix_offsets[cut]:sizeof(float_prefix_code);
    assert(!memcmp((void *)(uintptr_t)FLOAT_PREFIX_START,float_prefix_code,unchanged));
    assert(!mprotect((void *)(uintptr_t)page,4096,PROT_READ|PROT_EXEC));installed=cut;
}
static unsigned accounting_marker(const JNPreparedCPU *before,unsigned completed,int operand_failure){
    unsigned marker=before->completed;
    for(unsigned i=0;i<completed;i++)if(float_prefix_projected[i])marker=1;
    if(operand_failure && completed<25 && float_prefix_projected[completed])marker=0;
    return marker;
}
static void compare(JNPreparedCPU before,unsigned completed,unsigned expected_reason,int operand_failure){
    uint8_t saved_stack[4096],expected_stack[4096];
    memcpy(saved_stack,stack_bytes,sizeof(saved_stack));
    unsigned full=path_count(&before),cut=completed==full?25:completed;
    assert(completed<=full && (before.mxcsr&0x1f80)==0x1f80);
    install_code(cut);jn_owned_native_input=before;jn_owned_native_entry=FLOAT_PREFIX_START;
    memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_kind=0;
    unsigned host_mxcsr=_mm_getcsr();jn_owned_initializer_enter();assert(_mm_getcsr()==host_mxcsr);
    unsigned native_exit=cut<25?1:full==7?2:full==19?3:4;
    assert(jn_owned_native_kind==native_exit);
    if(cut==25)native_exit_mask|=1U<<native_exit;
    JNPreparedCPU expected=before;
    memcpy(expected.reg,jn_owned_native_output.reg,sizeof(expected.reg));
    memcpy(expected.xmm,jn_owned_native_output.xmm,sizeof(expected.xmm));
    expected.flags=(uint32_t)jn_owned_native_flags;expected.mxcsr=jn_owned_native_output.mxcsr;
    expected.ip=cut<25?FLOAT_PREFIX_START+float_prefix_offsets[cut]:path_destination(full);
    memcpy(expected_stack,stack_bytes,sizeof(expected_stack));memcpy(stack_bytes,saved_stack,sizeof(saved_stack));
    JNPreparedCPU actual=before;
    for(unsigned i=0;i<30 && !reason;i++)(void)captured_float_prefix_execute(&actual);
    assert(_mm_getcsr()==host_mxcsr);
    expected.completed=accounting_marker(&before,completed,operand_failure);
    if(reason!=expected_reason || executed!=completed || actual.ip!=expected.ip){
        fprintf(stderr,"prefix count%u reason%u/%u executed%u ip%llx/%llx target%llx\n",
                completed,reason,expected_reason,executed,(unsigned long long)actual.ip,
                (unsigned long long)expected.ip,(unsigned long long)stop_at);
        assert(!"incorrect bounded prefix stop");
    }
    /* AND/XOR leave AF undefined. Later CMP replaces it with a defined flag. */
    unsigned undefined_af=completed==5 || (completed>=14 && completed<=17) || completed>=22;
    assert(((actual.flags^expected.flags)&~(undefined_af?16U:0U))==0);
    actual.flags=expected.flags;
    if(memcmp(&actual,&expected,sizeof(actual))){
        fprintf(stderr,"state mismatch count%u mxcsr%x/%x completed%u/%u\n",
                completed,actual.mxcsr,expected.mxcsr,actual.completed,expected.completed);
        for(size_t i=0;i<sizeof(actual);i++)if(((uint8_t *)&actual)[i]!=((uint8_t *)&expected)[i])
            fprintf(stderr,"byte%zu %x/%x\n",i,((uint8_t *)&actual)[i],((uint8_t *)&expected)[i]);
        assert(!"prefix state differs from Intel or accounting contract");
    }
    assert(!memcmp(stack_bytes,expected_stack,sizeof(stack_bytes)));
    assert(!memcmp((void *)(uintptr_t)FLOAT_PREFIX_LITERAL_PAGE,float_prefix_literal_page,4096));
}
static unsigned intel_cases,rejections;
static void accepted(uint32_t bits,unsigned variant,unsigned align){
    JNPreparedCPU c=setup(bits,variant,align);
    compare(c,path_count(&c),JN_PREPARED_UNSUPPORTED,0);intel_cases++;
}
int main(void){
    assert(sysconf(_SC_PAGESIZE)==4096);
    assert(FLOAT_PREFIX_START==UINT64_C(0x1417fa0c0) &&
           FLOAT_PREFIX_CLASS_TARGET==UINT64_C(0x1417fa3b3) &&
           FLOAT_PREFIX_LARGE_TARGET==UINT64_C(0x1417fa140) &&
           FLOAT_PREFIX_TAIL_TARGET==UINT64_C(0x1417fa290) &&
           FLOAT_PREFIX_LITERAL_PAGE==UINT64_C(0x141ba0000) &&
           FLOAT_PREFIX_LITERAL_ADDRESS==UINT64_C(0x141ba0230));
    const uint64_t pages[]={FLOAT_PREFIX_START&~UINT64_C(4095),FLOAT_PREFIX_LITERAL_PAGE};
    for(unsigned i=0;i<2;i++){
        void *p=mmap((void *)(uintptr_t)pages[i],4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
        assert(p!=MAP_FAILED && (uintptr_t)p==pages[i]);
    }
    memcpy((void *)(uintptr_t)FLOAT_PREFIX_LITERAL_PAGE,float_prefix_literal_page,4096);
    assert(get((void *)(uintptr_t)FLOAT_PREFIX_LITERAL_ADDRESS,8)==UINT64_C(0x3fe0000000000000));
    assert(!mprotect((void *)(uintptr_t)FLOAT_PREFIX_LITERAL_PAGE,4096,PROT_READ));
    unsigned host_mxcsr=_mm_getcsr();_mm_setcsr(0x3fa0);
    const uint32_t fractions[]={0,1,0x3fffff,0x400000,0x7ffffe,0x7fffff};
    for(unsigned exponent=0;exponent<256;exponent++)for(unsigned f=0;f<6;f++)
        for(unsigned sign=0;sign<2;sign++)for(unsigned align=0;align<2;align++){
            uint32_t bits=(sign<<31)|(exponent<<23)|fractions[f];
            if(!exponent && fractions[f]){
                JNPreparedCPU c=setup(bits,exponent+f+sign+align,align*7);
                compare(c,9,JN_PREPARED_UNSUPPORTED,1);rejections++;
            }else accepted(bits,exponent+f+sign+align,align*7);
        }
    uint32_t random=0x6d2b79f5;
    for(unsigned i=0;i<4096;i++){
        random=random*1664525U+1013904223U;uint32_t bits=random;
        if(!(bits&0x7f800000U) && (bits&0x7fffffU))bits|=0x00800000U;
        accepted(bits,i,i&7);
    }
    for(uint32_t bits=0x3f490fda;bits<=0x3f490fdc;bits++)
        for(unsigned sign=0;sign<2;sign++)for(unsigned align=0;align<2;align++)
            accepted(bits|(sign<<31),bits+sign+align,align*7);
    JNPreparedCPU c=setup(0x3db2b8c3,0,0);
    /* GPR/XMM/flags are captured; default masked MXCSR is a declared fixture
     * mode because the retained original snapshot does not expose MXCSR. */
    memcpy(c.reg,captured_reg,sizeof(captured_reg));memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));
    assert(get(c.xmm[0],4)==0x3db2b8c3);c.flags=captured_flags;c.reg[4]=(uintptr_t)(stack_bytes+3072);
    compare(c,25,JN_PREPARED_UNSUPPORTED,0);intel_cases++;
    for(unsigned n=0;n<25;n++)for(unsigned kind=0;kind<3;kind++){
        c=setup(0x3db2b8c3,63,0);
        if(kind==0)quota=n;else if(kind==1)deny_execute_at=FLOAT_PREFIX_START+float_prefix_offsets[n];
        else live[float_prefix_offsets[n]]^=1;
        compare(c,n,kind==0?JN_PREPARED_BUDGET:kind==1?JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED,0);rejections++;
    }
    const unsigned unsupported_modes[]={0x3f80,0x5f80,0x7f80,0x1fc0,0x9f80,0x9fc0};
    for(unsigned i=0;i<6;i++){
        c=setup(0x3db2b8c3,i,0);c.mxcsr=unsupported_modes[i];
        compare(c,9,JN_PREPARED_UNSUPPORTED,1);rejections++;
    }
    for(unsigned kind=0;kind<8;kind++){
        c=setup(0x3db2b8c3,63,0);unsigned completed=10;
        if(kind==0)stack_write=0;
        if(kind==1){stack_read=0;completed=11;}
        if(kind==2)stack_write_limit=3072-248+7;
        if(kind==3){stack_read_limit=3072-248+7;completed=11;}
        if(kind==4){literal_read=0;completed=23;}
        if(kind==5){literal_limit=7;completed=23;}
        if(kind==6)c.reg[4]=0;
        if(kind==7)c.reg[4]=UINT64_MAX;
        compare(c,completed,JN_PREPARED_ACCESS,1);rejections++;
    }
    _mm_setcsr(host_mxcsr);
    for(unsigned i=0;i<2;i++)assert(!munmap((void *)(uintptr_t)pages[i],4096));
    assert(intel_cases==10233 && rejections==109 && native_exit_mask==28);
    printf("{\"instructions\":25,\"bytes\":115,\"intelCases\":%u,\"rejections\":%u,"
           "\"nativeExitDestinations\":3,\"capturedMXCSRObserved\":false,"
           "\"fixtureDefaultMXCSRDeclared\":true,\"unknownTailExecuted\":false,\"gameplay\":false}\n",
           intel_cases,rejections);
}

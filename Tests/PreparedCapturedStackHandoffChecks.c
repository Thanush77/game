/* Exact original stack-handoff bytes, independently executed on Intel.
 * The destination gate is in owned fixture mappings, not in the game file. */
#include "PreparedPE.h"
#include "CapturedStackHandoffInputs.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

int captured_stack_handoff_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_unknown(void);
_Static_assert(offsetof(JNPreparedCPU,xmm)==160 && offsetof(JNPreparedCPU,mxcsr)==416 &&
               offsetof(JNPreparedCPU,flags)==424,"native observation ABI");
static _Alignas(16) unsigned char stack_bytes[4096],live[96];
static unsigned reason,executed,quota,stack_write,stack_read,deny_write_after,deny_read_after;
static uint64_t deny_execute_at,stop_at;
static int deny_target;
static unsigned failed_projected_block;
static size_t stack_limit;
static uint64_t get(const void *p){uint64_t v;memcpy(&v,p,8);return v;}
static void put(void *p,uint64_t v){memcpy(p,&v,8);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t bytes){
    return at>=lo && at-lo<=bytes && n<=bytes-(size_t)(at-lo);
}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;reason=why;stop_at=at;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return 0;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){
    return executed<=quota && n<=quota-executed ? 1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);
}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){
    (void)c;assert(executed<=quota && n<=quota-executed);executed+=n;return 1;
}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(at==deny_execute_at)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(!contains(at,n,HANDOFF_START,sizeof(handoff_code)) || memcmp(live+(size_t)(at-HANDOFF_START),expected,n))
        return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if(contains(at,n,(uintptr_t)stack_bytes,stack_limit) &&
       (write ? stack_write && executed<deny_write_after:stack_read && executed<deny_read_after))
        return (uint8_t *)(uintptr_t)at;
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_indirect_jump(JNPreparedCPU *c,uint64_t target){
    if(target!=HANDOFF_TARGET)return jn_prepared_stop(c,JN_PREPARED_CONTROL,target);
    if(deny_target)return jn_prepared_stop(c,JN_PREPARED_ACCESS,target);
    c->ip=target;return 1;
}
static JNPreparedCPU setup(unsigned variant,unsigned align,unsigned flags){
    JNPreparedCPU c={0};const unsigned bits[]={1,4,16,64,128,2048};
    for(unsigned i=0;i<16;i++){
        c.reg[i]=UINT64_C(0x7951234500000000)+(uint64_t)variant*65537+i;
        for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+variant);
    }
    memset(stack_bytes,0x53,sizeof(stack_bytes));c.reg[4]=(uintptr_t)(stack_bytes+3072+align);c.ip=HANDOFF_START;
    c.flags=0x202;for(unsigned i=0;i<6;i++)if(flags&(1U<<i))c.flags|=bits[i];
    const unsigned modes[]={0x1f80,0x3fa0,0x5fc0,0x7f80,0x9fc0,0xffbf,0,0x1f00};
    c.mxcsr=modes[variant&7];c.x87_control=0x37f;
    reason=executed=0;stop_at=deny_execute_at=0;quota=8;deny_target=0;failed_projected_block=0;
    stack_write=stack_read=1;deny_write_after=deny_read_after=99;stack_limit=sizeof(stack_bytes);
    memcpy(live,handoff_code,sizeof(handoff_code));return c;
}
static void install_code(unsigned completed){
    static unsigned last=99;if(last==completed)return;
    for(unsigned i=0;i<2;i++)assert(!mprotect((void *)(uintptr_t)handoff_pages[i],4096,PROT_READ|PROT_WRITE));
    memcpy((void *)(uintptr_t)HANDOFF_START,handoff_code,sizeof(handoff_code));
    uint64_t at=completed==8 ? HANDOFF_TARGET:HANDOFF_START+handoff_offsets[completed];
    const unsigned char jump[]={0xff,0x25,0,0,0,0};
    memcpy((void *)(uintptr_t)at,jump,6);put((void *)(uintptr_t)(at+6),(uintptr_t)jn_owned_initializer_unknown);
    size_t n=completed==8 ? sizeof(handoff_code):handoff_offsets[completed];
    assert(!memcmp((void *)(uintptr_t)HANDOFF_START,handoff_code,n));
    for(unsigned i=0;i<2;i++)assert(!mprotect((void *)(uintptr_t)handoff_pages[i],4096,PROT_READ|PROT_EXEC));
    last=completed;
}
static void compare(JNPreparedCPU before,unsigned completed,unsigned expected_reason){
    unsigned char saved[4096],expected_stack[4096];memcpy(saved,stack_bytes,sizeof(saved));
    install_code(completed);jn_owned_native_input=before;jn_owned_native_entry=HANDOFF_START;jn_owned_native_kind=0;
    memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_initializer_enter();assert(jn_owned_native_kind==4);
    JNPreparedCPU expected=before;
    memcpy(expected.reg,jn_owned_native_output.reg,sizeof(expected.reg));
    memcpy(expected.xmm,jn_owned_native_output.xmm,sizeof(expected.xmm));
    expected.flags=(uint32_t)jn_owned_native_flags;expected.mxcsr=jn_owned_native_output.mxcsr;
    expected.ip=completed==8 ? HANDOFF_TARGET:HANDOFF_START+handoff_offsets[completed];
    memcpy(expected_stack,stack_bytes,sizeof(expected_stack));memcpy(stack_bytes,saved,sizeof(saved));
    JNPreparedCPU actual=before;
    for(unsigned i=0;i<12 && !reason;i++)(void)captured_stack_handoff_execute(&actual);
    /* completed is JSNOW's last projected-block accounting, not an Intel
     * register. Check its own contract separately, including failed MOV. */
    expected.completed=failed_projected_block ? 0:(completed!=0);
    assert(actual.completed==expected.completed);
    if(reason!=expected_reason || executed!=completed || actual.ip!=expected.ip){
        fprintf(stderr,"count %u reason %u/%u executed %u ip %llx/%llx stop %llx\n",completed,reason,expected_reason,executed,
                (unsigned long long)actual.ip,(unsigned long long)expected.ip,(unsigned long long)stop_at);
        assert(!"incorrect stop or handoff accounting");
    }
    if(memcmp(&actual,&expected,sizeof(actual))){
        fprintf(stderr,"state mismatch count=%u flags=%x/%x mxcsr=%x/%x\n",completed,actual.flags,expected.flags,actual.mxcsr,expected.mxcsr);
        for(unsigned i=0;i<16;i++)if(actual.reg[i]!=expected.reg[i])
            fprintf(stderr,"reg%u %llx/%llx\n",i,(unsigned long long)actual.reg[i],(unsigned long long)expected.reg[i]);
        for(size_t i=0;i<sizeof(actual);i++)if(((unsigned char *)&actual)[i]!=((unsigned char *)&expected)[i])
            fprintf(stderr,"byte%zu %x/%x\n",i,((unsigned char *)&actual)[i],((unsigned char *)&expected)[i]);
        assert(!"machine state mismatch");
    }
    assert(!memcmp(stack_bytes,expected_stack,sizeof(stack_bytes)));
    if(completed==8){
        assert(actual.reg[1]==HANDOFF_CALLBACK && actual.reg[4]==before.reg[4]+40 && actual.reg[5]==before.reg[5]);
        assert(get((void *)(uintptr_t)(actual.reg[4]-8))==HANDOFF_TARGET);
    }
}
int main(void){
    assert(sysconf(_SC_PAGESIZE)==4096);
    for(unsigned i=0;i<2;i++){
        void *p=mmap((void *)(uintptr_t)handoff_pages[i],4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
        assert(p!=MAP_FAILED && (uintptr_t)p==handoff_pages[i]);
    }
    unsigned cases=0,rejections=0;
    for(unsigned f=0;f<64;f++)for(unsigned v=0;v<8;v++)for(unsigned a=0;a<8;a++){
        compare(setup(v,a,f),8,JN_PREPARED_UNSUPPORTED);cases++;
    }
    JNPreparedCPU c=setup(0,0,0);memcpy(c.reg,captured_reg,sizeof(captured_reg));
    memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));c.flags=captured_flags;c.reg[4]=(uintptr_t)(stack_bytes+3072);
    compare(c,8,JN_PREPARED_UNSUPPORTED);cases++;
    for(unsigned n=0;n<8;n++)for(unsigned mode=0;mode<3;mode++){
        c=setup(2,0,63);
        if(mode==0)quota=n;else if(mode==1)deny_execute_at=HANDOFF_START+handoff_offsets[n];else live[handoff_offsets[n]]^=1;
        compare(c,n,mode==0 ? JN_PREPARED_BUDGET:mode==1 ? JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED);rejections++;
    }
    c=setup(2,0,63);stack_write=0;failed_projected_block=1;compare(c,2,JN_PREPARED_ACCESS);rejections++;
    c=setup(2,0,63);deny_write_after=5;compare(c,5,JN_PREPARED_ACCESS);rejections++;
    c=setup(2,0,63);deny_read_after=7;compare(c,7,JN_PREPARED_ACCESS);rejections++;
    c=setup(2,0,63);deny_target=1;compare(c,7,JN_PREPARED_ACCESS);rejections++;
    c=setup(2,0,63);stack_limit=3072+32+7;failed_projected_block=1;compare(c,2,JN_PREPARED_ACCESS);rejections++;
    for(unsigned i=0;i<2;i++)assert(!munmap((void *)(uintptr_t)handoff_pages[i],4096));
    printf("{\"instructions\":8,\"intelCases\":%u,\"rejections\":%u,\"destinationExecuted\":false,\"gameplay\":false}\n",cases,rejections);
}

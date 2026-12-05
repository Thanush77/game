/* Exact captured MOV/LEA instructions versus Intel, one instruction at a time.
 * The owned memory/guard scaffold tests generated instructions, not the full
 * Windows runtime, a whole GTA function, or performance on an iPhone. */
#include "PreparedPE.h"
#include "CapturedSplitInputs.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

int captured_split_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void);
_Static_assert(offsetof(JNPreparedCPU,xmm)==160 &&
               offsetof(JNPreparedCPU,mxcsr)==416 &&
               offsetof(JNPreparedCPU,flags)==424,"native observation ABI");

static _Alignas(16) uint8_t object[512],stack_bytes[4096];
static uint8_t live[15],*image;
static const SplitInput *selected;
static unsigned reason,executed,quota,memory_allowed,execute_allowed;
static uint64_t stopped_at;
static int contains(uint64_t at,size_t n,uint64_t base,size_t size) {
    return at>=base && at-base<=size && n<=size-(size_t)(at-base);
}
int jn_prepared_stop(JNPreparedCPU *c,unsigned r,uint64_t at) {
    (void)c;reason=r;stopped_at=at;return 0;
}
int jn_prepared_has_exited(JNPreparedCPU *c) {(void)c;return 0;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n) {
    return executed<=quota && n<=quota-executed ? 1 :
        jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);
}
int jn_prepared_account(JNPreparedCPU *c,unsigned n) {
    (void)c;assert(executed<=quota && n<=quota-executed);executed+=n;return 1;
}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,
                                          unsigned n,const uint8_t *expected) {
    if(!execute_allowed)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(at!=selected->address || n!=selected->length || memcmp(live,expected,n))
        return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write) {
    (void)write;
    if(memory_allowed &&
       (contains(at,n,(uintptr_t)object,sizeof(object)) ||
        contains(at,n,(uintptr_t)stack_bytes,sizeof(stack_bytes)) ||
        (selected->rip_memory && contains(at,n,selected->rip_memory,selected->width))))
        return (uint8_t *)(uintptr_t)at;
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
static JNPreparedCPU setup(unsigned vector,unsigned offset,unsigned flags) {
    JNPreparedCPU c={0};const unsigned bits[]={1,4,16,64,128,2048};
    for(unsigned i=0;i<16;i++) {
        c.reg[i]=UINT64_C(0xa712345600000000)+(uint64_t)vector*65537+i;
        for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+vector);
    }
    for(unsigned i=0;i<sizeof(object);i++)object[i]=(uint8_t)(i*31+vector);
    for(unsigned i=0;i<sizeof(stack_bytes);i++)stack_bytes[i]=(uint8_t)(i*7+vector);
    c.reg[1]=(uintptr_t)(object+128+offset);
    c.reg[3]=(uintptr_t)(object+128+offset);
    c.reg[4]=(uintptr_t)(stack_bytes+2048+offset);
    c.ip=selected->address;c.flags=0x202;c.mxcsr=0x1f80;c.x87_control=0x37f;
    for(unsigned i=0;i<6;i++)if(flags&(1U<<i))c.flags|=bits[i];
    if(selected->rip_memory)memset((void *)(uintptr_t)(selected->rip_memory&~UINT64_C(4095)),0xa5,4096);
    memcpy(live,selected->bytes,selected->length);
    reason=executed=0;stopped_at=0;quota=1;memory_allowed=execute_allowed=1;
    return c;
}
static void execute(JNPreparedCPU *c) {
    for(unsigned i=0;i<4 && !reason;i++) {
        if(executed>=quota) {(void)jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);break;}
        (void)captured_split_execute(c);
    }
    assert(reason);
}
static void native_case(JNPreparedCPU before) {
    uint8_t saved_object[512],saved_stack[4096],saved_rip[4096];
    uint8_t expected_object[512],expected_stack[4096],expected_rip[4096];
    uint8_t *rip=selected->rip_memory ? (uint8_t *)(uintptr_t)(selected->rip_memory&~UINT64_C(4095)):NULL;
    memcpy(saved_object,object,sizeof(object));memcpy(saved_stack,stack_bytes,sizeof(stack_bytes));
    if(rip)memcpy(saved_rip,rip,4096);
    jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));
    jn_owned_native_entry=selected->address;jn_owned_native_kind=0;
    jn_owned_initializer_enter();assert(jn_owned_native_kind==1);
    JNPreparedCPU expected=before;
    memcpy(expected.reg,jn_owned_native_output.reg,sizeof(expected.reg));
    memcpy(expected.xmm,jn_owned_native_output.xmm,sizeof(expected.xmm));
    expected.flags=(uint32_t)jn_owned_native_flags;expected.mxcsr=jn_owned_native_output.mxcsr;
    expected.ip=before.ip+selected->length;
    /* Projected scalar blocks report their own completed-unit count. This is
     * JSNOW accounting state, not an Intel architectural register. */
    expected.completed=selected->projected_accounting;
    memcpy(expected_object,object,sizeof(object));memcpy(expected_stack,stack_bytes,sizeof(stack_bytes));
    if(rip)memcpy(expected_rip,rip,4096);
    memcpy(object,saved_object,sizeof(object));memcpy(stack_bytes,saved_stack,sizeof(stack_bytes));
    if(rip)memcpy(rip,saved_rip,4096);
    JNPreparedCPU actual=before;execute(&actual);
    assert(reason==JN_PREPARED_BUDGET && executed==1 && stopped_at==expected.ip);
    if(memcmp(&actual,&expected,sizeof(actual))) {
        fprintf(stderr,"split state mismatch at 0x%llx; ip %llx/%llx flags %x/%x mxcsr %x/%x\n",
                (unsigned long long)selected->address,(unsigned long long)actual.ip,
                (unsigned long long)expected.ip,actual.flags,expected.flags,actual.mxcsr,expected.mxcsr);
        for(unsigned i=0;i<16;i++)if(actual.reg[i]!=expected.reg[i])
            fprintf(stderr,"reg %u %llx/%llx\n",i,(unsigned long long)actual.reg[i],(unsigned long long)expected.reg[i]);
        const uint8_t *a=(const uint8_t *)&actual,*b=(const uint8_t *)&expected;
        for(unsigned i=0;i<sizeof(actual);i++)if(a[i]!=b[i])fprintf(stderr,"byte %u %x/%x\n",i,a[i],b[i]);
        assert(!"Intel and generated split state disagree");
    }
    assert(!memcmp(object,expected_object,sizeof(object)) &&
           !memcmp(stack_bytes,expected_stack,sizeof(stack_bytes)));
    if(rip)assert(!memcmp(rip,expected_rip,4096));
    assert(!memcmp((void *)(uintptr_t)selected->address,selected->bytes,selected->length));
}
static void rejected(JNPreparedCPU before,unsigned expected_reason) {
    uint8_t saved_object[512],saved_stack[4096],saved_rip[4096];
    uint8_t *rip=selected->rip_memory ? (uint8_t *)(uintptr_t)(selected->rip_memory&~UINT64_C(4095)):NULL;
    memcpy(saved_object,object,sizeof(object));memcpy(saved_stack,stack_bytes,sizeof(stack_bytes));
    if(rip)memcpy(saved_rip,rip,4096);
    JNPreparedCPU actual=before;execute(&actual);
    assert(reason==expected_reason && executed==0 && !memcmp(&actual,&before,sizeof(actual)));
    assert(!memcmp(object,saved_object,sizeof(object)) && !memcmp(stack_bytes,saved_stack,sizeof(stack_bytes)));
    if(rip)assert(!memcmp(rip,saved_rip,4096));
}
int main(void) {
    assert(sysconf(_SC_PAGESIZE)==4096);
    image=mmap((void *)(uintptr_t)IMAGE_BASE,IMAGE_BYTES,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
    assert(image!=MAP_FAILED && (uintptr_t)image==IMAGE_BASE);
    unsigned cases=0,rejections=0;
    for(unsigned row=0;row<sizeof(split_inputs)/sizeof(split_inputs[0]);row++) {
        selected=&split_inputs[row];uint64_t page=selected->address&~UINT64_C(4095);
        size_t size=(size_t)((selected->address+selected->length+14-page+4095)&~UINT64_C(4095));
        assert(contains(page,size,IMAGE_BASE,IMAGE_BYTES));
        assert(!selected->rip_memory || !contains(selected->rip_memory,selected->width,page,size));
        assert(!mprotect((void *)(uintptr_t)page,size,PROT_READ|PROT_WRITE));
        uint8_t *code=(uint8_t *)(uintptr_t)selected->address;
        memcpy(code,selected->bytes,selected->length);
        const uint8_t jump[]={0xff,0x25,0,0,0,0};uint64_t gate=(uintptr_t)jn_owned_initializer_return;
        memcpy(code+selected->length,jump,sizeof(jump));memcpy(code+selected->length+6,&gate,8);
        assert(!mprotect((void *)(uintptr_t)page,size,PROT_READ|PROT_EXEC));
        for(unsigned f=0;f<64;f++)for(unsigned v=0;v<8;v++)for(unsigned o=0;o<8;o++) {
            native_case(setup(v,o,f));cases++;
        }
        JNPreparedCPU c=setup(1,0,63);quota=0;rejected(c,JN_PREPARED_BUDGET);rejections++;
        c=setup(1,0,63);live[0]^=1;rejected(c,JN_PREPARED_CODE_CHANGED);rejections++;
        c=setup(1,0,63);execute_allowed=0;rejected(c,JN_PREPARED_ACCESS);rejections++;
        c=setup(1,0,63);c.ip++;rejected(c,JN_PREPARED_UNSUPPORTED);rejections++;
        if(selected->memory_operand) {
            c=setup(1,0,63);memory_allowed=0;rejected(c,JN_PREPARED_ACCESS);rejections++;
        }
        assert(!mprotect((void *)(uintptr_t)page,size,PROT_READ|PROT_WRITE));
    }
    assert(!munmap(image,IMAGE_BYTES));
    printf("{\"splitInstructions\":%zu,\"intelCases\":%u,\"rejections\":%u,\"wholeCPUAndMemoryCompared\":true,\"gameplay\":false}\n",
           sizeof(split_inputs)/sizeof(split_inputs[0]),cases,rejections);
}

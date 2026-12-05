/* Exact original nullable-slot reset versus Intel. These memory/stack/guard
 * hooks are owned scaffolding, not a qualification of the actual runtime.
 * A separate nonreturning gate observes the nonnull path before its unknown
 * callee; no callee result or resumed nonnull execution is supplied. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include "CapturedNullableSlotResetInputs.h"
#define START UINT64_C(0x1407d5080)
#define BOUNDARY UINT64_C(0x14001e60c)
#define OBJECT UINT64_C(0x1425bbb88)
#define RETURN UINT64_C(0x7ffd00000000)
#define PAGE 4096U
#define STACK_SLOT 3080U
#define ARITH (1U|4U|16U|64U|128U|2048U)
int captured_nullable_slot_reset_execute(JNPreparedCPU *);
int captured_nullable_slot_post_store_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void),jn_owned_initializer_unknown(void);
_Static_assert(offsetof(JNPreparedCPU,reg)==0&&offsetof(JNPreparedCPU,xmm)==160&&offsetof(JNPreparedCPU,mxcsr)==416&&offsetof(JNPreparedCPU,flags)==424,"assembly ABI");
_Static_assert(sizeof(original_code)==77&&sizeof(captured_object)==32,"capture sizes");
static const uint64_t null_path[]={START,START+5,START+10,START+11,START+15,START+19,START+21,START+24,START+27,START+30,START+39,START+42,START+45,START+58,START+63,START+66,START+71,START+75,START+76};
static const uint64_t nonnull_path[]={START,START+5,START+10,START+11,START+15,START+19,START+21,START+24,START+27,START+30,START+32,START+39,START+42,START+45,START+47,START+50};
static uint8_t live_code[77],gate_bytes[14];
static uint8_t *main_page,*gate_page,*object_page;
static _Alignas(16) uint8_t stack_bytes[4096],pointee[8192];
static uint64_t object_address,stopped_at,deny_execute_at,deny_read_at,deny_write_at;
static unsigned reason,done,executed,quota,executable,stack_read,stack_write;
static size_t stack_low,stack_limit,read_limit,write_limit,pointee_limit;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t bytes){return (!n||at<=UINT64_MAX-(n-1))&&at>=lo&&at-lo<=bytes&&n<=bytes-(size_t)(at-lo);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t target){(void)c;reason=why;stopped_at=target;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable||at==deny_execute_at)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(!contains(at,n,START,sizeof(live_code))||memcmp(live_code+(size_t)(at-START),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if(write?c->ip==deny_write_at:c->ip==deny_read_at)goto denied;
    if((write?stack_write:stack_read)&&stack_low<=stack_limit&&contains(at,n,(uintptr_t)stack_bytes+stack_low,stack_limit-stack_low))return (uint8_t *)(uintptr_t)at;
    if(contains(at,n,object_address,write?write_limit:read_limit))return (uint8_t *)(uintptr_t)at;
    if(contains(at,n,(uintptr_t)pointee,pointee_limit))return (uint8_t *)(uintptr_t)at;
denied:(void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t v){
    if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);
    uint8_t *p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;put(p,v,8);c->reg[4]-=8;return 1;
}
int jn_prepared_stack_pop(JNPreparedCPU *c,unsigned r){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;uint64_t v=get(p,8);c->reg[4]+=8;c->reg[r]=v;return 1;}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t returned){if(!jn_prepared_stack_push(c,returned))return 0;c->ip=target;return 1;}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;uint64_t v=get(p,8);
    if(v!=RETURN&&v!=START+55)return jn_prepared_stop(c,JN_PREPARED_ABI,v);
    c->ip=v;c->reg[4]+=8;if(v==RETURN)done=1;return 1;
}
static unsigned parity(uint64_t v){unsigned p=0;for(unsigned i=0;i<8;i++)p^=(unsigned)(v>>i)&1U;return !p;}
static uint64_t arithmetic(JNPreparedCPU *c,uint64_t a,uint64_t b,int sub){
    uint64_t r=sub?a-b:a+b;unsigned f=0;
    if(sub?a<b:r<a)f|=1;if(parity(r))f|=4;if((a^b^r)&16)f|=16;if(!r)f|=64;if(r>>63)f|=128;
    if((sub?(a^b)&(a^r):~(a^b)&(a^r))>>63)f|=2048;c->flags=(c->flags&~ARITH)|f;return r;
}
static void logical(JNPreparedCPU *c,uint64_t v){c->flags=(c->flags&~(ARITH&~16U))|(parity(v)?4U:0U)|(!v?64U:0U)|((v>>63)?128U:0U);}
static void unchanged(const JNPreparedCPU *a,const JNPreparedCPU *b){
    assert(!memcmp(a->xmm,b->xmm,sizeof(a->xmm))&&a->mxcsr==b->mxcsr&&a->x87_control==b->x87_control);
    assert(a->gs_base==b->gs_base&&a->context==b->context&&a->data==b->data&&a->aux==b->aux);
    assert(a->data_address==b->data_address&&a->aux_address==b->aux_address&&a->data_bytes==b->data_bytes&&a->aux_bytes==b->aux_bytes);
}
static JNPreparedCPU setup(unsigned variant,unsigned placement,unsigned flags,int nonnull){
    JNPreparedCPU c={0};const unsigned bits[]={1,4,16,64,128,2048};
    for(unsigned i=0;i<16;i++){
        c.reg[i]=UINT64_C(0xba11730000000000)+((uint64_t)variant<<32)+variant*37+i;
        for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+variant);
    }
    for(unsigned i=0;i<PAGE;i++)object_page[i]=(uint8_t)(i*31+variant);
    memset(stack_bytes,0x53,sizeof(stack_bytes));memset(pointee,0x67,sizeof(pointee));
    object_address=OBJECT+placement*32;c.ip=START;c.reg[1]=object_address;c.reg[4]=(uintptr_t)(stack_bytes+STACK_SLOT+placement*16);
    put((void *)(uintptr_t)c.reg[4],RETURN,8);put((void *)(uintptr_t)(object_address+8),nonnull?(uintptr_t)pointee:0,8);
    c.flags=0x202;for(unsigned i=0;i<6;i++)if(flags&(1U<<i))c.flags|=bits[i];
    c.mxcsr=0x1f80|(variant&63);c.x87_control=0x37f;memcpy(live_code,original_code,sizeof(live_code));
    reason=done=executed=0;stopped_at=deny_execute_at=deny_read_at=deny_write_at=0;quota=1000;executable=stack_read=stack_write=1;
    stack_low=0;stack_limit=sizeof(stack_bytes);read_limit=write_limit=32;pointee_limit=sizeof(pointee);return c;
}
static void execute(JNPreparedCPU *c){
    for(unsigned i=0;i<64&&!done&&!reason&&c->ip!=BOUNDARY;i++)(void)captured_nullable_slot_reset_execute(c);
    assert(done||reason||c->ip==BOUNDARY);
}
static void raw_code_unchanged(void){
    assert(!memcmp(main_page+(START&(PAGE-1)),original_code,sizeof(original_code)));
    assert(!memcmp(gate_page+(BOUNDARY&(PAGE-1)),gate_bytes,sizeof(gate_bytes)));
}
/* Independent model of original instructions and writes completed before stop. */
static unsigned prefix(JNPreparedCPU *c,unsigned count,int nonnull,uint8_t *s,uint8_t *g,uint8_t *p){
    unsigned defined=UINT32_MAX;const uint64_t *path=nonnull?nonnull_path:null_path;
    assert(count<=(nonnull?16U:19U));
    for(unsigned i=0;i<count;i++)switch(path[i]-START){
    case 0:put(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes)+8,c->reg[3],8);break;
    case 5:put(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes)+16,c->reg[6],8);break;
    case 10:c->reg[4]-=8;put(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes),c->reg[7],8);break;
    case 11:c->reg[4]=arithmetic(c,c->reg[4],32,1);defined=UINT32_MAX;break;
    case 15:c->reg[3]=c->reg[1]+8;break;
    case 19:c->reg[6]=0;logical(c,0);defined=~16U;break;
    case 21:c->reg[7]=c->reg[1];break;
    case 24:c->reg[0]=get(g+(size_t)(c->reg[3]-(uintptr_t)object_page),8);break;
    case 27:logical(c,c->reg[0]);defined=~16U;break;
    case 30:assert(!!(c->flags&64)==!nonnull);break;
    case 32:assert(c->reg[0]==(uintptr_t)pointee);p[0x1630]=255;break;
    case 39:c->reg[1]=get(g+(size_t)(c->reg[3]-(uintptr_t)object_page),8);break;
    case 42:logical(c,c->reg[1]);defined=~16U;break;
    case 45:assert(!!(c->flags&64)==!nonnull);break;
    case 47:c->reg[2]=c->reg[3];break;
    case 50:c->reg[4]-=8;put(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes),START+55,8);break;
    case 58:c->reg[3]=get(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes)+48,8);break;
    case 63:put(g+(size_t)(c->reg[7]-(uintptr_t)object_page),c->reg[6],2);break;
    case 66:c->reg[6]=get(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes)+56,8);break;
    case 71:c->reg[4]=arithmetic(c,c->reg[4],32,0);defined=UINT32_MAX;break;
    case 75:c->reg[7]=get(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes),8);c->reg[4]+=8;break;
    case 76:assert(get(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes),8)==RETURN);c->reg[4]+=8;break;
    default:assert(0);
    }
    c->ip=count==(nonnull?16U:19U)?(nonnull?BOUNDARY:RETURN):path[count];return defined;
}
static void rejected(JNPreparedCPU c,unsigned status,unsigned completed,uint64_t target,int nonnull){
    JNPreparedCPU before=c,expected=c;uint8_t s[4096],g[PAGE],p[sizeof(pointee)];
    memcpy(s,stack_bytes,sizeof(s));memcpy(g,object_page,PAGE);memcpy(p,pointee,sizeof(p));
    unsigned defined=prefix(&expected,completed,nonnull,s,g,p);execute(&c);
    if(reason!=status||executed!=completed||c.ip!=expected.ip||stopped_at!=target)
        fprintf(stderr,"reject reason%u/%u count%u/%u ip%llx/%llx target%llx/%llx\n",reason,status,executed,completed,(unsigned long long)c.ip,(unsigned long long)expected.ip,(unsigned long long)stopped_at,(unsigned long long)target);
    assert(reason==status&&!done&&executed==completed&&c.ip==expected.ip&&stopped_at==target);
    assert(!memcmp(c.reg,expected.reg,sizeof(c.reg))&&((c.flags^expected.flags)&defined)==0);unchanged(&c,&before);
    assert(!memcmp(s,stack_bytes,sizeof(s))&&!memcmp(g,object_page,PAGE)&&!memcmp(p,pointee,sizeof(p)));
}
static void isolated_rejected(JNPreparedCPU c,unsigned status,uint64_t target){
    JNPreparedCPU before=c;uint8_t s[4096],g[PAGE],p[sizeof(pointee)];memcpy(s,stack_bytes,sizeof(s));memcpy(g,object_page,PAGE);memcpy(p,pointee,sizeof(p));
    execute(&c);assert(reason==status&&!done&&!executed&&c.ip==before.ip&&stopped_at==target);
    assert(!memcmp(c.reg,before.reg,sizeof(c.reg))&&c.flags==before.flags);unchanged(&c,&before);
    assert(!memcmp(s,stack_bytes,sizeof(s))&&!memcmp(g,object_page,PAGE)&&!memcmp(p,pointee,sizeof(p)));
}
static void compare_native(JNPreparedCPU before,int nonnull){
    uint8_t old_s[4096],old_g[PAGE],old_p[sizeof(pointee)],ns[4096],ng[PAGE],np[sizeof(pointee)];
    memcpy(old_s,stack_bytes,sizeof(old_s));memcpy(old_g,object_page,PAGE);memcpy(old_p,pointee,sizeof(old_p));
    put((void *)(uintptr_t)before.reg[4],(uintptr_t)jn_owned_initializer_return,8);
    jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_kind=0;jn_owned_native_entry=START;
    uint32_t csr_before,csr_after;__asm__ volatile("stmxcsr %0":"=m"(csr_before));
    jn_owned_initializer_enter();__asm__ volatile("stmxcsr %0":"=m"(csr_after));
    assert(csr_before==csr_after&&jn_owned_native_kind==(nonnull?4U:1U));
    JNPreparedCPU native=jn_owned_native_output;uint32_t flags=(uint32_t)jn_owned_native_flags;
    memcpy(ns,stack_bytes,sizeof(ns));memcpy(ng,object_page,PAGE);memcpy(np,pointee,sizeof(np));put(ns+(size_t)(before.reg[4]-(uintptr_t)stack_bytes),RETURN,8);
    memcpy(stack_bytes,old_s,sizeof(old_s));memcpy(object_page,old_g,PAGE);memcpy(pointee,old_p,sizeof(old_p));
    JNPreparedCPU math=before;unsigned n=nonnull?16:19,defined=prefix(&math,n,nonnull,old_s,old_g,old_p);
    assert(!memcmp(old_s,ns,sizeof(ns))&&!memcmp(old_g,ng,PAGE)&&!memcmp(old_p,np,sizeof(np)));
    assert(!memcmp(native.reg,math.reg,sizeof(math.reg))&&((flags^math.flags)&defined)==0);
    JNPreparedCPU actual=before;quota=n;execute(&actual);
    assert(!reason&&done==!nonnull&&executed==n&&actual.ip==(nonnull?BOUNDARY:RETURN));
    assert(!memcmp(actual.reg,native.reg,sizeof(actual.reg))&&!memcmp(actual.xmm,native.xmm,sizeof(actual.xmm)));
    assert(((actual.flags^flags)&defined)==0&&actual.mxcsr==native.mxcsr);unchanged(&actual,&before);
    assert(!memcmp(stack_bytes,ns,sizeof(ns))&&!memcmp(object_page,ng,PAGE)&&!memcmp(pointee,np,sizeof(np)));raw_code_unchanged();
}
static void *owned_page(uint64_t address,int code){
    uint64_t lo=address&~(uint64_t)(PAGE-1);void *p=mmap((void *)(uintptr_t)lo,PAGE,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
    if(p==MAP_FAILED||(uintptr_t)p!=lo){fprintf(stderr,"owned mapping unavailable at %llx\n",(unsigned long long)lo);if(p!=MAP_FAILED)assert(!munmap(p,PAGE));return NULL;}
    memset(p,code?0xcc:0,PAGE);return p;
}
int main(void){
    assert(sysconf(_SC_PAGESIZE)==PAGE);main_page=owned_page(START,1);gate_page=owned_page(BOUNDARY,1);object_page=owned_page(OBJECT,0);
    if(!main_page||!gate_page||!object_page)return 1;
    memcpy(main_page+(START&(PAGE-1)),original_code,sizeof(original_code));
    /* Owned observer replaces only the unavailable callee, never main bytes. */
    gate_bytes[0]=0xff;gate_bytes[1]=0x25;put(gate_bytes+6,(uintptr_t)jn_owned_initializer_unknown,8);
    memcpy(gate_page+(BOUNDARY&(PAGE-1)),gate_bytes,sizeof(gate_bytes));
    assert(!mprotect(main_page,PAGE,PROT_READ|PROT_EXEC)&&!mprotect(gate_page,PAGE,PROT_READ|PROT_EXEC));
    unsigned native_cases=0,handoffs=0,rejections=0;
    for(unsigned f=0;f<64;f++)for(unsigned v=0;v<16;v++)for(unsigned p=0;p<8;p++){compare_native(setup(v,p,f,0),0);native_cases++;}
    JNPreparedCPU c=setup(0,0,0,0);memcpy(c.reg,captured_reg,sizeof(captured_reg));memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));c.flags=captured_flags;
    c.reg[4]=(uintptr_t)(stack_bytes+STACK_SLOT);assert(c.reg[1]==OBJECT);memcpy((void *)(uintptr_t)OBJECT,captured_object,sizeof(captured_object));
    assert(captured_stack_offset<=STACK_SLOT&&sizeof(captured_stack)<=sizeof(stack_bytes)-(STACK_SLOT-captured_stack_offset));
    memcpy(stack_bytes+STACK_SLOT-captured_stack_offset,captured_stack,sizeof(captured_stack));assert(get(stack_bytes+STACK_SLOT,8)==captured_return);put(stack_bytes+STACK_SLOT,RETURN,8);
    compare_native(c,0);native_cases++;
    for(unsigned f=0;f<64;f++){compare_native(setup(f,f%8,f,1),1);handoffs++;}
    c=setup(1,0,63,0);executable=0;rejected(c,JN_PREPARED_ACCESS,0,START,0);rejections++;
    c=setup(1,0,63,0);assert(original_mapped_prefix[0]!=original_code[0]);memcpy(live_code,original_mapped_prefix,sizeof(original_mapped_prefix));rejected(c,JN_PREPARED_CODE_CHANGED,0,START,0);rejections++;
    for(unsigned i=0;i<19;i++){
        c=setup(1,0,63,0);deny_execute_at=null_path[i];rejected(c,JN_PREPARED_ACCESS,i,null_path[i],0);rejections++;
        c=setup(1,0,63,0);live_code[null_path[i]-START]^=1;rejected(c,JN_PREPARED_CODE_CHANGED,i,null_path[i],0);rejections++;
        c=setup(1,0,63,0);quota=i;rejected(c,JN_PREPARED_BUDGET,i,null_path[i],0);rejections++;
    }
    const unsigned reads[]={7,10,13,15,17,18},writes[]={0,1,2,14};
    for(unsigned i=0;i<6;i++){
        c=setup(1,0,63,0);unsigned step=reads[i];deny_read_at=null_path[step];uint64_t targets[]={OBJECT+8,OBJECT+8,c.reg[4]+8,c.reg[4]+16,c.reg[4]-8,c.reg[4]};
        rejected(c,JN_PREPARED_ACCESS,step,targets[i],0);rejections++;
    }
    for(unsigned i=0;i<4;i++){
        c=setup(1,0,63,0);unsigned step=writes[i];deny_write_at=null_path[step];uint64_t targets[]={c.reg[4]+8,c.reg[4]+16,c.reg[4]-8,OBJECT};
        rejected(c,JN_PREPARED_ACCESS,step,targets[i],0);rejections++;
    }
    for(unsigned i=0;i<16;i++){c=setup(1,0,63,0);read_limit=i;rejected(c,JN_PREPARED_ACCESS,7,OBJECT+8,0);rejections++;}
    for(unsigned i=0;i<2;i++){c=setup(1,0,63,0);write_limit=i;rejected(c,JN_PREPARED_ACCESS,14,OBJECT,0);rejections++;}
    c=setup(1,0,63,0);stack_limit=STACK_SLOT+15;rejected(c,JN_PREPARED_ACCESS,0,c.reg[4]+8,0);rejections++;
    c=setup(1,0,63,0);stack_limit=STACK_SLOT+23;rejected(c,JN_PREPARED_ACCESS,1,c.reg[4]+16,0);rejections++;
    c=setup(1,0,63,0);stack_low=STACK_SLOT-7;rejected(c,JN_PREPARED_ACCESS,2,c.reg[4]-8,0);rejections++;
    c=setup(1,0,63,0);put(stack_bytes+STACK_SLOT,START+1,8);rejected(c,JN_PREPARED_ABI,18,START+1,0);rejections++;
    for(unsigned i=0;i<2;i++){c=setup(1,0,63,0);c.ip=START+(i?77:1);isolated_rejected(c,JN_PREPARED_UNSUPPORTED,c.ip);rejections++;}
    for(unsigned i=0;i<2;i++){c=setup(1,0,63,0);c.reg[4]=i?UINT64_MAX-3:0;isolated_rejected(c,JN_PREPARED_ACCESS,c.reg[4]+8);rejections++;}
    c=setup(1,0,63,0);c.ip=START+10;c.reg[4]=4;isolated_rejected(c,JN_PREPARED_ACCESS,4);rejections++;
    c=setup(1,0,63,1);pointee_limit=0x1630;rejected(c,JN_PREPARED_ACCESS,10,(uintptr_t)pointee+0x1630,1);rejections++;
    c=setup(1,0,63,1);deny_read_at=START+39;rejected(c,JN_PREPARED_ACCESS,11,OBJECT+8,1);rejections++;
    c=setup(1,0,63,1);stack_low=STACK_SLOT-47;rejected(c,JN_PREPARED_ACCESS,15,c.reg[4]-48,1);rejections++;
    c=setup(1,0,63,0);c.ip=START+55;c.reg[3]=OBJECT+8;c.reg[6]=UINT64_C(0xdeadbeef12345678);quota=1;
    /* The skipped post-call QWORD store is checked separately without callee success. */
    (void)captured_nullable_slot_post_store_execute(&c);assert(!reason&&executed==1&&c.ip==START+58&&get((void *)(uintptr_t)(OBJECT+8),8)==c.reg[6]);
    assert(native_cases==8193&&handoffs==64&&rejections==99);raw_code_unchanged();
    assert(!munmap(main_page,PAGE)&&!munmap(gate_page,PAGE)&&!munmap(object_page,PAGE));
    printf("{\"originalIntelReturnCases\":%u,\"nonNullIntelHandoffs\":%u,\"checkedRejections\":%u,\"isolatedPostCallStoreCases\":1,\"originalBodyInstructions\":23,\"nullPathInstructions\":19,\"gameplay\":false}\n",native_cases,handoffs,rejections);
}

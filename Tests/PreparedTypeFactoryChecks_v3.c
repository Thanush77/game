/* Original zero-selector factory/constructor/float chain versus raw Intel.
 * Allocation is an explicit owned fixture contract, never a game substitute.
 * Other selectors stop at that allocation handoff. Exceptional float modes
 * and unqualified callbacks keep explicit stops. Guard/memory/stack hooks here
 * are scaffolding and do not newly qualify the full runtime. */
#include "PreparedPE.h"
#include "CapturedTypeFactoryInputs.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include <xmmintrin.h>
#define START UINT64_C(0x1407d5bdc)
#define CTOR UINT64_C(0x1407d2e50)
#define WRAPPER UINT64_C(0x1407d66e0)
#define FLOATING UINT64_C(0x1407d6a3c)
#define ALLOC UINT64_C(0x140001000)
#define RETURN UINT64_C(0x7ffd00000000)
#define PAGE 4096U
#define SLOT 3080U
#define ARITH (1U|4U|16U|64U|128U|2048U)
int captured_type_factory_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void),jn_owned_initializer_unknown(void);
_Static_assert(offsetof(JNPreparedCPU,xmm)==160&&offsetof(JNPreparedCPU,mxcsr)==416&&offsetof(JNPreparedCPU,flags)==424,"assembly ABI");
static const uint64_t literal_addresses[]={0x141a46b0cULL,0x141a4a538ULL,0x141a4a53cULL,0x1419c4e8cULL,0x1419f1930ULL};
static const uint64_t code_pages[]={0x1407d5000ULL,0x1407d2000ULL,0x1407d6000ULL,0x140001000ULL};
static const uint64_t data_pages[]={0x141a46000ULL,0x141a4a000ULL,0x1419c4000ULL,0x1419f1000ULL};
static uint8_t *cp[4],*dp[4],live[4][331];
static _Alignas(16) uint8_t stack_bytes[4096],object[320];
typedef struct {uint8_t stack[4096],obj[320],data[4][PAGE];} Memory;
static Memory saved,native_mem;
static unsigned reason,done,executed,quota,executable,mode,fail_alloc,allocation_calls,variant;
static uint64_t stopped_at,deny_read_at,deny_write_at,deny_execute_at,obj;
static size_t stack_limit,object_limit;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t z){return (!n||at<=UINT64_MAX-(n-1))&&at>=lo&&at-lo<=z&&n<=z-(size_t)(at-lo);}
static void save(Memory *m){memcpy(m->stack,stack_bytes,sizeof(stack_bytes));memcpy(m->obj,object,sizeof(object));for(unsigned i=0;i<4;i++)memcpy(m->data[i],dp[i],PAGE);}
static void restore(const Memory *m){memcpy(stack_bytes,m->stack,sizeof(stack_bytes));memcpy(object,m->obj,sizeof(object));for(unsigned i=0;i<4;i++)memcpy(dp[i],m->data[i],PAGE);}
static int same_mem(const Memory *m){if(memcmp(stack_bytes,m->stack,sizeof(stack_bytes))||memcmp(object,m->obj,sizeof(object)))return 0;for(unsigned i=0;i<4;i++)if(memcmp(dp[i],m->data[i],PAGE))return 0;return 1;}
int jn_prepared_stop(JNPreparedCPU *c,unsigned r,uint64_t at){(void)c;reason=r;stopped_at=at;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
 if(!executable||at==deny_execute_at)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
 for(unsigned i=0;i<4;i++)if(contains(at,n,captured_segments[i].address,captured_segments[i].bytes))
  return memcmp(live[i]+(size_t)(at-captured_segments[i].address),expected,n)?jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at):1;
 return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
 if(c->ip==(write?deny_write_at:deny_read_at))goto denied;
 if(contains(at,n,(uintptr_t)stack_bytes,stack_limit)||contains(at,n,obj,object_limit))return (uint8_t *)(uintptr_t)at;
 if(!write)for(unsigned i=0;i<5;i++)if(contains(at,n,literal_addresses[i],4))return (uint8_t *)(uintptr_t)at;
denied:(void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t v){if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);uint8_t *p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;put(p,v,8);c->reg[4]-=8;return 1;}
int jn_prepared_stack_pop(JNPreparedCPU *c,unsigned r){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;uint64_t v=get(p,8);c->reg[4]+=8;c->reg[r]=v;return 1;}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t returned){if(!jn_prepared_stack_push(c,returned))return 0;c->ip=target;return 1;}
int jn_prepared_stack_return(JNPreparedCPU *c){
 uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;uint64_t at=get(p,8);int okay=at==RETURN;
 for(unsigned i=0;i<sizeof(captured_returns)/sizeof(captured_returns[0]);i++)okay|=at==captured_returns[i];
 if(!okay)return jn_prepared_stop(c,JN_PREPARED_ABI,at);c->ip=at;c->reg[4]+=8;if(at==RETURN)done=1;return 1;
}
static unsigned flags(unsigned k){const unsigned b[]={1,4,16,64,128,2048};unsigned v=0;for(unsigned i=0;i<6;i++)if(k&(1U<<i))v|=b[i];return v;}
static void allocation(JNPreparedCPU *c){
 assert(c->ip==ALLOC&&allocation_calls++==0&&(c->reg[4]&15)==8);
 assert(c->reg[1]==232);uint64_t at=get((void *)(uintptr_t)c->reg[4],8);assert(at==START+306);
 const unsigned vol[]={1,2,8,9,10,11};for(unsigned i=0;i<6;i++)c->reg[vol[i]]=UINT64_C(0x8172635400000000)+variant*31+vol[i];
 for(unsigned i=0;i<6;i++)for(unsigned j=0;j<16;j++)c->xmm[i][j]=(uint8_t)(i*31+j+variant);
 c->flags=(c->flags&~ARITH)|flags(variant);c->reg[0]=fail_alloc?0:obj;c->reg[4]+=8;c->ip=at;
}
static void execute(JNPreparedCPU *c){for(unsigned i=0;i<1000&&!done&&!reason;i++){
 if(c->ip==ALLOC){if(mode==1)break;allocation(c);}else(void)captured_type_factory_execute(c);
 }assert(done||reason||(mode==1&&c->ip==ALLOC));}
static JNPreparedCPU setup(unsigned v,unsigned f,unsigned selector,unsigned floats){
 JNPreparedCPU c={0};variant=v;for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xba11730000000000)+(uint64_t)v*37+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+v);}
 memset(stack_bytes,0x53,sizeof(stack_bytes));memset(object,(int)(0x61+v),sizeof(object));for(unsigned i=0;i<4;i++)memset(dp[i],0x5a+i,PAGE);
 obj=(uintptr_t)(object+32+(v&3));c.ip=START;c.reg[1]=selector;c.reg[4]=(uintptr_t)(stack_bytes+SLOT);put(stack_bytes+SLOT,RETURN,8);
 c.flags=0x202|flags(f);c.mxcsr=0x1f80|(v&63);c.x87_control=0x37f;
 const float values[]={0.0f,-0.0f,0.25f,-1.0f,2.5f,42.0f,-4.0f,1.0f};
 float input[]={values[v&7],(floats&1)?-2.0f:0.5f,(floats&2)?-3.0f:1.0f,(v&1)?0.5f:1.0f,(v&2)?0.5f:2.0f};
 for(unsigned i=0;i<5;i++)memcpy((void *)(uintptr_t)literal_addresses[i],input+i,4);
 for(unsigned i=0;i<4;i++)memcpy(live[i],captured_segments[i].raw,captured_segments[i].bytes);
 reason=done=executed=allocation_calls=0;stopped_at=deny_read_at=deny_write_at=deny_execute_at=0;quota=10000;executable=1;mode=fail_alloc=0;
 stack_limit=sizeof(stack_bytes);object_limit=232;return c;
}
static JNPreparedCPU capture(JNPreparedCPU in){
 jn_owned_native_input=in;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_entry=in.ip;jn_owned_native_kind=0;
 unsigned before=_mm_getcsr();jn_owned_initializer_enter();assert(_mm_getcsr()==before);
 JNPreparedCPU out=in;memcpy(out.reg,jn_owned_native_output.reg,sizeof(out.reg));memcpy(out.xmm,jn_owned_native_output.xmm,sizeof(out.xmm));out.mxcsr=jn_owned_native_output.mxcsr;out.flags=(uint32_t)jn_owned_native_flags;return out;
}
static void object_model(uint8_t *expected){
 size_t off=(size_t)(obj-(uintptr_t)object);uint8_t *p=expected+off;put(p,UINT64_C(0x141a4a380),8);put(p+8,0,8);put(p+16,0,4);
 for(unsigned i=0;i<8;i++)put(p+60+i*24,0,4);
 uint32_t mask=(uint32_t)get(p+36,4);put(p+36,(mask&UINT32_C(0xffffffc2))|0x42U,4);put(p+20,0,4);
 float a,b,c,k1,k2;memcpy(&a,(void *)(uintptr_t)literal_addresses[2],4);memcpy(&b,(void *)(uintptr_t)literal_addresses[1],4);memcpy(&c,(void *)(uintptr_t)literal_addresses[0],4);
 memcpy(&k1,(void *)(uintptr_t)literal_addresses[3],4);memcpy(&k2,(void *)(uintptr_t)literal_addresses[4],4);
 memcpy(p+24,&a,4);if(b>=0)memcpy(p+28,&b,4);if(c>=0)memcpy(p+32,&c,4);
 if(b<0&&c<0){volatile float delta=a-k1;float x=delta>0?delta:0.0f;volatile float product=a*k2;float y=product;memcpy(p+28,&x,4);memcpy(p+32,&y,4);}
}
static void same_cpu(const JNPreparedCPU *a,const JNPreparedCPU *b,unsigned mask){
 assert(!memcmp(a->reg,b->reg,sizeof(a->reg))&&!memcmp(a->xmm,b->xmm,sizeof(a->xmm))&&((a->flags^b->flags)&mask)==0&&a->mxcsr==b->mxcsr);
 assert(a->gs_base==b->gs_base&&a->context==b->context&&a->x87_control==b->x87_control);
}
static void compare_native(JNPreparedCPU before,int invalid){
 save(&saved);uint8_t expected_object[320];memcpy(expected_object,object,sizeof(object));if(!invalid&&!fail_alloc&&mode!=1)object_model(expected_object);
 put(stack_bytes+SLOT,(uintptr_t)jn_owned_initializer_return,8);JNPreparedCPU native=before;unsigned nc=0;
 for(unsigned i=0;i<3;i++){
  native=capture(native);
  if(jn_owned_native_kind==1){native.ip=RETURN;break;}
  assert(jn_owned_native_kind==4);native.ip=ALLOC;
  if(mode==1)break;allocation(&native);nc++;
 }
 assert(jn_owned_native_kind==(mode==1?4U:1U));put(stack_bytes+SLOT,RETURN,8);save(&native_mem);
 if(mode==1){assert(!nc);unsigned type=(uint32_t)before.reg[1];const unsigned sizes[]={232,232,232,232,232,232,480,232,240};assert(type<9&&native.reg[1]==sizes[type]);}
 else{assert(nc==(invalid?0U:1U));assert(!memcmp(expected_object,object,sizeof(object)));}
 restore(&saved);allocation_calls=0;JNPreparedCPU actual=before;unsigned host=_mm_getcsr();execute(&actual);assert(_mm_getcsr()==host);
 assert(!reason&&done==(mode!=1)&&actual.ip==native.ip);same_cpu(&actual,&native,mode==1?~16U:UINT32_MAX);assert(same_mem(&native_mem));
 if(invalid)assert(executed==26);if(!invalid&&mode!=1)assert(allocation_calls==1);for(unsigned i=0;i<4;i++)assert(!memcmp((void *)(uintptr_t)captured_segments[i].address,captured_segments[i].raw,captured_segments[i].bytes));
}
static void isolated_rejected(JNPreparedCPU c,unsigned status,uint64_t target){
 JNPreparedCPU before=c;Memory mem;save(&mem);unsigned host=_mm_getcsr();(void)captured_type_factory_execute(&c);
 assert(reason==status&&!done&&!executed&&c.ip==before.ip&&stopped_at==target);same_cpu(&c,&before,UINT32_MAX);assert(same_mem(&mem)&&_mm_getcsr()==host);
}
static void *mapping(uint64_t lo){void *p=mmap((void *)(uintptr_t)lo,PAGE,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);if(p==MAP_FAILED||(uintptr_t)p!=lo){if(p!=MAP_FAILED)assert(!munmap(p,PAGE));return NULL;}memset(p,0xcc,PAGE);return p;}
static void gate(uint64_t at){uint8_t bytes[14]={0xff,0x25};put(bytes+6,(uintptr_t)jn_owned_initializer_unknown,8);memcpy((void *)(uintptr_t)at,bytes,sizeof(bytes));}
int main(void){
 assert(sysconf(_SC_PAGESIZE)==PAGE);for(unsigned i=0;i<4;i++){cp[i]=mapping(code_pages[i]);dp[i]=mapping(data_pages[i]);if(!cp[i]||!dp[i])return 1;}
 for(unsigned i=0;i<4;i++)memcpy((void *)(uintptr_t)captured_segments[i].address,captured_segments[i].raw,captured_segments[i].bytes);
 gate(ALLOC);for(unsigned i=0;i<4;i++)assert(!mprotect(cp[i],PAGE,PROT_READ|PROT_EXEC));
 unsigned full=0,failures=0,handoffs=0,invalids=0,rejects=0;
 for(unsigned f=0;f<64;f++)for(unsigned v=0;v<8;v++)for(unsigned m=0;m<4;m++){compare_native(setup(v,f,0,m),0);full++;}
 JNPreparedCPU c=setup(0,0,0,0);memcpy(c.reg,captured_reg,sizeof(captured_reg));memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));c.flags=captured_flags;c.reg[4]=(uintptr_t)(stack_bytes+SLOT);compare_native(c,0);full++;
 for(unsigned f=0;f<64;f++)for(unsigned p=0;p<2;p++){c=setup(p,f,0,0);fail_alloc=1;compare_native(c,0);failures++;}
 for(unsigned f=0;f<64;f++)for(unsigned k=0;k<9;k++){c=setup(1,f,k,0);if(!k)c.reg[1]|=UINT64_C(0x9172635400000000);mode=1;compare_native(c,0);handoffs++;}
 const unsigned bad[]={9,10,0x80000000U,0xffffffffU};for(unsigned f=0;f<64;f++)for(unsigned k=0;k<4;k++){compare_native(setup(k,f,bad[k],0),1);invalids++;}
 for(unsigned i=0;i<sizeof(captured_rvas)/sizeof(captured_rvas[0]);i++)for(unsigned k=0;k<3;k++){
  c=setup(1,63,0,0);c.ip=captured_rvas[i];if(k==0)quota=0;else if(k==1)deny_execute_at=c.ip;else for(unsigned s=0;s<4;s++)if(contains(c.ip,1,captured_segments[s].address,captured_segments[s].bytes))live[s][c.ip-captured_segments[s].address]^=1;
  isolated_rejected(c,k==0?JN_PREPARED_BUDGET:k==1?JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED,c.ip);rejects++;
 }
 c=setup(1,63,0,0);c.reg[4]=4;isolated_rejected(c,JN_PREPARED_ACCESS,4);rejects++;
 for(unsigned i=0;i<3;i++){
  c=setup(1,63,0,0);c.ip=WRAPPER+4+i*8;deny_read_at=c.ip;const unsigned positions[]={0,1,2};isolated_rejected(c,JN_PREPARED_ACCESS,literal_addresses[positions[i]]);rejects++;
 }
 for(unsigned i=0;i<4;i++){c=setup(1,63,0,0);c.ip=CTOR+0x25;c.reg[0]=obj+228;object_limit=228+i;isolated_rejected(c,JN_PREPARED_ACCESS,obj+228);rejects++;}
 for(unsigned i=0;i<4;i++){
  c=setup(1,63,0,0);c.ip=FLOATING+17;uint32_t bits=i==0?1U:i==1?0x7fc00000U:i==2?0x7f800000U:0x7f800001U;memcpy(c.xmm[2],&bits,4);memset(c.xmm[4],0,16);
  isolated_rejected(c,JN_PREPARED_UNSUPPORTED,0);rejects++;
 }
 for(unsigned i=0;i<3;i++){c=setup(1,63,0,0);c.ip=FLOATING+17;c.mxcsr=i==0?0x3f80:i==1?0x9fc0:0;memset(c.xmm[2],0,16);memset(c.xmm[4],0,16);isolated_rejected(c,JN_PREPARED_UNSUPPORTED,0);rejects++;}
 assert(full==2049&&failures==128&&handoffs==576&&invalids==256&&rejects==504);
 for(unsigned i=0;i<4;i++)assert(!memcmp((void *)(uintptr_t)captured_segments[i].address,captured_segments[i].raw,captured_segments[i].bytes));
 for(unsigned i=0;i<4;i++)assert(!munmap(cp[i],PAGE)&&!munmap(dp[i],PAGE));
 printf("{\"zeroSelectorCompoundIntelCases\":%u,\"ownedAllocationFailureIntelCases\":%u,\"allocationHandoffIntelCases\":%u,\"invalidSelectorIntelCases\":%u,\"isolatedRejections\":%u,\"allocatorIsOwnedFixtureContractOnly\":true,\"gameplay\":false}\n",full,failures,handoffs,invalids,rejects);
}

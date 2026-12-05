/* Exact six-byte AND/RET clear versus Intel; AF undefined only after AND; scaffold memory/stack/guards are
 * not a new full-core qualification. No game allocation or callee substitute. */
#include "PreparedPE.h"
#include "CapturedQwordClearInputs.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define START UINT64_C(0x1413a8e68)
#define RETURN UINT64_C(0x7ffd00000000)
#define SLOT 3080U
#define PAGE 4096U
int captured_qword_clear_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void);
_Static_assert(offsetof(JNPreparedCPU,xmm)==160&&offsetof(JNPreparedCPU,mxcsr)==416&&offsetof(JNPreparedCPU,flags)==424,"assembly ABI");
_Static_assert(sizeof(original_code)==6,"exact leaf size");
static uint8_t *code_page,*code;
static _Alignas(16) uint8_t stack_bytes[4096],object[256];
static uint8_t live_code[6];
static uint64_t object_base,stopped_at,deny_execute_at;
static size_t object_limit,stack_limit;
static unsigned reason,done,executed,quota,output_write,stack_read;
static const unsigned offsets[]={0,5};
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t z){return (!n||at<=UINT64_MAX-(n-1))&&at>=lo&&at-lo<=z&&n<=z-(size_t)(at-lo);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned r,uint64_t at){(void)c;reason=r;stopped_at=at;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
 if(at==deny_execute_at)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
 if(!contains(at,n,START,6)||memcmp(live_code+(size_t)(at-START),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
 if(!write&&stack_read&&contains(at,n,(uintptr_t)stack_bytes,stack_limit))return (uint8_t *)(uintptr_t)at;
 if(write&&output_write&&contains(at,n,object_base,object_limit))return (uint8_t *)(uintptr_t)at;
 (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *c){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;uint64_t at=get(p,8);if(at!=RETURN)return jn_prepared_stop(c,JN_PREPARED_ABI,at);c->ip=at;c->reg[4]+=8;done=1;return 1;}
static JNPreparedCPU setup(unsigned v,unsigned offset,unsigned f){
 JNPreparedCPU c={0};const unsigned bits[]={1,4,16,64,128,2048};
 for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xba11730000000000)+((uint64_t)v<<32)+37*v+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+v);}
 for(unsigned i=0;i<sizeof(object);i++)object[i]=(uint8_t)(i*31+v);memset(stack_bytes,0x53,sizeof(stack_bytes));
 object_base=(uintptr_t)(object+64+offset);c.reg[1]=object_base;c.reg[2]=v&1?UINT64_MAX-((uint64_t)v<<32):((uint64_t)v<<40);c.reg[4]=(uintptr_t)(stack_bytes+SLOT);put(stack_bytes+SLOT,RETURN,8);
 c.ip=START;c.flags=0x202;for(unsigned i=0;i<6;i++)if(f&(1U<<i))c.flags|=bits[i];
 const unsigned modes[]={0x1f80,0x3fa0,0x5fc0,0x7f80,0x9fc0,0xffbf,0,0x1f00};c.mxcsr=modes[v&7];c.x87_control=0x37f;
 reason=done=executed=0;stopped_at=deny_execute_at=0;quota=2;output_write=stack_read=1;object_limit=20;stack_limit=sizeof(stack_bytes);memcpy(live_code,original_code,6);return c;
}
static void execute(JNPreparedCPU *c){for(unsigned i=0;i<8&&!done&&!reason;i++)(void)captured_qword_clear_execute(c);assert(reason||done);}
static void same_cpu(const JNPreparedCPU *a,const JNPreparedCPU *b,unsigned ignore_af){assert(!memcmp(a->reg,b->reg,sizeof(a->reg))&&!memcmp(a->xmm,b->xmm,sizeof(a->xmm))&&((a->flags^b->flags)&~(ignore_af?16U:0U))==0&&a->mxcsr==b->mxcsr&&a->x87_control==b->x87_control&&a->gs_base==b->gs_base&&a->context==b->context&&a->data==b->data&&a->aux==b->aux&&a->data_address==b->data_address&&a->aux_address==b->aux_address&&a->data_bytes==b->data_bytes&&a->aux_bytes==b->aux_bytes);}
static void compare_native(JNPreparedCPU before){
 uint8_t old_stack[4096],old_object[256],expected_object[256];memcpy(old_stack,stack_bytes,sizeof(old_stack));memcpy(old_object,object,sizeof(old_object));memcpy(expected_object,object,sizeof(expected_object));put(expected_object+(size_t)(before.reg[1]-(uintptr_t)object)+12,0,8);
 put(stack_bytes+SLOT,(uintptr_t)jn_owned_initializer_return,8);jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_entry=START;jn_owned_native_kind=0;
 unsigned mxcsr;__asm__ volatile("stmxcsr %0":"=m"(mxcsr));jn_owned_initializer_enter();unsigned after;__asm__ volatile("stmxcsr %0":"=m"(after));assert(mxcsr==after&&jn_owned_native_kind==1);
 JNPreparedCPU native=before;memcpy(native.reg,jn_owned_native_output.reg,sizeof(native.reg));memcpy(native.xmm,jn_owned_native_output.xmm,sizeof(native.xmm));native.mxcsr=jn_owned_native_output.mxcsr;native.flags=(uint32_t)jn_owned_native_flags;
 JNPreparedCPU math=before;math.flags=(math.flags&~0x8d5U)|0x44U;math.reg[4]+=8;same_cpu(&native,&math,1);
 put(stack_bytes+SLOT,RETURN,8);assert(!memcmp(stack_bytes,old_stack,sizeof(stack_bytes))&&!memcmp(object,expected_object,sizeof(object)));
 memcpy(object,old_object,sizeof(object));JNPreparedCPU actual=before;execute(&actual);assert(!reason&&done&&executed==2&&actual.ip==RETURN);same_cpu(&actual,&native,1);
 assert(!memcmp(stack_bytes,old_stack,sizeof(stack_bytes))&&!memcmp(object,expected_object,sizeof(object))&&!memcmp(code,original_code,6));
}
static void rejected(JNPreparedCPU c,unsigned status,unsigned completed,uint64_t target){
 JNPreparedCPU expected=c;uint8_t s[4096],o[256];memcpy(s,stack_bytes,sizeof(s));memcpy(o,object,sizeof(o));
 if(completed>=1){put(o+(size_t)(c.reg[1]-(uintptr_t)object)+12,0,8);expected.flags=(expected.flags&~0x8d5U)|0x44U;}
 expected.ip=START+offsets[completed];execute(&c);
 assert(reason==status&&!done&&executed==completed&&c.ip==expected.ip&&stopped_at==target);same_cpu(&c,&expected,completed!=0);assert(!memcmp(s,stack_bytes,sizeof(s))&&!memcmp(o,object,sizeof(o)));
}
static void isolated(JNPreparedCPU c,unsigned status){JNPreparedCPU before=c;uint8_t s[4096],o[256];memcpy(s,stack_bytes,sizeof(s));memcpy(o,object,sizeof(o));execute(&c);assert(reason==status&&!done&&!executed&&c.ip==before.ip&&stopped_at==c.ip);same_cpu(&c,&before,0);assert(!memcmp(s,stack_bytes,sizeof(s))&&!memcmp(o,object,sizeof(o)));}
int main(void){
 assert(sysconf(_SC_PAGESIZE)==PAGE);uint64_t page=START&~UINT64_C(4095);code_page=mmap((void *)(uintptr_t)page,PAGE,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);if(code_page==MAP_FAILED||(uintptr_t)code_page!=page){if(code_page!=MAP_FAILED)assert(!munmap(code_page,PAGE));return 1;}
 code=code_page+(START-page);memcpy(code,original_code,6);assert(!mprotect(code_page,PAGE,PROT_READ|PROT_EXEC));
 unsigned cases=0,rejections=0;for(unsigned f=0;f<64;f++)for(unsigned v=0;v<32;v++)for(unsigned o=0;o<8;o++){compare_native(setup(v,o,f));cases++;}
 JNPreparedCPU c=setup(0,0,0);memcpy(c.reg,captured_reg,sizeof(captured_reg));memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));c.flags=captured_flags;c.reg[1]=object_base;c.reg[4]=(uintptr_t)(stack_bytes+SLOT);put((void *)(uintptr_t)(object_base+12),0,8);compare_native(c);cases++;
 for(unsigned i=0;i<2;i++)for(unsigned k=0;k<3;k++){
  c=setup(1,0,63);if(k==0)quota=i;else if(k==1)deny_execute_at=START+offsets[i];else live_code[offsets[i]]^=1;
  rejected(c,k==0?JN_PREPARED_BUDGET:k==1?JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED,i,START+offsets[i]);rejections++;
 }
 c=setup(1,0,63);output_write=0;rejected(c,JN_PREPARED_ACCESS,0,c.reg[1]+12);rejections++;
 for(unsigned i=0;i<20;i++){c=setup(1,0,63);object_limit=i;rejected(c,JN_PREPARED_ACCESS,0,c.reg[1]+12);rejections++;}
 for(unsigned i=0;i<2;i++){c=setup(1,0,63);c.reg[1]=i?UINT64_MAX-3:0;rejected(c,JN_PREPARED_ACCESS,0,c.reg[1]+12);rejections++;}
 c=setup(1,0,63);stack_read=0;rejected(c,JN_PREPARED_ACCESS,1,c.reg[4]);rejections++;
 c=setup(1,0,63);put(stack_bytes+SLOT,RETURN+1,8);rejected(c,JN_PREPARED_ABI,1,RETURN+1);rejections++;
 c=setup(1,0,63);stack_limit=SLOT+7;rejected(c,JN_PREPARED_ACCESS,1,c.reg[4]);rejections++;
 for(unsigned i=0;i<2;i++){c=setup(1,0,63);c.ip=START+(i?6:1);isolated(c,JN_PREPARED_UNSUPPORTED);rejections++;}
 c=setup(1,0,63);c.reg[4]=0;rejected(c,JN_PREPARED_ACCESS,1,0);rejections++;
 assert(cases==16385&&rejections==35&&!memcmp(code,original_code,6));assert(!munmap(code_page,PAGE));
 printf("{\"originalIntelClearCases\":%u,\"checkedRejections\":%u,\"instructions\":2,\"definedFlagsCompared\":true,\"afUndefinedOnlyAfterAND\":true,\"gameplay\":false}\n",cases,rejections);
}

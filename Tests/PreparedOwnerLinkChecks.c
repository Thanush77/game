/* Exact seven-byte owner setter versus Intel; scaffold memory/stack/guards are
 * not a new full-core qualification. No game allocation or callee substitute. */
#include "PreparedPE.h"
#include "CapturedOwnerLinkInputs.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define START UINT64_C(0x1407d575c)
#define RETURN UINT64_C(0x7ffd00000000)
#define SLOT 3080U
#define PAGE 4096U
int captured_owner_link_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void);
_Static_assert(offsetof(JNPreparedCPU,xmm)==160&&offsetof(JNPreparedCPU,mxcsr)==416&&offsetof(JNPreparedCPU,flags)==424,"assembly ABI");
_Static_assert(sizeof(original_code)==7,"exact leaf size");
static uint8_t *code_page,*code;
static _Alignas(16) uint8_t stack_bytes[4096],object[256];
static uint8_t live_code[7];
static uint64_t object_base,stopped_at,deny_execute_at;
static size_t object_limit,stack_limit;
static unsigned reason,done,executed,quota,output_write,stack_read;
static const unsigned offsets[]={0,4,6};
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t z){return (!n||at<=UINT64_MAX-(n-1))&&at>=lo&&at-lo<=z&&n<=z-(size_t)(at-lo);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned r,uint64_t at){(void)c;reason=r;stopped_at=at;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
 if(at==deny_execute_at)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
 if(!contains(at,n,START,7)||memcmp(live_code+(size_t)(at-START),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);return 1;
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
 reason=done=executed=0;stopped_at=deny_execute_at=0;quota=3;output_write=stack_read=1;object_limit=16;stack_limit=sizeof(stack_bytes);memcpy(live_code,original_code,7);return c;
}
static void execute(JNPreparedCPU *c){for(unsigned i=0;i<8&&!done&&!reason;i++)(void)captured_owner_link_execute(c);assert(reason||done);}
static void same_cpu(const JNPreparedCPU *a,const JNPreparedCPU *b){assert(!memcmp(a->reg,b->reg,sizeof(a->reg))&&!memcmp(a->xmm,b->xmm,sizeof(a->xmm))&&a->flags==b->flags&&a->mxcsr==b->mxcsr&&a->x87_control==b->x87_control&&a->gs_base==b->gs_base&&a->context==b->context&&a->data==b->data&&a->aux==b->aux&&a->data_address==b->data_address&&a->aux_address==b->aux_address&&a->data_bytes==b->data_bytes&&a->aux_bytes==b->aux_bytes);}
static void compare_native(JNPreparedCPU before){
 uint8_t old_stack[4096],old_object[256],expected_object[256];memcpy(old_stack,stack_bytes,sizeof(old_stack));memcpy(old_object,object,sizeof(old_object));memcpy(expected_object,object,sizeof(expected_object));put(expected_object+(size_t)(before.reg[1]-(uintptr_t)object)+8,before.reg[2],8);
 put(stack_bytes+SLOT,(uintptr_t)jn_owned_initializer_return,8);jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_entry=START;jn_owned_native_kind=0;
 unsigned mxcsr;__asm__ volatile("stmxcsr %0":"=m"(mxcsr));jn_owned_initializer_enter();unsigned after;__asm__ volatile("stmxcsr %0":"=m"(after));assert(mxcsr==after&&jn_owned_native_kind==1);
 JNPreparedCPU native=before;memcpy(native.reg,jn_owned_native_output.reg,sizeof(native.reg));memcpy(native.xmm,jn_owned_native_output.xmm,sizeof(native.xmm));native.mxcsr=jn_owned_native_output.mxcsr;native.flags=(uint32_t)jn_owned_native_flags;
 JNPreparedCPU math=before;math.reg[0]=(math.reg[0]&~UINT64_C(255))|1;math.reg[4]+=8;same_cpu(&native,&math);
 put(stack_bytes+SLOT,RETURN,8);assert(!memcmp(stack_bytes,old_stack,sizeof(stack_bytes))&&!memcmp(object,expected_object,sizeof(object)));
 memcpy(object,old_object,sizeof(object));JNPreparedCPU actual=before;execute(&actual);assert(!reason&&done&&executed==3&&actual.ip==RETURN);same_cpu(&actual,&native);
 assert(!memcmp(stack_bytes,old_stack,sizeof(stack_bytes))&&!memcmp(object,expected_object,sizeof(object))&&!memcmp(code,original_code,7));
}
static void rejected(JNPreparedCPU c,unsigned status,unsigned completed,uint64_t target){
 JNPreparedCPU expected=c;uint8_t s[4096],o[256];memcpy(s,stack_bytes,sizeof(s));memcpy(o,object,sizeof(o));
 if(completed>=1)put(o+(size_t)(c.reg[1]-(uintptr_t)object)+8,c.reg[2],8);
 if(completed>=2)expected.reg[0]=(expected.reg[0]&~UINT64_C(255))|1;
 expected.ip=START+offsets[completed];execute(&c);
 assert(reason==status&&!done&&executed==completed&&c.ip==expected.ip&&stopped_at==target);same_cpu(&c,&expected);assert(!memcmp(s,stack_bytes,sizeof(s))&&!memcmp(o,object,sizeof(o)));
}
static void isolated(JNPreparedCPU c,unsigned status){JNPreparedCPU before=c;uint8_t s[4096],o[256];memcpy(s,stack_bytes,sizeof(s));memcpy(o,object,sizeof(o));execute(&c);assert(reason==status&&!done&&!executed&&c.ip==before.ip&&stopped_at==c.ip);same_cpu(&c,&before);assert(!memcmp(s,stack_bytes,sizeof(s))&&!memcmp(o,object,sizeof(o)));}
int main(void){
 assert(sysconf(_SC_PAGESIZE)==PAGE);uint64_t page=START&~UINT64_C(4095);code_page=mmap((void *)(uintptr_t)page,PAGE,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);if(code_page==MAP_FAILED||(uintptr_t)code_page!=page){if(code_page!=MAP_FAILED)assert(!munmap(code_page,PAGE));return 1;}
 code=code_page+(START-page);memcpy(code,original_code,7);assert(!mprotect(code_page,PAGE,PROT_READ|PROT_EXEC));
 unsigned cases=0,rejections=0;for(unsigned f=0;f<64;f++)for(unsigned v=0;v<32;v++)for(unsigned o=0;o<8;o++){compare_native(setup(v,o,f));cases++;}
 JNPreparedCPU c=setup(0,0,0);memcpy(c.reg,captured_reg,sizeof(captured_reg));memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));c.flags=captured_flags;c.reg[1]=object_base;c.reg[4]=(uintptr_t)(stack_bytes+SLOT);compare_native(c);cases++;
 for(unsigned i=0;i<3;i++)for(unsigned k=0;k<3;k++){
  c=setup(1,0,63);if(k==0)quota=i;else if(k==1)deny_execute_at=START+offsets[i];else live_code[offsets[i]]^=1;
  rejected(c,k==0?JN_PREPARED_BUDGET:k==1?JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED,i,START+offsets[i]);rejections++;
 }
 c=setup(1,0,63);output_write=0;rejected(c,JN_PREPARED_ACCESS,0,c.reg[1]+8);rejections++;
 for(unsigned i=0;i<16;i++){c=setup(1,0,63);object_limit=i;rejected(c,JN_PREPARED_ACCESS,0,c.reg[1]+8);rejections++;}
 for(unsigned i=0;i<2;i++){c=setup(1,0,63);c.reg[1]=i?UINT64_MAX-3:0;rejected(c,JN_PREPARED_ACCESS,0,c.reg[1]+8);rejections++;}
 c=setup(1,0,63);stack_read=0;rejected(c,JN_PREPARED_ACCESS,2,c.reg[4]);rejections++;
 c=setup(1,0,63);put(stack_bytes+SLOT,RETURN+1,8);rejected(c,JN_PREPARED_ABI,2,RETURN+1);rejections++;
 c=setup(1,0,63);stack_limit=SLOT+7;rejected(c,JN_PREPARED_ACCESS,2,c.reg[4]);rejections++;
 for(unsigned i=0;i<2;i++){c=setup(1,0,63);c.ip=START+(i?7:1);isolated(c,JN_PREPARED_UNSUPPORTED);rejections++;}
 c=setup(1,0,63);c.reg[4]=0;rejected(c,JN_PREPARED_ACCESS,2,0);rejections++;
 assert(cases==16385&&rejections==34&&!memcmp(code,original_code,7));assert(!munmap(code_page,PAGE));
 printf("{\"originalIntelSetterCases\":%u,\"checkedRejections\":%u,\"instructions\":3,\"onlyALChangesUpperRAXPreserved\":true,\"allFlagsPreserved\":true,\"gameplay\":false}\n",cases,rejections);
}

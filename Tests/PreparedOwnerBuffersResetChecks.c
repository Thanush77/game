/* Caller/ABI experiment with explicitly owned, memory-preserving substitutes.
 * Separately compare the two captured helpers with unpatched Intel bytes.
 * No substitute is a real callee implementation or is linked into GTA. The
 * memory/stack/permission hooks are fixture scaffolding, not real-core proof. */
#include "PreparedPE.h"
#include "CapturedOwnerBuffersResetInputs.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define START UINT64_C(0x140777bd4)
#define FLOAT_HELPER UINT64_C(0x141615c88)
#define LOOP_HELPER UINT64_C(0x140777710)
#define FILL UINT64_C(0x1417fa3d0)
#define POINTER_HELPER UINT64_C(0x140746c34)
#define STATIC UINT64_C(0x142592280)
#define GLOBAL1 UINT64_C(0x1425960b8)
#define GLOBAL2 UINT64_C(0x1425a6e80)
#define LOOP_DATA UINT64_C(0x1425701a0)
#define LITERAL UINT64_C(0x141e751d0)
#define RETURN UINT64_C(0x7ffd00000000)
#define ARITH (1U|4U|16U|64U|128U|2048U)
#define PAGE 4096U
#define SLOT 3080U
enum {CALLER=1,FLOATING=2,LOOPING=3};
int captured_owner_buffers_reset_execute(JNPreparedCPU *);
int captured_owner_buffers_reset_word_execute(JNPreparedCPU *,unsigned);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void),jn_owned_initializer_unknown(void);
_Static_assert(offsetof(JNPreparedCPU,reg)==0&&offsetof(JNPreparedCPU,xmm)==160&&offsetof(JNPreparedCPU,mxcsr)==416&&offsetof(JNPreparedCPU,flags)==424,"assembly ABI");
_Static_assert(sizeof(original_code)==176&&sizeof(float_code)==34&&sizeof(loop_code)==36&&sizeof(captured_owner)==768,"captured sizes");
static const unsigned offsets[]={0,5,6,10,12,15,17,21,25,29,33,37,41,45,49,56,63,69,74,81,86,92,99,103,105,111,117,124,130,137,142,147,154,159,164,170,174,175};
static const unsigned float_offsets[]={0,8,15,25,33},loop_offsets[]={0,4,9,11,15,18,22,25,29,32,34};
static const unsigned call_steps[]={17,19,29,30,32};
static const uint64_t call_targets[]={FILL,FLOAT_HELPER,FILL,POINTER_HELPER,LOOP_HELPER};
static const unsigned call_returns[]={74,86,142,147,159};
static _Alignas(16) uint8_t stack_bytes[4096],owner[1024],heap_bytes[256064];
static uint8_t *main_page,*float_page,*fill_page,*pointer_page,*fixed,*global_page,*loop_page,*literal_page;
static uint8_t live_main[176],live_float[34],live_loop[36];
static struct {uint64_t address;size_t size;uint8_t *live;const uint8_t *raw;} code[]={
 {START,176,live_main,original_code},{FLOAT_HELPER,34,live_float,float_code},{LOOP_HELPER,36,live_loop,loop_code}};
enum {STACK_MEM,OWNER_MEM,FIXED_MEM,GLOBAL_MEM,LOOP_MEM,LITERAL_MEM,HEAP_MEM,REGIONS};
typedef struct {uint8_t stack[4096],object[1024],fixed[5*PAGE],global[PAGE],loop[PAGE],literal[PAGE],heap[256064];} Memory;
typedef struct {uint64_t target,returned;JNPreparedCPU cpu;} Call;
static Memory saved,expected_mem,native_mem;
static Call actual_calls[5],expected_calls[5],native_calls[5];
static uint8_t *region[REGIONS];static size_t region_size[REGIONS],read_limit[REGIONS],write_limit[REGIONS];
static unsigned mode,variant,reason,done,executed,quota,calls,executable;
static uint64_t stopped_at,deny_execute_at,deny_read_at,deny_write_at,object_base,heap_base;
static size_t heap_contract_limit=256000,static_contract_limit=16000;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t bytes){return (!n||at<=UINT64_MAX-(n-1))&&at>=lo&&at-lo<=bytes&&n<=bytes-(size_t)(at-lo);}
static uint8_t *part(Memory *m,unsigned i){uint8_t *p[]={m->stack,m->object,m->fixed,m->global,m->loop,m->literal,m->heap};return p[i];}
static void save(Memory *m){for(unsigned i=0;i<REGIONS;i++)memcpy(part(m,i),region[i],region_size[i]);}
static void restore(const Memory *m){for(unsigned i=0;i<REGIONS;i++)memcpy(region[i],part((Memory *)m,i),region_size[i]);}
static uint8_t *mptr(Memory *m,uint64_t at,unsigned n){for(unsigned i=0;i<REGIONS;i++)if(contains(at,n,(uintptr_t)region[i],region_size[i]))return part(m,i)+(size_t)(at-(uintptr_t)region[i]);assert(0);return NULL;}
static int same_memory(const Memory *m){for(unsigned i=0;i<REGIONS;i++)if(memcmp(part((Memory *)m,i),region[i],region_size[i]))return 0;return 1;}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;reason=why;stopped_at=at;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *bytes){
 if(!executable||at==deny_execute_at)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
 for(unsigned i=0;i<3;i++)if(contains(at,n,code[i].address,code[i].size))return memcmp(code[i].live+(size_t)(at-code[i].address),bytes,n)?jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at):1;
 return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
 if(c->ip==(write?deny_write_at:deny_read_at))goto denied;
 for(unsigned i=0;i<REGIONS;i++)if(contains(at,n,(uintptr_t)region[i],write?write_limit[i]:read_limit[i]))return region[i]+(size_t)(at-(uintptr_t)region[i]);
denied:(void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t v){if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);uint8_t *p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;put(p,v,8);c->reg[4]-=8;return 1;}
int jn_prepared_stack_pop(JNPreparedCPU *c,unsigned r){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;uint64_t v=get(p,8);c->reg[4]+=8;c->reg[r]=v;return 1;}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t returned){if(!jn_prepared_stack_push(c,returned))return 0;c->ip=target;return 1;}
int jn_prepared_stack_return(JNPreparedCPU *c){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;uint64_t target=get(p,8);if(target!=RETURN)return jn_prepared_stop(c,JN_PREPARED_ABI,target);c->ip=target;c->reg[4]+=8;done=1;return 1;}
int captured_owner_model_pending(JNPreparedCPU *c){return mode==CALLER&&(c->ip==FILL||c->ip==FLOAT_HELPER||c->ip==POINTER_HELPER||c->ip==LOOP_HELPER);}
static unsigned flags_for(unsigned x){const unsigned b[]={1,4,16,64,128,2048};unsigned f=0;for(unsigned i=0;i<6;i++)if(x&(1U<<i))f|=b[i];return f;}
static unsigned parity(uint64_t x){unsigned p=0;for(unsigned i=0;i<8;i++)p^=(unsigned)(x>>i)&1;return !p;}
static uint64_t arithmetic(JNPreparedCPU *c,uint64_t a,uint64_t b,int sub){uint64_t r=sub?a-b:a+b;unsigned f=0;if(sub?a<b:r<a)f|=1;if(parity(r))f|=4;if((a^b^r)&16)f|=16;if(!r)f|=64;if(r>>63)f|=128;if((sub?(a^b)&(a^r):~(a^b)&(a^r))>>63)f|=2048;c->flags=(c->flags&~ARITH)|f;return r;}
static void logical(JNPreparedCPU *c,uint32_t v){c->flags=(c->flags&~(ARITH&~16U))|(parity(v)?4U:0U)|(!v?64U:0U)|((v>>31)?128U:0U);}
static void clobber(JNPreparedCPU *c,unsigned call){
 const unsigned volatile_regs[]={0,1,2,8,9,10,11};
 for(unsigned i=0;i<7;i++){unsigned r=volatile_regs[i];c->reg[r]=UINT64_C(0x1122334400000000)^((uint64_t)(variant+1)<<24)^((uint64_t)(call+1)<<16)^(r*37);}
 for(unsigned i=0;i<6;i++)for(unsigned j=0;j<16;j++)c->xmm[i][j]=(uint8_t)(i*31+j*7+variant+call*13);
 c->flags=(c->flags&~ARITH)|flags_for((variant*11+call*17)&63);
}
static void record(Call *log,unsigned i,const JNPreparedCPU *c,uint64_t returned){assert(i<5);log[i].target=c->ip;log[i].returned=returned;log[i].cpu=*c;}
static void compare_calls(const Call *a,const Call *b,unsigned n){for(unsigned i=0;i<n;i++){
 assert(a[i].target==b[i].target&&a[i].returned==b[i].returned&&!memcmp(a[i].cpu.reg,b[i].cpu.reg,sizeof(a[i].cpu.reg))&&!memcmp(a[i].cpu.xmm,b[i].cpu.xmm,sizeof(a[i].cpu.xmm)));
 assert(a[i].cpu.mxcsr==b[i].cpu.mxcsr&&((a[i].cpu.flags^b[i].cpu.flags)&((i==0||i==2)?~16U:UINT32_MAX))==0);
}}
static int owned_call(JNPreparedCPU *c,Call *log,unsigned i,int validate){
 if(i>=5||c->ip!=call_targets[i])return jn_prepared_stop(c,JN_PREPARED_CONTROL,c->ip);
 uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;uint64_t ret=get(p,8);
 if(ret!=START+call_returns[i]||(c->reg[4]&15)!=8)return jn_prepared_stop(c,JN_PREPARED_ABI,ret);
 if(i==0||i==2){uint64_t base=i?heap_base:STATIC;size_t size=i?heap_contract_limit:static_contract_limit;
  if(c->reg[1]!=base||c->reg[2]!=0||c->reg[8]!=(i?256000U:16000U)||!contains(c->reg[1],(size_t)c->reg[8],base,size))return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[1]);
 }
 if(i==1)assert(c->reg[1]==STATIC);if(i==4)assert(c->reg[1]==LOOP_DATA);
 (void)validate;record(log,i,c,ret);clobber(c,i);c->reg[4]+=8;c->ip=ret;return 1;
}
static void execute(JNPreparedCPU *c){for(unsigned i=0;i<128&&!reason&&!done;i++){
 if(captured_owner_model_pending(c)){if(!owned_call(c,actual_calls,calls,1))break;calls++;}
 else (void)captured_owner_buffers_reset_execute(c);
 }assert(reason||done);}
static const uint32_t mxcsrs[]={0x1f80,0x1fbf,0x3f80,0x5fc0,0x7f80,0x9fc0,0xffbf,0};
static JNPreparedCPU setup(unsigned which,unsigned v,unsigned placement,unsigned flags){
 JNPreparedCPU c={0};mode=which;variant=v;for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xba11730000000000)+((uint64_t)v<<32)+37*v+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+v);}
 for(unsigned i=0;i<REGIONS;i++){memset(region[i],(int)(0x51+i+v),region_size[i]);read_limit[i]=write_limit[i]=region_size[i];}
 object_base=(uintptr_t)(owner+32+placement);heap_base=(uintptr_t)(heap_bytes+32+placement);put((void *)(uintptr_t)(object_base+0xb8),heap_base,8);
 c.reg[1]=which==CALLER?object_base:which==FLOATING?STATIC+placement:LOOP_DATA+placement;
 c.reg[4]=(uintptr_t)(stack_bytes+SLOT);put(stack_bytes+SLOT,RETURN,8);c.ip=which==CALLER?START:which==FLOATING?FLOAT_HELPER:LOOP_HELPER;
 c.flags=0x202|flags_for(flags);c.mxcsr=mxcsrs[v&7];c.x87_control=0x37f;
 for(unsigned i=0;i<3;i++)memcpy(code[i].live,code[i].raw,code[i].size);
 reason=done=executed=calls=0;stopped_at=deny_execute_at=deny_read_at=deny_write_at=0;executable=1;quota=1000;
 heap_contract_limit=256000;static_contract_limit=16000;memset(actual_calls,0,sizeof(actual_calls));return c;
}
static unsigned steps(unsigned which){return which==CALLER?38:which==FLOATING?5:60;}
static uint64_t step_ip(unsigned which,unsigned step){if(which==CALLER)return START+offsets[step];if(which==FLOATING)return FLOAT_HELPER+float_offsets[step];return LOOP_HELPER+loop_offsets[step<3?step:step==59?10:3+(step-3)%7];}
static unsigned model(JNPreparedCPU *c,unsigned which,unsigned count,Memory *m,Call *log){
 unsigned defined=UINT32_MAX,ci=0;uint64_t initial_sp=c->reg[4];
 for(unsigned i=0;i<count;i++){
  if(which==CALLER){unsigned off=offsets[i];
   if(i==0)put(mptr(m,c->reg[4]+8,8),c->reg[3],8);
   else if(i==1){c->reg[4]-=8;put(mptr(m,c->reg[4],8),c->reg[7],8);}
   else if(i==2){c->reg[4]=arithmetic(c,c->reg[4],32,1);defined=UINT32_MAX;}
   else if(i==3){c->reg[7]=0;logical(c,0);defined=~16U;}
   else if(i==4)c->reg[3]=c->reg[1];
   else if(i==5||i==23){c->reg[2]=0;logical(c,0);defined=~16U;}
   else if(i>=6&&i<=13)put(mptr(m,c->reg[1]+0x30+(i-6)*8,8),0,8);
   else if(i==14)put(mptr(m,c->reg[1]+0x84,2),c->reg[7],2);
   else if(i==15||i==18)c->reg[1]=STATIC;
   else if(i==16)c->reg[8]=16000;
   else if(i==20)put(mptr(m,GLOBAL1,4),0,4);
   else if(i==21)c->reg[1]=get(mptr(m,c->reg[3]+0xb8,8),8);
   else if(i==22){put(mptr(m,c->reg[3]+0x70,4),UINT32_MAX,4);logical(c,UINT32_MAX);defined=~16U;}
   else if(i==24)c->reg[8]=256000;
   else if(i==25)put(mptr(m,c->reg[3]+0x90,4),0,4);
   else if(i==26)put(mptr(m,c->reg[3]+0x94,2),c->reg[7],2);
   else if(i==27)put(mptr(m,c->reg[3]+0x2f4,4),0,4);
   else if(i==28)put(mptr(m,c->reg[3]+0xb0,8),0,8);
   else if(i==31)c->reg[1]=LOOP_DATA;
   else if(i==33)c->reg[3]=get(mptr(m,c->reg[4]+48,8),8);
   else if(i==34)put(mptr(m,GLOBAL2,4),0,4);
   else if(i==35){c->reg[4]=arithmetic(c,c->reg[4],32,0);defined=UINT32_MAX;}
   else if(i==36){c->reg[7]=get(mptr(m,c->reg[4],8),8);c->reg[4]+=8;}
   else if(i==37)c->reg[4]+=8;
   else {assert(ci<5&&i==call_steps[ci]);c->reg[4]-=8;put(mptr(m,c->reg[4],8),START+call_returns[ci],8);c->ip=call_targets[ci];record(log,ci,c,START+call_returns[ci]);clobber(c,ci++);c->reg[4]+=8;defined=UINT32_MAX;}
   (void)off;
  }else if(which==FLOATING){
   if(i==0){memset(c->xmm[0],0,16);memcpy(c->xmm[0],mptr(m,LITERAL,4),4);}
   if(i==1){put(mptr(m,c->reg[1]+0x3e6c,4),0,4);logical(c,0);defined=~16U;}
   if(i==2)put(mptr(m,c->reg[1]+0x3e60,4),0x41f00000,4);
   if(i==3)memcpy(mptr(m,c->reg[1]+0x3e64,4),c->xmm[0],4);
   if(i==4)c->reg[4]+=8;
  }else{
   if(i==0)c->reg[1]=arithmetic(c,c->reg[1],20,0);
   else if(i==1)c->reg[0]=8;
   else if(i==2){c->reg[2]=0;logical(c,0);defined=~16U;}
   else if(i==59)c->reg[4]+=8;
   else switch((i-3)%7){
    case 0:put(mptr(m,c->reg[1]-4,8),0,8);break;case 1:put(mptr(m,c->reg[1]+4,4),0,4);break;
    case 2:put(mptr(m,c->reg[1]-16,8),0,8);break;case 3:put(mptr(m,c->reg[1]-20,4),0,4);break;
    case 4:c->reg[1]+=32;break;case 5:{unsigned cf=c->flags&1;c->reg[0]=arithmetic(c,c->reg[0],1,1);c->flags=(c->flags&~1U)|cf;defined=UINT32_MAX;break;}
    case 6:break;default:assert(0);
   }
  }
 }
 assert(count<steps(which)||c->reg[4]==initial_sp+8);c->ip=count==steps(which)?RETURN:step_ip(which,count);return defined;
}
static void same_cpu(const JNPreparedCPU *a,const JNPreparedCPU *b,unsigned defined){assert(!memcmp(a->reg,b->reg,sizeof(a->reg))&&!memcmp(a->xmm,b->xmm,sizeof(a->xmm))&&((a->flags^b->flags)&defined)==0&&a->mxcsr==b->mxcsr&&a->x87_control==b->x87_control&&a->gs_base==b->gs_base&&a->context==b->context&&a->data==b->data&&a->aux==b->aux&&a->data_address==b->data_address&&a->aux_address==b->aux_address&&a->data_bytes==b->data_bytes&&a->aux_bytes==b->aux_bytes);}
static JNPreparedCPU native_capture(JNPreparedCPU input){jn_owned_native_input=input;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_entry=input.ip;jn_owned_native_kind=0;uint32_t a,b;__asm__ volatile("stmxcsr %0":"=m"(a));jn_owned_initializer_enter();__asm__ volatile("stmxcsr %0":"=m"(b));assert(a==b);JNPreparedCPU out=input;memcpy(out.reg,jn_owned_native_output.reg,sizeof(out.reg));memcpy(out.xmm,jn_owned_native_output.xmm,sizeof(out.xmm));out.mxcsr=jn_owned_native_output.mxcsr;out.flags=(uint32_t)jn_owned_native_flags;return out;}
static void compare_native(JNPreparedCPU before){
 save(&saved);expected_mem=saved;memset(expected_calls,0,sizeof(expected_calls));JNPreparedCPU math=before;
 unsigned defined=model(&math,mode,steps(mode),&expected_mem,expected_calls);
 put((void *)(uintptr_t)before.reg[4],(uintptr_t)jn_owned_initializer_return,8);JNPreparedCPU native=before;unsigned nc=0;
 do {native=native_capture(native);if(jn_owned_native_kind==4){assert(mode==CALLER&&nc<5);native.ip=call_targets[nc];assert(owned_call(&native,native_calls,nc,0));nc++;}else{assert(jn_owned_native_kind==1);native.ip=RETURN;break;}}while(nc<=5);
 assert(nc==(mode==CALLER?5U:0U));put(stack_bytes+(size_t)(before.reg[4]-(uintptr_t)stack_bytes),RETURN,8);save(&native_mem);
 same_cpu(&native,&math,defined);assert(!memcmp(&native_mem,&expected_mem,sizeof(native_mem)));if(mode==CALLER)compare_calls(native_calls,expected_calls,5);
 restore(&saved);JNPreparedCPU actual=before;quota=steps(mode);execute(&actual);
 assert(!reason&&done&&executed==steps(mode)&&actual.ip==RETURN);same_cpu(&actual,&native,defined);assert(same_memory(&native_mem));
 if(mode==CALLER){assert(calls==5);compare_calls(actual_calls,native_calls,5);}
 assert(!memcmp(main_page+(START&(PAGE-1)),original_code,176));
}
static void reject(JNPreparedCPU c,unsigned status,unsigned completed,uint64_t target){
 save(&saved);expected_mem=saved;JNPreparedCPU before=c,math=c;unsigned defined=model(&math,mode,completed,&expected_mem,expected_calls);execute(&c);
 if(reason!=status||executed!=completed||c.ip!=math.ip||stopped_at!=target)fprintf(stderr,"reject mode%u reason%u/%u count%u/%u ip%llx/%llx target%llx/%llx\n",mode,reason,status,executed,completed,(unsigned long long)c.ip,(unsigned long long)math.ip,(unsigned long long)stopped_at,(unsigned long long)target);
 assert(reason==status&&!done&&executed==completed&&c.ip==math.ip&&stopped_at==target);same_cpu(&c,&math,defined);assert(same_memory(&expected_mem));(void)before;
}
static void isolated_reject(JNPreparedCPU c,unsigned status,uint64_t target){save(&saved);JNPreparedCPU before=c;execute(&c);assert(reason==status&&!done&&!executed&&c.ip==before.ip&&stopped_at==target);same_cpu(&c,&before,UINT32_MAX);assert(same_memory(&saved));}
static void contract_reject(JNPreparedCPU c,unsigned step,uint64_t target){
 save(&saved);expected_mem=saved;JNPreparedCPU math=c;unsigned defined=model(&math,CALLER,step,&expected_mem,expected_calls);
 unsigned ci=step==17?0:2;math.reg[4]-=8;put(mptr(&expected_mem,math.reg[4],8),START+call_returns[ci],8);math.ip=FILL;execute(&c);
 assert(reason==JN_PREPARED_ACCESS&&!done&&executed==step+1&&c.ip==FILL&&stopped_at==target&&calls==ci);
 same_cpu(&c,&math,defined);assert(same_memory(&expected_mem));
}
static void *mapping(uint64_t at,size_t bytes){uint64_t lo=at&~(uint64_t)(PAGE-1);void *p=mmap((void *)(uintptr_t)lo,bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);if(p==MAP_FAILED||(uintptr_t)p!=lo){fprintf(stderr,"exact owned mapping unavailable at %llx\n",(unsigned long long)lo);if(p!=MAP_FAILED)assert(!munmap(p,bytes));return NULL;}memset(p,0xcc,bytes);return p;}
static void gate(uint8_t *page,uint64_t at){uint8_t bytes[14]={0xff,0x25,0,0,0,0};uint64_t target=(uintptr_t)jn_owned_initializer_unknown;memcpy(bytes+6,&target,8);memcpy(page+(at&(PAGE-1)),bytes,14);}
static unsigned word_checks(void){
 const uint16_t values[]={0,1,2,15,16,127,128,255,256,0x7fff,0x8000,0x8001,0xff00,0xfff0,0xfffe,0xffff};unsigned n=0;
 for(unsigned which=0;which<2;which++)for(unsigned v=0;v<16;v++)for(unsigned upper=0;upper<4;upper++)for(unsigned a=0;a<8;a++)for(unsigned f=0;f<64;f++){
  JNPreparedCPU c={0};for(unsigned r=0;r<16;r++)c.reg[r]=UINT64_C(0xabcde12345670000)+r+((uint64_t)upper<<40);
  c.ip=START+(which?117:49);c.flags=0x202|flags_for(f);c.mxcsr=0x1f80;c.reg[7]=(UINT64_C(0x1234abcd98760000)+((uint64_t)upper<<32))|values[v];c.reg[which?3:1]=(uintptr_t)(owner+32+a);
  memset(owner,0x67,sizeof(owner));uint8_t expected[1024];memcpy(expected,owner,sizeof(owner));unsigned off=which?0x94:0x84;put(expected+32+a+off,c.reg[7],2);
  uint64_t di=c.reg[7],base=c.reg[which?3:1],nf,initial=c.flags;
  if(which)__asm__ volatile("pushq %3;popfq;.byte 0x66,0x89,0xbb,0x94,0,0,0;pushfq;popq %0":"=&r"(nf),"+D"(di),"+b"(base):"r"(initial):"cc","memory");
  else __asm__ volatile("pushq %3;popfq;.byte 0x66,0x89,0xb9,0x84,0,0,0;pushfq;popq %0":"=&r"(nf),"+D"(di),"+c"(base):"r"(initial):"cc","memory");
  assert(di==c.reg[7]&&base==c.reg[which?3:1]&&(uint32_t)nf==c.flags&&!memcmp(owner,expected,sizeof(owner)));memset(owner,0x67,sizeof(owner));
  JNPreparedCPU before=c;reason=done=executed=0;quota=1;deny_execute_at=deny_read_at=deny_write_at=0;executable=1;for(unsigned i=0;i<3;i++)memcpy(code[i].live,code[i].raw,code[i].size);
  assert(captured_owner_buffers_reset_word_execute(&c,which));assert(!reason&&!done&&executed==1&&c.ip==START+(which?124:56));same_cpu(&c,&before,UINT32_MAX);assert(!memcmp(owner,expected,sizeof(owner)));n++;
 }return n;
}
int main(void){
 assert(sysconf(_SC_PAGESIZE)==PAGE);main_page=mapping(START,PAGE);float_page=mapping(FLOAT_HELPER,PAGE);fill_page=mapping(FILL,PAGE);pointer_page=mapping(POINTER_HELPER,PAGE);
 fixed=mapping(STATIC,5*PAGE);global_page=mapping(GLOBAL2,PAGE);loop_page=mapping(LOOP_DATA,PAGE);literal_page=mapping(LITERAL,PAGE);
 if(!main_page||!float_page||!fill_page||!pointer_page||!fixed||!global_page||!loop_page||!literal_page)return 1;
 uint8_t *p[]={stack_bytes,owner,fixed,global_page,loop_page,literal_page,heap_bytes};size_t z[]={sizeof(stack_bytes),sizeof(owner),5*PAGE,PAGE,PAGE,PAGE,sizeof(heap_bytes)};for(unsigned i=0;i<REGIONS;i++){region[i]=p[i];region_size[i]=z[i];}
 memcpy(main_page+(START&(PAGE-1)),original_code,176);memcpy(main_page+(LOOP_HELPER&(PAGE-1)),loop_code,36);memcpy(float_page+(FLOAT_HELPER&(PAGE-1)),float_code,34);
 assert(!mprotect(main_page,PAGE,PROT_READ|PROT_EXEC)&&!mprotect(float_page,PAGE,PROT_READ|PROT_EXEC));
 const uint32_t bits[]={0,1,0x007fffff,0x00800000,0x3f800000,0x80000000,0x80000001,0x807fffff,0x7f800000,0xff800000,0x7fc00000,0x7fa00001,0xffc12345,0x7f7fffff,0x00800001,0xffffffff};
 unsigned float_cases=0,loop_cases=0,caller_cases=0,rejections=0;
 for(unsigned f=0;f<64;f++)for(unsigned b=0;b<16;b++)for(unsigned a=0;a<8;a++){JNPreparedCPU c=setup(FLOATING,(b+a)&7,a,f);put((void *)(uintptr_t)LITERAL,bits[b],4);compare_native(c);float_cases++;}
 for(unsigned f=0;f<64;f++)for(unsigned a=0;a<8;a++)for(unsigned v=0;v<4;v++){compare_native(setup(LOOPING,v,a,f));loop_cases++;}
 assert(!memcmp(float_page+(FLOAT_HELPER&(PAGE-1)),float_code,34)&&!memcmp(main_page+(LOOP_HELPER&(PAGE-1)),loop_code,36));
 /* Only owned callee copies change in this phase. The original caller stays
  * unpatched. Gates capture real CALL state; owned host resumes supply RETs. */
 assert(!mprotect(main_page,PAGE,PROT_READ|PROT_WRITE)&&!mprotect(float_page,PAGE,PROT_READ|PROT_WRITE));
 gate(main_page,LOOP_HELPER);gate(float_page,FLOAT_HELPER);gate(fill_page,FILL);gate(pointer_page,POINTER_HELPER);
 assert(!mprotect(main_page,PAGE,PROT_READ|PROT_EXEC)&&!mprotect(float_page,PAGE,PROT_READ|PROT_EXEC)&&!mprotect(fill_page,PAGE,PROT_READ|PROT_EXEC)&&!mprotect(pointer_page,PAGE,PROT_READ|PROT_EXEC));
 for(unsigned f=0;f<64;f++)for(unsigned a=0;a<8;a++)for(unsigned v=0;v<8;v++){compare_native(setup(CALLER,v,a,f));caller_cases++;}
 JNPreparedCPU c=setup(CALLER,0,0,0);memcpy(c.reg,captured_reg,sizeof(captured_reg));memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));c.flags=captured_flags;c.reg[1]=object_base;c.reg[4]=(uintptr_t)(stack_bytes+SLOT);
 memcpy((void *)(uintptr_t)object_base,captured_owner,768);put((void *)(uintptr_t)(object_base+0xb8),heap_base,8);compare_native(c);caller_cases++;
 unsigned words=word_checks();
 for(unsigned which=CALLER;which<=LOOPING;which++){
  unsigned count=steps(which);for(unsigned i=0;i<count;i++){
   c=setup(which,1,0,63);quota=i;reject(c,JN_PREPARED_BUDGET,i,step_ip(which,i));rejections++;
  }
  unsigned static_count=which==CALLER?38:which==FLOATING?5:11;
  for(unsigned i=0;i<static_count;i++)for(unsigned k=0;k<2;k++){
   unsigned prefix=which==LOOPING&&i==10?59:i;c=setup(which,1,0,63);uint64_t at=step_ip(which,prefix);
   if(k)deny_execute_at=at;else for(unsigned j=0;j<3;j++)if(contains(at,1,code[j].address,code[j].size))code[j].live[at-code[j].address]^=1;
   reject(c,k?JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED,prefix,at);rejections++;
  }
 }
 /* Caller-owned memory and stack rejection points retain preceding stores. */
 const unsigned memsteps[]={0,1,6,14,20,21,22,25,26,27,28,33,34,36,37};
 for(unsigned i=0;i<sizeof(memsteps)/sizeof(memsteps[0]);i++){
  c=setup(CALLER,1,0,63);unsigned s=memsteps[i];if(s==21||s==33||s==36||s==37)deny_read_at=step_ip(CALLER,s);else deny_write_at=step_ip(CALLER,s);
  uint64_t targets[]={c.reg[4]+8,c.reg[4]-8,object_base+0x30,object_base+0x84,GLOBAL1,object_base+0xb8,object_base+0x70,object_base+0x90,object_base+0x94,object_base+0x2f4,object_base+0xb0,c.reg[4]+8,GLOBAL2,c.reg[4]-8,c.reg[4]};
  reject(c,JN_PREPARED_ACCESS,s,targets[i]);rejections++;
 }
 for(unsigned s=0;s<2;s++)for(unsigned n=0;n<2;n++){
  c=setup(CALLER,1,0,63);unsigned index=s?26:14;write_limit[OWNER_MEM]=(size_t)(object_base-(uintptr_t)owner)+(s?0x94:0x84)+n;
  /* Earlier writes fit; this proves the complete two-byte store is required. */
  reject(c,JN_PREPARED_ACCESS,index,object_base+(s?0x94:0x84));rejections++;
 }
 for(unsigned i=0;i<5;i++){
  c=setup(FLOATING,1,0,63);const uint64_t targets[]={LITERAL,c.reg[1]+0x3e6c,c.reg[1]+0x3e60,c.reg[1]+0x3e64,c.reg[4]};
  if(i==0||i==4)deny_read_at=step_ip(FLOATING,i);else deny_write_at=step_ip(FLOATING,i);
  reject(c,JN_PREPARED_ACCESS,i,targets[i]);rejections++;
 }
 for(unsigned n=0;n<4;n++){
  c=setup(FLOATING,1,0,63);read_limit[LITERAL_MEM]=(size_t)(LITERAL-(uintptr_t)literal_page)+n;reject(c,JN_PREPARED_ACCESS,0,LITERAL);rejections++;
  c=setup(FLOATING,1,0,63);write_limit[FIXED_MEM]=(size_t)(c.reg[1]+0x3e6c-(uintptr_t)fixed)+n;reject(c,JN_PREPARED_ACCESS,1,c.reg[1]+0x3e6c);rejections++;
 }
 for(unsigned i=0;i<3;i++){
  c=setup(LOOPING,1,0,63);unsigned step=i==0?3:i==1?6:59;
  if(i==2)deny_read_at=step_ip(LOOPING,step);else deny_write_at=step_ip(LOOPING,step);
  reject(c,JN_PREPARED_ACCESS,step,i==0?c.reg[1]+16:i==1?c.reg[1]:c.reg[4]);rejections++;
 }
 c=setup(LOOPING,1,0,63);write_limit[LOOP_MEM]=(size_t)(c.reg[1]-(uintptr_t)loop_page)+247;reject(c,JN_PREPARED_ACCESS,52,c.reg[1]+240);rejections++;
 c=setup(CALLER,1,0,63);uint64_t bad=START+1;put(stack_bytes+SLOT,bad,8);reject(c,JN_PREPARED_ABI,37,bad);rejections++;
 c=setup(CALLER,1,0,63);deny_write_at=START+69;reject(c,JN_PREPARED_ACCESS,17,c.reg[4]-48);rejections++;
 c=setup(CALLER,1,0,63);write_limit[STACK_MEM]=SLOT+15;reject(c,JN_PREPARED_ACCESS,0,c.reg[4]+8);rejections++;
 for(unsigned i=0;i<2;i++){c=setup(CALLER,1,0,63);c.reg[4]=i?UINT64_MAX-3:0;isolated_reject(c,JN_PREPARED_ACCESS,c.reg[4]+8);rejections++;}
 c=setup(CALLER,1,0,63);c.ip=START+5;c.reg[4]=4;isolated_reject(c,JN_PREPARED_ACCESS,4);rejections++;
 for(unsigned i=0;i<2;i++){c=setup(CALLER,1,0,63);c.ip=START+(i?176:1);isolated_reject(c,JN_PREPARED_UNSUPPORTED,c.ip);rejections++;}
 for(unsigned i=0;i<2;i++){c=setup(CALLER,1,0,63);c.ip=START+(i?117:49);c.reg[i?3:1]=UINT64_MAX-(i?0x93:0x83);isolated_reject(c,JN_PREPARED_ACCESS,0);rejections++;}
 for(unsigned i=0;i<4;i++){
  c=setup(CALLER,1,0,63);if(i==0)static_contract_limit=15999;else heap_contract_limit=255999;
  if(i>=2){heap_contract_limit=256000;put((void *)(uintptr_t)(object_base+0xb8),i==2?0:UINT64_MAX-3,8);}
  contract_reject(c,i?29:17,i<2?(i?heap_base:STATIC):i==2?0:UINT64_MAX-3);rejections++;
 }
 assert(float_cases==8192&&loop_cases==2048&&caller_cases==4097&&words==65536&&rejections==261);
 assert(!memcmp(main_page+(START&(PAGE-1)),original_code,176));
 assert(!mprotect(main_page,PAGE,PROT_READ|PROT_WRITE)&&!mprotect(float_page,PAGE,PROT_READ|PROT_WRITE));memcpy(main_page+(LOOP_HELPER&(PAGE-1)),loop_code,36);memcpy(float_page+(FLOAT_HELPER&(PAGE-1)),float_code,34);
 assert(!memcmp(main_page+(START&(PAGE-1)),original_code,176)&&!memcmp(main_page+(LOOP_HELPER&(PAGE-1)),loop_code,36)&&!memcmp(float_page+(FLOAT_HELPER&(PAGE-1)),float_code,34));
 assert(!munmap(main_page,PAGE)&&!munmap(float_page,PAGE)&&!munmap(fill_page,PAGE)&&!munmap(pointer_page,PAGE)&&!munmap(fixed,5*PAGE)&&!munmap(global_page,PAGE)&&!munmap(loop_page,PAGE)&&!munmap(literal_page,PAGE));
 printf("{\"ownedCallerABIIntelCases\":%u,\"capturedFloatHelperIntelCases\":%u,\"capturedLoopHelperIntelCases\":%u,\"isolatedWordMovIntelCases\":%u,\"checkedScaffoldRejections\":%u,\"realCalleesQualifiedBySubstitutes\":false,\"gameplay\":false}\n",caller_cases,float_cases,loop_cases,words,rejections);
}

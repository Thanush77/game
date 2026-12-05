/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Original method/slices on Intel vs generated code. Owned gates observe calls
 * without returning or inventing actual game callback/helper behavior. */
#include "PreparedPE.h"
#include "CapturedVirtualMethodInputs.h"
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define START (BASE+UINT64_C(0x12e1978))
#define RESUME (BASE+UINT64_C(0x12e19b1))
#define HELPER (BASE+UINT64_C(0x12fecb4))
#define TLS_INDEX UINT64_C(0x142f75b60)
#define RETURN UINT64_C(0x7ffd00000000)
int captured_virtual_method_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
unsigned jn_owned_native_kind;
#if defined(__x86_64__)
void jn_owned_native_enter(void),jn_owned_native_return(void),jn_owned_native_slot100(void),jn_owned_native_slot50(void),jn_owned_native_helper(void);
#endif
_Static_assert(offsetof(JNPreparedCPU,reg)==0&&offsetof(JNPreparedCPU,xmm)==160&&offsetof(JNPreparedCPU,flags)==424,"Owned assembly CPU layout");
static _Alignas(16) uint8_t object[128],children[9][40],vtables[9][272],stack_bytes[4096],tls_table[24],tls_blocks[3][256],teb[128];
static uint32_t tls_index;
static unsigned reason,done,executed,quota,executable,object_read,child_read,vtable_read,stack_read,stack_write,tls_read,permit100,permit50;
static size_t object_limit,vtable_limit;
static uint64_t stop_target,slot100,slot50,native_image_base;
static unsigned terminal_kind;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t bytes){return at>=lo&&at-lo<=bytes&&n<=bytes-(size_t)(at-lo);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;reason=why;stop_target=at;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
 if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
 if(!contains(at,n,START,sizeof(code_data))||memcmp(code_data+(size_t)(at-START),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
 if(object_read&&contains(at,n,(uintptr_t)object,object_limit))return object+(size_t)(at-(uintptr_t)object);
 if(child_read&&contains(at,n,(uintptr_t)children,sizeof(children)))return (uint8_t*)children+(size_t)(at-(uintptr_t)children);
 if(vtable_read&&!write)for(unsigned i=0;i<9;i++)if(contains(at,n,(uintptr_t)vtables[i],vtable_limit))return vtables[i]+(size_t)(at-(uintptr_t)vtables[i]);
 if((write?stack_write:stack_read)&&contains(at,n,(uintptr_t)stack_bytes,sizeof(stack_bytes)))return stack_bytes+(size_t)(at-(uintptr_t)stack_bytes);
 if(tls_read&&!write){
  if(contains(at,n,TLS_INDEX,4))return (uint8_t*)&tls_index+(size_t)(at-TLS_INDEX);
  void *regions[]={teb,tls_table,tls_blocks};size_t sizes[]={sizeof(teb),sizeof(tls_table),sizeof(tls_blocks)};
  for(unsigned i=0;i<3;i++)if(contains(at,n,(uintptr_t)regions[i],sizes[i]))return (uint8_t*)regions[i]+(size_t)(at-(uintptr_t)regions[i]);
 }
 (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t v){if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);uint8_t*p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;put(p,v,8);c->reg[4]-=8;return 1;}
int jn_prepared_stack_pop(JNPreparedCPU*c,unsigned reg){uint8_t*p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->reg[reg]=get(p,8);c->reg[4]+=8;return 1;}
int jn_prepared_stack_return(JNPreparedCPU*c){uint8_t*p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p,8);c->reg[4]+=8;if(c->ip==RETURN){done=1;terminal_kind=1;}return 1;}
int jn_prepared_stack_call(JNPreparedCPU*c,uint64_t target,uint64_t next){if(!jn_prepared_stack_push(c,next))return 0;c->ip=target;if(target==HELPER)terminal_kind=4;return 1;}
int jn_prepared_indirect_call(JNPreparedCPU*c,uint64_t target,uint64_t next){
 if((target==slot100&&permit100)||(target==slot50&&permit50)){if(!jn_prepared_stack_call(c,target,next))return 0;terminal_kind=target==slot100?2:3;return 3;}
 return jn_prepared_stop(c,JN_PREPARED_CONTROL,target);
}
static uint64_t entry_stack(void){return (uintptr_t)(stack_bytes+3080);}
static JNPreparedCPU setup(unsigned variant,int32_t count,int nonnull,int continuation,unsigned index,uint64_t answer){
 JNPreparedCPU c={0};
 for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xab12340000000000)+(uint64_t)variant*0x1000+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(variant+i*7+j);}
 memset(object,(int)(variant*19),sizeof(object));memset(children,0x5c,sizeof(children));memset(vtables,0x31,sizeof(vtables));memset(stack_bytes,0x5a,sizeof(stack_bytes));
 for(unsigned i=0;i<9;i++){put(object+8+i*8,(uintptr_t)children[i],8);put(children[i],(uintptr_t)vtables[i],8);put(vtables[i]+256,slot100,8);put(vtables[i]+80,slot50,8);}
 put(object+72,(uint32_t)count,4);c.reg[1]=(uintptr_t)object;c.reg[2]=nonnull?UINT64_C(0x6abc12345678):0;c.reg[4]=entry_stack();put(stack_bytes+3080,RETURN,8);
 c.ip=START;c.flags=variant&1?0xa47:0x202;c.gs_base=(uintptr_t)teb;c.mxcsr=0x1f80;c.x87_control=0x37f;
 if(continuation){put(stack_bytes+3088,c.reg[3],8);put(stack_bytes+3096,c.reg[5],8);put(stack_bytes+3104,c.reg[6],8);put(stack_bytes+3072,c.reg[7],8);c.reg[4]-=40;c.reg[0]=answer;c.reg[3]=index;c.reg[5]=UINT64_C(0x6abc12345678);c.reg[6]=(uintptr_t)object+8+index*8;c.reg[7]=(uintptr_t)object;c.ip=RESUME;}
 memset(teb,0,sizeof(teb));memset(tls_table,0,sizeof(tls_table));memset(tls_blocks,0,sizeof(tls_blocks));put(teb+88,(uintptr_t)tls_table,8);tls_index=variant%3;for(unsigned i=0;i<3;i++)put(tls_table+i*8,(uintptr_t)tls_blocks[i],8);
 reason=done=executed=terminal_kind=0;stop_target=0;quota=1000;executable=object_read=child_read=vtable_read=stack_read=stack_write=tls_read=permit100=permit50=1;object_limit=sizeof(object);vtable_limit=sizeof(vtables[0]);return c;
}
static int run(JNPreparedCPU*c){for(unsigned i=0;i<128&&!done&&!terminal_kind;i++)if(!captured_virtual_method_execute(c))return 0;assert(done||terminal_kind);return 1;}
static uint64_t normalized(uint64_t v,size_t bytes){if(contains(v,0,native_image_base,bytes))return START+(v-native_image_base);return v;}
#if defined(__x86_64__)
static void native_run(JNPreparedCPU c){
 put(stack_bytes+3080,(uintptr_t)jn_owned_native_return,8);jn_owned_native_input=c;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_kind=0;
 jn_owned_native_entry=native_image_base+(c.ip-START);jn_owned_native_enter();assert(jn_owned_native_kind);jn_owned_native_output.flags=(uint32_t)jn_owned_native_flags;
}
static void compare_native(JNPreparedCPU before,size_t image_bytes){
 uint8_t oldstack[sizeof(stack_bytes)],expectedstack[sizeof(stack_bytes)],oldobject[sizeof(object)],oldchildren[sizeof(children)],oldtables[sizeof(vtables)];
 memcpy(oldstack,stack_bytes,sizeof(stack_bytes));memcpy(oldobject,object,sizeof(object));memcpy(oldchildren,children,sizeof(children));memcpy(oldtables,vtables,sizeof(vtables));
 native_run(before);JNPreparedCPU expected=jn_owned_native_output;unsigned kind=jn_owned_native_kind;memcpy(expectedstack,stack_bytes,sizeof(stack_bytes));
 for(unsigned i=0;i+8<=sizeof(stack_bytes);i+=8){uint64_t v=get(expectedstack+i,8);if(v==(uintptr_t)jn_owned_native_return)v=RETURN;else v=normalized(v,image_bytes);put(expectedstack+i,v,8);}
 assert(!memcmp(oldobject,object,sizeof(object))&&!memcmp(oldchildren,children,sizeof(children))&&!memcmp(oldtables,vtables,sizeof(vtables)));
 memcpy(stack_bytes,oldstack,sizeof(stack_bytes));JNPreparedCPU c=before;assert(run(&c)&&!reason&&terminal_kind==kind);
 for(unsigned i=0;i<16;i++)assert(c.reg[i]==expected.reg[i]);assert((c.flags&~0x10U)==(expected.flags&~0x10U));
 assert(!memcmp(c.xmm,expected.xmm,sizeof(c.xmm))&&!memcmp(stack_bytes,expectedstack,sizeof(stack_bytes)));
 assert(!memcmp(oldobject,object,sizeof(object))&&!memcmp(oldchildren,children,sizeof(children))&&!memcmp(oldtables,vtables,sizeof(vtables)));
 if(kind==1)assert(done&&c.ip==RETURN);if(kind==2)assert(!done&&c.ip==slot100);if(kind==3)assert(!done&&c.ip==slot50);if(kind==4)assert(!done&&c.ip==HELPER);
}
#endif
int main(void){unsigned intel=0,tls=0,rejected=0;
#if defined(__x86_64__)
 slot100=(uintptr_t)jn_owned_native_slot100;slot50=(uintptr_t)jn_owned_native_slot50;
 const size_t image_bytes=0x1e000;uint8_t*image=mmap(NULL,image_bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);native_image_base=(uintptr_t)image;
 memcpy(image,code_data,sizeof(code_data));uint8_t*helper=image+(HELPER-START);helper[0]=0xff;helper[1]=0x25;memset(helper+2,0,4);put(helper+6,(uintptr_t)jn_owned_native_helper,8);assert(!mprotect(image,image_bytes,PROT_READ|PROT_EXEC));
 for(unsigned v=0;v<32;v++){
  JNPreparedCPU c=setup(v,1,0,0,0,0);if(v&2)c.reg[1]=0;compare_native(c,image_bytes);intel++;
  const int32_t counts[]={INT32_MIN,-1,0,1,2,8};for(unsigned k=0;k<6;k++){c=setup(v,counts[k],1,0,0,0);compare_native(c,image_bytes);intel++;}
  const uint64_t answers[]={0,UINT64_C(0x1234567800000000),1,0x100,0x101,UINT64_MAX};
  const unsigned indices[]={0,2,4,5,7};
  for(unsigned k=0;k<5;k++)for(unsigned a=0;a<6;a++){unsigned index=indices[k];c=setup(v,8,1,1,index,answers[a]);if(!(answers[a]&255)&&a==0)put(object+72,index+1,4);if(a&1)put(object+8+index*8,(uintptr_t)children[8],8);compare_native(c,image_bytes);intel++;}
 }
 assert(!munmap(image,image_bytes));
#endif
 /* The original GS:[0x58] slice is checked against an owned guest TLS model,
  * not executed with the Mac's GS state and not represented as an Intel oracle. */
 for(unsigned v=0;v<16;v++)for(unsigned index=1;index<=3;index+=2)for(unsigned enabled=0;enabled<2;enabled++){
  JNPreparedCPU c=setup(v,8,1,1,index,1),before=c;put(tls_blocks[tls_index]+216,enabled,4);uint8_t oldobj[sizeof(object)];memcpy(oldobj,object,sizeof(object));
  assert(run(&c)&&!reason);assert(!memcmp(object,oldobj,sizeof(object))&&!memcmp(c.xmm,before.xmm,sizeof(c.xmm)));
  if(enabled){assert(!done&&terminal_kind==3&&c.reg[1]==(uintptr_t)children[index]&&c.reg[2]==before.reg[5]&&c.reg[4]==before.reg[4]-8);assert(get((void*)(uintptr_t)c.reg[4],8)==BASE+0x12e1a18);}
  else{assert(done&&terminal_kind==1&&c.ip==RETURN&&c.reg[4]==entry_stack()+8&&c.reg[0]==(uintptr_t)tls_blocks[tls_index]);assert(c.reg[3]==get(stack_bytes+3088,8)&&c.reg[5]==get(stack_bytes+3096,8)&&c.reg[6]==get(stack_bytes+3104,8)&&c.reg[7]==get(stack_bytes+3072,8));}
  tls++;
 }
 for(unsigned i=0;i<18;i++){
  JNPreparedCPU c=setup(1,2,1,i>=14,1,1);unsigned why=JN_PREPARED_ACCESS;
  if(i==0)executable=0;if(i==1){code_data[0]^=1;why=JN_PREPARED_CODE_CHANGED;}if(i==2){quota=0;why=JN_PREPARED_BUDGET;}
  if(i==3)stack_write=0;if(i==4){c=setup(1,1,0,0,0,0);stack_read=0;}if(i==5)object_read=0;if(i==6)object_limit=75;if(i==7)child_read=0;if(i==8)vtable_read=0;if(i==9)vtable_limit=263;
  if(i==10){permit100=0;why=JN_PREPARED_CONTROL;}if(i==11)put(object+8,0,8);if(i==12)put(children[0],UINT64_MAX-10,8);if(i==13){quota=3;why=JN_PREPARED_BUDGET;}
  if(i==14)tls_read=0;if(i==15){tls_index=3;}if(i==16)put(tls_table+tls_index*8,UINT64_MAX-100,8);if(i==17){put(tls_blocks[tls_index]+216,1,4);permit50=0;why=JN_PREPARED_CONTROL;}
  int ok=run(&c);if(ok||done||reason!=why)fprintf(stderr,"rejected %u ok=%d done=%u reason=%u expected=%u ip=%llx target=%llx\n",i,ok,done,reason,why,(unsigned long long)c.ip,(unsigned long long)stop_target);
  assert(!ok&&!done&&reason==why);if(i==1)code_data[0]^=1;
  if(i==10)assert(c.reg[4]==entry_stack()-40&&get(stack_bytes+3032,8)==UINT64_C(0x5a5a5a5a5a5a5a5a));
  if(i==17)assert(c.reg[4]==entry_stack()-40);rejected++;
 }
 printf("{\"originalIntelBoundedCases\":%u,\"ownedGuestTLSCases\":%u,\"rejectedCases\":%u,\"originalInstructions\":46,\"originalBytes\":162,\"unknownCalleeResultsInvented\":false,\"gameplay\":false}\n",intel,tls,rejected);
}

/* SPDX-License-Identifier: GPL-3.0-or-later */
/* The unchanged original range query on Intel, its generated body and an
 * independently expressed unsigned interval model. No original callbacks. */
#include "PreparedPE.h"
#include "CapturedVirtualRangeInputs.h"
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define START UINT64_C(0x1412e5508)
#define RETURN UINT64_C(0x7ffd00000000)
int captured_virtual_range_execute(JNPreparedCPU*);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
unsigned jn_owned_native_kind;
void jn_owned_native_enter(void),jn_owned_native_return(void);
_Static_assert(offsetof(JNPreparedCPU,reg)==0&&offsetof(JNPreparedCPU,xmm)==160&&offsetof(JNPreparedCPU,flags)==424,"Owned assembly CPU layout");
static _Alignas(16) uint8_t object[288],stack_bytes[4096];
static unsigned reason,done,executed,quota,executable,object_read,stack_read;
static size_t object_limit;
static uint64_t stop_target;
static uint64_t get(const void*p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void*p,uint64_t value,unsigned n){memcpy(p,&value,n);}
static int contains(uint64_t at,size_t n,uint64_t base,size_t count){return at>=base&&at-base<=count&&n<=count-(size_t)(at-base);}
int jn_prepared_stop(JNPreparedCPU*c,unsigned why,uint64_t at){(void)c;reason=why;stop_target=at;return 0;}
int jn_prepared_has_exited(JNPreparedCPU*c){(void)c;return done;}
int jn_prepared_budget(JNPreparedCPU*c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU*c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU*c,uint64_t at,unsigned n,const uint8_t*expected){
 if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
 if(!contains(at,n,START,sizeof(code_data))||memcmp(code_data+(size_t)(at-START),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);return 1;
}
uint8_t*jn_prepared_memory(JNPreparedCPU*c,uint64_t at,size_t n,int write){
 if(!write&&object_read&&contains(at,n,(uintptr_t)object,object_limit))return object+(size_t)(at-(uintptr_t)object);
 if(!write&&stack_read&&contains(at,n,(uintptr_t)stack_bytes,sizeof(stack_bytes)))return stack_bytes+(size_t)(at-(uintptr_t)stack_bytes);
 (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU*c){uint8_t*p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p,8);c->reg[4]+=8;if(c->ip==RETURN)done=1;return 1;}
static JNPreparedCPU setup(unsigned v,uint64_t base,uint64_t extent,uint64_t query){
 JNPreparedCPU c={0};for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xab12340000000000)+(uint64_t)v*0x1000+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(v+7*i+j);}
 memset(object,(int)(v*19),sizeof(object));memset(stack_bytes,0x5a,sizeof(stack_bytes));put(object+8,base,8);put(object+280,extent,8);put(stack_bytes+3080,RETURN,8);
 c.reg[1]=(uintptr_t)object;c.reg[2]=query;c.reg[4]=(uintptr_t)(stack_bytes+3080);c.ip=START;c.flags=v&1?0xa47:0x202;c.mxcsr=0x1f80;c.x87_control=0x37f;
 reason=done=executed=0;stop_target=0;quota=100;executable=object_read=stack_read=1;object_limit=sizeof(object);return c;
}
static unsigned parity(uint8_t value){unsigned bits=0;for(unsigned i=0;i<8;i++)bits+=(value>>i)&1;return !(bits&1);}
static uint32_t cmp64_flags(uint32_t before,uint64_t left,uint64_t right){
 uint64_t result=left-right;unsigned carry=left<right,sign=(unsigned)(result>>63);
 unsigned overflow=((left>>63)!=(right>>63))&&((left>>63)!=(result>>63));
 unsigned auxiliary=(left&15)<(right&15);
 return (before&~0x8d5U)|carry|(parity((uint8_t)result)<<2)|(auxiliary<<4)|((result==0)<<6)|(sign<<7)|(overflow<<11);
}
static JNPreparedCPU model(JNPreparedCPU before,uint64_t base,uint64_t extent,uint64_t query){
 JNPreparedCPU c=before;uint64_t lower=base+16,upper=base+extent;c.reg[8]=base;
 if(query<lower){c.reg[0]=0;c.flags=(before.flags&~0x8d5U)|0x44;}
 else{c.reg[1]=upper;if(query>=upper){c.reg[0]=0;c.flags=(before.flags&~0x8d5U)|0x44;}else{c.reg[0]=1;c.flags=cmp64_flags(before.flags,query,upper);}}
 c.reg[4]+=8;c.ip=RETURN;return c;
}
static void compare(JNPreparedCPU before,uint64_t base,uint64_t extent,uint64_t query){
 uint8_t old_object[sizeof(object)],old_stack[sizeof(stack_bytes)];memcpy(old_object,object,sizeof(object));memcpy(old_stack,stack_bytes,sizeof(stack_bytes));
 put(stack_bytes+3080,(uintptr_t)jn_owned_native_return,8);jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_kind=0;jn_owned_native_enter();assert(jn_owned_native_kind==1);
 JNPreparedCPU intel=jn_owned_native_output;intel.flags=(uint32_t)jn_owned_native_flags;
 put(stack_bytes+3080,RETURN,8);assert(!memcmp(object,old_object,sizeof(object))&&!memcmp(stack_bytes,old_stack,sizeof(stack_bytes)));
 JNPreparedCPU c=before,expected=model(before,base,extent,query);assert(captured_virtual_range_execute(&c)&&done&&!reason);
 for(unsigned i=0;i<16;i++)assert(c.reg[i]==intel.reg[i]&&c.reg[i]==expected.reg[i]);
 uint32_t mask=c.reg[0]?UINT32_MAX:~0x10U; /* XOR leaves AF undefined; CMP defines it. */
 assert((c.flags&mask)==(intel.flags&mask)&&(c.flags&mask)==(expected.flags&mask));
 assert(c.ip==expected.ip&&!memcmp(c.xmm,intel.xmm,sizeof(c.xmm))&&!memcmp(c.xmm,before.xmm,sizeof(c.xmm)));
 assert(c.data_address==before.data_address&&c.aux_address==before.aux_address&&c.gs_base==before.gs_base&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);
 assert(c.data==before.data&&c.aux==before.aux&&c.data_bytes==before.data_bytes&&c.aux_bytes==before.aux_bytes&&c.context==before.context);
 assert(!memcmp(object,old_object,sizeof(object))&&!memcmp(stack_bytes,old_stack,sizeof(stack_bytes)));
}
static uint64_t mix(uint64_t value){value^=value>>30;value*=UINT64_C(0xbf58476d1ce4e5b9);value^=value>>27;value*=UINT64_C(0x94d049bb133111eb);return value^(value>>31);}
int main(void){
 unsigned cases=0,rejected=0,short_reads=0;
 void*image=mmap(NULL,4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);memcpy(image,code_data,sizeof(code_data));assert(!mprotect(image,4096,PROT_READ|PROT_EXEC));jn_owned_native_entry=(uintptr_t)image;
 const uint64_t special[]={0,1,15,16,17,31,32,UINT64_MAX,UINT64_MAX-15,UINT64_MAX-16,UINT64_MAX-31,UINT64_C(0x8000000000000000),UINT64_C(0x3000000010),UINT64_C(0x1d1ffff0)};
 for(unsigned v=0;v<128;v++)for(unsigned k=0;k<32;k++){
  uint64_t base=v<14?special[v]:mix(v+1),extent=v<14?special[(v*3+4)%14]:mix(v+0x1234),lower=base+16,upper=base+extent;
  const uint64_t edges[]={0,1,base,base+15,lower-1,lower,lower+1,upper-1,upper,upper+1,UINT64_MAX,UINT64_C(0x8000000000000000)};
  uint64_t query=k<12?edges[k]:mix(v*32+k+1);
  if(v==0&&k==0){base=UINT64_C(0x3000000010);extent=UINT64_C(0x1d1ffff0);query=UINT64_C(0x3000010540);}
  JNPreparedCPU c=setup(v,base,extent,query);if(query<base+16){object_limit=16;short_reads++;}compare(c,base,extent,query);cases++;
 }
 assert(short_reads>0&&!munmap(image,4096));
 for(unsigned i=0;i<11;i++){
  JNPreparedCPU c=setup(i,0x1000,0x100,0x1020);unsigned expected=JN_PREPARED_ACCESS;
  if(i==0)executable=0;if(i==1){code_data[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}if(i==2){quota=0;expected=JN_PREPARED_BUDGET;}
  if(i==3)object_read=0;if(i==4)object_limit=15;if(i==5)stack_read=0;if(i==6)object_limit=287;if(i==7)c.reg[1]=0;if(i==8)c.reg[4]=UINT64_MAX-4;
  if(i==9){quota=3;expected=JN_PREPARED_BUDGET;}if(i==10){c.reg[2]=0;code_data[36]^=1;expected=JN_PREPARED_CODE_CHANGED;}
  int ok=captured_virtual_range_execute(&c);if(ok||done||reason!=expected)fprintf(stderr,"reject %u ok=%d done=%u reason=%u expected=%u target=%llx\n",i,ok,done,reason,expected,(unsigned long long)stop_target);assert(!ok&&!done&&reason==expected);
  if(i==1)code_data[0]^=1;if(i==10)code_data[36]^=1;rejected++;
 }
 printf("{\"originalIntelAndOwnedModelCases\":%u,\"rejectedCases\":%u,\"shortObjectLowerBranchCases\":%u,\"originalInstructions\":12,\"originalBytes\":37,\"actualCapturedQueryIncluded\":true,\"unknownCalleeResultsInvented\":false,\"gameplay\":false}\n",cases,rejected,short_reads);
}

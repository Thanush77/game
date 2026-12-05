/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Additional independent return/TLS assertions. Keep the qualified v1 source
 * unchanged and bind it as an input; these are owned continuation states. */
#include "CapturedVirtualMethodOracleHelpers.h"

static unsigned even_parity(uint8_t value){unsigned ones=0;for(unsigned i=0;i<8;i++)ones+=(value>>i)&1;return !(ones&1);}
static uint32_t expected_cmp_zero32(uint32_t prior,uint32_t value){
 return (prior&~0x8d5U)|(even_parity((uint8_t)value)<<2)|((value==0)<<6)|((value>>31)<<7);
}
static uint32_t expected_add_stack32(uint32_t prior,uint64_t old){
 const uint64_t result=old+32;unsigned carry=result<old;
 unsigned overflow=((old>>63)==0)&&((result>>63)!=0);
 unsigned auxiliary=0; /* adding 0x20 never carries bit 3 */
 return (prior&~0x8d5U)|carry|(even_parity((uint8_t)result)<<2)|(auxiliary<<4)|
        ((result==0)<<6)|((uint32_t)(result>>63)<<7)|(overflow<<11);
}
#if defined(__x86_64__)
static void strict_native(JNPreparedCPU before,size_t image_bytes){
 uint8_t oldstack[sizeof(stack_bytes)],expectedstack[sizeof(stack_bytes)],oldobject[sizeof(object)],oldchildren[sizeof(children)],oldtables[sizeof(vtables)];
 memcpy(oldstack,stack_bytes,sizeof(stack_bytes));memcpy(oldobject,object,sizeof(object));memcpy(oldchildren,children,sizeof(children));memcpy(oldtables,vtables,sizeof(vtables));
 native_run(before);JNPreparedCPU expected=jn_owned_native_output;unsigned kind=jn_owned_native_kind;memcpy(expectedstack,stack_bytes,sizeof(stack_bytes));
 for(unsigned i=0;i+8<=sizeof(stack_bytes);i+=8){uint64_t value=get(expectedstack+i,8);if(value==(uintptr_t)jn_owned_native_return)value=RETURN;else value=normalized(value,image_bytes);put(expectedstack+i,value,8);}
 memcpy(stack_bytes,oldstack,sizeof(stack_bytes));JNPreparedCPU c=before;assert(run(&c)&&!reason&&terminal_kind==kind);
 for(unsigned i=0;i<16;i++)assert(c.reg[i]==expected.reg[i]);
 /* Every case entering here ends after CMP or ADD: AF is defined and checked. */
 assert(c.flags==expected.flags&&!memcmp(c.xmm,expected.xmm,sizeof(c.xmm))&&!memcmp(stack_bytes,expectedstack,sizeof(stack_bytes)));
 assert(!memcmp(oldobject,object,sizeof(object))&&!memcmp(oldchildren,children,sizeof(children))&&!memcmp(oldtables,vtables,sizeof(vtables)));
 if(kind==1)assert(done&&c.ip==RETURN);if(kind==2)assert(!done&&c.ip==slot100);if(kind==3)assert(!done&&c.ip==slot50);if(kind==4)assert(!done&&c.ip==HELPER);
}
#endif

int main(void){unsigned strict=0,returns=0,tls=0;
#if defined(__x86_64__)
 (void)compare_native; /* v1's narrower comparator remains in the bound helper prefix. */
 slot100=(uintptr_t)jn_owned_native_slot100;slot50=(uintptr_t)jn_owned_native_slot50;
 const size_t image_bytes=0x1e000;uint8_t*image=mmap(NULL,image_bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);native_image_base=(uintptr_t)image;
 memcpy(image,code_data,sizeof(code_data));uint8_t*helper=image+(HELPER-START);helper[0]=0xff;helper[1]=0x25;memset(helper+2,0,4);put(helper+6,(uintptr_t)jn_owned_native_helper,8);assert(!mprotect(image,image_bytes,PROT_READ|PROT_EXEC));
 const int32_t counts[]={INT32_MIN,-1,0,1,2,8};const unsigned indices[]={0,2,4,5,7};
 const uint64_t false_answers[]={0,0x100,UINT64_C(0xdead000)};
 const uint64_t return_answers[]={0,1,0x100,0x101,UINT64_MAX,INT64_MAX,UINT64_C(0x8000000000000000),UINT64_C(0x1234567800000000)};
 for(unsigned v=0;v<32;v++){
  for(unsigned k=0;k<6;k++){JNPreparedCPU c=setup(v,counts[k],1,0,0,0);strict_native(c,image_bytes);strict++;}
  for(unsigned k=0;k<5;k++)for(unsigned a=0;a<3;a++){
   unsigned index=indices[k];JNPreparedCPU c=setup(v,8,1,1,index,false_answers[a]);
   if(!a)put(object+72,index+1,4);strict_native(c,image_bytes);strict++;
  }
  for(unsigned a=0;a<8;a++){
   JNPreparedCPU c=setup(v,8,1,1,v%8,return_answers[a]);
   /* After the second callback: run original JMP + full restore/RET unchanged. */
   c.ip=BASE+UINT64_C(0x12e1a18);strict_native(c,image_bytes);returns++;
  }
 }
 assert(!munmap(image,image_bytes));
#endif
 const uint32_t enabled_values[]={0,1,0x100,0x10000,0x80000000U,0xffffffffU,0x1000000};
 for(unsigned v=0;v<16;v++)for(unsigned index=1;index<=3;index+=2)for(unsigned e=0;e<7;e++){
  JNPreparedCPU c=setup(v,8,1,1,index,UINT64_C(0x1234567800000001)),before=c,expected=c;
  uint32_t value=enabled_values[e];put(tls_blocks[tls_index]+216,value,4);
  unsigned selected=(v&1)?8:index;put(object+8+index*8,(uintptr_t)children[selected],8);
  uint8_t expected_stack[sizeof(stack_bytes)],old_object[sizeof(object)],old_children[sizeof(children)],old_tables[sizeof(vtables)],old_teb[sizeof(teb)],old_tls_table[sizeof(tls_table)],old_tls_blocks[sizeof(tls_blocks)];
  memcpy(expected_stack,stack_bytes,sizeof(stack_bytes));memcpy(old_object,object,sizeof(object));memcpy(old_children,children,sizeof(children));memcpy(old_tables,vtables,sizeof(vtables));memcpy(old_teb,teb,sizeof(teb));memcpy(old_tls_table,tls_table,sizeof(tls_table));memcpy(old_tls_blocks,tls_blocks,sizeof(tls_blocks));
  expected.flags=expected_cmp_zero32(before.flags,value);
  if(value){
   expected.reg[0]=(uintptr_t)vtables[selected];expected.reg[1]=(uintptr_t)children[selected];expected.reg[2]=before.reg[5];expected.reg[4]-=8;expected.ip=slot50;
   put(expected_stack+(size_t)(expected.reg[4]-(uintptr_t)stack_bytes),BASE+UINT64_C(0x12e1a18),8);
  }else{
   expected.reg[0]=(uintptr_t)tls_blocks[tls_index];expected.reg[1]=(uintptr_t)tls_table;expected.reg[2]=216;
   expected.reg[3]=get(stack_bytes+3088,8);expected.reg[5]=get(stack_bytes+3096,8);expected.reg[6]=get(stack_bytes+3104,8);expected.reg[7]=get(stack_bytes+3072,8);
   expected.flags=expected_add_stack32(expected.flags,before.reg[4]);expected.reg[4]=entry_stack()+8;expected.ip=RETURN;
  }
  assert(run(&c)&&!reason&&terminal_kind==(value?3U:1U)&&done==!value);
  for(unsigned i=0;i<16;i++)assert(c.reg[i]==expected.reg[i]);
  assert(c.flags==expected.flags&&c.ip==expected.ip&&!memcmp(c.xmm,expected.xmm,sizeof(c.xmm)));
  /* Compare fields, not unspecified C padding. Internal completed accounting
   * is outside the architectural state comparison. */
  assert(c.data_address==before.data_address&&c.aux_address==before.aux_address&&c.gs_base==before.gs_base);
  assert(c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);
  assert(c.data_bytes==before.data_bytes&&c.aux_bytes==before.aux_bytes&&c.data==before.data&&c.aux==before.aux&&c.context==before.context);
  assert(!memcmp(stack_bytes,expected_stack,sizeof(stack_bytes))&&!memcmp(object,old_object,sizeof(object))&&!memcmp(children,old_children,sizeof(children))&&!memcmp(vtables,old_tables,sizeof(vtables)));
  assert(!memcmp(teb,old_teb,sizeof(teb))&&!memcmp(tls_table,old_tls_table,sizeof(tls_table))&&!memcmp(tls_blocks,old_tls_blocks,sizeof(tls_blocks)));tls++;
 }
 printf("{\"strictIntelBoundedCases\":%u,\"intelOwnedReturnContinuations\":%u,\"ownedFullTLSCases\":%u,\"definedAuxiliaryFlagChecked\":true,\"upperByteOnlyTLSValuesChecked\":true,\"unknownCalleeResultsInvented\":false,\"gameplay\":false}\n",strict,returns,tls);
}

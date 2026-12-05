// SPDX-License-Identifier: GPL-2.0-or-later
// Independent two-capability ABI/ownership ledger; no GPU/frame claim.
#define PC_JF_METAL_GAME_RENDER 1
#define PC_JF_METAL_GAME_TEXTURES 1
#include "../RuntimeDeviceProbe/JitFreeMetalBridge.c"
#include <stdio.h>
static unsigned checks;
#define T(x) do{checks++;if(!(x)){fprintf(stderr,"encoder label line %d: %s\n",__LINE__,#x);abort();}}while(0)
typedef struct{unsigned char bytes[128];unsigned calls,labels,refs[8];int deny_read,fail;uint64_t encoder,label;} Fixture;
static int access_mem(void *c,uint64_t a,size_t n,uint32_t p){Fixture *f=c;return a>=4096&&a-4096<=128&&n<=128-(a-4096)&&!(p&PC_JF_METAL_WRITE)&&!f->deny_read;}
static int32_t read_mem(void *c,uint64_t a,void *v,size_t n){T(access_mem(c,a,n,PC_JF_METAL_READ));memcpy(v,((Fixture *)c)->bytes+(a-4096),n);return 0;}
static int32_t write_mem(void *c,uint64_t a,const void *v,size_t n){(void)c;(void)a;(void)v;(void)n;T(0);return 1;}
static int32_t provider(void *c,uint32_t code,void *p,size_t n){Fixture *f=c;uint64_t *a=p;f->calls++;
 if(code==86){T(n==16&&a[0]>0&&a[0]<8&&a[1]<8);T(f->refs[a[0]]&&(!a[1]||f->refs[a[1]]));f->encoder=a[0];f->label=a[1];f->labels++;return f->fail?(int32_t)UNSUCCESSFUL:0;}
 if(code==1){T(n==8&&a[0]<8&&f->refs[a[0]]);f->refs[a[0]]--;return 0;}
 if(code==33){T(n==8&&a[0]<8&&f->refs[a[0]]);return 0;}
 T(0);return 1;
}
static Object *object(PCJitFreeMetalBridge *b,Fixture *f,unsigned kind,unsigned native){Object *o=free_object(b);T(o&&initialize_object(b,o,native,kind));o->references=1;f->refs[native]++;b->stats.native_references++;return o;}
static uint32_t call(PCJitFreeMetalBridge *b,Fixture *f,uint64_t encoder,uint64_t label,size_t n){uint64_t words[2]={encoder,label};memcpy(f->bytes,words,16);
 PCJitFreeMetalGuestMemory m={f,access_mem,read_mem,write_mem};uint32_t s=UINT32_MAX;T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,86,4096,n,&m,&s));T(!memcmp(f->bytes,words,16));return s;}
int main(void){Fixture f={0};PCJitFreeMetalProvider p={&f,provider,NULL};PCJitFreeMetalBridge *b=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,8);T(b&&pc_jf_metal_enable_clear_rendering(b));
 Object *render=object(b,&f,RENDER_ENCODER,1),*blit=object(b,&f,BLIT_ENCODER,2),*label=object(b,&f,NATIVE_STRING,3),*wrong=object(b,&f,DEVICE,4);
 render->render_state=blit->render_state=1;
 for(unsigned i=0;i<2;i++){uint64_t e=i?blit->handle:render->handle;T(call(b,&f,e,label->handle,16)==SUCCESS);T(f.encoder==(i?2u:1u)&&f.label==3);T(call(b,&f,e,0,16)==SUCCESS&&f.label==0);}
 unsigned calls=f.calls;T(call(b,&f,render->handle,wrong->handle,16)==INVALID_HANDLE);T(call(b,&f,wrong->handle,label->handle,16)==INVALID_HANDLE);T(call(b,&f,render->handle,UINT64_MAX,16)==INVALID_HANDLE);T(f.calls==calls);
 T(call(b,&f,render->handle,label->handle,15)==INVALID_PARAMETER&&f.calls==calls);
 f.deny_read=1;T(call(b,&f,render->handle,label->handle,16)==ACCESS_VIOLATION&&f.calls==calls);f.deny_read=0;
 render->render_state=2;T(call(b,&f,render->handle,label->handle,16)==INVALID_PARAMETER&&f.calls==calls);render->render_state=1;
 f.fail=1;T(call(b,&f,render->handle,label->handle,16)==UNSUCCESSFUL);f.fail=0;
 uint64_t stale=label->handle;T(!release_owned(b,label,1));hide_object(b,label);calls=f.calls;T(call(b,&f,render->handle,stale,16)==INVALID_HANDLE&&f.calls==calls);
 pc_jf_metal_destroy(b,NULL);for(unsigned i=0;i<8;i++)T(!f.refs[i]);
 printf("{\"passed\":true,\"checks\":%u,\"nativeSink\":\"independent capability ledger\",\"gameplayQualified\":false}\n",checks);return 0;
}

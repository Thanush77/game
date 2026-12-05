// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeOpenGLLifecycle.h"
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#define BASE UINT64_C(0x50000000)
#define ARG (BASE+32)
#define TEB (BASE+8192)
typedef struct { uint8_t bytes[16384];int read_error,write_error; } Fixture;
static unsigned checks;
static void check(int yes,const char *what) { if(!yes) { fprintf(stderr,"FAILED %s\n",what);exit(1); }checks++; }
static int allowed(void *c,uint64_t a,size_t n,uint32_t mode) {
    (void)c;return mode==4 ? a==BASE+512 && n==1 : a>=BASE && n<=16384 && a-BASE<=16384-n;
}
static int32_t read_data(void *c,uint64_t a,void *p,size_t n) {
    Fixture *f=c;if(f->read_error)return 17;memcpy(p,f->bytes+(a-BASE),n);return 0;
}
static int32_t write_data(void *c,uint64_t a,const void *p,size_t n) {
    Fixture *f=c;if(f->write_error)return 18;memcpy(f->bytes+(a-BASE),p,n);return 0;
}
static uint32_t call(PCJitFreeOpenGLLifecycle *b,Fixture *f,unsigned code,uint64_t a,int32_t *error) {
    PCJitFreeMetalGuestMemory m={f,allowed,read_data,write_data};uint32_t status=0;
    *error=pc_jf_opengl_call(b,PC_JF_OPENGL_MODULE_TOKEN,code,a,TEB,&m,&status);return status;
}
int main(void) {
    Fixture f={0};int32_t error;uint64_t self=TEB;memcpy(f.bytes+8192+0x30,&self,8);
    PCJitFreeOpenGLLifecycle *b=pc_jf_opengl_create();check(b!=NULL,"headless owner allocated");
    check(call(b,&f,1,TEB,&error)==0xc0000135U,"thread cannot initialize before process");
    for(unsigned i=0;i<4;i++) {
        uint64_t bad[]={0,BASE-1,UINT64_MAX-2,BASE+16380};
        check(call(b,&f,0,bad[i],&error)==0xc0000005U,"outer process argument checked");
    }
    uint64_t cb=BASE+256;memcpy(f.bytes+32,&cb,8);
    check(call(b,&f,0,ARG,&error)==0xc0000005U,"callback must be original guest executable data");
    cb=BASE+512;memcpy(f.bytes+32,&cb,8);
    f.read_error=1;check(call(b,&f,0,ARG,&error)==0xc0000002U && error==17,"read failure before state mutation");f.read_error=0;
    check(call(b,&f,0,ARG,&error)==0 && !error,"process lifecycle stores checked guest callback without invoking it");
    check(call(b,&f,0,ARG,&error)==0xc000000dU,"double attach rejects");
    check(call(b,&f,1,TEB+8,&error)==0xc0000005U,"thread attach requires current process-owned TEB");
    check(call(b,&f,1,TEB,&error)==0 && !error,"current thread gets opaque null table");
    uint64_t params[3]={TEB,0xdeadbeef,0xaaaaaaaaaaaaaaaaULL};memcpy(f.bytes+32,params,sizeof(params));
    check(call(b,&f,115,ARG,&error)==0,"null glGetError handled");uint32_t glerror;memcpy(&glerror,f.bytes+40,4);
    check(glerror==0x502,"exact original Wine GL_INVALID_OPERATION");
    check(call(b,&f,130,ARG,&error)==0 && !error,"null glGetString handled");memcpy(&cb,f.bytes+48,8);
    check(cb==0,"no vendor or GL context invented");
    params[0]=TEB+8;memcpy(f.bytes+32,params,sizeof(params));
    check(call(b,&f,115,ARG,&error)==0xc0000005U,"nested foreign TEB rejects");
    params[0]=TEB;memcpy(f.bytes+32,params,sizeof(params));f.write_error=1;
    check(call(b,&f,115,ARG,&error)==0 && error==18,"backend output error propagates");f.write_error=0;
    for(unsigned code=3;code<115;code++) {
        memset(f.bytes+32,0xa5,24);
        check(call(b,&f,code,ARG,&error)==0xc0000002U && f.bytes[32]==0xa5,"missing GL driver operations remain unsupported");
    }
    PCJitFreeOpenGLLifecycle *peer=pc_jf_opengl_create_peer(b);
    check(peer && call(peer,&f,1,TEB,&error)==0xc0000135U,"child does not inherit attach state");
    cb=0;memcpy(f.bytes+32,&cb,8);check(call(peer,&f,0,ARG,&error)==0,"private child process initializes");
    check(call(b,&f,2,0,&error)==0 && call(b,&f,115,ARG,&error)==0xc0000135U,"detach invalidates process lifecycle");
    pc_jf_opengl_destroy(b);check(call(peer,&f,1,TEB,&error)==0,"child survives parent owner destruction");
    PCJitFreeOpenGLStats stats;pc_jf_opengl_stats(peer,&stats);check(!stats.native_calls,"no GL native renderer or context was used");
    pc_jf_opengl_destroy(peer);
    printf("{\"passed\":true,\"checks\":%u,\"headlessOnly\":true,\"graphicsQualified\":false,\"gtaStartupQualified\":false}\n",checks);
}

// SPDX-License-Identifier: GPL-2.0-or-later
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include <stdio.h>
static unsigned tests;
#define T(c) do{tests++;if(!(c)){fprintf(stderr,"USER line %d: %s\n",__LINE__,#c);exit(1);}}while(0)
static uint64_t query(uc_engine *uc,Process *p,unsigned syscall,uint64_t h,uint64_t parameter,unsigned code) {
    uint64_t a[18]={h,parameter,code},v=0;T(user_nt_call(uc,p,syscall,a,&v));return v;
}
static void default_geometry(uc_engine *uc,Process *p) {
    uint64_t pointer=STACK+0x400;T(!uc_mem_write(uc,TEB+0x60,&pointer,8));
    pointer=STACK+0x800;T(!uc_mem_write(uc,STACK+0x420,&pointer,8));
    uint32_t startup[8]={0};T(!uc_mem_write(uc,STACK+0x888,startup,32));
    uint64_t args[18]={0};int32_t g[4];unsigned show=0;
    args[5]=0x80000000;args[6]=0x180000000ULL;args[7]=640;args[8]=480;
    T(user_create_geometry(uc,p,0x10cf0000,args,g,&show));
    T(g[0]==0 && g[1]==0 && g[2]==640 && g[3]==480 && show==5);
    args[7]=0xffffffff80000000ULL;args[8]=42;
    T(user_create_geometry(uc,p,0x10cf0000,args,g,&show));
    T(g[2]==960 && g[3]==540);
    args[5]=0x8000;args[6]=0;args[7]=0x8000;
    T(user_create_geometry(uc,p,0x10cf0000,args,g,&show));T(g[0]==0 && g[1]==0 && show==0);
    startup[0]=23;startup[1]=45;startup[2]=600;startup[3]=400;startup[7]=6;
    T(!uc_mem_write(uc,STACK+0x888,startup,32));args[6]=1;
    T(user_create_geometry(uc,p,0x10cf0000,args,g,&show));
    T(g[0]==23 && g[1]==45 && g[2]==600 && g[3]==400 && show==1);
    args[5]=15;args[6]=25;args[7]=0x80000000;
    T(user_create_geometry(uc,p,0x10cf0000,args,g,&show));
    T(g[0]==15 && g[1]==25 && g[2]==600 && g[3]==400);
    startup[7]=0;T(!uc_mem_write(uc,STACK+0x888,startup,32));
    T(user_create_geometry(uc,p,0x10cf0000,args,g,&show));T(g[2]==945 && g[3]==515);
    args[7]=640;args[8]=0x80000000;
    T(user_create_geometry(uc,p,0x10cf0000,args,g,&show));T(g[2]==640 && g[3]==515);
    args[5]=0x80000000;args[6]=0x80000000;args[7]=640;args[8]=480;
    T(user_create_geometry(uc,p,0x90000000,args,g,&show));T(g[0]==0 && g[1]==0);
    args[7]=0x80000000;T(!user_create_geometry(uc,p,0x90000000,args,g,&show));
    args[7]=640;args[6]=3;T(!user_create_geometry(uc,p,0x10cf0000,args,g,&show));
    args[5]=0;args[6]=0x80000000;T(!user_create_geometry(uc,p,0x10cf0000,args,g,&show));
    args[5]=1000;args[6]=0;args[7]=0x80000000;
    T(!user_create_geometry(uc,p,0x10cf0000,args,g,&show));
    args[5]=(uint32_t)-16385;args[7]=640;T(!user_create_geometry(uc,p,0x10cf0000,args,g,&show));
    args[5]=0;args[7]=16385;T(!user_create_geometry(uc,p,0x10cf0000,args,g,&show));
    pointer=0x1234;T(!uc_mem_write(uc,TEB+0x60,&pointer,8));
    args[5]=0x80000000;args[7]=640;T(!user_create_geometry(uc,p,0x10cf0000,args,g,&show));
    uint32_t error=0;T(!uc_mem_read(uc,TEB+0x68,&error,4));T(error==998);
    // Explicit geometry must not dereference unrelated startup parameters.
    args[5]=0;T(user_create_geometry(uc,p,0x10cf0000,args,g,&show));
}
int main(void) {
    uc_engine *uc=NULL;T(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    T(!uc_mem_map(uc,STACK,STACK_BYTES,3));T(!uc_mem_map(uc,TEB,TEB_BYTES,3));
    PCJitFreeResult r={0};Process p={.result=&r};p.user.width=1280;p.user.height=720;p.user.dpi=96;p.user.initialized=1;
    default_geometry(uc,&p);T(!r.status);
    p.user.classes[0].live=1;p.user.classes[0].ansi=1;p.user.classes[0].proc_index=3;loader_store(p.user.classes[0].definition+8,0x140008888ULL,8);
    JFUserWindow *w=&p.user.windows[0];w->live=1;w->handle=JF_USER_HANDLE_BASE+JF_USER_HANDLE_STRIDE;w->class_index=0;
    w->x=-17;w->y=39;w->width=800;w->height=600;w->style=0x88000000;w->ex_style=0x40000;w->instance=0x140000000ULL;w->visible=1;w->title_chars=18;
    T(query(uc,&p,0x1336,w->handle,(uint64_t)-20,9)==0x40000);
    T(query(uc,&p,0x1336,w->handle,(uint64_t)-16,10)==0x88000000);
    T(query(uc,&p,0x1336,w->handle,(uint64_t)-6,11)==0x140000000ULL);
    T(query(uc,&p,0x1336,w->handle,(uint64_t)-6,9)==0x40000000ULL);
    T(query(uc,&p,0x1336,w->handle,(uint64_t)-4,11)==0x140008888ULL);
    T(query(uc,&p,0x1336,w->handle,(uint64_t)-4,12)==JF_USER_PROC_BASE+3);
    T(!query(uc,&p,0x1332,w->handle,11,0));w->style&=~0x08000000U;
    T(query(uc,&p,0x1332,w->handle,11,0)==1);T(!query(uc,&p,0x1332,w->handle,12,0));
    p.user.classes[0].ansi=0;T(query(uc,&p,0x1332,w->handle,12,0)==1);T(query(uc,&p,0x1332,w->handle,9,0)==18);
    int32_t point[2]={123,-44};T(!uc_mem_write(uc,STACK+64,point,8));
    T(query(uc,&p,0x1336,w->handle,STACK+64,0)==1);T(!uc_mem_read(uc,STACK+64,point,8));T(point[0]==106 && point[1]==-5);
    T(query(uc,&p,0x1336,w->handle,STACK+64,23)==1);T(!uc_mem_read(uc,STACK+64,point,8));T(point[0]==123 && point[1]==-44);
    point[0]=INT32_MIN;T(!uc_mem_write(uc,STACK+64,point,8));T(!query(uc,&p,0x1336,w->handle,STACK+64,0));
    T(!uc_mem_read(uc,STACK+64,point,8));T(point[0]==INT32_MIN);
    T(!query(uc,&p,0x1336,w->handle,0x1234,0));T(!r.status);
    T(!query(uc,&p,0x1336,w->handle,0,9));T(!query(uc,&p,0x1336,w->handle+4,(uint64_t)-16,9));
    w->live=0;T(!query(uc,&p,0x1332,w->handle,10,0));T(!r.status);T(!uc_close(uc));
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Owned USER window queries, ABI and coordinate transforms\"}\n",tests);return 0;
}

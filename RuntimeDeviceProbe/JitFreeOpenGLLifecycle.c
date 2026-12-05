// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeOpenGLLifecycle.h"
#include <stdlib.h>
#include <string.h>
#define NULL_TABLE UINT64_C(0x50434f474c000002)
#define GL_TABLE_OFFSET 0x1238U
struct PCJitFreeOpenGLLifecycle { uint32_t attached;uint64_t callback;PCJitFreeOpenGLStats stats; };
PCJitFreeOpenGLLifecycle *pc_jf_opengl_create(void) { return calloc(1,sizeof(PCJitFreeOpenGLLifecycle)); }
PCJitFreeOpenGLLifecycle *pc_jf_opengl_create_peer(const PCJitFreeOpenGLLifecycle *b) {
    return b ? pc_jf_opengl_create() : NULL;
}
void pc_jf_opengl_destroy(PCJitFreeOpenGLLifecycle *b) { free(b); }
void pc_jf_opengl_stats(const PCJitFreeOpenGLLifecycle *b,PCJitFreeOpenGLStats *s) {
    if(s) { if(b)*s=b->stats;else memset(s,0,sizeof(*s)); }
}
static int access_data(const PCJitFreeMetalGuestMemory *m,uint64_t a,size_t n,uint32_t f) {
    return a && n && n<=UINT64_MAX-a && m->access(m->context,a,n,f);
}
int32_t pc_jf_opengl_call(PCJitFreeOpenGLLifecycle *b,uint64_t token,uint32_t code,uint64_t args,
    uint64_t teb,const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    if(!b || !m || !m->access || !m->read || !m->write || !status)return -1;
    b->stats.calls++;*status=0xc0000002U;
    if(token!=PC_JF_OPENGL_MODULE_TOKEN) { b->stats.unsupported_calls++;return 0; }
    uint64_t value=0;int32_t error=0;
    if(code==0) {
        if(b->attached) { *status=0xc000000dU;return 0; }
        if(!access_data(m,args,8,PC_JF_METAL_READ))goto fault;
        if((error=m->read(m->context,args,&value,8)))return error;
        // Original process_attach stores the callback, sorts a static extension
        // list and creates no GL context. Extensions are unavailable here.
        if(value && !access_data(m,value,1,4))goto fault; // Guest executable data.
        b->callback=value;b->attached=1;*status=0;return 0;
    }
    if(!b->attached) { *status=0xc0000135U;return 0; }
    if(code==2) {
        if(args) { *status=0xc000000dU;return 0; }
        // No Vulkan/GL objects can be created by this headless backend.
        b->attached=0;b->callback=0;*status=0;return 0;
    }
    if(code!=1 && code!=115 && code!=130) { b->stats.unsupported_calls++;return 0; }
    if(teb>UINT64_MAX-GL_TABLE_OFFSET || !access_data(m,teb,GL_TABLE_OFFSET+8,PC_JF_METAL_READ|PC_JF_METAL_WRITE))goto fault;
    if((error=m->read(m->context,teb+0x30,&value,8)))return error;
    if(value!=teb)goto fault;
    if(code==1) {
        if(args!=teb)goto fault;
        value=NULL_TABLE;error=m->write(m->context,teb+GL_TABLE_OFFSET,&value,8);*status=0;return error;
    }
    size_t bytes=code==115 ? 16 : 24;
    if(!access_data(m,args,bytes,PC_JF_METAL_READ|PC_JF_METAL_WRITE))goto fault;
    uint64_t argument_teb=0,table=0;
    if((error=m->read(m->context,args,&argument_teb,8)) ||
       (error=m->read(m->context,teb+GL_TABLE_OFFSET,&table,8)))return error;
    if(argument_teb!=teb || table!=NULL_TABLE)goto fault;
    // Exact pinned Wine null_glGetError and null_glGetString semantics.
    // This reports the lack of a context rather than graphics success.
    if(code==115) { uint32_t invalid_operation=0x502;error=m->write(m->context,args+8,&invalid_operation,4); }
    else { value=0;error=m->write(m->context,args+16,&value,8); }
    *status=0;return error;
fault:
    b->stats.rejected_pointers++;*status=0xc0000005U;return 0;
}

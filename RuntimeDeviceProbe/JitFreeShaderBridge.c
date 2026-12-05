// SPDX-License-Identifier: GPL-2.0-or-later
#define _POSIX_C_SOURCE 200112L
#include "JitFreeShaderBridge.h"
#include <stdlib.h>
#include <string.h>
#include <stdatomic.h>
#define BAD UINT32_C(0xc000000d)
#define ACCESS UINT32_C(0xc0000005)
#define HANDLE UINT32_C(0xc0000008)
#define LIMIT UINT32_C(0xc000009a)
#define UNSUPPORTED UINT32_C(0xc0000002)
#define FAILED UINT32_C(0xc0000001)
enum { SHADER=1, BITCODE=2, ERROR=3, SLOTS=PC_JF_SHADER_OBJECT_LIMIT, MAX_BYTECODE=16*1024*1024,
       MAX_BITCODE=32*1024*1024, TOTAL_BYTES=128*1024*1024, MAX_ARGS=16 };
typedef struct { uint64_t head[2];uint32_t counts[2];uint8_t tail[48]; } Unused;
// MTL_SHADER_REFLECTION: all scalar fields, including its 4-byte tail padding.
typedef struct {
    uint32_t constant_binding,argument_binding,constants,arguments,stage[3];
    uint16_t constant_mask,sampler_mask;
    uint64_t uav_mask,srv_hi,srv_lo;
    uint32_t outputs,threads,qwords,padding;
} Reflection;
_Static_assert(sizeof(Reflection)==72,"SM50 reflection ABI");
typedef struct {
    uint64_t id,native,guest;
    void *snapshot,*mapped;
    size_t snapshot_bytes,mapped_bytes,bitcode_bytes;
    uint32_t kind,published;
    Reflection reflection;
} ShaderObject;
struct PCJitFreeShaderBridge {
    PCJitFreeMetalProvider provider;
    PCJitFreeMetalSharedMemory mapping;
    size_t bytes;
    PCJitFreeShaderStats stats;
    ShaderObject objects[SLOTS];
};
static _Atomic uint64_t serial=1;
size_t pc_jf_shader_argument_bytes(uint32_t code) {
    switch(code) {
    case 74: case 76:return 48;
    case 75: case 78: case 80:return 8;
    case 77:return 16;
    case 79:return 32;
    case 81: case 82: case 84: case 85:return 56;
    case 88:return 24;
    default:return 0;
    }
}
PCJitFreeShaderBridge *pc_jf_shader_create(const PCJitFreeMetalProvider *p,const PCJitFreeMetalSharedMemory *m) {
    if(!p || !p->call || !m || !m->map || !m->unmap)return NULL;
    PCJitFreeShaderBridge *b=calloc(1,sizeof(*b));
    if(b) { b->provider=*p;b->mapping=*m;b->stats.capacity=SLOTS; }return b;
}
void pc_jf_shader_stats(const PCJitFreeShaderBridge *b,PCJitFreeShaderStats *stats) {
    if(!stats)return;
    if(!b) { memset(stats,0,sizeof(*stats));return; }
    *stats=b->stats;stats->live_bytes=b->bytes;
}
uint32_t pc_jf_shader_argument_counts(const PCJitFreeShaderBridge *b,uint64_t id,
    PCJitFreeShaderArgumentCounts *counts) {
    if(!b || !counts)return BAD;
    if(!id)return HANDLE;
    for(unsigned i=0;i<SLOTS;i++) {
        const ShaderObject *o=&b->objects[i];
        if(o->id!=id)continue;
        if(o->kind!=SHADER || !o->native || !o->published)return HANDLE;
        if(o->reflection.constants>256 || o->reflection.arguments>1024)return LIMIT;
        PCJitFreeShaderArgumentCounts value={o->reflection.constants,o->reflection.arguments};
        *counts=value;return 0;
    }
    return HANDLE;
}
static ShaderObject *find(PCJitFreeShaderBridge *b,uint64_t id,uint32_t kind) {
    for(unsigned i=0;i<SLOTS;i++)if(id && b->objects[i].id==id && b->objects[i].kind==kind)return &b->objects[i];
    return NULL;
}
static ShaderObject *reserve(PCJitFreeShaderBridge *b,uint32_t kind) {
    for(unsigned i=0;i<SLOTS;i++)if(!b->objects[i].kind) {
        uint64_t n=atomic_fetch_add(&serial,1);
        if(n>=UINT64_C(0x00ffffffffffffff))return NULL;
        ShaderObject *o=&b->objects[i];o->kind=kind;o->id=UINT64_C(0x5300000000000000)|n;
        b->stats.live_objects++;
        if(b->stats.live_objects>b->stats.peak_objects)b->stats.peak_objects=b->stats.live_objects;
        return o;
    }
    b->stats.object_capacity_failures++;return NULL;
}
static uint32_t invoke(PCJitFreeShaderBridge *b,uint32_t code,void *args) {
    return (uint32_t)b->provider.call(b->provider.context,code,args,pc_jf_shader_argument_bytes(code));
}
static uint32_t discard(PCJitFreeShaderBridge *b,ShaderObject *o) {
    if(!o)return 0;
    if(o->guest) {
        uint32_t s=b->mapping.unmap(b->mapping.context,o->guest,o->mapped_bytes);
        if(s)return s;
        o->guest=0;
    }
    if(o->native) {
        uint64_t n=o->native;uint32_t s=invoke(b,o->kind==SHADER ? 75 : o->kind==BITCODE ? 78 : 80,&n);
        if(s)return s;
        o->native=0;
    }
    free(o->snapshot);free(o->mapped);b->bytes-=o->snapshot_bytes+o->mapped_bytes;
    if(o->kind)b->stats.live_objects--;
    memset(o,0,sizeof(*o));return 0;
}
uint32_t pc_jf_shader_destroy(PCJitFreeShaderBridge **address) {
    if(!address)return BAD;
    PCJitFreeShaderBridge *b=*address;if(!b)return 0;
    for(unsigned i=0;i<SLOTS;i++) { uint32_t s=discard(b,&b->objects[i]);if(s)return s; }
    free(b);*address=NULL;return 0;
}
static int range(const PCJitFreeMetalGuestMemory *m,uint64_t p,size_t n,uint32_t perm) {
    return !n || (p && p<=UINT64_MAX-n && m->access(m->context,p,n,perm));
}
static int overlap(uint64_t a,size_t n,uint64_t b,size_t z) {
    return n && z && a<b+z && b<a+n;
}
// Small, nonoverlapping output transaction. A failed copy rolls back all
// prior writes before the caller releases an unpublished native result.
typedef struct { uint64_t address;size_t bytes;const void *data;uint8_t prior[72]; } Output;
static int outputs_valid(const PCJitFreeMetalGuestMemory *m,Output *o,unsigned count) {
    for(unsigned i=0;i<count;i++) {
        if(o[i].bytes>sizeof(o[i].prior) || !range(m,o[i].address,o[i].bytes,3))return 0;
        for(unsigned j=0;j<i;j++)if(overlap(o[i].address,o[i].bytes,o[j].address,o[j].bytes))return 0;
    }return 1;
}
static int32_t publish(const PCJitFreeMetalGuestMemory *m,Output *o,unsigned count) {
    for(unsigned i=0;i<count;i++) { int32_t e=m->read(m->context,o[i].address,o[i].prior,o[i].bytes);if(e)return e; }
    for(unsigned i=0;i<count;i++) {
        int32_t e=m->write(m->context,o[i].address,o[i].data,o[i].bytes);
        if(e) { for(unsigned j=0;j<=i;j++) { int32_t r=m->write(m->context,o[j].address,o[j].prior,o[j].bytes);if(r)e=r; }return e; }
    }return 0;
}
// Pinned compilation arguments have bounded next chains and at most one
// auxiliary array/bytecode pointer. All native pointers address copied data.
typedef struct { uint64_t words[6];void *extra; } Argument;
static int32_t arguments_copy(const PCJitFreeMetalGuestMemory *m,uint64_t head,Argument nodes[MAX_ARGS],uint32_t *status) {
    uint64_t seen[MAX_ARGS]={0};unsigned count=0;
    while(head) {
        if(count==MAX_ARGS) { *status=BAD;return 0; }
        for(unsigned i=0;i<count;i++)if(seen[i]==head) { *status=BAD;return 0; }
        seen[count]=head;
        uint64_t header[2];
        if(!range(m,head,16,1)) { *status=ACCESS;return 0; }
        int32_t e=m->read(m->context,head,header,16);if(e)return e;
        uint32_t type=(uint32_t)header[1];size_t n=0,extra=0,offset=0;
        switch(type) {
        case 1:n=48;break;case 2:n=16;break;case 3:n=24;break;case 4:n=32;break;
        case 5:n=24;break;case 6:n=16;break;case 7:n=16;break;case 8:n=32;break;
        default:*status=UNSUPPORTED;return 0;
        }
        if(!range(m,head,n,1)) { *status=ACCESS;return 0; }
        e=m->read(m->context,head,nodes[count].words,n);if(e)return e;
        uint32_t words[12];memcpy(words,nodes[count].words,sizeof(words));
        if(type==1) {
            if(words[3]>4 || words[4]>256) { *status=BAD;return 0; }
            extra=(size_t)words[4]*16;offset=40;
        } else if(type==4) {
            if(words[3]>2 || words[5]>32) { *status=BAD;return 0; }
            extra=(size_t)words[5]*20;offset=24;
        } else if(type==8) {
            if(words[6]>MAX_BYTECODE) { *status=LIMIT;return 0; }
            extra=words[6];offset=16;
        } else if(type==2 && words[3]!=310 && words[3]!=320) { *status=BAD;return 0; }
        const uint8_t *raw=(void *)nodes[count].words;
        if((type==3 && (raw[16]>1 || raw[17]>1)) || (type==5 && raw[16]>1) ||
           (type==6 && raw[12]>1)) { *status=BAD;return 0; }
        if(offset) {
            uint64_t address=nodes[count].words[offset/8];
            if(extra) {
                if(!range(m,address,extra,1)) { *status=ACCESS;return 0; }
                nodes[count].extra=malloc(extra);if(!nodes[count].extra) { *status=LIMIT;return 0; }
                e=m->read(m->context,address,nodes[count].extra,extra);if(e)return e;
            }
            nodes[count].words[offset/8]=(uint64_t)(uintptr_t)nodes[count].extra;
        }
        head=header[0];nodes[count].words[0]=0;
        if(count)nodes[count-1].words[0]=(uint64_t)(uintptr_t)nodes[count].words;
        count++;
    }return 0;
}
int32_t pc_jf_shader_call(PCJitFreeShaderBridge *b,uint32_t code,uint64_t address,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    if(!b || !m || !m->access || !m->read || !m->write || !status)return -1;
    *status=0;size_t bytes=pc_jf_shader_argument_bytes(code);
    if(!bytes) { *status=UNSUPPORTED;return 0; }
    if(!range(m,address,bytes,1)) { *status=ACCESS;return 0; }
    uint64_t a[7]={0};int32_t e=m->read(m->context,address,a,bytes);if(e)return e;
    if(code==75 || code==78 || code==80) {
        if(!a[0])return 0; // native delete accepts nullptr
        ShaderObject *o=find(b,a[0],code==75 ? SHADER : code==78 ? BITCODE : ERROR);
        *status=o ? discard(b,o) : HANDLE;return 0;
    }
    if(code==74) {
        uint64_t shader=0,error=0;int32_t result=0;Reflection reflection={0};
        Output out[4]={{.address=a[2],.bytes=8,.data=&shader},
            {.address=a[3],.bytes=sizeof(reflection),.data=&reflection},
            {.address=a[4],.bytes=8,.data=&error},{.address=address+40,.bytes=4,.data=&result}};
        if(!a[1] || a[1]>MAX_BYTECODE || a[1]>TOTAL_BYTES-b->bytes) { *status=LIMIT;return 0; }
        if(!range(m,a[0],(size_t)a[1],1) || !outputs_valid(m,out,4)) { *status=ACCESS;return 0; }
        ShaderObject *s=reserve(b,SHADER),*err=reserve(b,ERROR);
        if(!s || !err) { (void)discard(b,s);(void)discard(b,err);*status=LIMIT;return 0; }
        s->snapshot=malloc((size_t)a[1]);
        if(!s->snapshot) { (void)discard(b,s);(void)discard(b,err);*status=LIMIT;return 0; }
        s->snapshot_bytes=(size_t)a[1];b->bytes+=s->snapshot_bytes;
        if(b->bytes>b->stats.peak_bytes)b->stats.peak_bytes=b->bytes;
        e=m->read(m->context,a[0],s->snapshot,s->snapshot_bytes);
        if(!e) {
            uint64_t n[6]={(uint64_t)(uintptr_t)s->snapshot,a[1],(uint64_t)(uintptr_t)&s->native,
                (uint64_t)(uintptr_t)&reflection,(uint64_t)(uintptr_t)&err->native,0};
            *status=invoke(b,74,n);result=(int32_t)n[5];
            if(!*status && (reflection.constants>256 || reflection.arguments>1024)) *status=LIMIT;
            if(!*status && !result && !s->native)*status=FAILED;
            s->reflection=reflection;shader=s->native ? s->id : 0;error=err->native ? err->id : 0;
            if(!*status) {
                e=publish(m,out,4);
                // A rollback cleanup failure may keep this native owner alive,
                // but it never grants trusted metadata for an unpublished ID.
                if(!e && s->native)s->published=1;
            }
        }
        if(e || *status || !s->native)(void)discard(b,s);
        if(e || *status || !err->native)(void)discard(b,err);
        return e;
    }
    if(code==79) {
        ShaderObject *o=find(b,a[0],ERROR);if(!o) { *status=HANDLE;return 0; }
        // The upstream implementation subtracts one from BufferSize. Never
        // forward zero (would underflow), and never publish its native pointer.
        if(!a[2] || a[2]>65536) { *status=BAD;return 0; }
        if(!range(m,a[1],(size_t)a[2],2) || !range(m,address+24,8,2) || overlap(a[1],a[2],address,32)) { *status=ACCESS;return 0; }
        char *text=calloc(1,(size_t)a[2]);if(!text) { *status=LIMIT;return 0; }
        uint64_t n[4]={o->native,(uint64_t)(uintptr_t)text,a[2],0};*status=invoke(b,79,n);
        if(!*status && n[3]>=a[2])*status=FAILED;
        if(!*status) { e=m->write(m->context,a[1],text,(size_t)n[3]+1);if(!e)e=m->write(m->context,address+24,&n[3],8); }
        free(text);return e;
    }
    if(code==88) {
        ShaderObject *o=find(b,a[0],SHADER);if(!o) { *status=HANDLE;return 0; }
        size_t cn=a[1] ? (size_t)o->reflection.constants*16 : 0,an=a[2] ? (size_t)o->reflection.arguments*16 : 0;
        if(!range(m,a[1],cn,2) || !range(m,a[2],an,2) || overlap(a[1],cn,a[2],an)) { *status=ACCESS;return 0; }
        void *c=cn ? calloc(1,cn) : NULL,*r=an ? calloc(1,an) : NULL;
        if((cn && !c) || (an && !r)) { free(c);free(r);*status=LIMIT;return 0; }
        uint64_t n[3]={o->native,(uint64_t)(uintptr_t)c,(uint64_t)(uintptr_t)r};*status=invoke(b,88,n);
        if(!*status) { if(cn)e=m->write(m->context,a[1],c,cn);if(!e && an)e=m->write(m->context,a[2],r,an); }
        free(c);free(r);return e;
    }
    if(code==77) {
        ShaderObject *o=find(b,a[0],BITCODE);if(!o) { *status=HANDLE;return 0; }
        if(!range(m,a[1],16,2)) { *status=ACCESS;return 0; }
        if(!o->guest) {
            uint64_t data[2]={0},n[2]={o->native,(uint64_t)(uintptr_t)data};*status=invoke(b,77,n);
            if(*status)return 0;
            if(!data[0] || !data[1] || data[1]>MAX_BITCODE) { *status=LIMIT;return 0; }
            size_t length=((size_t)data[1]+16383)&~(size_t)16383;
            if(length>TOTAL_BYTES-b->bytes) { *status=LIMIT;return 0; }
            if(posix_memalign(&o->mapped,16384,length)) { *status=LIMIT;return 0; }
            memset(o->mapped,0,length);memcpy(o->mapped,(const void *)(uintptr_t)data[0],(size_t)data[1]);
            o->mapped_bytes=length;o->bitcode_bytes=(size_t)data[1];b->bytes+=length;
            if(b->bytes>b->stats.peak_bytes)b->stats.peak_bytes=b->bytes;
            *status=b->mapping.map(b->mapping.context,o->mapped,length,&o->guest);
            if(*status) { free(o->mapped);o->mapped=NULL;o->mapped_bytes=0;b->bytes-=length;return 0; }
            if(!o->guest || o->guest==(uint64_t)(uintptr_t)o->mapped) { *status=FAILED;return 0; }
        }
        uint64_t data[2]={o->guest,o->bitcode_bytes};return m->write(m->context,a[1],data,16);
    }
    // Normal, geometry and tessellation compilation share the tail ABI.
    unsigned shift=code==76 ? 0 : 1;
    ShaderObject *s=find(b,a[0],SHADER),*s2=shift ? find(b,a[1],SHADER) : NULL;
    if(!s || (shift && !s2)) { *status=HANDLE;return 0; }
    uint64_t bitcode=0,error=0;int32_t result=0;
    Output out[3]={{.address=a[3+shift],.bytes=8,.data=&bitcode},
        {.address=a[4+shift],.bytes=8,.data=&error},
        {.address=address+40+8*shift,.bytes=4,.data=&result}};
    if(!outputs_valid(m,out,3)) { *status=ACCESS;return 0; }
    char name[1024];size_t used=0;
    for(;used<sizeof(name);used++) {
        if(a[2+shift]>UINT64_MAX-used || !range(m,a[2+shift]+used,1,1)) { *status=ACCESS;return 0; }
        e=m->read(m->context,a[2+shift]+used,&name[used],1);if(e)return e;
        if(!name[used])break;
    }
    if(!used || used==sizeof(name)) { *status=BAD;return 0; }
    Argument args[MAX_ARGS]={0};e=arguments_copy(m,a[1+shift],args,status);
    ShaderObject *bc=NULL,*err=NULL;
    if(!e && !*status) {
        bc=reserve(b,BITCODE);err=reserve(b,ERROR);
        if(!bc || !err)*status=LIMIT;
    }
    if(!e && !*status) {
        uint64_t n[7]={0};n[0]=s->native;if(shift)n[1]=s2->native;
        n[1+shift]=a[1+shift] ? (uint64_t)(uintptr_t)args[0].words : 0;
        n[2+shift]=(uint64_t)(uintptr_t)name;n[3+shift]=(uint64_t)(uintptr_t)&bc->native;n[4+shift]=(uint64_t)(uintptr_t)&err->native;
        *status=invoke(b,code,n);result=(int32_t)n[5+shift];
        if(!*status && !result && !bc->native)*status=FAILED;
        bitcode=bc->native ? bc->id : 0;error=err->native ? err->id : 0;
        if(!*status)e=publish(m,out,3);
    }
    for(unsigned i=0;i<MAX_ARGS;i++)free(args[i].extra);
    if(bc && (e || *status || !bc->native))(void)discard(b,bc);
    if(err && (e || *status || !err->native))(void)discard(b,err);
    return e;
}

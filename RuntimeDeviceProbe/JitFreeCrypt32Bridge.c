// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeCrypt32Bridge.h"
#include <stdlib.h>
#include <string.h>
#include <stdatomic.h>
#define BAD_ARGUMENT 0xc000000dU
#define BAD_POINTER 0xc0000005U
#define BAD_HANDLE 0xc0000008U
#define NOT_READY 0xc0000135U
#define TOO_SMALL 0xc0000023U
#define NO_MEMORY 0xc0000017U
#define BAD_PROVIDER 0xc0000001U
#define LIMIT (1024U*1024U)
#define STORE_LIMIT 16
typedef struct { uint64_t blob,password,data_out,count_out; } OpenArgs;
typedef struct { uint32_t bytes,padding;uint64_t data; } Blob;
typedef struct { uint64_t data,buffer,size; } KeyArgs;
typedef struct { uint64_t data;uint32_t index,padding;uint64_t buffer,size; } CertArgs;
typedef struct { uint64_t buffer;uint32_t size,padding;uint64_t needed; } RootArgs;
_Static_assert(sizeof(OpenArgs)==32 && sizeof(Blob)==16 && sizeof(KeyArgs)==24 &&
    sizeof(CertArgs)==32 && sizeof(RootArgs)==24,"Original AMD64 Wine Crypt32 ABI");
struct PCJitFreeCrypt32Bridge {
    PCJitFreeCrypt32Provider provider;
    PCJitFreeCrypt32Stats stats;
    uint32_t attached,root_index;
    struct { uint64_t token,native; } stores[STORE_LIMIT];
};
static _Atomic uint64_t next_handle=UINT64_C(0x4352000000000001);
PCJitFreeCrypt32Bridge *pc_jf_crypt32_create(const PCJitFreeCrypt32Provider *p) {
    if(!p || !p->call || !p->root)return NULL;
    PCJitFreeCrypt32Bridge *b=calloc(1,sizeof(*b));if(b)b->provider=*p;return b;
}
PCJitFreeCrypt32Bridge *pc_jf_crypt32_create_peer(const PCJitFreeCrypt32Bridge *b) {
    return b ? pc_jf_crypt32_create(&b->provider) : NULL;
}
void pc_jf_crypt32_stats(const PCJitFreeCrypt32Bridge *b,PCJitFreeCrypt32Stats *s) {
    if(s) { if(b)*s=b->stats;else memset(s,0,sizeof(*s)); }
}
static uint32_t invoke(PCJitFreeCrypt32Bridge *b,uint32_t code,void *args,size_t bytes) {
    b->stats.native_calls++;return (uint32_t)b->provider.call(b->provider.context,code,args,bytes);
}
static void close_stores(PCJitFreeCrypt32Bridge *b) {
    for(unsigned i=0;i<STORE_LIMIT;i++)if(b->stores[i].token) {
        uint64_t native=b->stores[i].native;
        if(invoke(b,5,&native,8))b->stats.provider_failures++;
        memset(&b->stores[i],0,sizeof(b->stores[i]));
    }
    b->stats.stores=0;
}
void pc_jf_crypt32_destroy(PCJitFreeCrypt32Bridge *b) {
    if(!b)return;
    close_stores(b);
    if(b->attached && (int32_t)invoke(b,1,NULL,0)<0)b->stats.provider_failures++;
    free(b);
}
static int access_data(const PCJitFreeMetalGuestMemory *m,uint64_t a,size_t bytes,uint32_t flags) {
    return a && bytes && bytes<=UINT64_MAX-a && m->access(m->context,a,bytes,flags);
}
static int overlap(uint64_t a,size_t x,uint64_t b,size_t y) { return x && y && a<b+y && b<a+x; }
static int store_index(PCJitFreeCrypt32Bridge *b,uint64_t token) {
    for(unsigned i=0;i<STORE_LIMIT;i++)if(token && b->stores[i].token==token)return (int)i;
    return -1;
}
int32_t pc_jf_crypt32_call(PCJitFreeCrypt32Bridge *b,uint64_t token,uint32_t code,uint64_t arguments,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    if(!b || !m || !m->read || !m->write || !m->access || !status)return -1;
    b->stats.calls++;*status=0xc0000002U;
    if(token!=PC_JF_CRYPT32_MODULE_TOKEN || code>=7) { b->stats.unsupported_calls++;return 0; }
    if(code<2) {
        if(arguments) { *status=BAD_ARGUMENT;return 0; }
        if(code==0) {
            if(b->attached) { *status=BAD_ARGUMENT;return 0; }
            *status=invoke(b,0,NULL,0);
            if((int32_t)*status>=0)b->attached=1; // Wine's original returns TRUE (1).
        } else {
            if(!b->attached) { *status=NOT_READY;return 0; }
            close_stores(b);*status=invoke(b,1,NULL,0);b->attached=0;
        }
        return 0;
    }
    if(!b->attached) { *status=NOT_READY;return 0; }
    const size_t sizes[]={0,0,32,24,32,8,24};
    if(!access_data(m,arguments,sizes[code],PC_JF_METAL_READ))goto fault;
    uint8_t raw[32]={0};int32_t error=m->read(m->context,arguments,raw,sizes[code]);if(error)return error;
    if(code==2) {
        OpenArgs a;Blob blob;memcpy(&a,raw,sizeof(a));
        if(!access_data(m,a.blob,16,PC_JF_METAL_READ) ||
           !access_data(m,a.data_out,8,PC_JF_METAL_WRITE) || !access_data(m,a.count_out,4,PC_JF_METAL_WRITE))goto fault;
        if(overlap(a.data_out,8,a.count_out,4)) { *status=BAD_ARGUMENT;return 0; }
        if((error=m->read(m->context,a.blob,&blob,16)))return error;
        if(blob.bytes>LIMIT || (blob.bytes && !access_data(m,blob.data,blob.bytes,PC_JF_METAL_READ)))goto fault;
        uint16_t password[4096]={0};
        if(a.password) {
            unsigned i;
            for(i=0;i<4096;i++) {
                if((uint64_t)i*2>UINT64_MAX-a.password || !access_data(m,a.password+i*2,2,PC_JF_METAL_READ))goto fault;
                if((error=m->read(m->context,a.password+i*2,password+i,2)))return error;
                if(!password[i])break;
            }
            if(i==4096) { *status=BAD_ARGUMENT;return 0; }
        }
        unsigned slot;
        for(slot=0;slot<STORE_LIMIT && b->stores[slot].token;slot++);
        if(slot==STORE_LIMIT) { *status=NO_MEMORY;return 0; }
        uint8_t *data=calloc(1,blob.bytes ? blob.bytes : 1);
        if(!data) { *status=NO_MEMORY;return 0; }
        if(blob.bytes && (error=m->read(m->context,blob.data,data,blob.bytes))) { free(data);return error; }
        Blob nb={blob.bytes,0,(uint64_t)(uintptr_t)data};uint64_t native=0;uint32_t keys=0;
        OpenArgs na={(uint64_t)(uintptr_t)&nb,(uint64_t)(uintptr_t)(a.password ? password : NULL),
            (uint64_t)(uintptr_t)&native,(uint64_t)(uintptr_t)&keys};
        *status=invoke(b,2,&na,sizeof(na));free(data);
        if(!*status) {
            if(!native || keys>1) {
                if(native)invoke(b,5,&native,8);
                b->stats.provider_failures++;*status=BAD_PROVIDER;return 0;
            }
            uint64_t handle=atomic_fetch_add(&next_handle,1);
            if(!handle || handle==UINT64_MAX) { invoke(b,5,&native,8);*status=NO_MEMORY;return 0; }
            error=m->write(m->context,a.data_out,&handle,8);
            if(!error)error=m->write(m->context,a.count_out,&keys,4);
            if(error)invoke(b,5,&native,8);
            else { b->stores[slot].token=handle;b->stores[slot].native=native;b->stats.stores++; }
        }
        return error;
    }
    if(code==5) {
        uint64_t handle;memcpy(&handle,raw,8);int slot=store_index(b,handle);
        if(slot<0) { *status=BAD_HANDLE;return 0; }
        uint64_t native=b->stores[slot].native;*status=invoke(b,5,&native,8);
        if(!*status) { memset(&b->stores[slot],0,sizeof(b->stores[slot]));b->stats.stores--; }
        return 0;
    }
    uint64_t buffer,size_pointer;uint32_t capacity,index=0;int slot=-1;
    if(code==6) { RootArgs a;memcpy(&a,raw,sizeof(a));buffer=a.buffer;capacity=a.size;size_pointer=a.needed; }
    else {
        CertArgs a={0};
        if(code==3) { KeyArgs k;memcpy(&k,raw,sizeof(k));a.data=k.data;a.buffer=k.buffer;a.size=k.size; }
        else memcpy(&a,raw,sizeof(a));
        slot=store_index(b,a.data);if(slot<0) { *status=BAD_HANDLE;return 0; }
        buffer=a.buffer;size_pointer=a.size;index=a.index;capacity=0;
        if(!access_data(m,size_pointer,4,PC_JF_METAL_READ))goto fault;
        if((error=m->read(m->context,size_pointer,&capacity,4)))return error;
    }
    if(!access_data(m,size_pointer,4,PC_JF_METAL_WRITE) || capacity>LIMIT || (code==6 && capacity && !buffer) ||
       (buffer && capacity && !access_data(m,buffer,capacity,PC_JF_METAL_WRITE)))goto fault;
    if(buffer && overlap(buffer,capacity,size_pointer,4)) { *status=BAD_ARGUMENT;return 0; }
    uint32_t needed=0;
    if(code==6) { b->stats.native_calls++;*status=(uint32_t)b->provider.root(b->provider.context,b->root_index,NULL,0,&needed); }
    else {
        KeyArgs k={b->stores[slot].native,0,(uint64_t)(uintptr_t)&needed};
        CertArgs c={k.data,index,0,0,k.size};
        *status=invoke(b,code,code==3 ? (void *)&k : (void *)&c,sizes[code]);
    }
    if((code==6 && *status) || (code!=6 && *status!=TOO_SMALL))return 0;
    if(!needed || needed>LIMIT) { *status=BAD_PROVIDER;b->stats.provider_failures++;return 0; }
    if(!buffer || capacity<needed) {
        // Original root enumerator returns SUCCESS with the required size;
        // key/certificate queries return BUFFER_TOO_SMALL, without consuming.
        return m->write(m->context,size_pointer,&needed,4);
    }
    uint8_t *data=calloc(1,needed);if(!data) { *status=NO_MEMORY;return 0; }
    uint32_t size=needed;
    if(code==6) { b->stats.native_calls++;*status=(uint32_t)b->provider.root(b->provider.context,b->root_index,data,needed,&size); }
    else {
        KeyArgs k={b->stores[slot].native,(uint64_t)(uintptr_t)data,(uint64_t)(uintptr_t)&size};
        CertArgs c={k.data,index,0,k.buffer,k.size};
        *status=invoke(b,code,code==3 ? (void *)&k : (void *)&c,sizes[code]);
    }
    if(!*status) {
        if(size!=needed) { *status=BAD_PROVIDER;b->stats.provider_failures++; }
        else {
            error=m->write(m->context,buffer,data,needed);
            if(!error && code==6)error=m->write(m->context,size_pointer,&needed,4);
            if(!error && code==6)b->root_index++;
        }
    }
    free(data);return error;
fault:
    *status=BAD_POINTER;b->stats.rejected_pointers++;return 0;
}

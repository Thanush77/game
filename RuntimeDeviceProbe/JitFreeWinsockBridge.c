// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeWinsockBridge.h"
#include <arpa/inet.h>
#include <stdlib.h>
#include <string.h>
#define WSA_FAULT 10014U
#define WSA_UNSUPPORTED 10045U
#define WSA_NO_MEMORY 8U
#define INVALID_PARAMETER 0xc000000dU
#define PROVIDER_FAILURE 0xc0000001U
#define CAPACITY (64U*1024U)
struct PCJitFreeWinsockBridge { PCJitFreeWinsockProvider provider;PCJitFreeWinsockStats stats; };
typedef struct { uint64_t node,service,hints,info,size; } AddressArguments;
typedef struct { int32_t flags,family,type,protocol;uint64_t length,canonical,address,next; } AddressInfo;
typedef struct { uint64_t name;uint32_t size,padding; } HostnameArguments;
typedef struct { uint64_t address;int32_t length,padding;uint64_t host;uint32_t host_length,padding2;
    uint64_t service;uint32_t service_length;int32_t flags; } NameArguments;
_Static_assert(sizeof(AddressArguments)==40 && sizeof(AddressInfo)==48,"original Wine address ABI");
_Static_assert(sizeof(HostnameArguments)==16 && sizeof(NameArguments)==48,"original Wine name ABI");
PCJitFreeWinsockBridge *pc_jf_winsock_create(const PCJitFreeWinsockProvider *p) {
    if(!p || !p->call)return NULL;
    PCJitFreeWinsockBridge *b=calloc(1,sizeof(*b));if(b)b->provider=*p;return b;
}
PCJitFreeWinsockBridge *pc_jf_winsock_create_peer(const PCJitFreeWinsockBridge *source) {
    return source ? pc_jf_winsock_create(&source->provider) : NULL;
}
void pc_jf_winsock_destroy(PCJitFreeWinsockBridge *b) { free(b); }
void pc_jf_winsock_stats(const PCJitFreeWinsockBridge *b,PCJitFreeWinsockStats *stats) {
    if(stats) { if(b)*stats=b->stats;else memset(stats,0,sizeof(*stats)); }
}
static int allowed(const PCJitFreeMetalGuestMemory *m,uint64_t address,size_t bytes,uint32_t mode) {
    return address && bytes && bytes<=UINT64_MAX-address && m->access(m->context,address,bytes,mode);
}
static int overlap(uint64_t a,size_t n,uint64_t b,size_t k) { return n && k && a<b+k && b<a+n; }
static int32_t read_data(const PCJitFreeMetalGuestMemory *m,uint64_t a,void *out,size_t size) {
    return m->read(m->context,a,out,size);
}
static int32_t write_data(const PCJitFreeMetalGuestMemory *m,uint64_t a,const void *in,size_t size) {
    return m->write(m->context,a,in,size);
}
static int32_t string(const PCJitFreeMetalGuestMemory *m,uint64_t a,char *out,size_t size,uint32_t *status) {
    for(size_t i=0;i<size;i++) {
        if(i>UINT64_MAX-a || !allowed(m,a+i,1,PC_JF_METAL_READ)) { *status=WSA_FAULT;return 0; }
        int32_t e=read_data(m,a+i,out+i,1);if(e)return e;
        if(!out[i])return 0;
    }
    *status=WSA_FAULT;return 0;
}
static uint32_t native_call(PCJitFreeWinsockBridge *b,uint32_t code,void *p,size_t bytes) {
    b->stats.native_calls++;
    return (uint32_t)b->provider.call(b->provider.context,code,p,bytes);
}
// Validate every native pointer before translating it. Even the original
// provider cannot publish host addresses, a cyclic list or oversized data.
static int relocate_addresses(uint8_t *data,size_t size,uint64_t guest_base,size_t *used) {
    uint64_t host=(uint64_t)(uintptr_t)data;size_t offsets[128],count=0,at=0;*used=0;
    for(;;) {
        if(count==128 || at>size || sizeof(AddressInfo)>size-at)return 0;
        for(size_t i=0;i<count;i++)if(offsets[i]==at)return 0;
        offsets[count++]=at;AddressInfo info;memcpy(&info,data+at,sizeof(info));
        if((info.family!=2 && info.family!=23) || info.length!=(info.family==2 ? 16U : 28U) ||
           info.address<host || info.address-host>size || info.length>size-(info.address-host))return 0;
        if(info.canonical && (info.canonical<host || info.canonical-host>=size ||
           strnlen((const char *)data+(info.canonical-host),size-(info.canonical-host))==size-(info.canonical-host)))return 0;
        if(at+sizeof(info)>*used)*used=at+sizeof(info);
        size_t end=(size_t)(info.address-host+info.length);if(end>*used)*used=end;
        if(info.canonical) {
            end=(size_t)(info.canonical-host)+strlen((const char *)(uintptr_t)info.canonical)+1;
            if(end>*used)*used=end;
        }
        if(!info.next)break;
        if(info.next<host || info.next-host>=size)return 0;
        at=(size_t)(info.next-host);
    }
    for(size_t i=0;i<count;i++) {
        AddressInfo info;memcpy(&info,data+offsets[i],sizeof(info));
        info.address=guest_base+(info.address-host);
        if(info.canonical)info.canonical=guest_base+(info.canonical-host);
        if(info.next)info.next=guest_base+(info.next-host);
        memcpy(data+offsets[i],&info,sizeof(info));
    }
    return 1;
}
int32_t pc_jf_winsock_call(PCJitFreeWinsockBridge *b,uint64_t token,uint32_t code,uint64_t arguments,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    if(!b || !m || !m->access || !m->read || !m->write || !status)return -1;
    *status=WSA_UNSUPPORTED;b->stats.calls++;
    if(token!=PC_JF_WINSOCK_MODULE_TOKEN || code>=5)return 0;
    if(code==1 || code==2) { b->stats.unsupported_calls++;return 0; }
    size_t bytes=code==0 ? sizeof(AddressArguments) : code==3 ? sizeof(HostnameArguments) : sizeof(NameArguments);
    if(!allowed(m,arguments,bytes,PC_JF_METAL_READ))goto fault;
    int32_t error=0;
    if(code==3) {
        HostnameArguments a={0};if((error=read_data(m,arguments,&a,sizeof(a))))return error;
        if(!a.size || a.size>4096 || !allowed(m,a.name,a.size,PC_JF_METAL_WRITE))goto fault;
        char *name=calloc(1,a.size);if(!name) { *status=WSA_NO_MEMORY;return 0; }
        HostnameArguments native={(uint64_t)(uintptr_t)name,a.size,0};
        *status=native_call(b,code,&native,sizeof(native));
        if(!*status) {
            if(strnlen(name,a.size)==a.size) { *status=PROVIDER_FAILURE;b->stats.provider_failures++; }
            else error=write_data(m,a.name,name,a.size);
        }
        free(name);return error;
    }
    if(code==0) {
        AddressArguments a={0};if((error=read_data(m,arguments,&a,sizeof(a))))return error;
        if(!allowed(m,a.size,4,PC_JF_METAL_READ|PC_JF_METAL_WRITE))goto fault;
        uint32_t capacity=0;if((error=read_data(m,a.size,&capacity,4)))return error;
        if(capacity>CAPACITY || (!a.info && capacity) || (capacity && !allowed(m,a.info,capacity,PC_JF_METAL_WRITE)))goto fault;
        if(capacity && overlap(a.info,capacity,a.size,4)) { *status=INVALID_PARAMETER;return 0; }
        char node[1024]={0},service[256]={0};AddressInfo hints={0};
        if(a.node) { *status=0;if((error=string(m,a.node,node,sizeof(node),status)) || *status)return error; }
        if(a.service) { *status=0;if((error=string(m,a.service,service,sizeof(service),status)) || *status)return error; }
        if(a.hints) {
            if(!allowed(m,a.hints,sizeof(hints),PC_JF_METAL_READ))goto fault;
            if((error=read_data(m,a.hints,&hints,sizeof(hints))))return error;
            hints.length=hints.canonical=hints.address=hints.next=0;
        }
        uint8_t address[16];
        if((a.node && inet_pton(AF_INET,node,address)!=1 && inet_pton(AF_INET6,node,address)!=1) ||
           (!a.node && !a.service)) { *status=WSA_UNSUPPORTED;b->stats.unsupported_calls++;return 0; }
        for(size_t i=0;service[i];i++)if(service[i]<'0' || service[i]>'9') { *status=WSA_UNSUPPORTED;b->stats.unsupported_calls++;return 0; }
        // Numeric-only resolver flags prevent DNS, even when caller omitted
        // them for a literal address. No server or licence result is invented.
        hints.flags|=4|8;
        uint8_t *data=calloc(1,capacity ? capacity : 1);if(!data) { *status=WSA_NO_MEMORY;return 0; }
        uint32_t size=capacity;
        AddressArguments native={(uint64_t)(uintptr_t)(a.node ? node : NULL),
            (uint64_t)(uintptr_t)(a.service ? service : NULL),(uint64_t)(uintptr_t)&hints,
            (uint64_t)(uintptr_t)data,(uint64_t)(uintptr_t)&size};
        *status=native_call(b,code,&native,sizeof(native));
        if(!*status) {
            size_t used=0;
            if(size>capacity || !relocate_addresses(data,size,a.info,&used)) { *status=PROVIDER_FAILURE;b->stats.provider_failures++; }
            else if(used)error=write_data(m,a.info,data,used);
        }
        if(!error && (*status==0 || *status==122))error=write_data(m,a.size,&size,4);
        free(data);return error;
    }
    NameArguments a={0};if((error=read_data(m,arguments,&a,sizeof(a))))return error;
    if((a.length!=16 && a.length!=28) || !allowed(m,a.address,(size_t)a.length,PC_JF_METAL_READ) ||
       a.host_length>4096 || a.service_length>256 ||
       (a.host_length && !allowed(m,a.host,a.host_length,PC_JF_METAL_WRITE)) ||
       (a.service_length && !allowed(m,a.service,a.service_length,PC_JF_METAL_WRITE)))goto fault;
    if((a.host_length && !(a.flags&2)) || (a.service_length && !(a.flags&8))) {
        *status=WSA_UNSUPPORTED;b->stats.unsupported_calls++;return 0;
    }
    if(overlap(a.host,a.host_length,a.service,a.service_length)) { *status=INVALID_PARAMETER;return 0; }
    uint8_t addr[28]={0};if((error=read_data(m,a.address,addr,(size_t)a.length)))return error;
    uint16_t family=0;memcpy(&family,addr,2);
    if((family!=2 && family!=23) || a.length!=(family==2 ? 16 : 28)) { *status=10047;return 0; }
    char host[4096]={0},service[256]={0};NameArguments native=a;
    native.address=(uint64_t)(uintptr_t)addr;native.host=(uint64_t)(uintptr_t)(a.host_length ? host : NULL);
    native.service=(uint64_t)(uintptr_t)(a.service_length ? service : NULL);native.padding=native.padding2=0;
    *status=native_call(b,code,&native,sizeof(native));
    if(!*status) {
        if((a.host_length && strnlen(host,a.host_length)==a.host_length) ||
           (a.service_length && strnlen(service,a.service_length)==a.service_length)) {
            *status=PROVIDER_FAILURE;b->stats.provider_failures++;
        } else {
            if(a.host_length)error=write_data(m,a.host,host,a.host_length);
            if(!error && a.service_length)error=write_data(m,a.service,service,a.service_length);
        }
    }
    return error;
fault:
    *status=WSA_FAULT;b->stats.rejected_pointers++;return 0;
}

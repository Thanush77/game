// SPDX-License-Identifier: GPL-2.0-or-later
// Checked native/guest marshalling only; provider is a deterministic host mock.
#include "JitFreeWinsockBridge.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define BASE UINT64_C(0x40000000)
#define ARG (BASE+64)
typedef struct { uint8_t data[8192];unsigned calls,mode,read_failure,write_failure; } Fixture;
typedef struct { uint64_t node,service,hints,info,size; } Args;
typedef struct { int32_t flags,family,type,protocol;uint64_t length,canonical,address,next; } Info;
typedef struct { uint64_t address;int32_t length,padding;uint64_t host;uint32_t host_length,padding2;
    uint64_t service;uint32_t service_length;int32_t flags; } Name;
static unsigned checks;
static void check(int yes,const char *name) { if(!yes) { fprintf(stderr,"FAILED: %s\n",name);exit(1); }checks++; }
static int access(void *c,uint64_t a,size_t size,uint32_t mode) {
    (void)c;(void)mode;return a>=BASE && size<=8192 && a-BASE<=8192-size;
}
static int32_t read_data(void *c,uint64_t a,void *p,size_t n) {
    Fixture *f=c;if(f->read_failure)return 17;memcpy(p,f->data+(a-BASE),n);return 0;
}
static int32_t write_data(void *c,uint64_t a,const void *p,size_t n) {
    Fixture *f=c;if(f->write_failure)return 18;memcpy(f->data+(a-BASE),p,n);return 0;
}
static int32_t provider(void *c,uint32_t code,void *arguments,size_t bytes) {
    Fixture *f=c;f->calls++;
    if(f->mode==3)return 10022;
    if(code==3) {
        check(bytes==16,"exact native hostname arguments");uint64_t *p=arguments;
        uint32_t size=0;memcpy(&size,(uint8_t *)arguments+8,4);
        check(p[0]<BASE || p[0]>=BASE+8192,"guest hostname address never reaches native provider");
        if(size<11)return 10014;
        memcpy((void *)(uintptr_t)p[0],"probe-host",11);return 0;
    }
    if(code==4) {
        check(bytes==48,"exact native numeric name arguments");Name *a=arguments;
        check(a->flags==10 && a->length==16,"numeric name flags and address copied");
        memcpy((void *)(uintptr_t)a->host,"127.0.0.1",10);memcpy((void *)(uintptr_t)a->service,"80",3);return 0;
    }
    check(code==0 && bytes==40,"exact original address arguments");Args *a=arguments;
    check(!strcmp((const char *)(uintptr_t)a->node,"127.0.0.1") &&
        !strcmp((const char *)(uintptr_t)a->service,"80"),"native inputs are checked string snapshots");
    Info *h=(void *)(uintptr_t)a->hints;check((h->flags&12)==12 && !h->address && !h->next,"numeric policy and zero pointer hints");
    uint32_t *size=(void *)(uintptr_t)a->size;
    if(*size<80) { *size=80;return 122; }
    uint8_t *data=(void *)(uintptr_t)a->info;
    Info out={.family=2,.type=1,.protocol=6,.length=16,.address=a->info+48,.canonical=a->info+64};
    if(f->mode==1)out.address=0x123;
    if(f->mode==2)out.next=a->info;
    memcpy(data,&out,sizeof(out));uint16_t family=2;memcpy(data+48,&family,2);
    memcpy(data+64,"127.0.0.1",10);if(f->mode==4)*size+=1;return 0;
}
static uint32_t call(PCJitFreeWinsockBridge *b,Fixture *f,uint32_t code,uint64_t address,int32_t *error) {
    PCJitFreeMetalGuestMemory m={f,access,read_data,write_data};uint32_t status=0;
    *error=pc_jf_winsock_call(b,PC_JF_WINSOCK_MODULE_TOKEN,code,address,&m,&status);return status;
}
int main(void) {
    Fixture f={0};PCJitFreeWinsockProvider p={&f,provider};int32_t error;
    check(!pc_jf_winsock_create(NULL) && !pc_jf_winsock_create_peer(NULL),"missing capability rejects");
    PCJitFreeWinsockBridge *b=pc_jf_winsock_create(&p);check(b!=NULL,"bounded native Winsock bridge created");
    uint64_t host[2]={BASE+512,64};memcpy(f.data+64,host,16);
    check(call(b,&f,3,ARG,&error)==0 && !error && !strcmp((char *)f.data+512,"probe-host"),"actual provider hostname copied to guest");
    for(unsigned i=0;i<4;i++) {
        const uint64_t bad[]={0,UINT64_MAX-8,BASE+8190,BASE-1};unsigned before=f.calls;
        check(call(b,&f,3,bad[i],&error)==10014 && !error && f.calls==before,"bad outer argument rejected before native call");
    }
    host[0]=UINT64_MAX-8;memcpy(f.data+64,host,16);unsigned before=f.calls;
    check(call(b,&f,3,ARG,&error)==10014 && f.calls==before,"bad nested hostname output rejected");
    Args a={BASE+256,BASE+288,0,BASE+1024,BASE+320};strcpy((char *)f.data+256,"127.0.0.1");strcpy((char *)f.data+288,"80");
    uint32_t capacity=64;memcpy(f.data+320,&capacity,4);memcpy(f.data+64,&a,sizeof(a));
    check(call(b,&f,0,ARG,&error)==122 && !error,"original insufficient-buffer error preserved");
    memcpy(&capacity,f.data+320,4);check(capacity==80,"required resolver buffer size returned");
    capacity=128;memcpy(f.data+320,&capacity,4);memset(f.data+1024,0xa5,capacity);
    check(call(b,&f,0,ARG,&error)==0 && !error,"numeric original provider output marshalled");
    Info info;memcpy(&info,f.data+1024,sizeof(info));
    check(info.address==BASE+1072 && info.canonical==BASE+1088 && !info.next &&
        !strcmp((char *)f.data+1088,"127.0.0.1"),"native result pointers relocate to caller VM");
    check(f.data[1024+74]==0xa5 && f.data[1024+127]==0xa5,"unused caller output tail stays unchanged");
    for(unsigned mode=1;mode<=4;mode++) {
        f.mode=mode;memset(f.data+1024,0xa5,capacity);uint32_t status=call(b,&f,0,ARG,&error);
        check(status==(mode==3 ? 10022U : 0xc0000001U) && !error && f.data[1024]==0xa5,
            "bad native pointer cycles capacity and genuine provider errors never publish output");
    }
    f.mode=0;strcpy((char *)f.data+256,"example.invalid");before=f.calls;
    check(call(b,&f,0,ARG,&error)==10045 && f.calls==before,"offline policy never requests DNS");
    strcpy((char *)f.data+256,"127.0.0.1");a.size=a.info+4;memcpy(f.data+64,&a,sizeof(a));memcpy(f.data+1028,&capacity,4);before=f.calls;
    check(call(b,&f,0,ARG,&error)==0xc000000dU && f.calls==before,"overlapping independent outputs reject");
    a.size=BASE+320;memcpy(f.data+64,&a,sizeof(a));f.read_failure=1;
    check(call(b,&f,0,ARG,&error)==10045 && error==17,"real guest read backend failure propagated");f.read_failure=0;
    f.write_failure=1;check(call(b,&f,0,ARG,&error)==0 && error==18,"real guest write backend failure propagated");f.write_failure=0;
    before=f.calls;check(call(b,&f,1,ARG,&error)==10045 && call(b,&f,2,ARG,&error)==10045 && f.calls==before,"unsupported reverse and host lookups remain explicit");
    Name name={BASE+256,16,0,BASE+512,64,0,BASE+640,16,10};uint8_t addr[16]={2,0,0,80,127,0,0,1};
    memcpy(f.data+256,addr,16);memcpy(f.data+64,&name,sizeof(name));
    check(call(b,&f,4,ARG,&error)==0 && !error && !strcmp((char *)f.data+512,"127.0.0.1") &&
        !strcmp((char *)f.data+640,"80"),"numeric reverse formatting copies both checked outputs");
    name.flags=0;memcpy(f.data+64,&name,sizeof(name));before=f.calls;
    check(call(b,&f,4,ARG,&error)==10045 && f.calls==before,"nonnumeric reverse lookup cannot reach native resolver");
    PCJitFreeWinsockStats source,after,child;pc_jf_winsock_stats(b,&source);
    PCJitFreeWinsockBridge *peer=pc_jf_winsock_create_peer(b);check(peer!=NULL,"independent child bridge created");
    pc_jf_winsock_stats(peer,&child);check(!child.calls && !child.native_calls,"child does not inherit counters");
    host[0]=BASE+512;memcpy(f.data+64,host,16);
    check(call(peer,&f,3,ARG,&error)==0,"child calls native provider independently");
    pc_jf_winsock_stats(b,&after);check(!memcmp(&source,&after,sizeof(source)),"child does not change parent stats");
    pc_jf_winsock_destroy(b);check(call(peer,&f,3,ARG,&error)==0,"child survives source bridge destruction");pc_jf_winsock_destroy(peer);
    printf("{\"passed\":true,\"checks\":%u,\"provider\":\"host mock\",\"dnsRequested\":false,\"gtaStartupQualified\":false}\n",checks);return 0;
}

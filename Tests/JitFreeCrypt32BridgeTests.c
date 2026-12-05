// SPDX-License-Identifier: GPL-2.0-or-later
// Host boundary/ownership tests, not a GTA startup or real crypto qualification.
#include "JitFreeCrypt32Bridge.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define BASE UINT64_C(0x40000000)
#define ARG (BASE+64)
#define SMALL 0xc0000023U
typedef struct { uint8_t data[8192];unsigned calls[7],root_calls,mode,read_error,write_error,live; } Fixture;
typedef struct { uint64_t blob,password,out,count; } Open;
typedef struct { uint32_t size,padding;uint64_t data; } Blob;
typedef struct { uint64_t handle,buffer,size; } Key;
typedef struct { uint64_t handle;uint32_t index,padding;uint64_t buffer,size; } Cert;
typedef struct { uint64_t buffer;uint32_t size,padding;uint64_t needed; } Root;
static unsigned checks;
static void check(int condition,const char *text) {
    if(!condition) { fprintf(stderr,"FAILED %s\n",text);exit(1); }checks++;
}
static int allowed(void *c,uint64_t a,size_t bytes,uint32_t mode) {
    (void)c;(void)mode;return a>=BASE && bytes<=8192 && a-BASE<=8192-bytes;
}
static int32_t read_data(void *c,uint64_t a,void *p,size_t n) {
    Fixture *f=c;if(f->read_error)return 17;memcpy(p,f->data+(a-BASE),n);return 0;
}
static int32_t write_data(void *c,uint64_t a,const void *p,size_t n) {
    Fixture *f=c;if(f->write_error)return 18;memcpy(f->data+(a-BASE),p,n);return 0;
}
static int32_t provider(void *context,uint32_t code,void *args,size_t bytes) {
    Fixture *f=context;f->calls[code]++;
    if(f->mode==1)return (int32_t)0xc000000dU;
    if(code<2) { check(!args && !bytes,"native lifecycle null ABI");return code ? 0 : 1; }
    if(code==2) {
        Open *a=args;Blob *b=(void *)(uintptr_t)a->blob;uint16_t *password=(void *)(uintptr_t)a->password;
        check(bytes==32 && b->size==4 && !memcmp((void *)(uintptr_t)b->data,"PFX!",4),"snapshot native PFX bytes");
        check(password && password[0]=='x' && !password[1],"bounded UTF16 password snapshot");
        uint64_t *out=(void *)(uintptr_t)a->out;unsigned *keys=(void *)(uintptr_t)a->count;
        *out=(uint64_t)(uintptr_t)malloc(1);*keys=f->mode==2 ? 2 : 1;f->live++;return 0;
    }
    if(code==5) { check(bytes==8,"native close ABI");free((void *)(uintptr_t)*(uint64_t *)args);f->live--;return 0; }
    uint64_t buffer,size;
    if(code==3) { Key *a=args;check(bytes==24 && a->handle>BASE+8192,"private native key store");buffer=a->buffer;size=a->size; }
    else { Cert *a=args;check(code==4 && bytes==32 && a->index==0,"native certificate index ABI");buffer=a->buffer;size=a->size; }
    uint32_t *capacity=(void *)(uintptr_t)size;
    if(!buffer || *capacity<4) { *capacity=4;return (int32_t)SMALL; }
    memcpy((void *)(uintptr_t)buffer,"DER!",4);
    if(f->mode==3)*capacity=5;
    return 0;
}
static int32_t root(void *context,uint32_t index,void *buffer,uint32_t size,uint32_t *needed) {
    Fixture *f=context;f->root_calls++;
    if(index>=2)return (int32_t)0x8000001aU;
    *needed=4;
    if(buffer && size>=4)memcpy(buffer,index ? "CA02" : "CA01",4);
    return 0;
}
static uint32_t call(PCJitFreeCrypt32Bridge *b,Fixture *f,uint32_t code,uint64_t arg,int32_t *error) {
    PCJitFreeMetalGuestMemory m={f,allowed,read_data,write_data};uint32_t status;
    *error=pc_jf_crypt32_call(b,PC_JF_CRYPT32_MODULE_TOKEN,code,arg,&m,&status);return status;
}
static uint64_t open_store(PCJitFreeCrypt32Bridge *b,Fixture *f) {
    Open a={BASE+128,BASE+256,BASE+320,BASE+336};Blob blob={4,0,BASE+512};uint16_t password[]={'x',0};
    memcpy(f->data+64,&a,sizeof(a));memcpy(f->data+128,&blob,sizeof(blob));memcpy(f->data+512,"PFX!",4);
    memcpy(f->data+256,password,sizeof(password));int32_t error;
    check(call(b,f,2,ARG,&error)==0 && !error,"native store opened");uint64_t h;memcpy(&h,f->data+320,8);return h;
}
// Fake original table isolates provider reference ownership and its
// consumptive-root replay from cryptographic behavior (tested on the phone).
static unsigned attaches,detaches,native_root_index;
static int32_t attach(void *p) { check(!p,"original attach null");attaches++;return 1; }
static int32_t detach(void *p) { check(!p,"original detach null");detaches++;return 0; }
static int32_t unused(void *p) { (void)p;return (int32_t)0xc0000002U; }
static int32_t consumptive_root(void *p) {
    Root *a=p;if(native_root_index==2)return (int32_t)0x8000001aU;
    uint32_t *needed=(void *)(uintptr_t)a->needed;*needed=4;
    if(a->size>=4) { memcpy((void *)(uintptr_t)a->buffer,native_root_index ? "CA02" : "CA01",4);native_root_index++; }
    return 0;
}
int32_t (*const crypt32_unix_call_funcs[7])(void *)={attach,detach,unused,unused,unused,unused,consumptive_root};
int main(void) {
    Fixture f={0};PCJitFreeCrypt32Provider p={&f,provider,root};int32_t error;
    check(!pc_jf_crypt32_create(NULL),"missing provider rejects");
    PCJitFreeCrypt32Bridge *b=pc_jf_crypt32_create(&p);check(b!=NULL,"bridge allocation");
    check(call(b,&f,2,ARG,&error)==0xc0000135U,"no use before attach");
    check(call(b,&f,0,0,&error)==1 && !error,"original TRUE lifecycle preserved");
    check(call(b,&f,0,0,&error)==0xc000000dU,"duplicate attach rejects without another native ref");
    Open bad={BASE+128,0,BASE+320,BASE+324};memcpy(f.data+64,&bad,sizeof(bad));
    check(call(b,&f,2,ARG,&error)==0xc000000dU && !f.calls[2],"overlapping independent store outputs reject");
    uint64_t h=open_store(b,&f);check(h && h!=*(uint64_t *)(void *)(f.data+128),"guest opaque store");
    PCJitFreeCrypt32Bridge *peer=pc_jf_crypt32_create_peer(b);check(peer!=NULL,"fresh peer");
    check(call(peer,&f,0,0,&error)==1,"peer independent attach");
    memcpy(f.data+64,&h,8);unsigned closes=f.calls[5];
    check(call(peer,&f,5,ARG,&error)==0xc0000008U && f.calls[5]==closes,"cross-child store handle rejects");
    uint64_t peer_h=open_store(peer,&f);check(peer_h!=h,"unique peer handles");
    Key key={h,BASE+1024,BASE+352};uint32_t size=2;memcpy(f.data+64,&key,sizeof(key));memcpy(f.data+352,&size,4);
    check(call(b,&f,3,ARG,&error)==SMALL && !error,"insufficient key buffer propagated");
    memcpy(&size,f.data+352,4);check(size==4,"required key size copied");
    size=16;memcpy(f.data+352,&size,4);memset(f.data+1024,0xa5,16);
    check(call(b,&f,3,ARG,&error)==0 && !memcmp(f.data+1024,"DER!",4),"native serialized key copied");
    check(f.data[1028]==0xa5 && f.data[1039]==0xa5 && !memcmp(f.data+352,&size,4),"key tail and original capacity preserved");
    Cert cert={h,0,0,BASE+1024,BASE+352};memcpy(f.data+64,&cert,sizeof(cert));
    check(call(b,&f,4,ARG,&error)==0 && !error,"certificate marshalled");
    f.mode=3;memset(f.data+1024,0xa5,16);
    check(call(b,&f,4,ARG,&error)==0xc0000001U && f.data[1024]==0xa5,"bad provider extent rejected");f.mode=0;
    Root r={BASE+1024,2,0,BASE+352};memcpy(f.data+64,&r,sizeof(r));
    check(call(b,&f,6,ARG,&error)==0,"root insufficient capacity uses original success+size");
    r.size=16;memcpy(f.data+64,&r,sizeof(r));
    check(call(b,&f,6,ARG,&error)==0 && !memcmp(f.data+1024,"CA01",4),"root query does not consume");
    check(call(peer,&f,6,ARG,&error)==0 && !memcmp(f.data+1024,"CA01",4),"peer gets original first root");
    check(call(b,&f,6,ARG,&error)==0 && !memcmp(f.data+1024,"CA02",4),"next parent root");
    check(call(b,&f,6,ARG,&error)==0x8000001aU,"actual root exhaustion");
    for(unsigned code=2;code<=6;code++) {
        const uint64_t bad[]={0,BASE-1,BASE+8190,UINT64_MAX-7};
        for(unsigned i=0;i<4;i++)check(call(b,&f,code,bad[i],&error)==0xc0000005U && !error,"invalid outer pointers reject");
    }
    key.size=key.buffer;memcpy(f.data+64,&key,sizeof(key));size=16;memcpy(f.data+1024,&size,4);
    check(call(b,&f,3,ARG,&error)==0xc000000dU,"overlapping output size rejects");
    key.size=BASE+352;memcpy(f.data+64,&key,sizeof(key));f.read_error=1;
    check(call(b,&f,3,ARG,&error)==0xc0000002U && error==17,"backend read error survives");f.read_error=0;
    f.write_error=1;check(call(b,&f,3,ARG,&error)==0 && error==18,"backend write error survives");f.write_error=0;
    memcpy(f.data+64,&h,8);check(call(b,&f,5,ARG,&error)==0,"close parent store");
    check(call(b,&f,5,ARG,&error)==0xc0000008U,"stale handle rejects");
    pc_jf_crypt32_destroy(b);check(f.live==1,"parent teardown preserves peer store");
    memcpy(f.data+64,&peer_h,8);check(call(peer,&f,5,ARG,&error)==0,"peer survives parent teardown");pc_jf_crypt32_destroy(peer);
    check(!f.live && f.calls[0]==2 && f.calls[1]==2,"all stores and lifecycle refs balanced");
    b=pc_jf_crypt32_create(&p);check(call(b,&f,0,0,&error)==1,"error case attachment");
    f.mode=2;
    Open a={BASE+128,BASE+256,BASE+320,BASE+336};memcpy(f.data+64,&a,sizeof(a));
    check(call(b,&f,2,ARG,&error)==0xc0000001U && !f.live,"invalid native store result closed without publishing");
    f.mode=1;memset(f.data+320,0xa5,16);
    check(call(b,&f,2,ARG,&error)==0xc000000dU && f.data[320]==0xa5 && !f.live,"genuine crypto failure preserves caller output");
    f.mode=0;pc_jf_crypt32_destroy(b);
    // Native shared backend: multiple guest DLL attaches initialize once, and
    // the last detach cleans up. Root replay survives global native consumption.
    p=pc_jf_crypt32_ios_provider();b=pc_jf_crypt32_create(&p);peer=pc_jf_crypt32_create_peer(b);
    check(call(b,&f,0,0,&error)==1 && call(peer,&f,0,0,&error)==1 && attaches==1,"shared original backend initialized once");
    r.size=16;memcpy(f.data+64,&r,sizeof(r));
    check(call(b,&f,6,ARG,&error)==0 && !memcmp(f.data+1024,"CA01",4),"real consumptive root captured");
    check(call(peer,&f,6,ARG,&error)==0 && !memcmp(f.data+1024,"CA01",4) && native_root_index==1,"native root replay private cursor");
    pc_jf_crypt32_destroy(b);check(detaches==0,"one child cannot detach peer backend");
    check(call(peer,&f,6,ARG,&error)==0 && !memcmp(f.data+1024,"CA02",4),"peer enumerates after parent gone");
    pc_jf_crypt32_destroy(peer);check(detaches==1,"last owner deinitializes original backend");
    b=pc_jf_crypt32_create(&p);check(call(b,&f,0,0,&error)==1 && attaches==2,"fresh session initializes backend again");
    check(call(b,&f,6,ARG,&error)==0 && !memcmp(f.data+1024,"CA01",4),"fresh session has immutable original root snapshot");
    pc_jf_crypt32_destroy(b);check(detaches==2,"fresh session balances backend");
    printf("{\"passed\":true,\"checks\":%u,\"cryptoProvider\":\"host mock\",\"gtaStartupQualified\":false}\n",checks);
}

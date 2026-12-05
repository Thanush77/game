// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeNativeDigest.h"
#include <string.h>
#define ACCESS UINT32_C(0xc0000005)
#define LIMIT UINT32_C(0xc000009a)
#define UNSUPPORTED UINT32_C(0xc0000002)
#define READ 1u
#define WRITE 2u
// Guest input is copied through the checked read callback in bounded chunks;
// no guest page is borrowed.
#define CHUNK 16384u
typedef struct { uint32_t h[5];uint64_t bytes;uint8_t tail[64];unsigned used; } Sha1;

static uint32_t rol(uint32_t x,unsigned n) { return x<<n|x>>(32-n); }
static uint32_t be32(const uint8_t *p) { return (uint32_t)p[0]<<24|(uint32_t)p[1]<<16|(uint32_t)p[2]<<8|p[3]; }
static void blocks(uint32_t h[5],const uint8_t *p,size_t count) {
    for(;count;count--,p+=64) {
        uint32_t w[80],a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],t;unsigned i=0;
        for(;i<16;i++)w[i]=be32(p+4*i);
        for(;i<80;i++)w[i]=rol(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);
        for(i=0;i<20;i++) { t=rol(a,5)+((b&c)|(~b&d))+e+0x5a827999u+w[i];e=d;d=c;c=rol(b,30);b=a;a=t; }
        for(;i<40;i++) { t=rol(a,5)+(b^c^d)+e+0x6ed9eba1u+w[i];e=d;d=c;c=rol(b,30);b=a;a=t; }
        for(;i<60;i++) { t=rol(a,5)+((b&c)|(b&d)|(c&d))+e+0x8f1bbcdcu+w[i];e=d;d=c;c=rol(b,30);b=a;a=t; }
        for(;i<80;i++) { t=rol(a,5)+(b^c^d)+e+0xca62c1d6u+w[i];e=d;d=c;c=rol(b,30);b=a;a=t; }
        h[0]+=a;h[1]+=b;h[2]+=c;h[3]+=d;h[4]+=e;
    }
}
static void begin(Sha1 *s) {
    static const uint32_t initial[5]={0x67452301u,0xefcdab89u,0x98badcfeu,0x10325476u,0xc3d2e1f0u};
    memcpy(s->h,initial,sizeof(initial));s->bytes=0;s->used=0;
}
static void update(Sha1 *s,const uint8_t *p,size_t n) {
    s->bytes+=n;
    if(s->used) {
        size_t take=64-s->used<n ? 64-s->used : n;
        memcpy(s->tail+s->used,p,take);s->used+=(unsigned)take;p+=take;n-=take;
        if(s->used<64)return;
        blocks(s->h,s->tail,1);s->used=0;
    }
    blocks(s->h,p,n/64);p+=n/64*64;n%=64;
    if(n)memcpy(s->tail,p,n);
    s->used=(unsigned)n;
}
static void finish(Sha1 *s,uint8_t digest[20]) {
    uint64_t bits=s->bytes*8;uint8_t pad[64]={0x80},length[8];
    update(s,pad,(s->used<56 ? 56 : 120)-s->used);
    for(unsigned i=0;i<8;i++)length[i]=(uint8_t)(bits>>(56-8*i));
    update(s,length,8);
    for(unsigned i=0;i<20;i++)digest[i]=(uint8_t)(s->h[i/4]>>(24-8*(i%4)));
}
void pc_jf_sha1(const void *data,size_t bytes,uint8_t digest[20]) {
    Sha1 s;begin(&s);
    if(bytes)update(&s,data,bytes);
    finish(&s,digest);
}

size_t pc_jf_digest_argument_bytes(uint32_t code) {
    return code==PC_JF_DIGEST_SHA1_CODE ? PC_JF_DIGEST_SHA1_ARGUMENT_BYTES : 0;
}
static int range(const PCJitFreeMetalGuestMemory *m,uint64_t p,uint64_t n,uint32_t permission) {
    return !n || (p && p<=UINT64_MAX-n && n<=SIZE_MAX && m->access(m->context,p,(size_t)n,permission));
}
static int32_t fail(uint32_t *status,uint32_t value,PCJitFreeDigestStats *stats) {
    *status=value;if(stats)stats->failures++;return 0;
}
int32_t pc_jf_digest_call(uint32_t code,uint64_t arguments,const PCJitFreeMetalGuestMemory *m,uint32_t *status,
                          PCJitFreeDigestStats *stats) {
    if(!status || !m || !m->access || !m->read || !m->write)return -1;
    *status=0;
    if(code!=PC_JF_DIGEST_SHA1_CODE)return fail(status,UNSUPPORTED,stats);
    uint64_t a[3];
    if(!range(m,arguments,sizeof(a),READ))return fail(status,ACCESS,stats);
    int32_t error=m->read(m->context,arguments,a,sizeof(a));if(error)return error;
    if(a[1]>PC_JF_DIGEST_INPUT_LIMIT)return fail(status,LIMIT,stats);
    if(!range(m,a[0],a[1],READ) || !range(m,a[2],20,WRITE))return fail(status,ACCESS,stats);
    Sha1 s;uint8_t chunk[CHUNK],digest[20];begin(&s);
    for(uint64_t done=0;done<a[1];) {
        size_t n=a[1]-done<CHUNK ? (size_t)(a[1]-done) : CHUNK;
        if((error=m->read(m->context,a[0]+done,chunk,n)))return error;
        update(&s,chunk,n);done+=n;
    }
    finish(&s,digest);
    if((error=m->write(m->context,a[2],digest,sizeof(digest))))return error;
    if(stats) { stats->calls++;stats->bytes+=a[1]; }
    return 0;
}

// SPDX-License-Identifier: GPL-2.0-or-later
// winemetal Unix call 141 (native SHA-1 for DXMT shader keys). Checks FIPS 180
// vectors, CommonCrypto as an independent oracle over every length class and
// chunk boundary, and the guest-memory contract: range checks before any copy,
// one output write after the whole input, unchanged memory on every failure,
// and callback errors returned unchanged. Authored inputs only; no game data.
#include "JitFreeNativeDigest.h"
#include <CommonCrypto/CommonDigest.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define BASE UINT64_C(0x500000000)
#define PAGE 4096u
#define PAGES 4200u
static unsigned checks;
#define T(x) do { checks++; if(!(x)) { fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#x); exit(1); } } while(0)

typedef struct {
    uint8_t *bytes;uint8_t permission[PAGES];
    int32_t read_error,write_error;uint64_t fail_read_at;
    unsigned reads,writes;size_t largest_read;
} Guest;
static int contains(uint64_t p,size_t n) { return p>=BASE && n<=(uint64_t)PAGES*PAGE && p-BASE<=(uint64_t)PAGES*PAGE-n; }
static int g_access(void *c,uint64_t p,size_t n,uint32_t want) {
    Guest *g=c;if(!n)return 1;
    if(!contains(p,n))return 0;
    for(uint64_t page=(p-BASE)/PAGE;page<=(p-BASE+n-1)/PAGE;page++)
        if((g->permission[page]&want)!=want)return 0;
    return 1;
}
static int32_t g_read(void *c,uint64_t p,void *out,size_t n) {
    Guest *g=c;g->reads++;if(n>g->largest_read)g->largest_read=n;
    if(g->read_error && (!g->fail_read_at || (p<=g->fail_read_at && g->fail_read_at<p+n)))return g->read_error;
    if(!contains(p,n))return 7;
    memcpy(out,g->bytes+(p-BASE),n);return 0;
}
static int32_t g_write(void *c,uint64_t p,const void *in,size_t n) {
    Guest *g=c;g->writes++;
    if(g->write_error)return g->write_error;
    if(!contains(p,n))return 7;
    memcpy(g->bytes+(p-BASE),in,n);return 0;
}
static Guest guest;
static PCJitFreeMetalGuestMemory memory={&guest,g_access,g_read,g_write};
static void reset(void) {
    memset(guest.bytes,0xa5,(size_t)PAGES*PAGE);memset(guest.permission,3,sizeof(guest.permission));
    guest.read_error=guest.write_error=0;guest.fail_read_at=0;guest.reads=guest.writes=0;guest.largest_read=0;
}
static void put_args(uint64_t at,uint64_t data,uint64_t bytes,uint64_t out) {
    uint64_t a[3]={data,bytes,out};memcpy(guest.bytes+(at-BASE),a,sizeof(a));
}
static void oracle(const void *p,size_t n,uint8_t out[20]) {
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
    CC_SHA1(p,(CC_LONG)n,out);
#pragma clang diagnostic pop
}
static uint64_t seed=0x243f6a8885a308d3ULL;
static uint64_t rnd(void) { seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;return seed; }
static void hex(const char *text,uint8_t out[20]) { for(unsigned i=0;i<20;i++)sscanf(text+2*i,"%2hhx",&out[i]); }

#define ARGS (BASE+16)
#define OUT (BASE+64)
#define DATA (BASE+2*PAGE)
// Runs call 141 on [DATA+offset, +n) and compares with CommonCrypto.
static void via_call(size_t offset,size_t n) {
    for(size_t i=0;i<n;i++)guest.bytes[DATA-BASE+offset+i]=(uint8_t)rnd();
    put_args(ARGS,DATA+offset,n,OUT);
    uint8_t before[64];memcpy(before,guest.bytes,64);
    uint32_t status=1;PCJitFreeDigestStats stats={0};
    T(pc_jf_digest_call(141,ARGS,&memory,&status,&stats)==0);T(status==0);
    T(stats.calls==1 && stats.bytes==n && !stats.failures);
    uint8_t want[20],direct[20];oracle(guest.bytes+(DATA-BASE)+offset,n,want);
    T(!memcmp(guest.bytes+(OUT-BASE),want,20));
    pc_jf_sha1(guest.bytes+(DATA-BASE)+offset,n,direct);T(!memcmp(direct,want,20));
    T(!memcmp(guest.bytes,before,64));        // arguments and bytes before OUT unchanged
    T(guest.writes==1 && guest.largest_read<=16384);
}
// A failing call must leave all guest memory unchanged.
static void unchanged_after(uint32_t code,uint32_t want_status,int32_t want_error) {
    uint8_t *copy=malloc((size_t)PAGES*PAGE);memcpy(copy,guest.bytes,(size_t)PAGES*PAGE);
    uint32_t status=0;PCJitFreeDigestStats stats={0};
    int32_t error=pc_jf_digest_call(code,ARGS,&memory,&status,&stats);
    T(error==want_error);
    if(!want_error) { T(status==want_status);T(stats.failures==1 && !stats.calls); }
    T(!memcmp(copy,guest.bytes,(size_t)PAGES*PAGE));
    free(copy);
}

int main(void) {
    guest.bytes=malloc((size_t)PAGES*PAGE);reset();
    // FIPS 180-2 appendix A vectors and the empty message.
    static const struct { const char *text;const char *digest;unsigned repeat; } vectors[]={
        {"","da39a3ee5e6b4b0d3255bfef95601890afd80709",1},
        {"abc","a9993e364706816aba3e25717850c26c9cd0d89d",1},
        {"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq","84983e441c3bd26ebaae4aa1f95129e5e54670f1",1},
        {"a","34aa973cd4c4daa4f61eeb2bdbad27316534016f",1000000},
    };
    for(unsigned v=0;v<4;v++) {
        size_t unit=strlen(vectors[v].text),n=unit*vectors[v].repeat;
        uint8_t *p=malloc(n+1),want[20],got[20];
        for(unsigned r=0;r<vectors[v].repeat;r++)memcpy(p+r*unit,vectors[v].text,unit);
        hex(vectors[v].digest,want);pc_jf_sha1(p,n,got);T(!memcmp(got,want,20));
        if(n<=(PAGES-4)*PAGE) {
            reset();memcpy(guest.bytes+(DATA-BASE),p,n);put_args(ARGS,n ? DATA : 0,n,OUT);
            uint32_t status=1;T(!pc_jf_digest_call(141,ARGS,&memory,&status,NULL) && !status);
            T(!memcmp(guest.bytes+(OUT-BASE),want,20));
        }
        free(p);
    }
    // Every length around the padding and block edges, every alignment, and
    // lengths around the 16 KiB read chunk, then random DXBC-sized inputs.
    reset();
    for(size_t n=0;n<=300;n++)for(size_t offset=0;offset<8;offset++) { guest.writes=0;via_call(offset,n); }
    static const size_t edges[]={16383,16384,16385,32767,32768,32769,49152+55,49152+56,49152+64};
    for(unsigned i=0;i<sizeof(edges)/sizeof(*edges);i++) { guest.writes=0;via_call(3,edges[i]); }
    for(unsigned i=0;i<400;i++) { guest.writes=0;via_call(rnd()%64,(size_t)(rnd()%200000)); }
    guest.writes=0;via_call(0,PC_JF_DIGEST_INPUT_LIMIT);   // exactly the limit, 1024 chunks
    // Size limit: rejected before any input byte is read.
    reset();put_args(ARGS,DATA,PC_JF_DIGEST_INPUT_LIMIT+1ull,OUT);
    guest.reads=0;unchanged_after(141,0xc000009a,0);T(guest.reads==1);
    // Wrong code, unreadable arguments, input and output ranges.
    reset();put_args(ARGS,DATA,100,OUT);unchanged_after(140,0xc0000002,0);
    unchanged_after(142,0xc0000002,0);T(pc_jf_digest_argument_bytes(141)==24 && !pc_jf_digest_argument_bytes(140));
    guest.permission[0]=0;unchanged_after(141,0xc0000005,0);guest.permission[0]=3;
    put_args(ARGS,DATA+PAGE-10,100,OUT);guest.permission[3]=0;unchanged_after(141,0xc0000005,0);guest.permission[3]=3;
    put_args(ARGS,DATA,100,OUT);guest.permission[0]=1;
    // Output page read-only: the arguments still read, nothing is written.
    unchanged_after(141,0xc0000005,0);guest.permission[0]=3;
    put_args(ARGS,0,100,OUT);unchanged_after(141,0xc0000005,0);
    put_args(ARGS,UINT64_MAX-50,100,OUT);unchanged_after(141,0xc0000005,0);
    put_args(ARGS,DATA,100,UINT64_MAX-10);unchanged_after(141,0xc0000005,0);
    put_args(ARGS,DATA,100,0);unchanged_after(141,0xc0000005,0);
    put_args(ARGS,DATA,(PAGES+1ull)*PAGE,OUT);unchanged_after(141,0xc000009a,0);
    // Callback errors are returned unchanged, with no write.
    put_args(ARGS,DATA,40000,OUT);guest.read_error=11;guest.fail_read_at=DATA+39999;guest.writes=0;
    unchanged_after(141,0,11);T(!guest.writes);guest.read_error=0;guest.fail_read_at=0;
    guest.read_error=12;unchanged_after(141,0,12);guest.read_error=0;    // argument read
    guest.write_error=13;unchanged_after(141,0,13);guest.write_error=0;
    // Host programming errors.
    uint32_t status=0;PCJitFreeMetalGuestMemory broken=memory;broken.write=NULL;
    T(pc_jf_digest_call(141,ARGS,NULL,&status,NULL)==-1);
    T(pc_jf_digest_call(141,ARGS,&memory,NULL,NULL)==-1);
    T(pc_jf_digest_call(141,ARGS,&broken,&status,NULL)==-1);
    // The output may overlap the input: the input is fully read first.
    reset();for(unsigned i=0;i<1000;i++)guest.bytes[DATA-BASE+i]=(uint8_t)rnd();
    uint8_t want[20];oracle(guest.bytes+(DATA-BASE),1000,want);
    put_args(ARGS,DATA,1000,DATA+5);T(!pc_jf_digest_call(141,ARGS,&memory,&status,NULL) && !status);
    T(!memcmp(guest.bytes+(DATA-BASE)+5,want,20));
    printf("native digest tests passed: %u checks\n",checks);
    free(guest.bytes);return 0;
}

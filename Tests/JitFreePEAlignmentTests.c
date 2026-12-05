// SPDX-License-Identifier: GPL-2.0-or-later
// Reader-only PE mapping tests. Synthetic malformed inputs are temporary
// files; original Wine/GTA files are opened read-only and never rewritten.
#include "JitFreePEImage.h"
#include <CommonCrypto/CommonDigest.h>
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define INVALID_IMAGE UINT32_C(0xc000007b)
#define NOT_SUPPORTED UINT32_C(0xc00000bb)
#define IO_ERROR UINT32_C(0xc0000185)
#define BLOB_BYTES 0x2200U
#define PE 0x80U
#define OPTIONAL (PE+24U)
#define TABLE (OPTIONAL+240U)
#define DECLARED 0x2800U
static unsigned checks, accepted, rejected, real_images;

static void check(bool yes,const char *name) {
    if(!yes) { fprintf(stderr,"FAILED: %s\n",name);exit(1); }checks++;
}
static uint32_t u32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static void p16(uint8_t *p,uint16_t value) { memcpy(p,&value,2); }
static void p32(uint8_t *p,uint32_t value) { memcpy(p,&value,4); }
static void p64(uint8_t *p,uint64_t value) { memcpy(p,&value,8); }
static void fixture(uint8_t *p) {
    memset(p,0,BLOB_BYTES);p[0]='M';p[1]='Z';p32(p+0x3c,PE);
    memcpy(p+PE,"PE\0\0",4);p16(p+PE+4,0x8664);p16(p+PE+6,1);
    p16(p+PE+20,240);p16(p+PE+22,0x22);
    uint8_t *o=p+OPTIONAL;p16(o,0x20b);p32(o+16,0x1000);
    p64(o+24,UINT64_C(0x140000000));p32(o+32,0x1000);p32(o+36,0x200);
    p16(o+40,6);p16(o+48,6);p32(o+56,DECLARED);p32(o+60,0x200);
    p16(o+68,3);p64(o+72,0x100000);p64(o+80,0x1000);p32(o+108,16);
    uint8_t *s=p+TABLE;memcpy(s,".text",5);p32(s+8,0x1800);p32(s+12,0x1000);
    p32(s+16,0x400);p32(s+20,0x200);p32(s+36,UINT32_C(0xe0000020));
    for(unsigned i=0x200;i<BLOB_BYTES;i++)p[i]=(uint8_t)(i*29U+17U);
    p[0x200]=0xc3;
}
static uint32_t read_blob(const uint8_t *p,size_t physical,uint64_t reported,PCJitFreePEImage **out) {
    char path[]="/tmp/pc-jf-pe-alignment-XXXXXX";
    int fd=mkstemp(path);check(fd>=0,"create isolated synthetic input");
    check(unlink(path)==0,"unlink temporary synthetic input");
    size_t written=0;
    while(written<physical) {
        ssize_t n=write(fd,p+written,physical-written);
        if(n<0&&errno==EINTR)continue;
        check(n>0,"write complete synthetic input");written+=(size_t)n;
    }
    uint32_t status=pc_jf_pe_read(fd,reported,out);
    check(close(fd)==0,"close temporary reader input");return status;
}
static void accept_blob(const uint8_t *p,size_t physical,uint32_t declared) {
    PCJitFreePEImage *image=NULL;
    check(read_blob(p,physical,physical,&image)==0&&image,"non-page declaration accepted");
    uint32_t mapped=(declared+4095U)&~4095U;
    check(image->metadata.declared_size==declared,"metadata retains raw SizeOfImage");
    check(image->metadata.size==mapped,"mapping extent rounded to complete page");
    check(u32(image->bytes+OPTIONAL+56)==declared,"mapped SizeOfImage header unchanged");
    check(!memcmp(image->bytes,p,0x200),"complete original headers preserved");
    uint32_t raw_bytes=u32(p+TABLE+16);
    check(!memcmp(image->bytes+0x1000,p+0x200,raw_bytes),"complete raw section bytes preserved");
    for(uint32_t i=0x1000+raw_bytes;i<declared;i++)check(image->bytes[i]==0,"virtual section tail contains zero");
    for(uint32_t i=declared;i<mapped;i++)check(image->bytes[i]==0,"mapping padding contains zero");
    check(image->metadata.sections[0].offset==0x1000&&image->metadata.sections[0].size==0x2000,
          "section mapping includes complete final page");
    pc_jf_pe_destroy(image);accepted++;
}
static void reject_blob(const uint8_t *p,size_t physical,uint64_t reported,uint32_t expected,
                        const char *name) {
    PCJitFreePEImage *image=(PCJitFreePEImage *)(uintptr_t)1;
    check(read_blob(p,physical,reported,&image)==expected,name);
    check(image==NULL,"rejected image produces no owned snapshot");rejected++;
}
static bool hash_file(int fd,uint64_t bytes,uint8_t digest[CC_SHA256_DIGEST_LENGTH]) {
    CC_SHA256_CTX ctx;if(!CC_SHA256_Init(&ctx))return false;
    uint8_t buffer[65536];uint64_t offset=0;
    while(offset<bytes) {
        size_t count=bytes-offset>sizeof(buffer)?sizeof(buffer):(size_t)(bytes-offset);
        ssize_t n=pread(fd,buffer,count,(off_t)offset);
        if(n<0&&errno==EINTR)continue;
        if(n<=0||!CC_SHA256_Update(&ctx,buffer,(CC_LONG)n))return false;
        offset+=(uint64_t)n;
    }
    return CC_SHA256_Final(digest,&ctx)!=0;
}
static void original(const char *path,bool gta) {
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);struct stat before,after;
    check(fd>=0&&!fstat(fd,&before)&&S_ISREG(before.st_mode),"open original PE read-only");
    uint8_t digest_before[32],digest_after[32];
    check(hash_file(fd,(uint64_t)before.st_size,digest_before),"hash original before reader");
    PCJitFreePEImage *image=NULL;
    check(pc_jf_pe_read(fd,(uint64_t)before.st_size,&image)==0&&image,"read original Windows PE unchanged");
    uint32_t pe=u32(image->bytes+0x3c),declared=u32(image->bytes+pe+24+56);
    check(image->metadata.declared_size==declared,"real PE declaration retained");
    check(image->metadata.size==((declared+4095U)&~4095U),"real PE mapping rounds SizeOfImage");
    for(uint32_t i=declared;i<image->metadata.size;i++)check(image->bytes[i]==0,"real PE tail mapping zero");
    if(gta) {
        check(declared==UINT32_C(0x3c95800),"actual GTA V declaration matches unchanged installation");
        check(image->metadata.size==UINT32_C(0x3c96000),"GTA page-rounded mapping exact");
    }
    check(hash_file(fd,(uint64_t)before.st_size,digest_after)&&!fstat(fd,&after),"hash original after reader");
    check(before.st_size==after.st_size&&before.st_ino==after.st_ino&&before.st_dev==after.st_dev&&
          !memcmp(digest_before,digest_after,32),"original file identity and every raw byte unchanged");
    check(close(fd)==0,"close original PE read-only");pc_jf_pe_destroy(image);real_images++;
}
int main(int argc,char **argv) {
    if(argc<2||argc>3) { fprintf(stderr,"usage: pe-alignment-tests original-amd64-ntdll.dll [unchanged-GTA5.exe]\n");return 2; }
    uint8_t p[BLOB_BYTES];fixture(p);accept_blob(p,0x600,DECLARED);
    fixture(p);p32(p+TABLE+16,0x1800);accept_blob(p,0x1a00,DECLARED);
    fixture(p);p32(p+TABLE+8,0);p32(p+TABLE+16,0x1800);accept_blob(p,0x1a00,DECLARED);
    fixture(p);p32(p+OPTIONAL+56,0x3000);accept_blob(p,0x600,0x3000);
    fixture(p);p32(p+OPTIONAL+112+11*8,DECLARED-16);p32(p+OPTIONAL+116+11*8,16);
    accept_blob(p,0x600,DECLARED);
    fixture(p);p32(p+TABLE+8,0x1801);reject_blob(p,0x600,0x600,INVALID_IMAGE,"virtual extent beyond declaration rejected");
    fixture(p);p32(p+TABLE+16,0x1a00);reject_blob(p,0x1c00,0x1c00,INVALID_IMAGE,"raw extent beyond declaration rejected");
    fixture(p);p32(p+TABLE+12,DECLARED);reject_blob(p,0x600,0x600,INVALID_IMAGE,"section outside declaration rejected");
    fixture(p);p32(p+OPTIONAL+16,DECLARED);reject_blob(p,0x600,0x600,INVALID_IMAGE,"entry in mapped padding rejected");
    fixture(p);p32(p+OPTIONAL+112,DECLARED);p32(p+OPTIONAL+116,1);
    reject_blob(p,0x600,0x600,INVALID_IMAGE,"directory in mapped padding rejected");
    fixture(p);p32(p+OPTIONAL+112,DECLARED-16);p32(p+OPTIONAL+116,32);
    reject_blob(p,0x600,0x600,INVALID_IMAGE,"directory crossing declared end rejected");
    fixture(p);p32(p+OPTIONAL+112,UINT32_MAX-7);p32(p+OPTIONAL+116,32);
    reject_blob(p,0x600,0x600,INVALID_IMAGE,"overflowing directory range rejected");
    fixture(p);p32(p+OPTIONAL+56,UINT32_C(0x10000001));
    reject_blob(p,0x600,0x600,INVALID_IMAGE,"maximum image plus rounding byte rejected");
    fixture(p);p32(p+OPTIONAL+56,UINT32_MAX);
    reject_blob(p,0x600,0x600,INVALID_IMAGE,"mapping rounding overflow rejected");
    fixture(p);p32(p+OPTIONAL+56,0);
    reject_blob(p,0x600,0x600,INVALID_IMAGE,"zero declaration rejected");
    fixture(p);p64(p+OPTIONAL+24,UINT64_C(0x00007fffffff0000));
    reject_blob(p,0x600,0x600,INVALID_IMAGE,"preferred mapping address limit rejected");
    fixture(p);reject_blob(p,0x5ff,0x5ff,INVALID_IMAGE,"declared raw bytes truncated rejected");
    fixture(p);reject_blob(p,0x5ff,0x600,IO_ERROR,"unexpected EOF despite reported file length rejected");
    fixture(p);p32(p+TABLE+8,UINT32_MAX);
    reject_blob(p,0x600,0x600,INVALID_IMAGE,"section mapping extent overflow rejected");
    fixture(p);p16(p+PE+4,0xaa64);
    reject_blob(p,0x600,0x600,NOT_SUPPORTED,"ARM64 PE excluded from AMD64 reader");
    fixture(p);p32(p+OPTIONAL+112+10*8,0x1100);p32(p+OPTIONAL+116+10*8,208);
    p32(p+0x300,208);p64(p+0x300+200,UINT64_C(0x140001300));
    reject_blob(p,0x600,0x600,NOT_SUPPORTED,"CHPE hybrid remains excluded");
    fixture(p);p32(p+OPTIONAL+112+14*8,0x1100);p32(p+OPTIONAL+116+14*8,72);
    reject_blob(p,0x600,0x600,NOT_SUPPORTED,"CLR integration remains excluded");
    original(argv[1],false);if(argc==3)original(argv[2],true);
    printf("{\"passed\":true,\"checks\":%u,\"syntheticAccepted\":%u,\"syntheticRejected\":%u,"
           "\"originalImages\":%u,\"gtaExecuted\":false,\"standaloneGta60SecondsQualified\":false,"
           "\"scope\":\"PE reader declaration versus mapping bounds only\"}\n",checks,accepted,rejected,real_images);
    return 0;
}

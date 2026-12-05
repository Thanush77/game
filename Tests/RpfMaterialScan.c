/* SPDX-License-Identifier: GPL-3.0-or-later
 * Read-only fingerprint locator for offline archive interoperability.
 * Outputs offsets, never key/table bytes; does not execute or patch the input.
 */
#include <CommonCrypto/CommonDigest.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

typedef struct { unsigned char digest[20]; uint32_t id; } Target;
static int compare(const void *a,const void *b) { return memcmp(((const Target *)a)->digest,((const Target *)b)->digest,20); }
static uint32_t le32(const unsigned char *p) {
    return (uint32_t)p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}
int main(int argc,char **argv) {
    if(argc!=3)return 2;
    int input=open(argv[1],O_RDONLY|O_NOFOLLOW),manifest=open(argv[2],O_RDONLY|O_NOFOLLOW);
    struct stat before,after,meta;
    if(input<0 || manifest<0 || fstat(input,&before) || fstat(manifest,&meta) ||
       !S_ISREG(before.st_mode) || before.st_size<1 || before.st_size>134217728 ||
       !S_ISREG(meta.st_mode) || meta.st_size<12 || meta.st_size>32768)return 3;
    unsigned char *data=mmap(NULL,(size_t)before.st_size,PROT_READ,MAP_PRIVATE,input,0);
    unsigned char *spec=mmap(NULL,(size_t)meta.st_size,PROT_READ,MAP_PRIVATE,manifest,0);
    if(data==MAP_FAILED || spec==MAP_FAILED || memcmp(spec,"JNRS",4))return 4;
    uint32_t groups=le32(spec+4);size_t cursor=8;
    if(groups<1 || groups>8)return 5;
    for(uint32_t group=0;group<groups;group++) {
        if(cursor+8>(size_t)meta.st_size)return 6;
        uint32_t width=le32(spec+cursor),count=le32(spec+cursor+4);cursor+=8;
        if(width<1 || width>4096 || count<1 || count>512 || cursor+(size_t)count*24>(size_t)meta.st_size)return 7;
        Target targets[512];
        for(uint32_t i=0;i<count;i++) {
            targets[i].id=le32(spec+cursor);memcpy(targets[i].digest,spec+cursor+4,20);cursor+=24;
        }
        qsort(targets,count,sizeof(Target),compare);
        for(size_t offset=0;width<=(size_t)before.st_size && offset<=(size_t)before.st_size-width;offset+=8) {
            Target needle={0};
            /* SHA1 is used only to match the upstream format fingerprints.
             * Original-input integrity is separately bound with SHA-256. */
            CC_SHA1(data+offset,(CC_LONG)width,needle.digest);
            const Target *match=bsearch(&needle,targets,count,sizeof(Target),compare);
            if(match)printf("%u %u %zu\n",width,match->id,offset);
        }
    }
    if(cursor!=(size_t)meta.st_size || fstat(input,&after) || before.st_dev!=after.st_dev ||
       before.st_ino!=after.st_ino || before.st_size!=after.st_size ||
       before.st_mtimespec.tv_sec!=after.st_mtimespec.tv_sec || before.st_mtimespec.tv_nsec!=after.st_mtimespec.tv_nsec ||
       before.st_ctimespec.tv_sec!=after.st_ctimespec.tv_sec || before.st_ctimespec.tv_nsec!=after.st_ctimespec.tv_nsec)return 8;
    munmap(data,(size_t)before.st_size);munmap(spec,(size_t)meta.st_size);close(input);close(manifest);
    return 0;
}

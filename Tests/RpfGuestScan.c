/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "RpfGuestScan.h"
#include <CommonCrypto/CommonDigest.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

typedef struct { uint8_t digest[20];uint32_t id;unsigned matched; } Target;
typedef struct { uint32_t width,count;Target targets[512];uint64_t readable,denied; } Group;
typedef struct { uint32_t group,id;uint64_t address; } Match;
static uint32_t little(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}
static int order(const void *a,const void *b) {return memcmp(((const Target *)a)->digest,((const Target *)b)->digest,20);}
static double clock_seconds(void) {
    struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))return -1;
    return (double)t.tv_sec+(double)t.tv_nsec/1e9;
}
int jn_rpf_guest_scan(void *context,JNRpfReadOnly read,uint64_t base,size_t bytes,
                      const char *spec_path,const char *output,unsigned seconds) {
    if(!read || !spec_path || !output || !bytes || bytes>134217728 || base>UINT64_MAX-bytes ||
       (base&7) || !seconds || seconds>120)return 0;
    int fd=open(spec_path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);struct stat info;
    if(fd<0)return 0;
    if(fstat(fd,&info) || !S_ISREG(info.st_mode) || info.st_size<16 || info.st_size>32768) {close(fd);return 0;}
    uint8_t spec[32768];size_t used=0,total=(size_t)info.st_size;
    while(used<total) {
        ssize_t count=pread(fd,spec+used,total-used,(off_t)used);
        if(count<=0) {close(fd);return 0;}used+=(size_t)count;
    }
    close(fd);
    if(memcmp(spec,"JNRS",4))return 0;
    unsigned group_count=little(spec+4);size_t cursor=8;
    if(!group_count || group_count>8)return 0;
    Group *groups=calloc(group_count,sizeof(*groups));Match *matches=calloc(4096,sizeof(*matches));
    if(!groups || !matches) {free(groups);free(matches);return 0;}
    int valid=1;
    for(unsigned g=0;g<group_count;g++) {
        if(cursor+8>total) {valid=0;break;}
        Group *group=groups+g;group->width=little(spec+cursor);group->count=little(spec+cursor+4);cursor+=8;
        if(!group->width || group->width>4096 || !group->count || group->count>512 || cursor+(size_t)group->count*24>total) {valid=0;break;}
        for(unsigned i=0;i<group->count;i++) {
            Target *target=group->targets+i;target->id=little(spec+cursor);memcpy(target->digest,spec+cursor+4,20);cursor+=24;
            for(unsigned j=0;j<i;j++)if(group->targets[j].id==target->id)valid=0;
        }
        qsort(group->targets,group->count,sizeof(Target),order);
    }
    if(cursor!=total)valid=0;
    if(!valid) {free(groups);free(matches);return 0;}
    double began=clock_seconds();unsigned timed_out=0,truncated=0,count=0;
    if(began<0) {free(groups);free(matches);return 0;}
    for(unsigned g=0;g<group_count && !timed_out;g++) {
        Group *group=groups+g;
        for(size_t offset=0;group->width<=bytes && offset<=bytes-group->width;offset+=8) {
            if(!(offset&32767)) {
                double now=clock_seconds();
                if(now<0 || now-began>=seconds) {timed_out=1;break;}
            }
            const uint8_t *data=read(context,base+offset,group->width);
            if(!data) {group->denied++;continue;}
            group->readable++;Target target={0};
            CC_SHA1(data,(CC_LONG)group->width,target.digest);
            const Target *found=bsearch(&target,group->targets,group->count,sizeof(Target),order);
            if(found) {
                size_t first=(size_t)(found-group->targets);
                while(first && !order(group->targets+first-1,&target))first--;
                for(size_t i=first;i<group->count && !order(group->targets+i,&target);i++) {
                    Target *alias=group->targets+i;
                    if(alias->matched)continue;
                    alias->matched=1;
                    if(count<4096)matches[count++]=(Match){g,alias->id,base+offset};else truncated=1;
                }
            }
        }
    }
    double elapsed=clock_seconds()-began;
    fd=open(output,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
    if(fd<0) {free(groups);free(matches);return 0;}
    FILE *out=fdopen(fd,"w");if(!out) {close(fd);free(groups);free(matches);return 0;}
    fprintf(out,"{\"schema\":\"jsnow.rpf-guest-fingerprints/1\",\"base\":\"0x%llx\",\"imageBytes\":%zu,\"alignmentBytes\":8,\"elapsedSeconds\":%.9f,\"timeBoundReached\":%s,\"matchesTruncated\":%s,\"keyBytesWritten\":false,\"groups\":[",
        (unsigned long long)base,bytes,elapsed,timed_out ? "true":"false",truncated ? "true":"false");
    for(unsigned g=0;g<group_count;g++) {
        Group *group=groups+g;
        fprintf(out,"%s{\"width\":%u,\"targets\":%u,\"readableWindows\":%llu,\"deniedWindows\":%llu,\"matches\":[",g ? ",":"",group->width,group->count,
            (unsigned long long)group->readable,(unsigned long long)group->denied);
        unsigned emitted=0;
        for(unsigned i=0;i<count;i++)if(matches[i].group==g) {
            fprintf(out,"%s{\"index\":%u,\"address\":\"0x%llx\"}",emitted++ ? ",":"",matches[i].id,(unsigned long long)matches[i].address);
        }
        fprintf(out,"]}");
    }
    fprintf(out,"]}\n");int okay=!ferror(out);if(fclose(out))okay=0;
    free(groups);free(matches);return okay;
}

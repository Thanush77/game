// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JF_PROCESS_TEST_SUPPORT_H
#define PC_JF_PROCESS_TEST_SUPPORT_H
#include "JitFreeProcessLifecycle.h"
#include "JitFreeSession.h"
#include "JitFreePEImage.h"
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
extern int32_t NtQueryPerformanceCounter(int64_t *,int64_t *);
extern int32_t NtQuerySystemTime(int64_t *);
static unsigned checks;
static void require(int condition,const char *label) {
    if(!condition) { fprintf(stderr,"FAILED: %s\n",label);exit(1); }
    checks++;
}
static uint16_t u16(const uint8_t *p) { uint16_t v;memcpy(&v,p,2);return v; }
static uint32_t u32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static uint8_t *read_file(const char *path,size_t *size) {
    struct stat st;int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    require(fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_size>0 && st.st_size<16*1024*1024,"open bounded original fixture data");
    *size=(size_t)st.st_size;uint8_t *bytes=malloc(*size);require(bytes!=NULL,"allocate fixture input");
    size_t at=0;
    while(at<*size) { ssize_t got=read(fd,bytes+at,*size-at);require(got>0,"read original fixture bytes");at+=(size_t)got; }
    close(fd);return bytes;
}
static PCJitFreePEImage *load_image(const char *root,const char *relative) {
    char path[4096];require(snprintf(path,sizeof(path),"%s/%s",root,relative)<(int)sizeof(path),"bounded fixture path");
    size_t size=0;uint8_t *bytes=read_file(path,&size);free(bytes);
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);require(fd>=0,"open original PE");
    PCJitFreePEImage *image=NULL;uint32_t status=pc_jf_pe_read(fd,size,&image);close(fd);
    require(!status && image,"parse actual original PE mapping");return image;
}
static uint32_t symbol(PCJitFreePEImage *image,const char *name) {
    uint32_t pe=u32(image->bytes+0x3c),rva=u32(image->bytes+pe+24+112);
    require(rva && rva<=image->metadata.size-40,"original export directory");
    const uint8_t *e=image->bytes+rva;
    uint32_t count=u32(e+24),names=u32(e+32),ordinals=u32(e+36),functions=u32(e+28);
    require(count<65536 && names<=image->metadata.size-count*4 && ordinals<=image->metadata.size-count*2,"bounded original export tables");
    for(uint32_t i=0;i<count;i++) {
        uint32_t n=u32(image->bytes+names+i*4);
        require(n<image->metadata.size,"bounded export name");
        if(!strcmp((const char *)image->bytes+n,name))return u32(image->bytes+functions+u16(image->bytes+ordinals+i*2)*4);
    }
    require(0,"required original export present");return 0;
}
static uint32_t guest_word(PCJitFreeProcess *process,uint64_t address) {
    uint32_t value=0;
    require(pc_jf_process_read(process,address,&value,sizeof(value))==PC_JF_OK,"read checked live guest state");return value;
}
static void wait_for_wake(uint64_t wake,uint64_t deadline) {
    uint64_t now=pc_jf_process_monotonic_us();
    if(now>=deadline)return;
    uint64_t delay=wake>now ? wake-now : 1000;
    if(delay>1000)delay=1000;
    if(delay>deadline-now)delay=deadline-now;
    struct timespec pause={0,(long)(delay*1000)};
    nanosleep(&pause,NULL);
}
#endif

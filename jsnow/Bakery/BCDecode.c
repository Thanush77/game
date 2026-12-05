// SPDX-License-Identifier: GPL-3.0-or-later
// Bounded Mac-only adapter; bcdec is retained unmodified under its MIT option.
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#define BCDEC_IMPLEMENTATION
#include "bcdec.h"

static int fail(const char *reason) { fprintf(stderr,"bcdecode: %s\n",reason); return 2; }
static unsigned dimension(const char *s) {
    char *end = NULL; errno = 0; unsigned long v = strtoul(s,&end,10);
    return !errno && s[0] && end && !*end && v>0 && v<=4096 ? (unsigned)v : 0;
}
int main(int argc,char **argv) {
    if (argc!=6) return fail("usage: bcdecode BC1|BC2|BC3|BC7 width height input.blocks output.rgba");
    unsigned w=dimension(argv[2]),h=dimension(argv[3]);
    uint16_t endian=1;
    if (!w || !h || *(const unsigned char *)&endian!=1) return fail("dimensions or host byte order");
    int mode=!strcmp(argv[1],"BC1")?1:!strcmp(argv[1],"BC2")?2:!strcmp(argv[1],"BC3")?3:!strcmp(argv[1],"BC7")?7:0;
    if (!mode) return fail("unsupported format");
    size_t stride=mode==1?8:16,bw=(w+3)/4,bh=(h+3)/4,bytes=bw*bh*stride,size=(size_t)w*h*4;
    int fd=open(argv[4],O_RDONLY|O_NOFOLLOW|O_NONBLOCK);struct stat st;
    if (fd<0) return fail("input open");
    if (fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_size!=(off_t)bytes) {close(fd);return fail("input byte count/type");}
    unsigned char *input=malloc(bytes),*rgba=malloc(size);
    if (!input || !rgba) {free(input);free(rgba);close(fd);return fail("allocation");}
    size_t at=0;
    while (at<bytes) {ssize_t n=read(fd,input+at,bytes-at);if(n<=0){free(input);free(rgba);close(fd);return fail("short input");}at+=(size_t)n;}
    close(fd);
    for (size_t by=0;by<bh;by++) for (size_t bx=0;bx<bw;bx++) {
        uint64_t block[2]={0,0}; _Alignas(uint32_t) unsigned char pixels[64];
        memcpy(block,input+(by*bw+bx)*stride,stride);
        if (mode==1) bcdec_bc1(block,pixels,16);
        else if (mode==2) bcdec_bc2(block,pixels,16);
        else if (mode==3) bcdec_bc3(block,pixels,16);
        // Direct3D specifies all-zero RGBA for reserved BC7 mode8. bcdec
        // implements that documented behavior; zero-filled blocks are retained.
        else bcdec_bc7(block,pixels,16);
        for (unsigned y=0;y<4 && by*4+y<h;y++) for (unsigned x=0;x<4 && bx*4+x<w;x++)
            memcpy(rgba+((by*4+y)*w+bx*4+x)*4,pixels+(y*4+x)*4,4);
    }
    free(input);
    fd=open(argv[5],O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
    if (fd<0) {free(rgba);return fail("output must be a new regular file");}
    at=0;
    while (at<size) {ssize_t n=write(fd,rgba+at,size-at);if(n<=0){close(fd);free(rgba);return fail("output write");}at+=(size_t)n;}
    free(rgba);if(close(fd))return fail("output close");return 0;
}

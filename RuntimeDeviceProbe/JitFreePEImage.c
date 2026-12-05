// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreePEImage.h"
#include <errno.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define PAGE 4096U
#define INVALID_IMAGE 0xc000007bU
#define NOT_SUPPORTED 0xc00000bbU
#define NO_MEMORY 0xc0000017U
#define IO_ERROR 0xc0000185U
#define MAX_IMAGE (256*1024*1024U)
static uint16_t u16(const uint8_t *p) { uint16_t v;memcpy(&v,p,2);return v; }
static uint32_t u32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static uint64_t u64(const uint8_t *p) { uint64_t v;memcpy(&v,p,8);return v; }
static int power(uint32_t v) { return v && !(v&(v-1)); }
static uint32_t read_at(int fd,void *out,size_t count,uint64_t offset) {
    size_t done=0;
    while (done<count) {
        ssize_t n=pread(fd,(uint8_t *)out+done,count-done,(off_t)(offset+done));
        if (n<0 && errno==EINTR) continue;
        if (n<=0) return IO_ERROR;
        done+=(size_t)n;
    }
    return 0;
}
int pc_jf_pe_access(const PCJitFreePEMetadata *m,uint64_t offset,size_t bytes,uint32_t permissions) {
    if (!m || !bytes || offset>=m->size || bytes>m->size-offset) return 0;
    uint64_t end=offset+bytes,cursor=offset;
    while (cursor<end) {
        uint64_t next=cursor;
        if (cursor<m->headers && (permissions&~1U)==0) next=m->headers;
        for (uint32_t i=0;i<m->section_count;i++) {
            const PCJitFreeSection *s=&m->sections[i];
            if (cursor>=s->offset && cursor-s->offset<s->size &&
                (s->protection&permissions)==permissions) { next=(uint64_t)s->offset+s->size;break; }
        }
        if (next==cursor) return 0;
        cursor=next<end ? next : end;
    }
    return 1;
}
void pc_jf_pe_destroy(PCJitFreePEImage *image) {
    if (image) { free(image->bytes);free(image); }
}
uint32_t pc_jf_pe_read(int fd,uint64_t file_bytes,PCJitFreePEImage **out) {
    if (!out) return INVALID_IMAGE;
    *out=NULL;
    if (fd<0 || file_bytes<64 || file_bytes>512*1024*1024ULL) return INVALID_IMAGE;
    uint8_t dos[64],nt[24],optional[4096];uint32_t status=read_at(fd,dos,64,0);
    if (status) return status;
    uint32_t pe=u32(dos+0x3c);
    if (dos[0]!='M' || dos[1]!='Z' || pe<64 || pe>1024*1024 || pe>file_bytes-24) return INVALID_IMAGE;
    if ((status=read_at(fd,nt,24,pe))) return status;
    uint16_t count=u16(nt+6),optional_bytes=u16(nt+20),machine=u16(nt+4),flags=u16(nt+22);
    if (memcmp(nt,"PE\0\0",4) || !count || count>96 || optional_bytes<112 || optional_bytes>sizeof(optional) ||
        (uint64_t)pe+24+optional_bytes+(uint64_t)count*40>file_bytes || !(flags&2)) return INVALID_IMAGE;
    if (machine!=0x8664) return NOT_SUPPORTED;
    if ((status=read_at(fd,optional,optional_bytes,(uint64_t)pe+24))) return status;
    if (u16(optional)!=0x20b) return NOT_SUPPORTED;
    uint32_t image_size=u32(optional+56),headers=u32(optional+60),alignment=u32(optional+32),file_alignment=u32(optional+36);
    uint32_t directories=u32(optional+108),entry=u32(optional+16);uint64_t preferred=u64(optional+24);
    if (!image_size || image_size>MAX_IMAGE || !headers || headers>1024*1024 ||
        headers>file_bytes || headers>image_size ||
        !power(alignment) || alignment<PAGE || alignment>65536 || !power(file_alignment) ||
        file_alignment<512 || file_alignment>65536 || alignment<file_alignment || headers%file_alignment ||
        (uint64_t)pe+24+optional_bytes+(uint64_t)count*40>headers ||
        directories>16 || 112+(uint64_t)directories*8>optional_bytes || entry>=image_size ||
        !preferred || preferred%65536 || preferred>0x00007fffffff0000ULL-image_size) return INVALID_IMAGE;
    // Wine allocates ROUND_SIZE(0, SizeOfImage, page_mask). Some executable
    // producers declare the exact last-section extent instead of its page
    // ceiling. Keep the input header unchanged and validate raw/virtual ranges
    // against that declaration before granting the final zero-filled page.
    uint32_t declared_size=image_size;
    image_size=(image_size+PAGE-1)&~(PAGE-1);
    if (image_size>MAX_IMAGE || preferred>0x00007fffffff0000ULL-image_size) return INVALID_IMAGE;
    uint32_t rounded_headers=(headers+PAGE-1)&~(PAGE-1);
    if (rounded_headers>image_size) return INVALID_IMAGE;
    PCJitFreePEImage *image=calloc(1,sizeof(*image));
    if (!image) return NO_MEMORY;
    PCJitFreePEMetadata *m=&image->metadata;
    *m=(PCJitFreePEMetadata){.preferred_base=preferred,.size=image_size,.declared_size=declared_size,.headers=rounded_headers,
        .entry_rva=entry,.stack_reserve=u64(optional+72),.stack_commit=u64(optional+80),
        .file_size=(uint32_t)file_bytes,.checksum=u32(optional+64),.subsystem=u16(optional+68),
        .loader_flags=u32(optional+104),.machine=machine,.characteristics=flags,
        .dll_characteristics=u16(optional+70),.subsystem_major=u16(optional+48),.subsystem_minor=u16(optional+50),
        .os_major=u16(optional+40),.os_minor=u16(optional+42),.section_count=count};
    uint8_t table[96*40];uint64_t table_offset=(uint64_t)pe+24+optional_bytes;
    if ((status=read_at(fd,table,count*40,table_offset))) goto fail;
    for (uint32_t i=0;i<count;i++) {
        const uint8_t *s=table+i*40;
        uint32_t virtual_size=u32(s+8),rva=u32(s+12),raw_size=u32(s+16),raw=u32(s+20),characteristics=u32(s+36);
        uint64_t span=virtual_size>raw_size ? virtual_size : raw_size;
        if (rva>=declared_size || span>declared_size-rva) { status=INVALID_IMAGE;goto fail; }
        span=(span+PAGE-1)&~(uint64_t)(PAGE-1);
        if (!span || rva<rounded_headers || rva%alignment || rva>=image_size || span>image_size-rva ||
            (raw_size && (raw<headers || raw%file_alignment || raw_size%file_alignment ||
                          raw>file_bytes || raw_size>file_bytes-raw))) { status=INVALID_IMAGE;goto fail; }
        for (uint32_t j=0;j<i;j++) {
            const PCJitFreeSection *prior=&m->sections[j];
            uint32_t prior_raw=u32(table+j*40+20),prior_size=u32(table+j*40+16);
            if (((uint64_t)rva<prior->offset+prior->size && prior->offset<(uint64_t)rva+span) ||
                (raw_size && prior_size && (uint64_t)raw<prior_raw+(uint64_t)prior_size && prior_raw<(uint64_t)raw+raw_size)) {
                status=INVALID_IMAGE;goto fail;
            }
        }
        uint32_t permissions=((characteristics&0x40000000U) ? 1U : 0U)|
            ((characteristics&0x80000000U) ? 2U : 0U)|((characteristics&0x20000000U) ? 4U : 0U);
        m->sections[i]=(PCJitFreeSection){rva,(uint32_t)span,permissions};
        if (characteristics&0x20000020U) m->contains_code=1;
    }
    image->bytes=calloc(1,image_size);
    if (!image->bytes) { status=NO_MEMORY;goto fail; }
    if ((status=read_at(fd,image->bytes,headers,0))) goto fail;
    for (uint32_t i=0;i<count;i++) {
        const uint8_t *s=table+i*40;uint32_t raw_size=u32(s+16);
        if (raw_size && (status=read_at(fd,image->bytes+m->sections[i].offset,raw_size,u32(s+20)))) goto fail;
    }
    for (uint32_t i=0;i<directories;i++) {
        uint32_t rva=u32(optional+112+i*8),size=u32(optional+116+i*8);
        if (!rva && !size) continue;
        if (i==4) { // Certificate directory uses file offsets, not RVAs.
            if (!rva || !size || rva>file_bytes || size>file_bytes-rva) { status=INVALID_IMAGE;goto fail; }
            continue;
        }
        if (!rva || !size || rva>=declared_size || size>declared_size-rva ||
            !pc_jf_pe_access(m,rva,size,1)) { status=INVALID_IMAGE;goto fail; }
        if (i==14) { status=NOT_SUPPORTED;goto fail; } // CLR runtime is not integrated.
        if (i==10 && size>=208 && u32(image->bytes+rva)>=208 && u64(image->bytes+rva+200)) {
            status=NOT_SUPPORTED;goto fail; // Hybrid CHPE/ARM64EC metadata needs a different CPU ABI.
        }
    }
    if (entry && !pc_jf_pe_access(m,entry,1,4)) { status=INVALID_IMAGE;goto fail; }
    if ((m->dll_characteristics&0x40) &&
        (m->contains_code || (directories>5 && u32(optional+112+5*8) && u32(optional+116+5*8)))) m->image_flags=4;
    *out=image;return 0;
fail:
    pc_jf_pe_destroy(image);return status;
}

// SPDX-License-Identifier: GPL-2.0-or-later
#include "InterpreterCpuBenchmark.h"
#include "JitFreePEImage.h"
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
static uint32_t u32(const uint8_t *p) { uint32_t v; memcpy(&v,p,4); return v; }
static uint16_t u16(const uint8_t *p) { uint16_t v; memcpy(&v,p,2); return v; }
static int span(const PCJitFreePEImage *m, uint64_t at, uint64_t bytes) {
    return at < m->metadata.size && bytes <= m->metadata.size - at;
}
static uint32_t exported(const PCJitFreePEImage *m, const char *name) {
    const uint8_t *b = m->bytes;
    uint32_t pe = u32(b + 60);
    if (!span(m, pe + 24 + 112, 8)) return 0;
    uint32_t rva = u32(b + pe + 24 + 112), size = u32(b + pe + 24 + 116);
    if (!span(m,rva,40)) return 0;
    const uint8_t *e = b + rva;
    uint32_t count = u32(e+24), total = u32(e+20), names = u32(e+32);
    uint32_t ordinals = u32(e+36), functions = u32(e+28);
    if (!span(m,names,(uint64_t)count*4) || !span(m,ordinals,(uint64_t)count*2) ||
        !span(m,functions,(uint64_t)total*4)) return 0;
    for (uint32_t i=0;i<count;i++) {
        uint32_t n = u32(b+names+i*4);
        if (!span(m,n,1) || !memchr(b+n,0,m->metadata.size-n)) return 0;
        if (!strcmp((const char *)b+n,name)) {
            uint16_t ordinal = u16(b+ordinals+i*2);
            if (ordinal>=total) return 0;
            uint32_t f = u32(b+functions+ordinal*4);
            if (!span(m,f,1) || (f>=rva && (uint64_t)f<rva+(uint64_t)size)) return 0;
            return f;
        }
    }
    return 0;
}
static uint32_t crc32(const uint8_t *p, size_t n) {
    uint32_t crc = ~0U;
    for (size_t i=0;i<n;i++) {
        crc ^= p[i];
        for (unsigned bit=0;bit<8;bit++) crc = (crc>>1) ^ (0xedb88320U & (0U-(crc&1U)));
    }
    return ~crc;
}
static int run(const char *path, FILE *output) {
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    struct stat st;
    PCJitFreePEImage *m=NULL;
    if (fd<0 || fstat(fd,&st) || pc_jf_pe_read(fd,(uint64_t)st.st_size,&m)) {
        if (fd>=0) close(fd);
        return 3;
    }
    close(fd);
    const char *names[]={"RtlComputeCrc32","RtlCompareMemory"};
    uint32_t entries[]={exported(m,names[0]),exported(m,names[1])};
    if (!entries[0] || !entries[1]) { pc_jf_pe_destroy(m); return 4; }
    const size_t sizes[]={4096,65536,262144};
    uint8_t *data=malloc(sizes[2]);
    if (!data) { pc_jf_pe_destroy(m); return 5; }
    uint32_t random=0x13579bdf;
    for (size_t i=0;i<sizes[2];i++) {
        random ^= random<<13; random ^= random>>17; random ^= random<<5;
        data[i]=(uint8_t)random;
    }
    int passed=1;
    for (unsigned op=0;op<2;op++) for (unsigned size=0;size<3;size++) for (unsigned repeat=0;repeat<3;repeat++) {
        PCCpuBenchmarkCase c={.image=m->bytes,.image_bytes=m->metadata.size,
            .image_base=m->metadata.preferred_base,.entry=m->metadata.preferred_base+entries[op],
            .input=data,.input_bytes=sizes[size],.operation=op+1,
            .expected=op ? sizes[size] : crc32(data,sizes[size])};
        PCCpuBenchmarkResult t={0},b={0};
        // Alternate order to limit a systematic host scheduling/cache bias.
        if (repeat&1) { pc_blink_cpu_benchmark(&c,&b); pc_tci_cpu_benchmark(&c,&t); }
        else { pc_tci_cpu_benchmark(&c,&t); pc_blink_cpu_benchmark(&c,&b); }
        fprintf(output,"{\"function\":\"%s\",\"bytes\":%zu,\"repeat\":%u,\"expected\":%llu,"
            "\"tci\":{\"passed\":%s,\"result\":%llu,\"milliseconds\":%.6f,\"fault\":%d},"
            "\"blink\":{\"passed\":%s,\"result\":%llu,\"milliseconds\":%.6f,\"steps\":%llu,\"fault\":%d}}\n",
            names[op],c.input_bytes,repeat,(unsigned long long)c.expected,
            t.passed?"true":"false",(unsigned long long)t.result,t.milliseconds,t.fault,
            b.passed?"true":"false",(unsigned long long)b.result,b.milliseconds,(unsigned long long)b.steps,b.fault);
        fflush(output);
        if (!t.passed || !b.passed) { passed=0; goto done; }
    }
done:
    free(data); pc_jf_pe_destroy(m);
    return passed?0:1;
}
int pc_cpu_benchmark_run_file(const char *path, const char *output_path) {
    FILE *output=fopen(output_path,"w");
    if (!output) return 6;
    int result=run(path,output);
    if (fclose(output) && !result) result=7;
    return result;
}
#ifndef PC_CPU_BENCHMARK_EMBEDDED
int main(int argc, char **argv) {
    return argc==2 ? run(argv[1],stdout) : 2;
}
#endif

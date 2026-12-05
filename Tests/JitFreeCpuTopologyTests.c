// SPDX-License-Identifier: GPL-2.0-or-later
// Host tests for the guest processor-topology contract: validation, exact
// AMD64 packing of SystemLogicalProcessorInformation(Ex), filtering, short and
// null buffers, affinity subsets, 64-processor masks and asymmetric layouts.
#include "JitFreeCpuTopology.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if defined(__APPLE__)
#include <sys/sysctl.h>
#endif
#define CHECK(c) do { if (!(c)) { fprintf(stderr,"failed line %d\n",__LINE__);exit(1); } } while(0)
#define SUCCESS 0U
#define INFO_LENGTH_MISMATCH 0xc0000004U
#define ACCESS_VIOLATION 0xc0000005U
#define INVALID_PARAMETER 0xc000000dU
static unsigned cases;

static uint16_t r16(const uint8_t *p) { uint16_t v;memcpy(&v,p,2);return v; }
static uint32_t r32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static uint64_t r64(const uint8_t *p) { uint64_t v;memcpy(&v,p,8);return v; }
static int zero(const uint8_t *p,size_t from,size_t to) {
    for (size_t i=from;i<to;i++) if (p[i]) return 0;
    return 1;
}

// One legacy 32-byte entry: mask, relationship, zero padding.
static void check_slpi(const uint8_t *e,uint64_t mask,uint32_t relationship) {
    CHECK(r64(e)==mask && r32(e+8)==relationship && zero(e,12,16));
}

static void single_cases(void) {
    PCJitFreeCpuTopology t;uint8_t buffer[512];uint32_t required=0;uint64_t process=0,system=0;
    CHECK(pc_jf_cpu_topology_single(&t)==SUCCESS && pc_jf_cpu_topology_validate(&t)==SUCCESS);cases++;
    CHECK(pc_jf_cpu_affinity(&t,&process,&system)==SUCCESS && process==1 && system==1);cases++;
    // Size probe exactly as GetLogicalProcessorInformation(NULL,&0) makes it.
    CHECK(pc_jf_cpu_logical_information(&t,NULL,0,&required)==INFO_LENGTH_MISMATCH && required==96);cases++;
    memset(buffer,0xa5,sizeof(buffer));
    CHECK(pc_jf_cpu_logical_information(&t,buffer,95,&required)==INFO_LENGTH_MISMATCH && required==96);
    for (size_t i=0;i<sizeof(buffer);i++) CHECK(buffer[i]==0xa5);cases++;  // nothing written when short
    CHECK(pc_jf_cpu_logical_information(&t,NULL,96,&required)==ACCESS_VIOLATION && required==96);cases++;
    CHECK(pc_jf_cpu_logical_information(&t,buffer,96,&required)==SUCCESS && required==96);
    check_slpi(buffer,1,PC_JF_CPU_RELATION_PACKAGE);CHECK(zero(buffer,16,32));
    check_slpi(buffer+32,1,PC_JF_CPU_RELATION_CORE);CHECK(zero(buffer+32,16,32));     // no SMT flag
    check_slpi(buffer+64,1,PC_JF_CPU_RELATION_NUMA_NODE);CHECK(zero(buffer+64,16,32)); // node 0
    CHECK(buffer[96]==0xa5);cases++;
    CHECK(pc_jf_cpu_logical_information(&t,buffer,96,NULL)==INVALID_PARAMETER);cases++;
    CHECK(pc_jf_cpu_logical_information(NULL,buffer,96,&required)==INVALID_PARAMETER && required==0);cases++;
}

// 8 processors, 2 threads per core, one package, per-core L1D, a shared L2 per
// two cores and one L3: the cache emission order follows first use per core.
static void uniform_cases(void) {
    PCJitFreeCpuTopology t;uint8_t buffer[2048];uint32_t required=0;
    CHECK(pc_jf_cpu_topology_uniform(&t,8,2,1)==SUCCESS && t.core_count==4 && t.package_count==1);
    for (uint32_t c=0;c<4;c++)
        CHECK(pc_jf_cpu_topology_add_cache(&t,1,PC_JF_CPU_CACHE_DATA,32768,64,8,t.core_masks[c])==SUCCESS);
    CHECK(pc_jf_cpu_topology_add_cache(&t,2,PC_JF_CPU_CACHE_UNIFIED,262144,64,8,0x0f)==SUCCESS);
    CHECK(pc_jf_cpu_topology_add_cache(&t,2,PC_JF_CPU_CACHE_UNIFIED,262144,64,8,0xf0)==SUCCESS);
    CHECK(pc_jf_cpu_topology_add_cache(&t,3,PC_JF_CPU_CACHE_UNIFIED,8388608,64,12,0xff)==SUCCESS);
    CHECK(t.cache_count==7);cases++;
    // Invalid additions are refused and leave the description unchanged.
    CHECK(pc_jf_cpu_topology_add_cache(&t,1,PC_JF_CPU_CACHE_DATA,32768,64,8,0x01)==INVALID_PARAMETER); // splits a core
    CHECK(pc_jf_cpu_topology_add_cache(&t,2,PC_JF_CPU_CACHE_UNIFIED,262144,64,8,0x30)==INVALID_PARAMETER); // overlaps an L2
    CHECK(pc_jf_cpu_topology_add_cache(&t,4,PC_JF_CPU_CACHE_UNIFIED,1,64,8,0xff)==INVALID_PARAMETER);
    CHECK(pc_jf_cpu_topology_add_cache(&t,1,PC_JF_CPU_CACHE_INSTRUCTION,0,64,8,0x03)==INVALID_PARAMETER);
    CHECK(pc_jf_cpu_topology_add_cache(&t,1,PC_JF_CPU_CACHE_INSTRUCTION,32768,0,8,0x03)==INVALID_PARAMETER);
    CHECK(pc_jf_cpu_topology_add_cache(&t,1,PC_JF_CPU_CACHE_INSTRUCTION,32768,64,8,0x300)==INVALID_PARAMETER);
    CHECK(pc_jf_cpu_topology_add_cache(&t,1,5,32768,64,8,0x03)==INVALID_PARAMETER);
    CHECK(t.cache_count==7 && pc_jf_cpu_topology_validate(&t)==SUCCESS);cases++;

    // package, core0, L1D0, L2a, L3, core1, L1D1, core2, L1D2, L2b, core3, L1D3, NUMA
    CHECK(pc_jf_cpu_logical_information(&t,buffer,sizeof(buffer),&required)==SUCCESS && required==13*32);
    const struct { uint64_t mask;uint32_t relationship; } order[]={
        {0xff,PC_JF_CPU_RELATION_PACKAGE},{0x03,PC_JF_CPU_RELATION_CORE},{0x03,PC_JF_CPU_RELATION_CACHE},
        {0x0f,PC_JF_CPU_RELATION_CACHE},{0xff,PC_JF_CPU_RELATION_CACHE},{0x0c,PC_JF_CPU_RELATION_CORE},
        {0x0c,PC_JF_CPU_RELATION_CACHE},{0x30,PC_JF_CPU_RELATION_CORE},{0x30,PC_JF_CPU_RELATION_CACHE},
        {0xf0,PC_JF_CPU_RELATION_CACHE},{0xc0,PC_JF_CPU_RELATION_CORE},{0xc0,PC_JF_CPU_RELATION_CACHE},
        {0xff,PC_JF_CPU_RELATION_NUMA_NODE}};
    for (unsigned i=0;i<13;i++) check_slpi(buffer+i*32,order[i].mask,order[i].relationship);
    CHECK(buffer[32+16]==1);                                                  // core: LTP_PC_SMT
    // CACHE_DESCRIPTOR: Level, Associativity, LineSize, Size, Type at 16/17/18/20/24.
    const uint8_t *l3=buffer+4*32;
    CHECK(l3[16]==3 && l3[17]==12 && r16(l3+18)==64 && r32(l3+20)==8388608 && r32(l3+24)==PC_JF_CPU_CACHE_UNIFIED);
    const uint8_t *l1=buffer+2*32;
    CHECK(l1[16]==1 && l1[17]==8 && r32(l1+20)==32768 && r32(l1+24)==PC_JF_CPU_CACHE_DATA && zero(l1,28,32));cases++;

    // Ex, RelationAll: 1 package + 4 cores (48), 7 caches (56), NUMA (48), group (80).
    uint32_t total=5*48+7*56+48+80;
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_ALL,NULL,0,&required)==INFO_LENGTH_MISMATCH && required==total);
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_ALL,NULL,16,&required)==INFO_LENGTH_MISMATCH);
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_ALL,NULL,48,&required)==ACCESS_VIOLATION);
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_ALL,buffer,sizeof(buffer),&required)==SUCCESS && required==total);
    const uint8_t *e=buffer;                                                   // package
    CHECK(r32(e)==PC_JF_CPU_RELATION_PACKAGE && r32(e+4)==48 && e[8]==0 && e[9]==0 && zero(e,10,30) &&
          r16(e+30)==1 && r64(e+32)==0xff && r16(e+40)==0 && zero(e,42,48));
    e+=48;                                                                     // core0
    CHECK(r32(e)==PC_JF_CPU_RELATION_CORE && r32(e+4)==48 && e[8]==1 && e[9]==0 && r16(e+30)==1 && r64(e+32)==0x03);
    e+=48;                                                                     // L1D0
    CHECK(r32(e)==PC_JF_CPU_RELATION_CACHE && r32(e+4)==56 && e[8]==1 && e[9]==8 && r16(e+10)==64 &&
          r32(e+12)==32768 && r32(e+16)==PC_JF_CPU_CACHE_DATA && zero(e,20,38) && r16(e+38)==1 &&
          r64(e+40)==0x03 && r16(e+48)==0 && zero(e,50,56));
    e=buffer+total-80-48;                                                      // NUMA
    CHECK(r32(e)==PC_JF_CPU_RELATION_NUMA_NODE && r32(e+4)==48 && r32(e+8)==0 && r16(e+30)==1 && r64(e+32)==0xff);
    e+=48;                                                                     // group
    CHECK(r32(e)==PC_JF_CPU_RELATION_GROUP && r32(e+4)==80 && r16(e+8)==1 && r16(e+10)==1 && zero(e,12,32) &&
          e[32]==8 && e[33]==8 && zero(e,34,72) && r64(e+72)==0xff);cases++;

    // Filtering, including a relationship with no records.
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_CORE,buffer,sizeof(buffer),&required)==SUCCESS && required==4*48);
    for (unsigned i=0;i<4;i++) CHECK(r32(buffer+i*48)==PC_JF_CPU_RELATION_CORE);
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_CACHE,buffer,sizeof(buffer),&required)==SUCCESS && required==7*56);
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_PACKAGE,buffer,sizeof(buffer),&required)==SUCCESS && required==48);
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_NUMA_NODE,buffer,sizeof(buffer),&required)==SUCCESS && required==48);
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_GROUP,buffer,80,&required)==SUCCESS && required==80);
    CHECK(pc_jf_cpu_logical_information_ex(&t,5,buffer,sizeof(buffer),&required)==SUCCESS && required==0);
    CHECK(pc_jf_cpu_logical_information_ex(&t,7,NULL,0,&required)==SUCCESS && required==0);cases++;

    // Short Ex buffer: whole entries that fit are copied, the rest untouched.
    memset(buffer,0xa5,sizeof(buffer));
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_ALL,buffer,48+48+10,&required)==INFO_LENGTH_MISMATCH && required==total);
    CHECK(r32(buffer)==PC_JF_CPU_RELATION_PACKAGE && r32(buffer+48)==PC_JF_CPU_RELATION_CORE);
    for (size_t i=96;i<sizeof(buffer);i++) CHECK(buffer[i]==0xa5);cases++;
}

static void geometry_cases(void) {
    PCJitFreeCpuTopology t;uint8_t buffer[8192];uint32_t required=0;uint64_t process=0,system=0;
    // 64 processors: full mask without a 64-bit shift.
    CHECK(pc_jf_cpu_all_mask(64)==UINT64_MAX && pc_jf_cpu_all_mask(63)==UINT64_MAX>>1 && pc_jf_cpu_all_mask(1)==1);
    CHECK(pc_jf_cpu_all_mask(0)==0 && pc_jf_cpu_all_mask(65)==0);cases++;
    CHECK(pc_jf_cpu_topology_uniform(&t,64,1,1)==SUCCESS && t.core_count==64);
    CHECK(pc_jf_cpu_affinity(&t,&process,&system)==SUCCESS && process==UINT64_MAX && system==UINT64_MAX);
    CHECK(t.core_masks[63]==UINT64_C(1)<<63);
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_GROUP,buffer,sizeof(buffer),&required)==SUCCESS && required==80);
    CHECK(buffer[32]==64 && buffer[33]==64 && r64(buffer+72)==UINT64_MAX);
    CHECK(pc_jf_cpu_logical_information(&t,buffer,sizeof(buffer),&required)==SUCCESS && required==(1+64+1)*32);cases++;
    CHECK(pc_jf_cpu_topology_uniform(&t,64,2,2)==SUCCESS && t.package_masks[0]==UINT32_MAX &&
          t.package_masks[1]==(uint64_t)UINT32_MAX<<32);cases++;
    // Shapes that cannot be described coherently are refused.
    CHECK(pc_jf_cpu_topology_uniform(&t,65,1,1)==INVALID_PARAMETER);
    CHECK(pc_jf_cpu_topology_uniform(&t,0,1,1)==INVALID_PARAMETER);
    CHECK(pc_jf_cpu_topology_uniform(&t,6,4,1)==INVALID_PARAMETER);   // uneven threads per core
    CHECK(pc_jf_cpu_topology_uniform(&t,6,2,2)==INVALID_PARAMETER);   // 3 cores across 2 packages
    CHECK(pc_jf_cpu_topology_uniform(&t,4,0,1)==INVALID_PARAMETER);
    CHECK(pc_jf_cpu_topology_uniform(NULL,4,1,1)==INVALID_PARAMETER);cases++;
    // Direct descriptions: overlaps, gaps and split cores are invalid.
    CHECK(pc_jf_cpu_topology_uniform(&t,4,1,1)==SUCCESS);
    PCJitFreeCpuTopology bad=t;bad.core_masks[1]=0x3;CHECK(pc_jf_cpu_topology_validate(&bad)==INVALID_PARAMETER);
    bad=t;bad.core_masks[3]=0;CHECK(pc_jf_cpu_topology_validate(&bad)==INVALID_PARAMETER);
    bad=t;bad.core_count=3;CHECK(pc_jf_cpu_topology_validate(&bad)==INVALID_PARAMETER);       // processor 3 uncovered
    bad=t;bad.core_masks[3]=0x18;CHECK(pc_jf_cpu_topology_validate(&bad)==INVALID_PARAMETER); // outside 0..3
    bad=t;bad.package_masks[0]=0x7;CHECK(pc_jf_cpu_topology_validate(&bad)==INVALID_PARAMETER);
    bad=t;bad.package_count=0;CHECK(pc_jf_cpu_topology_validate(&bad)==INVALID_PARAMETER);
    CHECK(pc_jf_cpu_topology_uniform(&bad,4,2,1)==SUCCESS);bad.package_count=2;bad.package_masks[0]=0x1;bad.package_masks[1]=0xe;
    CHECK(pc_jf_cpu_topology_validate(&bad)==INVALID_PARAMETER);                              // package splits a core
    CHECK(pc_jf_cpu_logical_information(&bad,buffer,sizeof(buffer),&required)==INVALID_PARAMETER && required==0);
    CHECK(pc_jf_cpu_logical_information_ex(&bad,PC_JF_CPU_RELATION_ALL,buffer,sizeof(buffer),&required)==INVALID_PARAMETER);
    CHECK(pc_jf_cpu_affinity(&bad,&process,&system)==INVALID_PARAMETER);cases++;
}

static void affinity_cases(void) {
    PCJitFreeCpuTopology t;
    CHECK(pc_jf_cpu_topology_uniform(&t,6,1,1)==SUCCESS);
    CHECK(pc_jf_cpu_affinity_subset(&t,0,0x3f)==SUCCESS && pc_jf_cpu_affinity_subset(&t,0,0x01)==SUCCESS);
    CHECK(pc_jf_cpu_affinity_subset(&t,0,0)==INVALID_PARAMETER);       // empty
    CHECK(pc_jf_cpu_affinity_subset(&t,0,0x40)==INVALID_PARAMETER);    // processor 6 does not exist
    CHECK(pc_jf_cpu_affinity_subset(&t,0x0c,0x04)==SUCCESS);           // thread within its process mask
    CHECK(pc_jf_cpu_affinity_subset(&t,0x0c,0x03)==INVALID_PARAMETER);
    CHECK(pc_jf_cpu_affinity_subset(&t,0x80,0x80)==INVALID_PARAMETER); // limit outside the system
    CHECK(pc_jf_cpu_affinity(&t,NULL,NULL)==INVALID_PARAMETER);cases++;
}

// Hybrid layouts: performance cores with SMT and efficiency cores without,
// each cluster with its own L2. Masks express it exactly; nothing is averaged.
static void asymmetric_cases(void) {
    PCJitFreeCpuTopology t;uint8_t buffer[4096];uint32_t required=0;
    memset(&t,0,sizeof(t));
    t.processors=8;t.core_count=6;t.package_count=1;t.package_masks[0]=0xff;
    t.core_masks[0]=0x03;t.core_masks[1]=0x0c;t.core_efficiency[0]=t.core_efficiency[1]=1;
    for (uint32_t c=2;c<6;c++) t.core_masks[c]=UINT64_C(1)<<(c+2);
    CHECK(pc_jf_cpu_topology_validate(&t)==SUCCESS);
    CHECK(pc_jf_cpu_topology_add_cache(&t,2,PC_JF_CPU_CACHE_UNIFIED,16777216,128,8,0x0f)==SUCCESS);
    CHECK(pc_jf_cpu_topology_add_cache(&t,2,PC_JF_CPU_CACHE_UNIFIED,4194304,128,8,0xf0)==SUCCESS);
    CHECK(pc_jf_cpu_topology_add_cache(&t,2,PC_JF_CPU_CACHE_UNIFIED,4194304,128,8,0x30)==INVALID_PARAMETER);cases++;
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_CORE,buffer,sizeof(buffer),&required)==SUCCESS && required==6*48);
    CHECK(buffer[8]==1 && buffer[9]==1 && r64(buffer+32)==0x03);             // P-core: SMT, faster class
    CHECK(buffer[48+8]==1 && buffer[48+9]==1 && r64(buffer+48+32)==0x0c);
    for (unsigned c=2;c<6;c++) CHECK(buffer[c*48+8]==0 && buffer[c*48+9]==0 && r64(buffer+c*48+32)==UINT64_C(1)<<(c+2));
    cases++;
    CHECK(pc_jf_cpu_logical_information(&t,buffer,sizeof(buffer),&required)==SUCCESS && required==(1+6+2+1)*32);
    // package, core0, L2(P), core1, core2, L2(E), core3..5, NUMA
    CHECK(r32(buffer+8)==PC_JF_CPU_RELATION_PACKAGE && r32(buffer+64+8)==PC_JF_CPU_RELATION_CACHE &&
          r64(buffer+64)==0x0f && r32(buffer+5*32+8)==PC_JF_CPU_RELATION_CACHE && r64(buffer+5*32)==0xf0);
    CHECK(buffer[32+16]==1 && buffer[4*32+16]==0);cases++;                 // SMT flag only on P-cores
    // A cache shared by one P-core thread and an E-core would split a core.
    CHECK(pc_jf_cpu_topology_add_cache(&t,3,PC_JF_CPU_CACHE_UNIFIED,8388608,128,12,0x12)==INVALID_PARAMETER);cases++;
}

// The host builder must produce a coherent description or refuse; it never
// guesses. Values are observational, compared only with the sysctls themselves.
static void host_cases(void) {
    PCJitFreeCpuTopology t;uint8_t buffer[16384];uint32_t required=0;
    uint32_t status=pc_jf_cpu_topology_host(&t);
    CHECK(status==SUCCESS || status==0xc00000bbU);
    if (status!=SUCCESS) { printf("{\"hostTopology\":\"refused\"}\n");cases++;return; }
    CHECK(pc_jf_cpu_topology_validate(&t)==SUCCESS && t.processors>=1 && t.processors<=64);
#if defined(__APPLE__)
    int active=0;size_t size=sizeof(active);
    if (!sysctlbyname("hw.activecpu",&active,&size,NULL,0)) CHECK((uint32_t)active==t.processors);
#endif
    CHECK(pc_jf_cpu_logical_information(&t,buffer,sizeof(buffer),&required)==SUCCESS);
    CHECK(pc_jf_cpu_logical_information_ex(&t,PC_JF_CPU_RELATION_GROUP,buffer,sizeof(buffer),&required)==SUCCESS && buffer[33]==t.processors);
    unsigned logical=0;for (uint32_t c=0;c<t.core_count;c++) logical+=__builtin_popcountll(t.core_masks[c]);
    CHECK(logical==t.processors);
    printf("{\"hostTopology\":{\"processors\":%u,\"cores\":%u,\"packages\":%u,\"caches\":%u}}\n",
           t.processors,t.core_count,t.package_count,t.cache_count);
    cases++;
}

int main(void) {
    single_cases();
    uniform_cases();
    geometry_cases();
    affinity_cases();
    asymmetric_cases();
    host_cases();
    printf("{\"passed\":true,\"testCases\":%u,\"physicalIPhoneTested\":false,\"gtaVTested\":false}\n",cases);
    return 0;
}

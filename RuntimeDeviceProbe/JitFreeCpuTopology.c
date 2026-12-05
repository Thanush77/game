// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeCpuTopology.h"
#include <string.h>
#if defined(__APPLE__)
#include <stdio.h>
#include <sys/sysctl.h>
#endif

_Static_assert(__BYTE_ORDER__==__ORDER_LITTLE_ENDIAN__, "Guest structures are written in host byte order");

#define SUCCESS 0U
#define INFO_LENGTH_MISMATCH 0xc0000004U
#define ACCESS_VIOLATION 0xc0000005U
#define INVALID_PARAMETER 0xc000000dU
#define NOT_SUPPORTED 0xc00000bbU
#define LTP_PC_SMT 1U
// AMD64 SYSTEM_LOGICAL_PROCESSOR_INFORMATION, and the Ex entry sizes pinned
// Wine produces: Relationship + Size (8) plus the relationship structure.
#define SLPI_BYTES 32U
#define EX_PROCESSOR_BYTES 48U
#define EX_NUMA_BYTES 48U
#define EX_CACHE_BYTES 56U
#define EX_GROUP_BYTES 80U
// Pinned Wine's associativity defaults when the host does not report one.
#define DEFAULT_ASSOCIATIVITY 8U
#define DEFAULT_L3_ASSOCIATIVITY 12U
#define DEFAULT_LINE_BYTES 64U

uint64_t pc_jf_cpu_all_mask(uint32_t processors) {
    if (!processors || processors>PC_JF_CPU_MAX_PROCESSORS) return 0;
    return processors==64 ? UINT64_MAX : (UINT64_C(1)<<processors)-1;
}
static unsigned popcount64(uint64_t value) {
    unsigned count=0;
    while (value) { value&=value-1;count++; }
    return count;
}
// A mask touches a core either completely or not at all.
static int splits_core(const PCJitFreeCpuTopology *t,uint64_t mask) {
    for (uint32_t c=0;c<t->core_count;c++) {
        uint64_t shared=t->core_masks[c]&mask;
        if (shared && shared!=t->core_masks[c]) return 1;
    }
    return 0;
}
uint32_t pc_jf_cpu_topology_validate(const PCJitFreeCpuTopology *t) {
    if (!t) return INVALID_PARAMETER;
    uint64_t all=pc_jf_cpu_all_mask(t->processors),seen=0;
    if (!all || !t->core_count || t->core_count>t->processors || !t->package_count ||
        t->package_count>t->core_count || t->cache_count>PC_JF_CPU_MAX_CACHES) return INVALID_PARAMETER;
    for (uint32_t c=0;c<t->core_count;c++) {
        uint64_t mask=t->core_masks[c];
        if (!mask || (mask&~all) || (mask&seen)) return INVALID_PARAMETER;
        seen|=mask;
    }
    if (seen!=all) return INVALID_PARAMETER;
    seen=0;
    for (uint32_t p=0;p<t->package_count;p++) {
        uint64_t mask=t->package_masks[p];
        if (!mask || (mask&~all) || (mask&seen) || splits_core(t,mask)) return INVALID_PARAMETER;
        seen|=mask;
    }
    if (seen!=all) return INVALID_PARAMETER;
    for (uint32_t k=0;k<t->cache_count;k++) {
        const PCJitFreeCpuCache *cache=&t->caches[k];
        if (cache->level<1 || cache->level>3 || cache->type>PC_JF_CPU_CACHE_TRACE || !cache->size_bytes ||
            !cache->line_bytes || !cache->mask || (cache->mask&~all) || splits_core(t,cache->mask))
            return INVALID_PARAMETER;
        // Two instances of one cache level and type cannot serve one processor.
        for (uint32_t j=0;j<k;j++)
            if (t->caches[j].level==cache->level && t->caches[j].type==cache->type && (t->caches[j].mask&cache->mask))
                return INVALID_PARAMETER;
    }
    return SUCCESS;
}
uint32_t pc_jf_cpu_topology_uniform(PCJitFreeCpuTopology *t,uint32_t processors,
    uint32_t threads_per_core,uint32_t packages) {
    if (!t) return INVALID_PARAMETER;
    memset(t,0,sizeof(*t));
    if (!pc_jf_cpu_all_mask(processors) || !threads_per_core || processors%threads_per_core || !packages ||
        (processors/threads_per_core)%packages) return INVALID_PARAMETER;
    uint32_t cores=processors/threads_per_core,per_package=cores/packages;
    uint64_t core_mask=pc_jf_cpu_all_mask(threads_per_core);
    t->processors=processors;t->core_count=cores;t->package_count=packages;
    for (uint32_t c=0;c<cores;c++) t->core_masks[c]=core_mask<<(c*threads_per_core);
    for (uint32_t p=0;p<packages;p++)
        for (uint32_t c=p*per_package;c<(p+1)*per_package;c++) t->package_masks[p]|=t->core_masks[c];
    return pc_jf_cpu_topology_validate(t);
}
uint32_t pc_jf_cpu_topology_single(PCJitFreeCpuTopology *t) {
    return pc_jf_cpu_topology_uniform(t,1,1,1);
}
static uint32_t push_cache(PCJitFreeCpuTopology *t,uint8_t level,uint32_t type,uint32_t size,
    uint16_t line,uint8_t associativity,uint64_t mask) {
    if (t->cache_count>=PC_JF_CPU_MAX_CACHES) return NOT_SUPPORTED;
    t->caches[t->cache_count++]=(PCJitFreeCpuCache){.mask=mask,.size_bytes=size,.line_bytes=line,
        .level=level,.associativity=associativity,.type=type};
    return SUCCESS;
}
uint32_t pc_jf_cpu_topology_add_cache(PCJitFreeCpuTopology *t,uint8_t level,uint32_t type,
    uint32_t size_bytes,uint16_t line_bytes,uint8_t associativity,uint64_t mask) {
    if (!t || pc_jf_cpu_topology_validate(t)) return INVALID_PARAMETER;
    if (push_cache(t,level,type,size_bytes,line_bytes,associativity,mask)) return INVALID_PARAMETER;
    uint32_t status=pc_jf_cpu_topology_validate(t);
    if (status) memset(&t->caches[--t->cache_count],0,sizeof(t->caches[0]));
    return status;
}
#if defined(__APPLE__)
// Darwin reports these as 32- or 64-bit integers depending on the name.
static int host_value(const char *name,uint64_t *value) {
    uint64_t result=0;size_t size=sizeof(result);
    if (sysctlbyname(name,&result,&size,NULL,0) || (size!=4 && size!=8)) return 0;
    if (size==4) { uint32_t narrow;memcpy(&narrow,&result,4);result=narrow; }
    *value=result;return 1;
}
static int level_value(unsigned level,const char *field,uint64_t *value) {
    char name[64];
    if (snprintf(name,sizeof(name),"hw.perflevel%u.%s",level,field)>=(int)sizeof(name)) return 0;
    return host_value(name,value);
}
// One cache level of one performance level: per-core L1s, shared clusters for
// L2/L3. Unknown sharing omits the cache; uneven sharing is refused.
static uint32_t host_level_caches(PCJitFreeCpuTopology *t,unsigned level,uint32_t first,uint32_t logical,
    uint32_t threads,uint32_t first_core,uint32_t cores,uint16_t line) {
    uint64_t size=0;
    const struct { const char *field;uint32_t type; } l1[]={{"l1icachesize",PC_JF_CPU_CACHE_INSTRUCTION},
        {"l1dcachesize",PC_JF_CPU_CACHE_DATA}};
    for (unsigned i=0;i<2;i++) {
        if (!level_value(level,l1[i].field,&size) || !size) continue;
        if (size>UINT32_MAX) return NOT_SUPPORTED;
        for (uint32_t c=first_core;c<first_core+cores;c++)
            if (push_cache(t,1,l1[i].type,(uint32_t)size,line,DEFAULT_ASSOCIATIVITY,t->core_masks[c])) return NOT_SUPPORTED;
    }
    const struct { const char *size,*sharing;uint8_t level,associativity; } shared[]={
        {"l2cachesize","cpusperl2",2,DEFAULT_ASSOCIATIVITY},{"l3cachesize","cpusperl3",3,DEFAULT_L3_ASSOCIATIVITY}};
    for (unsigned i=0;i<2;i++) {
        uint64_t sharing=0;
        if (!level_value(level,shared[i].size,&size) || !size) continue;
        if (!level_value(level,shared[i].sharing,&sharing) || !sharing) continue;
        if (size>UINT32_MAX || sharing>logical || sharing%threads || logical%sharing) return NOT_SUPPORTED;
        for (uint32_t base=0;base<logical;base+=(uint32_t)sharing)
            if (push_cache(t,shared[i].level,PC_JF_CPU_CACHE_UNIFIED,(uint32_t)size,line,shared[i].associativity,
                           pc_jf_cpu_all_mask((uint32_t)sharing)<<(first+base))) return NOT_SUPPORTED;
    }
    return SUCCESS;
}
#endif
uint32_t pc_jf_cpu_topology_host(PCJitFreeCpuTopology *t) {
    if (!t) return INVALID_PARAMETER;
    memset(t,0,sizeof(*t));
#if !defined(__APPLE__)
    return NOT_SUPPORTED;
#else
    uint64_t active=0,packages=1,line=0,levels=0;
    if (!host_value("hw.activecpu",&active) && !host_value("hw.logicalcpu",&active)) return NOT_SUPPORTED;
    if (!pc_jf_cpu_all_mask(active>UINT32_MAX ? 0 : (uint32_t)active)) return NOT_SUPPORTED;
    if (!host_value("hw.packages",&packages) || !packages) packages=1;
    if (!host_value("hw.cachelinesize",&line) || !line || line>UINT16_MAX) line=DEFAULT_LINE_BYTES;
    if (!host_value("hw.nperflevels",&levels) || !levels || levels>8) {
        // No per-level description: uniform cores, caches omitted (sharing unknown).
        uint64_t cores=0;
        if (!host_value("hw.physicalcpu",&cores) || !cores || cores>active || active%cores || cores%packages)
            return NOT_SUPPORTED;
        return pc_jf_cpu_topology_uniform(t,(uint32_t)active,(uint32_t)(active/cores),(uint32_t)packages) ?
            NOT_SUPPORTED : SUCCESS;
    }
    uint32_t next=0;
    for (unsigned level=0;level<levels;level++) {
        uint64_t logical=0,physical=0;
        if (!level_value(level,"logicalcpu",&logical) || !level_value(level,"physicalcpu",&physical) ||
            !logical || !physical || logical%physical || logical>active-next) return NOT_SUPPORTED;
        uint32_t threads=(uint32_t)(logical/physical),first_core=t->core_count;
        for (uint32_t c=0;c<physical;c++) {
            if (t->core_count>=PC_JF_CPU_MAX_PROCESSORS) return NOT_SUPPORTED;
            t->core_masks[t->core_count]=pc_jf_cpu_all_mask(threads)<<(next+c*threads);
            t->core_efficiency[t->core_count]=(uint8_t)(levels-1-level); // perflevel0 is fastest
            t->core_count++;
        }
        uint32_t status=host_level_caches(t,level,next,(uint32_t)logical,threads,first_core,(uint32_t)physical,(uint16_t)line);
        if (status) return status;
        next+=(uint32_t)logical;
    }
    // Offline processors cannot be attributed to a performance level.
    if (next!=active || t->core_count%packages) return NOT_SUPPORTED;
    t->processors=(uint32_t)active;t->package_count=(uint32_t)packages;
    uint32_t per_package=t->core_count/(uint32_t)packages;
    for (uint32_t p=0;p<packages;p++)
        for (uint32_t c=p*per_package;c<(p+1)*per_package;c++) t->package_masks[p]|=t->core_masks[c];
    return pc_jf_cpu_topology_validate(t) ? NOT_SUPPORTED : SUCCESS;
#endif
}
uint32_t pc_jf_cpu_affinity(const PCJitFreeCpuTopology *t,uint64_t *process_mask,uint64_t *system_mask) {
    if (!process_mask || !system_mask || pc_jf_cpu_topology_validate(t)) return INVALID_PARAMETER;
    *process_mask=*system_mask=pc_jf_cpu_all_mask(t->processors);
    return SUCCESS;
}
uint32_t pc_jf_cpu_affinity_subset(const PCJitFreeCpuTopology *t,uint64_t limit,uint64_t requested) {
    if (pc_jf_cpu_topology_validate(t)) return INVALID_PARAMETER;
    uint64_t all=pc_jf_cpu_all_mask(t->processors);
    if (!limit) limit=all;
    if (limit&~all) return INVALID_PARAMETER;
    return requested && !(requested&~limit) ? SUCCESS : INVALID_PARAMETER;
}

enum { RECORD_PACKAGE, RECORD_CORE, RECORD_CACHE, RECORD_NUMA, RECORD_GROUP };
typedef struct { uint8_t kind, index; } Record;
#define RECORD_CAPACITY (2*PC_JF_CPU_MAX_PROCESSORS+PC_JF_CPU_MAX_CACHES+2)
// Pinned Wine's order: a package when first reached, each core, the caches
// first reached at that core, then the NUMA node and (Ex only) the group.
static unsigned plan(const PCJitFreeCpuTopology *t,Record *records,int with_group) {
    unsigned count=0;uint8_t package_done[PC_JF_CPU_MAX_PROCESSORS]={0},cache_done[PC_JF_CPU_MAX_CACHES]={0};
    for (uint32_t c=0;c<t->core_count;c++) {
        for (uint32_t p=0;p<t->package_count;p++) if (t->package_masks[p]&t->core_masks[c]) {
            if (!package_done[p]) { records[count++]=(Record){RECORD_PACKAGE,(uint8_t)p};package_done[p]=1; }
            break;
        }
        records[count++]=(Record){RECORD_CORE,(uint8_t)c};
        for (uint32_t k=0;k<t->cache_count;k++)
            if (!cache_done[k] && (t->caches[k].mask&t->core_masks[c])) {
                records[count++]=(Record){RECORD_CACHE,(uint8_t)k};cache_done[k]=1;
            }
    }
    records[count++]=(Record){RECORD_NUMA,0};
    if (with_group) records[count++]=(Record){RECORD_GROUP,0};
    return count;
}
static void put16(uint8_t *p,uint16_t v) { memcpy(p,&v,2); }
static void put32(uint8_t *p,uint32_t v) { memcpy(p,&v,4); }
static void put64(uint8_t *p,uint64_t v) { memcpy(p,&v,8); }
static uint64_t record_mask(const PCJitFreeCpuTopology *t,Record r) {
    switch (r.kind) {
    case RECORD_PACKAGE: return t->package_masks[r.index];
    case RECORD_CORE: return t->core_masks[r.index];
    case RECORD_CACHE: return t->caches[r.index].mask;
    default: return pc_jf_cpu_all_mask(t->processors);
    }
}
static uint32_t record_relationship(Record r) {
    static const uint32_t relationship[]={PC_JF_CPU_RELATION_PACKAGE,PC_JF_CPU_RELATION_CORE,
        PC_JF_CPU_RELATION_CACHE,PC_JF_CPU_RELATION_NUMA_NODE,PC_JF_CPU_RELATION_GROUP};
    return relationship[r.kind];
}
uint32_t pc_jf_cpu_logical_information(const PCJitFreeCpuTopology *t,void *output,
    uint32_t length,uint32_t *required) {
    if (!required) return INVALID_PARAMETER;
    *required=0;
    if (pc_jf_cpu_topology_validate(t)) return INVALID_PARAMETER;
    Record records[RECORD_CAPACITY];unsigned count=plan(t,records,0);
    *required=count*SLPI_BYTES;
    if (length<*required) return INFO_LENGTH_MISMATCH;
    if (!output) return ACCESS_VIOLATION;
    uint8_t *out=output;memset(out,0,*required);
    for (unsigned i=0;i<count;i++,out+=SLPI_BYTES) {
        Record r=records[i];
        put64(out,record_mask(t,r));put32(out+8,record_relationship(r));
        if (r.kind==RECORD_CORE) out[16]=popcount64(t->core_masks[r.index])>1 ? LTP_PC_SMT : 0;
        else if (r.kind==RECORD_CACHE) {
            const PCJitFreeCpuCache *cache=&t->caches[r.index];
            out[16]=cache->level;out[17]=cache->associativity;put16(out+18,cache->line_bytes);
            put32(out+20,cache->size_bytes);put32(out+24,cache->type);
        } // Package: no data. NUMA: NodeNumber 0.
    }
    return SUCCESS;
}
static uint32_t ex_size(Record r) {
    switch (r.kind) {
    case RECORD_CACHE: return EX_CACHE_BYTES;
    case RECORD_NUMA: return EX_NUMA_BYTES;
    case RECORD_GROUP: return EX_GROUP_BYTES;
    default: return EX_PROCESSOR_BYTES;
    }
}
// One SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX entry, all reserved bytes zero.
// GroupCount is 1 for every per-group structure (Windows 11 layout); pinned
// Wine leaves it 0 for cache and NUMA records, where it was reserved before.
static void write_ex(const PCJitFreeCpuTopology *t,Record r,uint8_t *out) {
    uint32_t size=ex_size(r);uint64_t mask=record_mask(t,r);
    memset(out,0,size);put32(out,record_relationship(r));put32(out+4,size);
    switch (r.kind) {
    case RECORD_PACKAGE: case RECORD_CORE:
        if (r.kind==RECORD_CORE) {
            out[8]=popcount64(mask)>1 ? LTP_PC_SMT : 0;out[9]=t->core_efficiency[r.index];
        }
        put16(out+30,1);put64(out+32,mask);break;
    case RECORD_NUMA:
        put16(out+30,1);put64(out+32,mask);break;
    case RECORD_CACHE: {
        const PCJitFreeCpuCache *cache=&t->caches[r.index];
        out[8]=cache->level;out[9]=cache->associativity;put16(out+10,cache->line_bytes);
        put32(out+12,cache->size_bytes);put32(out+16,cache->type);put16(out+38,1);put64(out+40,mask);break;
    }
    default: // Group: one active group holding every processor.
        put16(out+8,1);put16(out+10,1);out[32]=(uint8_t)t->processors;out[33]=(uint8_t)t->processors;
        put64(out+72,mask);break;
    }
}
uint32_t pc_jf_cpu_logical_information_ex(const PCJitFreeCpuTopology *t,uint32_t relationship,
    void *output,uint32_t length,uint32_t *required) {
    if (!required) return INVALID_PARAMETER;
    *required=0;
    if (pc_jf_cpu_topology_validate(t)) return INVALID_PARAMETER;
    Record records[RECORD_CAPACITY];unsigned count=plan(t,records,1);
    uint32_t total=0;
    for (unsigned i=0;i<count;i++)
        if (relationship==PC_JF_CPU_RELATION_ALL || record_relationship(records[i])==relationship) total+=ex_size(records[i]);
    *required=total;
    uint32_t used=0;
    for (unsigned i=0;i<count;i++) {
        if (relationship!=PC_JF_CPU_RELATION_ALL && record_relationship(records[i])!=relationship) continue;
        uint32_t size=ex_size(records[i]);
        if (used+size>length) break;
        if (!output) return ACCESS_VIOLATION;
        write_ex(t,records[i],(uint8_t *)output+used);used+=size;
    }
    return length>=total ? SUCCESS : INFO_LENGTH_MISMATCH;
}

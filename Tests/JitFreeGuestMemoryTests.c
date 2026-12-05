// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeGuestMemory.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TEB 0x72000000ULL
#define OUTPUT 0x73000000ULL
#define BASE 0x400000000ULL
static unsigned tests;
int32_t NtQueryPerformanceCounter(int64_t *counter, int64_t *frequency) {
    *counter=123456; if (frequency) *frequency=10000000; return 0;
}
int32_t NtQuerySystemTime(int64_t *time) { *time=134039664000000000LL; return 0; }
static void check(const char *name, int passed) {
    if (!passed) { fprintf(stderr,"FAILED: %s\n",name); exit(1); }
    tests++;
}
static uint64_t call(PCJitFreeGuestMemory *m, uint32_t function, uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
    const uint64_t args[4]={a,b,c,d}; uint64_t value=0;
    assert(pc_jf_memory_call(m,function,args,&value)==UC_ERR_OK); return value;
}
static uint64_t word(uc_engine *uc, uint64_t address, size_t bytes) {
    uint64_t value=0; assert(uc_mem_read(uc,address,&value,bytes)==UC_ERR_OK); return value;
}
static void put(uc_engine *uc, uint64_t address, uint64_t value) {
    assert(uc_mem_write(uc,address,&value,8)==UC_ERR_OK);
}
static uint32_t nt_call(PCJitFreeGuestMemory *m, uint32_t function,
                       uint64_t a, uint64_t b, uint64_t c, uint64_t d, uint64_t e, uint64_t f) {
    const uint64_t args[6]={a,b,c,d,e,f}; uint32_t status=0;
    assert(pc_jf_memory_nt_call(m,function,args,&status)==UC_ERR_OK); return status;
}
static uint32_t dword(const uint8_t *data, size_t offset) {
    uint32_t value; memcpy(&value,data+offset,4); return value;
}
static void load(const char *path, uint8_t *image) {
    uint8_t raw[8192]; FILE *file=fopen(path,"rb"); assert(file);
    size_t length=fread(raw,1,sizeof(raw),file); assert(length>0 && length<sizeof(raw)); fclose(file);
    memset(image,0,0x6000); memcpy(image,raw,0x400);
    uint32_t pe=dword(raw,0x3c); uint16_t count,optional;
    memcpy(&count,raw+pe+6,2); memcpy(&optional,raw+pe+20,2);
    for (unsigned i=0;i<count;i++) {
        size_t section=pe+24+optional+i*40;
        uint32_t rva=dword(raw,section+12),size=dword(raw,section+16),offset=dword(raw,section+20);
        assert(rva<=0x6000 && size<=0x6000-rva && offset<=length && size<=length-offset);
        memcpy(image+rva,raw+offset,size);
    }
}
static void adjacent_reservation_case(void) {
    uc_engine *uc=NULL;PCJitFreeResult result={0};
    assert(uc_open(UC_ARCH_X86,UC_MODE_64,&uc)==UC_ERR_OK);
    assert(uc_mem_map(uc,TEB,4096,3)==UC_ERR_OK && uc_mem_map(uc,OUTPUT,4096,3)==UC_ERR_OK);
    PCJitFreeGuestMemory *memory=pc_jf_memory_create(uc,TEB,2*65536,&result);assert(memory);
    uint64_t first=call(memory,PC_JF_VIRTUAL_ALLOC,0,65536,0x3000,4);
    uint64_t second=call(memory,PC_JF_VIRTUAL_ALLOC,0,65536,0x3000,4);
    check("automatic reservations may be exactly adjacent",first && second==first+65536);
    put(uc,OUTPUT,second);put(uc,OUTPUT+8,0);
    check("NT release at adjacent boundary selects the new allocation",
        nt_call(memory,PC_JF_NT_FREE,UINT64_MAX,OUTPUT,OUTPUT+8,0x8000,0,0)==0 &&
        pc_jf_memory_access(memory,first,65536,3) && !pc_jf_memory_access(memory,second,1,1));
    PCJitFreeMemoryRegion region;uint64_t next;
    check("released boundary is absent while predecessor remains committed",
        pc_jf_memory_query_region(memory,second,&region,&next)==0 &&
        pc_jf_memory_query_region(memory,first+65535,&region,&next)==1 && region.allocation_base==first);
    check("predecessor remains independently releasable",call(memory,PC_JF_VIRTUAL_FREE,first,0,0x8000,0)==1);
    pc_jf_memory_destroy(memory);assert(uc_close(uc)==UC_ERR_OK);
}
static void larger_private_budget_case(void) {
    uc_engine *uc=NULL;PCJitFreeResult r={0};
    assert(uc_open(UC_ARCH_X86,UC_MODE_64,&uc)==UC_ERR_OK);
    assert(uc_mem_map(uc,TEB,4096,3)==UC_ERR_OK && uc_mem_map(uc,OUTPUT,4096,3)==UC_ERR_OK);
    check("oversized private budget cannot create a memory owner",
        !pc_jf_memory_create(uc,TEB,PC_JF_PRIVATE_MEMORY_MAX_BYTES+1,&r) && !r.private_memory_limit_bytes);
    PCJitFreeGuestMemory *m=pc_jf_memory_create(uc,TEB,PC_JF_PRIVATE_MEMORY_DEFAULT_BYTES,&r);assert(m);
    const uint64_t size=PC_JF_PRIVATE_MEMORY_DEFAULT_BYTES+4096;
    check("default private budget rejects reservation over 64 MiB",
        !call(m,PC_JF_VIRTUAL_ALLOC,0,size,0x2000,4) && r.memory_allocation_failures==1 &&
        r.last_allocation_error==8 && r.last_failed_allocation_bytes==size && !r.reserved_bytes_at_allocation_failure);
    pc_jf_memory_destroy(m);memset(&r,0,sizeof(r));
    m=pc_jf_memory_create(uc,TEB,66ULL*1024*1024,&r);assert(m);
    uint64_t base=call(m,PC_JF_VIRTUAL_ALLOC,0,size,0x2000,4);
    PCJitFreeMemoryRegion region;uint64_t next;
    check("explicit larger budget permits a real larger uncommitted reservation",
        base && r.private_memory_limit_bytes==66ULL*1024*1024 && r.peak_guest_reserved_bytes==size &&
        pc_jf_memory_query_region(m,base+size-1,&region,&next)==1 && region.state==0x2000 &&
        !pc_jf_memory_access(m,base,1,UC_PROT_READ));
    check("large reservation commits independent first and last pages",
        call(m,PC_JF_VIRTUAL_ALLOC,base,4096,0x1000,4)==base &&
        call(m,PC_JF_VIRTUAL_ALLOC,base+size-4096,4096,0x1000,4)==base+size-4096 &&
        word(uc,base,8)==0 && word(uc,base+size-4096,8)==0 &&
        !pc_jf_memory_access(m,base+4096,1,UC_PROT_READ));
    put(uc,base,123);put(uc,base+size-4096,456);
    check("larger budget still enforces its remaining reservation capacity",
        !call(m,PC_JF_VIRTUAL_ALLOC,0,2ULL*1024*1024,0x3000,4) &&
        r.last_failed_allocation_bytes==2ULL*1024*1024 && r.reserved_bytes_at_allocation_failure==size &&
        r.last_failed_allocation_flags==0x3000 && r.last_failed_allocation_protect==4 &&
        word(uc,base,8)==123 && word(uc,base+size-4096,8)==456);
    put(uc,OUTPUT,0);put(uc,OUTPUT+8,2ULL*1024*1024);
    call(m,PC_JF_SET_LAST_ERROR,777,0,0,0);
    check("large NT allocation failure preserves caller cells and LastError",
        nt_call(m,PC_JF_NT_ALLOCATE,UINT64_MAX,OUTPUT,0,OUTPUT+8,0x3000,4)==0xc0000017U &&
        word(uc,OUTPUT,8)==0 && word(uc,OUTPUT+8,8)==2ULL*1024*1024 && word(uc,TEB+0x68,4)==777);
    unsigned failures=r.memory_allocation_failures;
    check("invalid NT output pointer never replaces validated allocation evidence",
        nt_call(m,PC_JF_NT_ALLOCATE,UINT64_MAX,0,0,OUTPUT+8,0x3000,4)==0xc0000005U &&
        r.memory_allocation_failures==failures && r.last_failed_allocation_bytes==2ULL*1024*1024);
    check("large reservation releases all pages and budget",
        call(m,PC_JF_VIRTUAL_FREE,base,0,0x8000,0)==1 &&
        pc_jf_memory_query_region(m,base,&region,&next)==0 &&
        pc_jf_memory_query_region(m,base+size-1,&region,&next)==0);
    check("released large budget can be reused",call(m,PC_JF_VIRTUAL_ALLOC,base,size,0x2000,4)==base);
    assert(call(m,PC_JF_VIRTUAL_FREE,base,0,0x8000,0)==1);
    pc_jf_memory_destroy(m);
    check("large memory owner cleanup leaves no owned reservation",!r.outstanding_guest_reserved_bytes);
    m=pc_jf_memory_create(uc,TEB,PC_JF_PRIVATE_MEMORY_MAX_BYTES,&r);
    check("maximum private budget is accepted without eager large allocation",m!=NULL);
    pc_jf_memory_destroy(m);assert(uc_close(uc)==UC_ERR_OK);
}
int main(int argc, char **argv) {
    assert(argc==2);
    adjacent_reservation_case();
    larger_private_budget_case();
    uc_engine *uc=NULL; PCJitFreeResult r={0};
    assert(uc_open(UC_ARCH_X86,UC_MODE_64,&uc)==UC_ERR_OK);
    assert(uc_mem_map(uc,TEB,4096,UC_PROT_READ|UC_PROT_WRITE)==UC_ERR_OK);
    assert(uc_mem_map(uc,OUTPUT,4096,UC_PROT_READ|UC_PROT_WRITE)==UC_ERR_OK);
    PCJitFreeGuestMemory *m=pc_jf_memory_create(uc,TEB,3*4096,&r); assert(m);
#define ALLOC(a,b,c,d) call(m,PC_JF_VIRTUAL_ALLOC,a,b,c,d)
#define PROTECT(a,b,c,d) call(m,PC_JF_VIRTUAL_PROTECT,a,b,c,d)
#define FREE(a,b,c) call(m,PC_JF_VIRTUAL_FREE,a,b,c,0)
#define ERROR() call(m,PC_JF_GET_LAST_ERROR,0,0,0,0)
    check("reservation rounds address and page-crossing size",ALLOC(BASE+4095,2,0x2000,4)==BASE);
    PCJitFreeMemoryRegion region={0};uint64_t next_region=0;
    check("query preserves true reserve state and original allocation protection",
        pc_jf_memory_query_region(m,BASE+123,&region,&next_region)==1 && region.base==BASE &&
        region.allocation_base==BASE && region.region_size==8192 && region.state==0x2000 &&
        region.protect==0 && region.allocation_protect==4 && region.type==0x20000);
    check("query misses round address without inventing an allocation",
        pc_jf_memory_query_region(m,BASE-17,&region,&next_region)==0 && !region.region_size && next_region==BASE);
    check("reserved pages have no guest access",!pc_jf_memory_access(m,BASE,1,UC_PROT_READ));
    check("commit rounds within existing reservation",ALLOC(BASE+17,11,0x1000,4)==BASE &&
        pc_jf_memory_access(m,BASE,4096,UC_PROT_WRITE) && !pc_jf_memory_access(m,BASE+4096,1,UC_PROT_READ));
    check("query forward run stops where commit state changes",
        pc_jf_memory_query_region(m,BASE+99,&region,&next_region)==1 && region.region_size==4096 &&
        region.state==0x1000 && region.protect==4 &&
        pc_jf_memory_query_region(m,BASE+4096,&region,&next_region)==1 && region.state==0x2000 &&
        region.region_size==4096 && region.allocation_base==BASE);
    const uint64_t pattern=0x1122334455667788ULL;
    assert(uc_mem_write(uc,BASE,&pattern,8)==UC_ERR_OK);
    check("recommit preserves existing bytes",ALLOC(BASE,4096,0x1000,4)==BASE && word(uc,BASE,8)==pattern);
    check("protect crossing uncommitted page is atomic",!PROTECT(BASE,8192,32,OUTPUT) &&
        pc_jf_memory_access(m,BASE,1,UC_PROT_WRITE) && !pc_jf_memory_access(m,BASE,1,UC_PROT_EXEC));
    check("invalid output pointer leaves protection intact",!PROTECT(BASE,4096,32,0) && ERROR()==998 &&
        pc_jf_memory_access(m,BASE,4096,UC_PROT_WRITE));
    check("unsupported guard flag fails explicitly",!PROTECT(BASE,4096,0x104,OUTPUT) && ERROR()==87);
    check("commit crossing pages zeroes only new pages",ALLOC(BASE+4095,2,0x1000,4)==BASE &&
        word(uc,BASE,8)==pattern && word(uc,BASE+4096,8)==0);
    check("guest RX and old protection reflect Windows flags",PROTECT(BASE+4095,2,32,OUTPUT) && word(uc,OUTPUT,4)==4 &&
        pc_jf_memory_access(m,BASE,8192,UC_PROT_EXEC) && !pc_jf_memory_access(m,BASE,1,UC_PROT_WRITE));
    check("query interior page returns forward size and unchanged allocation protection",
        pc_jf_memory_query_region(m,BASE+4097,&region,&next_region)==1 && region.base==BASE+4096 &&
        region.region_size==4096 && region.protect==32 && region.allocation_protect==4);
    check("out of range commit cannot allocate implicitly",!ALLOC(BASE+8192,4096,0x1000,4) && ERROR()==487);
    check("conflicting reservation fails",!ALLOC(BASE,4096,0x3000,4) && ERROR()==487);
    check("overflows rejected without mapping",!ALLOC(UINT64_MAX-1,4096,0x3000,4) && ERROR()==87);
    check("fixed address in null page is never treated as automatic",!ALLOC(1,4096,0x3000,4) && ERROR()==487);
    check("unsupported allocation flags fail explicitly",!ALLOC(0,4096,0x203000,4) && ERROR()==87);
    check("reservation byte budget enforced",!ALLOC(0,8192,0x3000,4) && ERROR()==8);
    check("release requires original base and zero size",!FREE(BASE+4096,0,0x8000) &&
        !FREE(BASE,1,0x8000) && pc_jf_memory_access(m,BASE,8192,UC_PROT_EXEC));
    check("whole-region zero-size decommit",FREE(BASE,0,0x4000) && !pc_jf_memory_access(m,BASE,1,UC_PROT_READ));
    check("decommit query is reserved rather than committed noaccess",
        pc_jf_memory_query_region(m,BASE,&region,&next_region)==1 && region.state==0x2000 &&
        region.protect==0 && region.region_size==8192);
    check("recommit after decommit restores zero bytes",ALLOC(BASE,8192,0x1000,4)==BASE && word(uc,BASE,8)==0);
    check("PAGE_NOACCESS is committed not reserved",PROTECT(BASE,4096,1,OUTPUT) && word(uc,OUTPUT,4)==4 &&
        !pc_jf_memory_access(m,BASE,1,UC_PROT_READ));
    check("query distinguishes committed noaccess and adjacent readable page",
        pc_jf_memory_query_region(m,BASE,&region,&next_region)==1 && region.state==0x1000 &&
        region.protect==1 && region.region_size==4096 && region.allocation_protect==4);
    check("restoring noaccess returns original committed protection",PROTECT(BASE,4096,4,OUTPUT) && word(uc,OUTPUT,4)==1);
    check("last error is shared with guest TEB",call(m,PC_JF_SET_LAST_ERROR,1234,0,0,0)==0 &&
        ERROR()==1234 && word(uc,TEB+0x68,4)==1234);
    check("successful calls preserve last error",FREE(BASE,0,0x8000) && ERROR()==1234 &&
        !pc_jf_memory_access(m,BASE,1,UC_PROT_READ));
    check("released ownership query misses and preserves guest LastError",
        pc_jf_memory_query_region(m,BASE,&region,&next_region)==0 && !region.region_size && ERROR()==1234);
    memset(&region,0x5a,sizeof(region));PCJitFreeMemoryRegion sentinel=region;next_region=123;
    check("invalid queries preserve native output cells",
        pc_jf_memory_query_region(m,UINT64_MAX,&region,&next_region)==-1 &&
        !memcmp(&region,&sentinel,sizeof(region)) && next_region==123 &&
        pc_jf_memory_query_region(NULL,BASE,&region,&next_region)==-1 &&
        pc_jf_memory_query_region(m,BASE,NULL,&next_region)==-1 &&
        pc_jf_memory_query_region(m,BASE,&region,NULL)==-1);
    check("freed address can be reused with zeros",ALLOC(BASE,4096,0x3000,64)==BASE && word(uc,BASE,8)==0);
    check("flush rejects foreign process handle",!call(m,PC_JF_FLUSH_INSTRUCTION_CACHE,42,BASE,6,0) && ERROR()==6);
    check("flush validates overflowing guest range",!call(m,PC_JF_FLUSH_INSTRUCTION_CACHE,UINT64_MAX,UINT64_MAX-3,9,0));
    check("current process pseudo-handle is pointer sized",call(m,PC_JF_CURRENT_PROCESS,0,0,0,0)==UINT64_MAX);
    check("range and entire-process cache flushes succeed",call(m,PC_JF_FLUSH_INSTRUCTION_CACHE,UINT64_MAX,BASE,6,0) &&
        call(m,PC_JF_FLUSH_INSTRUCTION_CACHE,UINT64_MAX,0,0,0) && r.instruction_cache_flushes==2);
    check("execution/read/write access validates every page",pc_jf_memory_access(m,BASE,4096,7) &&
        !pc_jf_memory_access(m,BASE+4095,2,1) && !pc_jf_memory_access(m,UINT64_MAX,8,1));
    assert(FREE(BASE,0,0x8000));
    call(m,PC_JF_SET_LAST_ERROR,777,0,0,0);
    put(uc,OUTPUT,0); put(uc,OUTPUT+8,0x1001);
#define NT_ALLOC(process,base,bits,size,flags,protect) nt_call(m,PC_JF_NT_ALLOCATE,process,base,bits,size,flags,protect)
#define NT_PROTECT(base,size,protect,old) nt_call(m,PC_JF_NT_PROTECT,UINT64_MAX,base,size,protect,old,0)
#define NT_FREE(base,size,flags) nt_call(m,PC_JF_NT_FREE,UINT64_MAX,base,size,flags,0,0)
    check("NT foreign handle fails without allocation or LastError mutation",
        NT_ALLOC(0,OUTPUT,0,OUTPUT+8,0x3000,4)==0xc0000008U && word(uc,OUTPUT,8)==0 && ERROR()==777);
    check("NT invalid in/out pointer rejected before mapping",
        NT_ALLOC(UINT64_MAX,0,0,OUTPUT+8,0x3000,4)==0xc0000005U && ERROR()==777);
    check("NT overlapping output cells rejected",
        NT_ALLOC(UINT64_MAX,OUTPUT,0,OUTPUT+4,0x3000,4)==0xc000000dU);
    check("NT unsupported ZeroBits fails explicitly",
        NT_ALLOC(UINT64_MAX,OUTPUT,1,OUTPUT+8,0x3000,4)==0xc00000bbU);
    put(uc,OUTPUT+8,0);
    check("NT zero RegionSize invalid without pointer mutation",
        NT_ALLOC(UINT64_MAX,OUTPUT,0,OUTPUT+8,0x3000,4)==0xc000000dU && word(uc,OUTPUT,8)==0);
    put(uc,OUTPUT+8,0x1001);
    check("NT allocate writes rounded base and size and preserves LastError",
        NT_ALLOC(UINT64_MAX,OUTPUT,0,OUTPUT+8,0x3000,4)==0 && word(uc,OUTPUT+8,8)==8192 && ERROR()==777);
    uint64_t nt_base=word(uc,OUTPUT,8); assert(nt_base && pc_jf_memory_access(m,nt_base,8192,3));
    check("NT no-memory status preserves cells and LastError",
        NT_ALLOC(UINT64_MAX,OUTPUT+32,0,OUTPUT+8,0x3000,4)==0xc0000017U && word(uc,OUTPUT+32,8)==0 && ERROR()==777);
    put(uc,OUTPUT,nt_base+13); put(uc,OUTPUT+8,8);
    check("NT invalid old-protection pointer leaves mappings writable",
        NT_PROTECT(OUTPUT,OUTPUT+8,32,0)==0xc0000005U && pc_jf_memory_access(m,nt_base,4096,3));
    check("NT protect adjusts both in/out cells and old Windows protection",
        NT_PROTECT(OUTPUT,OUTPUT+8,32,OUTPUT+16)==0 && word(uc,OUTPUT,8)==nt_base &&
        word(uc,OUTPUT+8,8)==4096 && word(uc,OUTPUT+16,4)==4 && ERROR()==777 &&
        pc_jf_memory_access(m,nt_base,4096,5) && !pc_jf_memory_access(m,nt_base,1,2));
    check("NT release requires zero RegionSize",
        NT_FREE(OUTPUT,OUTPUT+8,0x8000)==0xc000000dU && pc_jf_memory_access(m,nt_base,1,4));
    put(uc,OUTPUT+8,0);
    check("NT decommit reports full region and recommit zeroes it",
        NT_FREE(OUTPUT,OUTPUT+8,0x4000)==0 && word(uc,OUTPUT+8,8)==8192 &&
        !pc_jf_memory_access(m,nt_base,1,1) && ALLOC(nt_base,8192,0x1000,4)==nt_base && word(uc,nt_base,8)==0);
    put(uc,nt_base,nt_base); put(uc,nt_base+8,4096);
    check("NT changing protection of its own output cells rejected explicitly",
        NT_PROTECT(nt_base,nt_base+8,2,OUTPUT+16)==0xc00000bbU && pc_jf_memory_access(m,nt_base,4096,3));
    put(uc,OUTPUT,nt_base); put(uc,OUTPUT+8,0);
    check("NT release clears caller outputs and guest reservation",
        NT_FREE(OUTPUT,OUTPUT+8,0x8000)==0 && word(uc,OUTPUT,8)==0 && word(uc,OUTPUT+8,8)==0 &&
        !pc_jf_memory_access(m,nt_base,1,1) && ERROR()==777);
    put(uc,OUTPUT,nt_base);
    check("NT absent reservation returns memory-not-allocated",
        NT_FREE(OUTPUT,OUTPUT+8,0x8000)==0xc00000a0U && ERROR()==777);
    const uint64_t adopted=0x77000000ULL;
    check("adoption refuses absent maps",pc_jf_memory_adopt(m,adopted,4096,4)==UC_ERR_ARG);
    assert(uc_mem_map(uc,adopted,4096,UC_PROT_READ|UC_PROT_WRITE)==UC_ERR_OK);
    put(uc,adopted,0x1020304050607080ULL);
    check("adoption checks alignment and complete mapped span",
        pc_jf_memory_adopt(m,adopted+4096,4096,4)==UC_ERR_ARG &&
        pc_jf_memory_adopt(m,adopted,4095,4)==UC_ERR_ARG &&
        pc_jf_memory_adopt(m,adopted,8192,4)==UC_ERR_ARG);
    check("adoption rejects incorrect actual protection without changing bytes",
        pc_jf_memory_adopt(m,adopted,4096,2)==UC_ERR_ARG && word(uc,adopted,8)==0x1020304050607080ULL);
    check("adoption transfers access and reservation accounting",
        pc_jf_memory_adopt(m,adopted,4096,4)==UC_ERR_OK && pc_jf_memory_access(m,adopted,4096,3) &&
        !pc_jf_memory_access(m,adopted,1,4) && word(uc,adopted,8)==0x1020304050607080ULL);
    check("double adoption cannot duplicate accounting",pc_jf_memory_adopt(m,adopted,4096,4)==UC_ERR_ARG);
    put(uc,OUTPUT,adopted);put(uc,OUTPUT+8,0);
    check("Wine can NT release adopted parameters and revoke access",
        NT_FREE(OUTPUT,OUTPUT+8,0x8000)==0 && !pc_jf_memory_access(m,adopted,1,1) && ERROR()==777);
    uint64_t unreadable=0;
    check("released parameter backing is unmapped",uc_mem_read(uc,adopted,&unreadable,8)==UC_ERR_READ_UNMAPPED);
    assert(uc_mem_map(uc,adopted,4*4096,UC_PROT_READ|UC_PROT_WRITE)==UC_ERR_OK);
    check("adoption enforces reservation budget without granting access",
        pc_jf_memory_adopt(m,adopted,4*4096,4)==UC_ERR_NOMEM && !pc_jf_memory_access(m,adopted,1,1));
    assert(uc_mem_unmap(uc,adopted,4*4096)==UC_ERR_OK);
    assert(ALLOC(BASE,4096,0x3000,64)==BASE);
    pc_jf_memory_destroy(m);
    check("unfinished reservation is reported on teardown",r.outstanding_guest_reserved_bytes==4096);
    assert(uc_close(uc)==UC_ERR_OK);
    // Real x64 calls through the production module runner, not a memory API mock.
    uint8_t original[0x6000],image[0x6000]; load(argv[1],original);
    const PCJitFreeSection sections[]={{0x1000,4096,5},{0x2000,4096,3},{0x3000,4096,3},
                                      {0x4000,4096,1},{0x5000,4096,1}};
    PCJitFreeImport imports[7];
    for (unsigned i=0;i<7;i++) imports[i]=(PCJitFreeImport){0x3080+i*8,PC_JF_VIRTUAL_ALLOC+i};
    for (unsigned repeat=0;repeat<25;repeat++) {
        memcpy(image,original,sizeof(image));
        PCJitFreeModule main={image,sizeof(image),0x140000000ULL,0x1000,0,imports,7,sections,5,NULL};
        pc_jit_free_wine_run_modules(&main,1,0,&r);
        if (r.status || !r.returned || r.return_value || r.memory_api_calls!=15 ||
            r.memory_allocations!=1 || r.memory_releases!=1 || r.instruction_cache_flushes!=2 ||
            r.peak_guest_reserved_bytes!=4096 || r.outstanding_guest_reserved_bytes ||
            dword(image,0x2008)!=42 || dword(image,0x200c)!=43 || dword(image,0x2014)!=1 || dword(image,0x2018)!=87) {
            fprintf(stderr,"module status=%d engine=%d ret=%llu calls=%u values=%u/%u/%u/%u\n",r.status,r.engine_error,
                (unsigned long long)r.return_value,r.memory_api_calls,dword(image,0x2008),dword(image,0x200c),
                dword(image,0x2014),dword(image,0x2018)); return 1;
        }
    }
    check("original x64 allocate/RX/42/rewrite/43/recommit/free workload",1);
    memcpy(image,original,sizeof(image));
    // Set the first VirtualProtect request to READONLY, so the subsequent
    // indirect x64 call must fail instruction fetch in the real engine.
    const uint8_t request[]={0x41,0xb8,0x20,0,0,0}; size_t offset=0;
    for (size_t i=0x1000;i<0x1400-sizeof(request);i++)
        if (!memcmp(image+i,request,sizeof(request))) { offset=i; break; }
    assert(offset); image[offset+2]=2;
    PCJitFreeModule main={image,sizeof(image),0x140000000ULL,0x1000,0,imports,7,sections,5,NULL};
    pc_jit_free_wine_run_modules(&main,1,0,&r);
    check("guest cannot execute READONLY data",r.status==PC_JF_ENGINE && r.engine_error==UC_ERR_FETCH_PROT && !r.returned);
    check("fault report identifies actual forbidden guest fetch",
        r.fault_instruction_pointer==0x300000000ULL && r.fault_address==0x300000000ULL &&
        r.fault_access_type==UC_MEM_FETCH_PROT);
    memcpy(image,original,sizeof(image));
    const uint8_t loop[]={0x53,0x48,0x83,0xec,0x20,0xbb,0x88,0x13,0,0,
        0xff,0x15,0x90,0x20,0,0,0xff,0xcb,0x75,0xf6,0x31,0xc0,0x48,0x83,0xc4,0x20,0x5b,0xc3};
    memcpy(image+0x1000,loop,sizeof(loop));
    pc_jit_free_wine_run_modules(&main,1,0,&r);
    check("memory API loop cannot exceed process call budget",r.status==PC_JF_BUDGET && !r.returned && r.memory_api_calls==4096);
    printf("{\"passed\":true,\"testCases\":%u,\"repeatedRuns\":25,\"hostExecutableAllocationRequested\":false,"
           "\"physicalIPhoneTested\":false,\"gtaVTested\":false}\n",tests);
    return 0;
}

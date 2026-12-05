// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeGuestMemory.h"
#include <stdlib.h>
#include <string.h>
#ifdef PC_JSNOW_NATIVE_MAIN
#include <stdio.h>
#endif
#ifdef PC_BLINK_DIRECT_BACKING
#include "BlinkUnicornAdapter.h"
#endif

#define PAGE 4096ULL
#define GRANULARITY 65536ULL
#define FIRST_ADDRESS 0x300000000ULL
#define ADDRESS_END 0x00007fffffff0000ULL
#ifndef PC_JF_RESERVATION_LIMIT
#define PC_JF_RESERVATION_LIMIT 256
#endif
#if PC_JF_RESERVATION_LIMIT < 256 || PC_JF_RESERVATION_LIMIT > 16384
#error Reservation metadata capacity must stay bounded between 256 and 16384
#endif
#define RESERVATIONS PC_JF_RESERVATION_LIMIT
#define COMMIT 0x1000U
#define RESERVE 0x2000U
#define DECOMMIT 0x4000U
#define RELEASE 0x8000U
#define INVALID_PARAMETER 87U
#define INVALID_ADDRESS 487U
#define NO_MEMORY 8U
#define NO_ACCESS 998U

typedef struct {
    uint64_t base;
    size_t length;
    // Zero means reserved/uncommitted; PAGE_NOACCESS (1) is committed.
    uint32_t *pages;
    uint32_t allocation_protect;
    int borrowed;
} Reservation;
struct PCJitFreeGuestMemory {
    uc_engine *uc;
    uint64_t teb;
    size_t maximum_bytes, reserved_bytes;
    uint32_t reservation_count;
    PCJitFreeResult *result;
    Reservation reservations[RESERVATIONS];
};
static void reservation_added(PCJitFreeGuestMemory *m) {
    m->reservation_count++;
    if(m->reservation_count>m->result->peak_guest_reservation_count)
        m->result->peak_guest_reservation_count=m->reservation_count;
}
uc_err pc_jf_memory_select_thread(PCJitFreeGuestMemory *m, uint64_t teb) {
    uint32_t last_error;
    if (!m || !teb) return UC_ERR_ARG;
    uc_err err=uc_mem_read(m->uc,teb+0x68,&last_error,4);
    if (!err) m->teb=teb;
    return err;
}
static int permissions(uint32_t protection, uint32_t *result) {
    switch (protection) {
    case 1: *result=UC_PROT_NONE; break;
    case 2: *result=UC_PROT_READ; break;
    case 4: *result=UC_PROT_READ|UC_PROT_WRITE; break;
    case 16: *result=UC_PROT_EXEC; break;
    case 32: *result=UC_PROT_READ|UC_PROT_EXEC; break;
    case 64: *result=UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC; break;
    default: return 0; // Private memory has no copy-on-write backing.
    }
    return 1;
}
static int page_range(uint64_t address, uint64_t size, uint64_t *base, uint64_t *end) {
    if (!size || address>=ADDRESS_END || size>ADDRESS_END-address || address+size>UINT64_MAX-(PAGE-1)) return 0;
    *base=address&~(PAGE-1); *end=(address+size+PAGE-1)&~(PAGE-1);
    return *end<=ADDRESS_END && *end>*base;
}
static Reservation *find(PCJitFreeGuestMemory *m, uint64_t base, uint64_t end) {
    for (size_t i=0;i<RESERVATIONS;i++) {
        Reservation *r=&m->reservations[i];
        if (r->length && base>=r->base && base-r->base<r->length &&
            end>=base && end-r->base<=r->length) return r;
    }
    return NULL;
}
static uc_err error(PCJitFreeGuestMemory *m, uint32_t number, uint64_t *returned) {
    *returned=0;
    return uc_mem_write(m->uc,m->teb+0x68,&number,4);
}
static uc_err allocation_error(PCJitFreeGuestMemory *m,const uint64_t a[4],
                               uint32_t number,uint64_t *returned) {
    PCJitFreeResult *r=m->result;
    if(r->memory_allocation_failures<UINT32_MAX)r->memory_allocation_failures++;
    r->last_failed_allocation_base=a[0];r->last_failed_allocation_bytes=a[1];
    r->last_failed_allocation_flags=(uint32_t)a[2];r->last_failed_allocation_protect=(uint32_t)a[3];
    r->reserved_bytes_at_allocation_failure=m->reserved_bytes;r->last_allocation_error=number;
#ifdef PC_JSNOW_NATIVE_MAIN
    size_t active=0;for(size_t i=0;i<RESERVATIONS;i++)active+=m->reservations[i].length!=0;
    fprintf(stderr,"[native-private-allocation-failure] error=%u reservations=%zu/%u reserved=%zu budget=%zu request=%llu\n",
        number,active,(unsigned)RESERVATIONS,m->reserved_bytes,m->maximum_bytes,(unsigned long long)a[1]);
#endif
    return error(m,number,returned);
}
static uc_err clear_page(PCJitFreeGuestMemory *m, uint64_t address) {
    const uint8_t zero[4096]={0};
    return uc_mem_write(m->uc,address,zero,sizeof(zero));
}
// uc_mem_read/write are debugger-like operations that do not enforce guest
// permissions. Validate output pointers against the actual map before use.
static int mapped_access(uc_engine *uc, uint64_t address, size_t bytes, uint32_t flags) {
    if (!bytes || bytes>UINT64_MAX-address) return 0;
    uc_mem_region *regions=NULL; uint32_t count=0;
    if (uc_mem_regions(uc,&regions,&count)!=UC_ERR_OK) return 0;
    uint64_t cursor=address, end=address+bytes;
    while (cursor<end) {
        int found=0;
        for (uint32_t i=0;i<count;i++) {
            if (cursor>=regions[i].begin && cursor<=regions[i].end && (regions[i].perms&flags)==flags) {
                uint64_t next=regions[i].end==UINT64_MAX ? end : regions[i].end+1;
                cursor=next<end ? next : end; found=1; break;
            }
        }
        if (!found) break;
    }
    uc_free(regions); return cursor==end;
}
static int compare_region_begin(const void *left,const void *right) {
    const uc_mem_region *a=left,*b=right;
    return a->begin<b->begin ? -1 : a->begin>b->begin;
}
static uint64_t choose_base_from_regions(uc_mem_region *regions,uint32_t count,uint64_t requested,size_t length) {
    // The checked CPU already returns address-sorted regions. Other engines
    // need not do so: sort only that owned inventory, never guest mappings.
    for(uint32_t i=1;i<count;i++)if(regions[i].begin<regions[i-1].begin) {
        qsort(regions,count,sizeof(*regions),compare_region_begin);break;
    }
    uint64_t candidate=requested ? requested : FIRST_ADDRESS;
    // One forward pass preserves first-fit and fixed-address rejection. The
    // former restart-per-overlap algorithm rescanned the entire inventory for
    // every occupied64-KiB address, becoming cubic across many allocations.
    for(uint32_t i=0;i<count;i++) {
        if(candidate>=ADDRESS_END || length>ADDRESS_END-candidate)return 0;
        if(regions[i].end<candidate)continue;
        if(regions[i].begin>=candidate+length)break;
        if(requested || regions[i].end>ADDRESS_END-GRANULARITY)return 0;
        candidate=(regions[i].end+GRANULARITY)&~(GRANULARITY-1);
    }
    return candidate>=ADDRESS_END || length>ADDRESS_END-candidate ? 0 : candidate;
}
static uc_err choose_base(PCJitFreeGuestMemory *m, uint64_t requested, size_t length, uint64_t *base) {
    uc_mem_region *regions=NULL; uint32_t count=0;
    uc_err status=uc_mem_regions(m->uc,&regions,&count);
    if(status)return status;
    uint64_t candidate=choose_base_from_regions(regions,count,requested,length);
    uc_free(regions); *base=candidate; return UC_ERR_OK;
}
static uc_err allocate(PCJitFreeGuestMemory *m, const uint64_t a[4], uint64_t *returned) {
    uint32_t flags=(uint32_t)a[2], protect=(uint32_t)a[3], perms=0;
    uint64_t base=0,end=0;
    if ((flags!=COMMIT && flags!=RESERVE && flags!=(COMMIT|RESERVE)) ||
        !permissions(protect,&perms) || !page_range(a[0],a[1],&base,&end))
        return allocation_error(m,a,INVALID_PARAMETER,returned);
    // NULL + MEM_COMMIT allocates a new reservation as Windows does.
    if ((flags&RESERVE) || !a[0]) {
        Reservation *r=NULL;
        for (size_t i=0;i<RESERVATIONS;i++) if (!m->reservations[i].length) { r=&m->reservations[i]; break; }
        if (a[0]) base=a[0]&~(GRANULARITY-1);
        if (a[0] && base<GRANULARITY) return allocation_error(m,a,INVALID_ADDRESS,returned);
        uint64_t length=end-base;
        if (!r || length>m->maximum_bytes-m->reserved_bytes) return allocation_error(m,a,NO_MEMORY,returned);
        uc_err status=choose_base(m,a[0] ? base : 0,(size_t)length,&base);
        if (status) return status;
        if (!base) return allocation_error(m,a,a[0] ? INVALID_ADDRESS : NO_MEMORY,returned);
        uint32_t *pages=calloc((size_t)length/PAGE,sizeof(*pages));
        if (!pages) return allocation_error(m,a,NO_MEMORY,returned);
        status=uc_mem_map(m->uc,base,(size_t)length,flags&COMMIT ? perms : UC_PROT_NONE);
        if (status) { free(pages); return status==UC_ERR_NOMEM ? allocation_error(m,a,NO_MEMORY,returned) : status; }
        *r=(Reservation){.base=base,.length=(size_t)length,.pages=pages,
            .allocation_protect=protect}; m->reserved_bytes+=(size_t)length;
        if (flags&COMMIT) for (size_t i=0;i<length/PAGE;i++) pages[i]=protect;
        m->result->memory_allocations++;reservation_added(m);
        if (m->reserved_bytes>m->result->peak_guest_reserved_bytes) m->result->peak_guest_reserved_bytes=m->reserved_bytes;
        *returned=base; return UC_ERR_OK;
    }
    Reservation *r=find(m,base,end);
    if (!r || r->borrowed) return allocation_error(m,a,INVALID_ADDRESS,returned);
    for (uint64_t page=base;page<end;page+=PAGE) {
        size_t index=(size_t)(page-r->base)/PAGE;
        // Recommit does not destroy bytes or change existing protection.
        if (r->pages[index]) continue;
        uc_err status=clear_page(m,page);
        if (status) return status;
        status=uc_mem_protect(m->uc,page,PAGE,perms);
        if (status) return status;
        r->pages[index]=protect;
    }
    *returned=base; return UC_ERR_OK;
}
static uc_err protect(PCJitFreeGuestMemory *m, const uint64_t a[4], uint64_t *returned) {
    uint64_t base=0,end=0; uint32_t perms=0;
    if (!permissions((uint32_t)a[2],&perms) || !page_range(a[0],a[1],&base,&end))
        return error(m,INVALID_PARAMETER,returned);
    Reservation *r=find(m,base,end);
    if (!r || r->borrowed) return error(m,INVALID_ADDRESS,returned);
    for (size_t i=(size_t)(base-r->base)/PAGE;i<(end-r->base)/PAGE;i++)
        if (!r->pages[i]) return error(m,INVALID_ADDRESS,returned);
    if (!mapped_access(m->uc,a[3],4,UC_PROT_WRITE)) return error(m,NO_ACCESS,returned);
    uint32_t old=r->pages[(base-r->base)/PAGE];
    // Store while the output pointer still has its original writable mapping.
    uc_err status=uc_mem_write(m->uc,a[3],&old,4);
    if (status) return status;
    status=uc_mem_protect(m->uc,base,(size_t)(end-base),perms);
    if (status) return status;
    for (size_t i=(size_t)(base-r->base)/PAGE;i<(end-r->base)/PAGE;i++) r->pages[i]=(uint32_t)a[2];
    *returned=1; return UC_ERR_OK;
}
static uc_err release(PCJitFreeGuestMemory *m, const uint64_t a[4], uint64_t *returned) {
    uint32_t flags=(uint32_t)a[2]; uint64_t base=0,end=0;
    if (flags!=RELEASE && flags!=DECOMMIT) return error(m,INVALID_PARAMETER,returned);
    if (flags==RELEASE || !a[1]) {
        Reservation *r=find(m,a[0],a[0]);
        if (!r || r->borrowed || r->base!=a[0] || (flags==RELEASE && a[1])) return error(m,INVALID_PARAMETER,returned);
        base=r->base; end=base+r->length;
        if (flags==RELEASE) {
            uc_err status=uc_mem_unmap(m->uc,base,r->length);
            if (status) return status;
            m->reserved_bytes-=r->length; free(r->pages); memset(r,0,sizeof(*r));
            m->reservation_count--;m->result->memory_releases++; *returned=1; return UC_ERR_OK;
        }
    } else if (!page_range(a[0],a[1],&base,&end)) return error(m,INVALID_PARAMETER,returned);
    Reservation *r=find(m,base,end);
    if (!r || r->borrowed) return error(m,INVALID_ADDRESS,returned);
    uc_err status=uc_mem_protect(m->uc,base,(size_t)(end-base),UC_PROT_NONE);
    if (status) return status;
    status=uc_ctl_remove_cache(m->uc,base,end);
    if (status) return status;
    for (uint64_t page=base;page<end;page+=PAGE) {
        status=clear_page(m,page); if (status) return status;
        r->pages[(page-r->base)/PAGE]=0;
    }
    *returned=1; return UC_ERR_OK;
}
PCJitFreeGuestMemory *pc_jf_memory_create(uc_engine *uc, uint64_t teb,
                                        size_t maximum_bytes, PCJitFreeResult *result) {
    if (!uc || !teb || !maximum_bytes || maximum_bytes>PC_JF_PRIVATE_MEMORY_MAX_BYTES || !result) return NULL;
    PCJitFreeGuestMemory *m=calloc(1,sizeof(*m));
    if (m) { m->uc=uc; m->teb=teb; m->maximum_bytes=maximum_bytes; m->result=result;
        result->private_memory_limit_bytes=maximum_bytes;result->reservation_slot_limit=RESERVATIONS; }
    return m;
}
uc_err pc_jf_memory_adopt(PCJitFreeGuestMemory *m,uint64_t base,size_t length,uint32_t protection) {
    uint32_t perms=0;
    if (!m || base<GRANULARITY || (base&(GRANULARITY-1)) || !length || (length&(PAGE-1)) ||
        base>=ADDRESS_END || length>ADDRESS_END-base || !permissions(protection,&perms)) return UC_ERR_ARG;
    Reservation *slot=NULL;
    const uint64_t end=base+length;
    for (size_t i=0;i<RESERVATIONS;i++) {
        Reservation *r=&m->reservations[i];
        if (!r->length) { if (!slot) slot=r;continue; }
        if (base<r->base+r->length && r->base<end) return UC_ERR_ARG;
    }
    if (!slot || length>m->maximum_bytes-m->reserved_bytes) return UC_ERR_NOMEM;
    uc_mem_region *regions=NULL;uint32_t count=0;
    uc_err status=uc_mem_regions(m->uc,&regions,&count);
    if (status) return status;
    uint64_t cursor=base;
    while (cursor<end) {
        int found=0;
        for (uint32_t i=0;i<count;i++) {
            if (cursor>=regions[i].begin && cursor<=regions[i].end && regions[i].perms==perms) {
                cursor=regions[i].end>=end-1 ? end : regions[i].end+1;
                found=1;break;
            }
        }
        if (!found) break;
    }
    uc_free(regions);
    if (cursor!=end) return UC_ERR_ARG;
    uint32_t *pages=malloc(length/PAGE*sizeof(*pages));
    if (!pages) return UC_ERR_NOMEM;
    for (size_t i=0;i<length/PAGE;i++) pages[i]=protection;
    *slot=(Reservation){.base=base,.length=length,.pages=pages,
        .allocation_protect=protection};m->reserved_bytes+=length;
    m->result->memory_allocations++;reservation_added(m);
    if (m->reserved_bytes>m->result->peak_guest_reserved_bytes)
        m->result->peak_guest_reserved_bytes=m->reserved_bytes;
    return UC_ERR_OK;
}
static uc_err shared_mapping_error(PCJitFreeGuestMemory *m,size_t length,uc_err error,unsigned stage) {
    m->result->shared_mapping_failures++;
    m->result->last_shared_mapping_error=error;
    m->result->last_failed_shared_mapping_bytes=length;
    m->result->shared_reserved_bytes_at_failure=m->reserved_bytes;
    m->result->last_shared_mapping_stage=stage;
    m->result->last_shared_reservation_count=m->reservation_count;
    if(stage==PC_JF_SHARED_MAP_SLOTS)m->result->shared_reservation_slot_failures++;
#ifdef PC_JSNOW_NATIVE_MAIN
    if(m->result->shared_mapping_failures==1)
        fprintf(stderr,"[native-shared-map-failure] error=%u stage=%u bytes=%zu reservations=%u/%u reserved=%zu limit=%zu\n",
            (unsigned)error,stage,length,m->reservation_count,(unsigned)RESERVATIONS,m->reserved_bytes,m->maximum_bytes);
#endif
    return error; // A native map failure must not change Windows LastError.
}
uc_err pc_jf_memory_map_shared(PCJitFreeGuestMemory *m,void *storage,size_t length,uint64_t *address) {
    if(!m || !storage || !address || ((uintptr_t)storage&(PAGE-1)) ||
       !length || (length&(PAGE-1)) || length>UINTPTR_MAX-(uintptr_t)storage)return UC_ERR_ARG;
    Reservation *slot=NULL;
    for(size_t i=0;i<RESERVATIONS;i++)if(!m->reservations[i].length) { slot=&m->reservations[i];break; }
    if(!slot)return shared_mapping_error(m,length,UC_ERR_NOMEM,PC_JF_SHARED_MAP_SLOTS);
    if(length>m->maximum_bytes-m->reserved_bytes)return shared_mapping_error(m,length,UC_ERR_NOMEM,PC_JF_SHARED_MAP_BYTES);
    uint64_t base=0;uc_err status=choose_base(m,0,length,&base);
    if(status)return shared_mapping_error(m,length,status,PC_JF_SHARED_MAP_ADDRESS_QUERY);
    if(!base)return shared_mapping_error(m,length,UC_ERR_NOMEM,PC_JF_SHARED_MAP_ADDRESS_SPACE);
    uint32_t *pages=malloc(length/PAGE*sizeof(*pages));
    if(!pages)return shared_mapping_error(m,length,UC_ERR_NOMEM,PC_JF_SHARED_MAP_METADATA);
    status=uc_mem_map_ptr(m->uc,base,length,UC_PROT_READ|UC_PROT_WRITE,storage);
#ifdef PC_BLINK_DIRECT_BACKING
    // GPU writes must be visible without mirror publication overwriting them.
    if(!status && !uc_blink_is_direct_backed(m->uc,base,length)) {
        uc_err removed=uc_mem_unmap(m->uc,base,length);
        free(pages);
        return shared_mapping_error(m,length,removed ? removed : UC_ERR_ARG,PC_JF_SHARED_MAP_BACKING);
    }
#endif
    if(status) { free(pages);return shared_mapping_error(m,length,status,PC_JF_SHARED_MAP_ENGINE); }
    for(size_t i=0;i<length/PAGE;i++)pages[i]=4;
    *slot=(Reservation){.base=base,.length=length,.pages=pages,.allocation_protect=4,.borrowed=1};
    m->reserved_bytes+=length;m->result->memory_allocations++;reservation_added(m);
    if(m->reserved_bytes>m->result->peak_guest_reserved_bytes)m->result->peak_guest_reserved_bytes=m->reserved_bytes;
    *address=base;return UC_ERR_OK;
}
uc_err pc_jf_memory_unmap_shared(PCJitFreeGuestMemory *m,uint64_t base,size_t length) {
    if(!m || !length || length>UINT64_MAX-base)return UC_ERR_ARG;
    Reservation *r=find(m,base,base+length);
    if(!r || !r->borrowed || r->base!=base || r->length!=length)return UC_ERR_ARG;
    uc_err status=uc_mem_unmap(m->uc,base,length);if(status)return status;
    m->reserved_bytes-=length;free(r->pages);memset(r,0,sizeof(*r));
    m->reservation_count--;m->result->memory_releases++;
    return UC_ERR_OK;
}
void pc_jf_memory_destroy(PCJitFreeGuestMemory *m) {
    if (!m) return;
    m->result->outstanding_guest_reserved_bytes=m->reserved_bytes;
    for (size_t i=0;i<RESERVATIONS;i++) free(m->reservations[i].pages);
    free(m); // uc_close owns and releases all remaining guest backing storage.
}
int pc_jf_memory_access(const PCJitFreeGuestMemory *m, uint64_t address, size_t bytes, uint32_t flags) {
    if (!m || !bytes || bytes>UINT64_MAX-address) return 0;
    uint64_t base=0,end=0;
    if (!page_range(address,bytes,&base,&end)) return 0;
    for (size_t n=0;n<RESERVATIONS;n++) {
        const Reservation *r=&m->reservations[n];
        if (!r->length || base<r->base || end-r->base>r->length) continue;
        for (size_t i=(size_t)(base-r->base)/PAGE;i<(end-r->base)/PAGE;i++) {
            uint32_t perms=0;
            if (!r->pages[i] || !permissions(r->pages[i],&perms) || (perms&flags)!=flags) return 0;
        }
        return 1;
    }
    return 0;
}
int pc_jf_memory_query_region(const PCJitFreeGuestMemory *m,uint64_t address,
                             PCJitFreeMemoryRegion *region,uint64_t *next_base) {
    if (!m || !region || !next_base || address>=ADDRESS_END) return -1;
    const uint64_t base=address&~(PAGE-1);
    uint64_t next=ADDRESS_END;
    const Reservation *owner=NULL;
    for (size_t i=0;i<RESERVATIONS;i++) {
        const Reservation *r=&m->reservations[i];
        if (!r->length) continue;
        if (r->base>base && r->base<next) next=r->base;
        if (base>=r->base && base-r->base<r->length) owner=r;
    }
    PCJitFreeMemoryRegion info={0};
    if (owner) {
        const size_t first=(size_t)(base-owner->base)/PAGE;
        const uint32_t protection=owner->pages[first];
        size_t end=first+1;
        while (end<owner->length/PAGE && owner->pages[end]==protection) end++;
        info=(PCJitFreeMemoryRegion){.base=base,.allocation_base=owner->base,
            .region_size=(uint64_t)(end-first)*PAGE,
            .allocation_protect=owner->allocation_protect,
            .state=protection ? COMMIT : RESERVE,.protect=protection,
            .type=owner->borrowed ? 0x40000U : 0x20000U}; // MEM_MAPPED / MEM_PRIVATE.
    }
    *region=info;*next_base=next;
    return owner!=NULL;
}
uc_err pc_jf_memory_call(PCJitFreeGuestMemory *m, uint32_t function, const uint64_t a[4], uint64_t *returned) {
    if (!m || !a || !returned) return UC_ERR_ARG;
    m->result->memory_api_calls++; *returned=0;
    switch (function) {
    case PC_JF_VIRTUAL_ALLOC: return allocate(m,a,returned);
    case PC_JF_VIRTUAL_PROTECT: return protect(m,a,returned);
    case PC_JF_VIRTUAL_FREE: return release(m,a,returned);
    case PC_JF_GET_LAST_ERROR: {
        uint32_t value=0; uc_err status=uc_mem_read(m->uc,m->teb+0x68,&value,4); *returned=value; return status;
    }
    case PC_JF_SET_LAST_ERROR: { uint32_t value=(uint32_t)a[0]; return uc_mem_write(m->uc,m->teb+0x68,&value,4); }
    case PC_JF_CURRENT_PROCESS: *returned=UINT64_MAX; return UC_ERR_OK;
    case PC_JF_FLUSH_INSTRUCTION_CACHE: {
        if (a[0]!=UINT64_MAX) return error(m,6,returned); // ERROR_INVALID_HANDLE
        uc_err status;
        if (!a[1]) status=uc_ctl_flush_tb(m->uc);
        else {
            if (!a[2] || a[2]>UINT64_MAX-a[1] || !mapped_access(m->uc,a[1],(size_t)a[2],0))
                return error(m,INVALID_ADDRESS,returned);
            status=uc_ctl_remove_cache(m->uc,a[1],a[1]+a[2]);
        }
        if (!status) { *returned=1; m->result->instruction_cache_flushes++; }
        return status;
    }
    default: return UC_ERR_ARG;
    }
}

uc_err pc_jf_memory_nt_call(PCJitFreeGuestMemory *m, uint32_t function,
                            const uint64_t a[6], uint32_t *nt_status) {
    if (!m || !a || !nt_status) return UC_ERR_ARG;
    *nt_status=0xc000000dU; // STATUS_INVALID_PARAMETER
    if (function<PC_JF_NT_ALLOCATE || function>PC_JF_NT_FREE) return UC_ERR_ARG;
    if (a[0]!=UINT64_MAX) { *nt_status=0xc0000008U; return UC_ERR_OK; }
    const uint64_t size_pointer=function==PC_JF_NT_ALLOCATE ? a[3] : a[2];
    if (!mapped_access(m->uc,a[1],8,UC_PROT_READ|UC_PROT_WRITE) ||
        !mapped_access(m->uc,size_pointer,8,UC_PROT_READ|UC_PROT_WRITE)) {
        *nt_status=0xc0000005U; return UC_ERR_OK;
    }
    // Overlapping in/out cells cannot represent two independent outputs.
    if (a[1]<size_pointer+8 && size_pointer<a[1]+8) return UC_ERR_OK;
    uint64_t address=0, bytes=0, rounded_base=0, rounded_end=0;
    uc_err status=uc_mem_read(m->uc,a[1],&address,8);
    if (status) return status;
    status=uc_mem_read(m->uc,size_pointer,&bytes,8);
    if (status) return status;
    uint64_t win32[4]={address,bytes,0,0}, returned=0;
    uint32_t win32_function=0;
    if (function==PC_JF_NT_ALLOCATE) {
        if (a[2]) { *nt_status=0xc00000bbU; return UC_ERR_OK; } // ZeroBits not yet supported.
        if (!page_range(address,bytes,&rounded_base,&rounded_end)) return UC_ERR_OK;
        if ((uint32_t)a[4]&RESERVE) rounded_base=address&~(GRANULARITY-1);
        win32[2]=a[4]; win32[3]=a[5]; win32_function=PC_JF_VIRTUAL_ALLOC;
    } else if (function==PC_JF_NT_PROTECT) {
        if (!page_range(address,bytes,&rounded_base,&rounded_end)) return UC_ERR_OK;
        if (!mapped_access(m->uc,a[4],4,UC_PROT_WRITE)) { *nt_status=0xc0000005U; return UC_ERR_OK; }
        if ((a[4]<a[1]+8 && a[1]<a[4]+4) || (a[4]<size_pointer+8 && size_pointer<a[4]+4))
            return UC_ERR_OK;
        // The narrow bridge does not change protection of its own output cells.
        // Reject this unsupported alias instead of silently ignoring guest permissions.
        if ((a[1]<rounded_end && rounded_base<a[1]+8) ||
            (size_pointer<rounded_end && rounded_base<size_pointer+8) ||
            (a[4]<rounded_end && rounded_base<a[4]+4)) {
            *nt_status=0xc00000bbU; return UC_ERR_OK;
        }
        win32[2]=a[3]; win32[3]=a[4]; win32_function=PC_JF_VIRTUAL_PROTECT;
    } else {
        win32[2]=a[3]; win32_function=PC_JF_VIRTUAL_FREE;
        if ((uint32_t)a[3]==RELEASE || !bytes) {
            Reservation *r=find(m,address,address);
            if (!r) { *nt_status=0xc00000a0U; return UC_ERR_OK; }
            rounded_base=r->base; rounded_end=r->base+r->length;
        } else if (!page_range(address,bytes,&rounded_base,&rounded_end)) return UC_ERR_OK;
        if ((a[1]<rounded_end && rounded_base<a[1]+8) ||
            (size_pointer<rounded_end && rounded_base<size_pointer+8)) {
            *nt_status=0xc00000bbU; return UC_ERR_OK;
        }
    }
    uint32_t saved_error=0, api_error=0;
    status=uc_mem_read(m->uc,m->teb+0x68,&saved_error,4);
    if (status) return status;
    status=pc_jf_memory_call(m,win32_function,win32,&returned);
    if (!status) status=uc_mem_read(m->uc,m->teb+0x68,&api_error,4);
    uc_err restore=uc_mem_write(m->uc,m->teb+0x68,&saved_error,4);
    if (status) return status;
    if (restore) return restore;
    if (!returned) {
        switch (api_error) {
        case NO_ACCESS: *nt_status=0xc0000005U; break;
        case NO_MEMORY: *nt_status=0xc0000017U; break;
        case INVALID_ADDRESS: *nt_status=function==PC_JF_NT_ALLOCATE ? 0xc0000018U : 0xc00000a0U; break;
        default: *nt_status=0xc000000dU; break;
        }
        return UC_ERR_OK;
    }
    if (function==PC_JF_NT_ALLOCATE) rounded_base=returned;
    uint64_t output_bytes=rounded_end-(function==PC_JF_NT_ALLOCATE ?
        (((uint32_t)a[4]&RESERVE) ? address&~(GRANULARITY-1) : address&~(PAGE-1)) : rounded_base);
    if (function==PC_JF_NT_FREE && (uint32_t)a[3]==RELEASE) { rounded_base=0; output_bytes=0; }
    status=uc_mem_write(m->uc,a[1],&rounded_base,8);
    if (status) return status;
    status=uc_mem_write(m->uc,size_pointer,&output_bytes,8);
    if (!status) *nt_status=0;
    return status;
}

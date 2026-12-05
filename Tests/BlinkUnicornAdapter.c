// SPDX-License-Identifier: GPL-2.0-or-later
// TEST ONLY. Original Blink f006a4fc with JIT compiled out, behind the checked
// Unicorn API subset used by the unchanged interpreted Wine test bridge.
// This is not a complete Unicorn implementation or a qualified GTA engine.
// No guest page is executable host memory. uc_mem_map_ptr backing is mirrored
// at native call gates and run boundaries by default. Explicit direct-backing
// opt-in borrows aligned buffers through the non-linear software page table.
// Exact raw x87 state is kept separately from Blink's double
// proxies. Only explicitly implemented load/store/environment instructions are
// supported; extended-precision arithmetic reports UC_ERR_INSN_INVALID.
// WRITE without READ mappings and overlapping caller backing aliases are
// explicitly unsupported rather than given misleading permission/coherence.
#include <unicorn/unicorn.h>
#include "../RuntimeDeviceProbe/JitFreeFastClock.h"
#include <unicorn/x86.h>
#include "BlinkUnicornAdapter.h"
#include <stdbool.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "blink/machine.h"
#include "blink/bus.h"
#include "blink/alu.h"
#include "blink/endian.h"
#include "blink/flags.h"
#include "blink/flag.h"
#include "blink/map.h"
#include "blink/modrm.h"
#include "blink/rde.h"
#include "blink/signal.h"
#include "blink/tunables.h"
#include "blink/thread.h"
#include "BlinkFloat80.h"
#ifdef PC_JSNOW_COMPACT_IR
#include "../jsnow/CPU/IRFormat.h"
#endif
#if defined(PC_JSNOW_LINKED_IR) && !defined(PC_JSNOW_COMPACT_IR)
#error Linked IR requires the checked compact IR lowerer
#endif
#if defined(PC_JSNOW_SIGNED_REGIONS) && !defined(PC_BLINK_AOT_BLOCKS)
#error Signed regions require the checked AOT dispatcher
#endif
#ifdef PC_BLINK_AOT_BLOCKS
#include "AotBlockReplay.h"
#ifdef PC_JSNOW_SIGNED_BLOCKS
#include "../jsnow/Compiler/SignedBlocks.h"
#endif
#ifdef PC_JSNOW_SIGNED_REGIONS
#include "../jsnow/Compiler/SignedRegions.h"
#endif
#endif
#if !defined(DISABLE_JIT) || defined(HAVE_JIT) || defined(DISABLE_X87)
#error Adapter requires the pinned compile-time JIT-free, x87-enabled core
#endif

#define ADAPTER_MAGIC UINT64_C(0x424c494e4b554331)
#define CONTEXT_MAGIC UINT64_C(0x424c494e4b435431)
#define PAGE_BYTES 4096U
#ifdef PC_JSNOW_NATIVE_MEMORY_PROFILE
#define MAX_PAGES (1024U * 1024U) // Native-only candidate: 4 GiB aggregate guest maps, never host executable.
#elif defined(PC_BLINK_LARGE_GAME_MAPPING_BUDGET)
#define MAX_PAGES (512U * 1024U) // Explicit separate diagnostic: 2 GiB aggregate interpreted mappings.
#else
#define MAX_PAGES (256U * 1024U)
#endif
#define MAX_HOOKS 32U
#define MAX_RUN_DEPTH 16U
#define BLOCK_OPERATIONS 64U
// Direct-mapped decoded-block cache. 64 entries thrashed on GTA startup: the
// iPhone profile spent 12% of the guest thread re-decoding evicted blocks.
// Each entry is ~5.6 KiB; calloc'd engine pages are committed only when used.
#ifndef PC_BLINK_BLOCK_CACHE
#define PC_BLINK_BLOCK_CACHE 4096U
#endif
#define BLOCK_CACHE PC_BLINK_BLOCK_CACHE
_Static_assert(BLOCK_CACHE && !(BLOCK_CACHE&(BLOCK_CACHE-1)),"block cache index is a power-of-two mask");
// The old four-entry operand cache collided for ordinary stack/heap accesses
// spaced 16 KiB apart. Keep checked data pointers longer without changing any
// protection or invalidation rule. This is data caching, never generated code.
// 4096 pages (16 MiB of data) keep GTA's working set out of the page search;
// entries carry a generation, so invalidation is a counter bump, not a memset.
#ifndef PC_BLINK_INTEGER_PAGE_CACHE
#define PC_BLINK_INTEGER_PAGE_CACHE 4096U
#endif
#define INTEGER_PAGE_CACHE PC_BLINK_INTEGER_PAGE_CACHE
// Executable-page cache: GTA code crosses pages on most calls/returns, and a
// single remembered page sent each crossing to a binary search of every page.
#ifndef PC_BLINK_FETCH_PAGE_CACHE
#define PC_BLINK_FETCH_PAGE_CACHE 512U
#endif
#define FETCH_PAGE_CACHE PC_BLINK_FETCH_PAGE_CACHE
_Static_assert(!(FETCH_PAGE_CACHE&(FETCH_PAGE_CACHE-1)),"FETCH_PAGE_CACHE must be a power of two");
_Static_assert(INTEGER_PAGE_CACHE>=2 && !(INTEGER_PAGE_CACHE&(INTEGER_PAGE_CACHE-1)),"operand page cache: power of two, two-way sets");
#define RFLAGS_DEFINED UINT32_C(0x003f7fd5)
#define RFLAGS_BLINK UINT32_C(0x00244fd5)
typedef struct {
    uint64_t base;
    uint8_t *backing;
    // VM-owned anonymous data, never executable host code. ReserveVirtual in
    // this adapter is always anonymous/nonlinear: after first commitment its
    // physical data allocation survives protection/context changes until
    // this AdapterPage is removed by uc_mem_unmap. No pointer into the
    // reallocatable page array is retained.
    uint8_t *native_data;
    uint8_t *original_data;
    size_t direct_host_index;
    uint32_t permission;
    // Conservative eligibility, not an instruction dirty-bit approximation:
    // writable guest pages can change at any time before the next boundary.
    // Nonwritable pages become ineligible only after pending writes publish.
    bool publication_required;
} AdapterPage;
// Valid only while generation equals the engine's page_generation.
typedef struct { uint64_t address;uint8_t *data;uint32_t permission,generation; } IntegerPage;
// permission has bit 31 set for a mapped page.
typedef struct { uint64_t base;uint8_t *data;uint32_t permission,generation; } FetchPage;
typedef struct {
    uc_hook handle;
    int type;
    void *callback, *opaque;
    uint64_t begin, end;
} AdapterHook;
enum { DISPATCH_VALID=1, DISPATCH_REJECT=2, DISPATCH_STRING=4, DISPATCH_SPECIAL=8 };
typedef struct {
    uint64_t key;
    nexgen32e_f operation;
    unsigned flags;
} AdapterDispatch;
typedef struct {
    // First 64 bytes: everything a pre-decoded operation reads.
    // Blocks run straight-line: the address after this instruction.
    uint64_t next_ip;
    // Displacement including the (fixed) next RIP for RIP-relative operands,
    // the target of a relative branch, and the immediate (decoded uimm0).
    int64_t address_disp;
    uint64_t jump_target;
    uint64_t immediate;
    nexgen32e_f operation;
    // Register operands as offsets inside struct Machine (the same in every
    // Machine), and this instruction's offset in the block.
    uint16_t reg_offset,rm_offset,offset;
    // Integer fast path decoded once (prepare_integer): the form, memory
    // operand size (0 for a register operand) and access.
    uint8_t integer_form,memory_bytes,memory_write,memory_aligned,to_reg,src_imm,dst_register;
    // Conditional branch inside a longer block: when taken, the block ends.
    uint8_t exits,side_exit,pause; // exits: side_exit || pause
    uint8_t address_fast,address_stack,address_rip,address_scale;
    int8_t address_base,address_index;
    uint8_t integer_kind,length;
    // Second 64 bytes: the decoded instruction, for Blink's generic handlers,
    // the writable-code byte check and diagnostics.
    struct XedDecodedInst decoded;
    uint8_t reserved[128-64-sizeof(struct XedDecodedInst)];
} AdapterBlockOperation;
_Static_assert(offsetof(AdapterBlockOperation,decoded)==64 && sizeof(AdapterBlockOperation)==128,
    "one cache line of fast-path fields per operation");
typedef struct {
    union {
        struct {
            uint8_t original[BLOCK_OPERATIONS*15];
            uint64_t address;
            unsigned count,bytes;
            // Frame copy, memory search or an AOT block: always dispatched by
            // uc_emu_start, never chained to from run_block.
            bool specialised;
#ifdef PC_JSNOW_LINKED_IR
            unsigned compact_prefix;
#endif
#ifdef PC_BLINK_AOT_BLOCKS
            // Signed-code identity only. Guest data pointers and permissions are
            // borrowed/rechecked at each synchronous execution, never cached here.
            const PCAotReplayBlock *aot_compiled;
#endif
        };
        uint8_t header[1024]; // operations start on a cache line
    };
    AdapterBlockOperation operations[BLOCK_OPERATIONS];
#ifdef PC_JSNOW_COMPACT_IR
    JSnowIROperation compact[BLOCK_OPERATIONS];
#endif
} AdapterBlock;
_Static_assert(offsetof(AdapterBlock,operations)%64==0 && sizeof(AdapterBlock)%64==0,"cache-line aligned operations");
typedef struct {
    uint64_t gpr[16], ip, base[6];
    uint16_t selector[6];
    uint32_t flags, mxcsr;
    uint16_t cw, sw, tw, op;
    uint64_t fp_ip, fp_dp;
    uint8_t fp[8][10], xmm[16][16];
} AdapterState;
struct uc_context { uint64_t magic; AdapterState state; };
struct uc_struct {
    uint64_t magic;
    struct System *system;
    struct Machine *machine;
    uint8_t raw_fp[8][10];
    uint32_t extra_flags;
    AdapterPage *pages;
    size_t page_count, page_capacity;
    AdapterHook hooks[MAX_HOOKS];
    size_t hook_count;
    uc_hook next_hook;
    unsigned depth;
    unsigned callback_depth;
    bool ever_mapped;
    bool api_backing_updates;
    bool idle_publication_skip,guest_publication_pending;
    bool direct_backing;
    size_t mirrored_backing_pages;
    bool fetch_page_valid,hook_page_valid,hook_page_possible;
    // Code-hook possibility per page, valid while generation==hook_generation
    // (every hook add/delete bumps it; 0 is never current).
    struct { uint64_t base;uint32_t generation;bool possible; } hook_pages[512];
    uint32_t hook_generation;
    uint64_t fetch_page_base,hook_page_base;
    uint32_t fetch_page_permission;
    uint8_t *fetch_page_data; // host bytes of fetch_page_base when already known
    FetchPage fetch_pages[FETCH_PAGE_CACHE];
    uint32_t page_generation; // never 0 after uc_open; 0 marks every entry stale
    bool stop[MAX_RUN_DEPTH];
    uc_err error;
    PCBlinkExecutionStats execution_stats;
    AdapterDispatch dispatch[256];
    bool block_dispatch;
    bool frame_copy;
    bool memory_search;
    unsigned pause_yield_threshold,pause_count;
    // Diagnostic bisection only (environment PC_BLINK_DISABLE_FORMS, unset in
    // normal launches): bits send pre-decoded forms back to Blink's handlers.
    unsigned disabled_forms;
#ifdef PC_BLINK_OPCODE_HISTOGRAM
    uint64_t opcode_histogram[PC_BLINK_OPCODE_HISTOGRAM_ENTRIES];
    uint32_t ip_buckets[PC_BLINK_IP_HISTOGRAM_ENTRIES];
    uint64_t ip_counts[PC_BLINK_IP_HISTOGRAM_ENTRIES];
#endif
#ifdef PC_BLINK_AOT_BLOCKS
    bool aot_dispatch;
    bool aot_chunked;
    bool signed_regions;
#endif
    AdapterBlock *blocks; // BLOCK_CACHE entries, 64-byte aligned inside blocks_allocation
    void *blocks_allocation;
    IntegerPage integer_pages[INTEGER_PAGE_CACHE];
#ifdef PC_BLINK_BLOCK_PROFILE
    struct AdapterProfile *profile;
#endif
};
#ifdef PC_BLINK_BLOCK_PROFILE
static struct AdapterProfile *profile_create(void);
#endif

_Noreturn void TerminateSignal(struct Machine *m, int signal, int code) {
    (void)signal; (void)code;
    // HaltMachine already set the original trap and restored RIP before it
    // asks its CLI embedding to terminate. Calling HaltMachine again here is
    // recursive signal delivery and destroys the original guest fault type.
    if(!m || !m->canhalt)abort();
    siglongjmp(m->onhalt,m->trapno?m->trapno:kMachineFatalSystemSignal);
}
static uint64_t clock_us(void) { return pc_jf_monotonic_us(); }
// Match the existing virtual cache topology in CPUID leaf4. Guest cache
// maintenance uses our checked coherent memory, not host cache instructions.
enum { CPUID_CLFLUSH_LINE_BYTES=64 };
static bool engine_valid(uc_engine *uc) { return uc && uc->magic==ADAPTER_MAGIC; }
static void add_counter(uint64_t *counter,uint64_t value) {
    *counter=value>UINT64_MAX-*counter ? UINT64_MAX : *counter+value;
}
uc_err uc_blink_execution_stats(const uc_engine *uc,PCBlinkExecutionStats *output) {
    if(!uc || uc->magic!=ADAPTER_MAGIC)return UC_ERR_HANDLE;
    if(!output || uc->depth || uc->callback_depth)return UC_ERR_ARG;
    *output=uc->execution_stats;return UC_ERR_OK;
}
uc_err uc_blink_enable_block_dispatch(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->depth || uc->callback_depth || uc->ever_mapped || uc->block_dispatch)return UC_ERR_ARG;
    uc->block_dispatch=true;return UC_ERR_OK;
}
uc_err uc_blink_enable_frame_copy(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->depth || uc->callback_depth || uc->ever_mapped || !uc->block_dispatch || uc->frame_copy)return UC_ERR_ARG;
    uc->frame_copy=true;return UC_ERR_OK;
}
uc_err uc_blink_enable_memory_search(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->depth || uc->callback_depth || uc->ever_mapped || !uc->block_dispatch || uc->memory_search)return UC_ERR_ARG;
    uc->memory_search=true;return UC_ERR_OK;
}
#ifdef PC_BLINK_OPCODE_HISTOGRAM
static void ip_sample(uc_engine *uc,uint64_t ip,uint64_t weight) {
    uint32_t bucket=(uint32_t)(ip>>16);
    for(unsigned probe=0;probe<PC_BLINK_IP_HISTOGRAM_ENTRIES;probe++) {
        unsigned at=(bucket*2654435761U+probe)&(PC_BLINK_IP_HISTOGRAM_ENTRIES-1);
        if(uc->ip_counts[at] && uc->ip_buckets[at]!=bucket)continue;
        uc->ip_buckets[at]=bucket;uc->ip_counts[at]+=weight;return;
    }
}
uc_err uc_blink_ip_histogram(const uc_engine *uc,uint32_t *buckets,uint64_t *counts,size_t entries) {
    if(!uc || uc->magic!=ADAPTER_MAGIC)return UC_ERR_HANDLE;
    if(!buckets || !counts || entries!=PC_BLINK_IP_HISTOGRAM_ENTRIES || uc->depth || uc->callback_depth)return UC_ERR_ARG;
    memcpy(buckets,uc->ip_buckets,sizeof(uc->ip_buckets));memcpy(counts,uc->ip_counts,sizeof(uc->ip_counts));
    return UC_ERR_OK;
}
uc_err uc_blink_opcode_histogram(const uc_engine *uc,uint64_t *output,size_t entries) {
    if(!uc || uc->magic!=ADAPTER_MAGIC)return UC_ERR_HANDLE;
    if(!output || entries!=PC_BLINK_OPCODE_HISTOGRAM_ENTRIES || uc->depth || uc->callback_depth)return UC_ERR_ARG;
    memcpy(output,uc->opcode_histogram,sizeof(uc->opcode_histogram));return UC_ERR_OK;
}
#endif
uc_err uc_blink_enable_pause_yield(uc_engine *uc,unsigned threshold) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->depth || uc->callback_depth || uc->ever_mapped || !threshold || uc->pause_yield_threshold)return UC_ERR_ARG;
    uc->pause_yield_threshold=threshold;return UC_ERR_OK;
}
#ifdef PC_BLINK_AOT_BLOCKS
uc_err uc_blink_enable_aot_dispatch(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->depth || uc->callback_depth || uc->ever_mapped || uc->aot_dispatch || !uc->block_dispatch)return UC_ERR_ARG;
    uc->aot_dispatch=true;return UC_ERR_OK;
}
uc_err uc_blink_enable_chunked_aot_dispatch(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->depth || uc->callback_depth || uc->ever_mapped || !uc->aot_dispatch || uc->aot_chunked)return UC_ERR_ARG;
    uc->aot_chunked=true;return UC_ERR_OK;
}
uc_err uc_blink_enable_signed_regions(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
#ifdef PC_JSNOW_SIGNED_REGIONS
    if(uc->depth || uc->callback_depth || uc->ever_mapped || !uc->aot_dispatch || uc->signed_regions)return UC_ERR_ARG;
    uc->signed_regions=true;return UC_ERR_OK;
#else
    return UC_ERR_ARG;
#endif
}
#endif
static uc_err record(uc_engine *uc,uc_err error) {
    if (engine_valid(uc)) uc->error=error;
    return error;
}
static size_t page_index(uc_engine *uc,uint64_t base) {
    size_t lo=0,hi=uc->page_count;
    while(lo<hi) { size_t mid=lo+(hi-lo)/2; if(uc->pages[mid].base<base)lo=mid+1;else hi=mid; }
    return lo;
}
static AdapterPage *find_page(uc_engine *uc,uint64_t address) {
    uint64_t base=address&~UINT64_C(4095);
    size_t i=page_index(uc,base);
    return i<uc->page_count && uc->pages[i].base==base ? &uc->pages[i] : NULL;
}
static uint8_t *page_data(uc_engine *uc,AdapterPage *page) {
    if(!page->native_data)page->native_data=SpyAddress(uc->machine,(i64)page->base);
    return page->native_data;
}
// The pinned non-linear Blink core indexes host storage in g_hostpages.
// Each committed anonymous leaf owns a unique index. Borrow caller storage
// only at this leaf, retaining its original allocator-owned page for teardown.
// Never replace page tables, map files, alter permissions or use host PROT_EXEC.
static int borrow_backing(uc_engine *uc,AdapterPage *page) {
    if(!uc->direct_backing || !page->backing || ((uintptr_t)page->backing&4095) || HasLinearMapping())return 0;
    uint8_t *original=page_data(uc,page);if(!original)return 0;
    uint64_t entry=uc->system->cr3;
    for(int level=39;level>=12;level-=9) {
        uint8_t *table=GetPageAddress(uc->system,entry,level==39);
        if(!table)return 0;
        entry=LoadPte(table+((page->base>>level)&511)*8);
        if(!(entry&PAGE_V) || (entry&(PAGE_RSRV|PAGE_PS)))return 0;
    }
    if((entry&(PAGE_HOST|PAGE_MAP|PAGE_MUG))!=PAGE_HOST)return 0;
    size_t index=(size_t)((entry&PAGE_TA)>>12);
    if(index>=(size_t)g_hostpages.n || g_hostpages.p[index]!=original)return 0;
    page->original_data=original;page->direct_host_index=index;
    g_hostpages.p[index]=page->backing;page->native_data=page->backing;
    add_counter(&uc->execution_stats.direct_backing_pages_mapped,1);
    ResetTlb(uc->machine);ResetInstructionCache(uc->machine);return 1;
}
static void detach_backing(uc_engine *uc,AdapterPage *page) {
    if(!page->original_data)return;
    // All guest execution/native hooks are serialized. This slot has never
    // been freed or recycled; only uc_mem_unmap/uc_close can release it.
    g_hostpages.p[page->direct_host_index]=page->original_data;
    page->native_data=page->original_data;page->original_data=NULL;
    add_counter(&uc->execution_stats.direct_backing_pages_detached,1);
    ResetTlb(uc->machine);ResetInstructionCache(uc->machine);
}
static bool valid_range(uint64_t address,uint64_t bytes) {
    return bytes && address<UINT64_C(0x800000000000) && bytes<=UINT64_C(0x800000000000)-address;
}
static bool page_range(uint64_t address,uint64_t bytes) {
    return valid_range(address,bytes) && !(address&4095) && !(bytes&4095);
}
static bool mapped_range(uc_engine *uc,uint64_t address,uint64_t bytes,uint32_t permission) {
    if(!bytes)return true;
    if(!valid_range(address,bytes))return false;
    uint64_t end=address+bytes;
    for(uint64_t at=address&~UINT64_C(4095);at<end;at+=4096) {
        AdapterPage *p=find_page(uc,at);
        if(!p || (p->permission&permission)!=permission)return false;
    }
    return true;
}
// These caches contain permission bits and page keys, never pointers into the
// reallocatable map/hook arrays. Every mapping/protection or hook mutation
// invalidates its cache before the next guest fetch. They execute no guest
// code and cannot grant permissions absent from the actual current map.
// Every map/protect/unmap makes all cached page lookups stale at once.
static void invalidate_page_caches(uc_engine *uc) {
    uc->fetch_page_valid=false;
    add_counter(&uc->execution_stats.page_cache_invalidations,1);
    if(!++uc->page_generation) {
        memset(uc->fetch_pages,0,sizeof(uc->fetch_pages));
        memset(uc->integer_pages,0,sizeof(uc->integer_pages));
        uc->page_generation=1;
    }
}
// Map/protect/unmap of one range: only that range's cached lookups become
// stale (both operand-cache ways of each set). A large range drops all.
static void invalidate_page_range(uc_engine *uc,uint64_t address,uint64_t size) {
    if(size/4096>INTEGER_PAGE_CACHE/4) { invalidate_page_caches(uc);return; }
    uc->fetch_page_valid=false;
    for(uint64_t at=address&~UINT64_C(4095);at<address+size;at+=4096) {
        FetchPage *fetch=&uc->fetch_pages[(at>>12)&(FETCH_PAGE_CACHE-1)];
        if(fetch->base==at)fetch->generation=0;
        IntegerPage *set=&uc->integer_pages[((at>>12)&(INTEGER_PAGE_CACHE/2-1))*2];
        if(set[0].address==at)set[0].generation=0;
        if(set[1].address==at)set[1].generation=0;
    }
}
static uc_err fetch_access(uc_engine *uc,uint64_t address,size_t bytes) {
    if(!valid_range(address,bytes))return UC_ERR_FETCH_UNMAPPED;
    uint64_t base=address&~UINT64_C(4095);
    if(!uc->fetch_page_valid || uc->fetch_page_base!=base) {
        FetchPage *cached=&uc->fetch_pages[(base>>12)&(FETCH_PAGE_CACHE-1)];
        if(cached->generation!=uc->page_generation || cached->base!=base) {
            AdapterPage *page=find_page(uc,address);
            *cached=(FetchPage){base,page ? page->native_data : NULL,page ? page->permission|UINT32_C(0x80000000) : 0,
                page ? uc->page_generation : 0};
        }
        uc->fetch_page_base=base;uc->fetch_page_valid=true;
        uc->fetch_page_permission=cached->permission;uc->fetch_page_data=cached->data;
    }
    if(!(uc->fetch_page_permission&UINT32_C(0x80000000)))return UC_ERR_FETCH_UNMAPPED;
    if(!(uc->fetch_page_permission&UC_PROT_EXEC))return UC_ERR_FETCH_PROT;
    if(bytes<=4096-(address&4095))return UC_ERR_OK;
    return mapped_range(uc,address,bytes,UC_PROT_EXEC) ? UC_ERR_OK : UC_ERR_FETCH_PROT;
}
static bool possible_code_hook(uc_engine *uc,uint64_t address) {
    uint64_t base=address&~UINT64_C(4095);
    if(!uc->hook_page_valid || uc->hook_page_base!=base) {
        __typeof__(uc->hook_pages[0]) *cached=&uc->hook_pages[(base>>12)&511];
        if(cached->generation!=uc->hook_generation || cached->base!=base) {
            bool possible=false;
            for(size_t i=0;i<uc->hook_count;i++) {
                const AdapterHook *hook=&uc->hooks[i];
                if(hook->type==UC_HOOK_CODE &&
                   (hook->begin>hook->end || (hook->begin<=base+4095 && hook->end>=base))) { possible=true;break; }
            }
            cached->base=base;cached->possible=possible;cached->generation=uc->hook_generation;
        }
        uc->hook_page_base=base;uc->hook_page_possible=cached->possible;uc->hook_page_valid=true;
    }
    return uc->hook_page_possible;
}
// Debugger-like API copies deliberately bypass guest protections, as Unicorn
// does. Guest CPU accesses still use Blink's actual page table permissions.
static uc_err copy_debug(uc_engine *uc,uint64_t address,void *bytes,uint64_t size,bool write) {
    if(!engine_valid(uc) || (!bytes&&size))return record(uc,UC_ERR_ARG);
    if(!size)return record(uc,UC_ERR_OK);
    if(!mapped_range(uc,address,size,0))return record(uc,write?UC_ERR_WRITE_UNMAPPED:UC_ERR_READ_UNMAPPED);
    uint8_t *buffer=bytes;
    while(size) {
        size_t count=4096-(size_t)(address&4095);
        if(count>size)count=(size_t)size;
        AdapterPage *page=find_page(uc,address);
        uint8_t *host=page_data(uc,page);
        if(!host)return record(uc,UC_ERR_NOMEM);
        host+=address&4095;
        if(write) {
            memmove(host,buffer,count);
            if(page->backing && !page->original_data && page->backing+(address&4095)!=buffer)
                memmove(page->backing+(address&4095),buffer,count);
        } else memcpy(buffer,host,count);
        address+=count;buffer+=count;size-=count;
    }
    if(write)ResetInstructionCache(uc->machine);
    return record(uc,UC_ERR_OK);
}
static uc_err publish_page(uc_engine *uc,AdapterPage *page) {
    if(!page->backing || page->original_data || !page->publication_required)return UC_ERR_OK;
    uint8_t *host=page_data(uc,page);
    if(!host)return UC_ERR_NOMEM;
    // Preserve the complete publication boundary: compare every candidate,
    // including every writable page, and copy a changed page in full. Avoid
    // rewriting identical buffers; this is not a last-store/dirty-bit guess.
    if(memcmp(page->backing,host,4096)) {
        memcpy(page->backing,host,4096);
        add_counter(&uc->execution_stats.backing_bytes_published,4096);
    }
    page->publication_required=(page->permission&UC_PROT_WRITE)!=0;
    return UC_ERR_OK;
}
static uc_err synchronize_backing_inner(uc_engine *uc,bool to_guest) {
    // Explicit opt-in only: native writes go through copy_debug, which updates
    // VM and caller backing together and invalidates changed instructions.
    // Never skip outgoing publication: Blink's last-write tuple does not cover
    // every store of REP or read-reserved atomic instructions.
    if(to_guest && uc->api_backing_updates)return UC_ERR_OK;
    if(!to_guest && uc->idle_publication_skip && !uc->guest_publication_pending) {
        add_counter(&uc->execution_stats.backing_idle_publications_skipped,1);
        return UC_ERR_OK;
    }
    if(uc->direct_backing && !uc->mirrored_backing_pages) {
        // Generic callers may directly edit code while stopped/in a callback.
        // API-only callers already invalidate on every uc_mem_write.
        if(to_guest && !uc->api_backing_updates)ResetInstructionCache(uc->machine);
        if(!to_guest)uc->guest_publication_pending=false;
        return UC_ERR_OK;
    }
    bool changed=false;
    for(size_t i=0;i<uc->page_count;i++) {
        AdapterPage *p=&uc->pages[i];if(!p->backing)continue;
        if(p->original_data) { if(to_guest)changed=true;continue; }
        if(!to_guest) {
            uc_err error=publish_page(uc,p);if(error)return error;
            continue;
        }
        uint8_t *host=page_data(uc,p);
        if(!host)return UC_ERR_NOMEM;
        // Caller buffers may change even when guest permissions are RO/RX.
        // Always compare/import every backed page, including executable code.
        if(memcmp(host,p->backing,4096)) { memcpy(host,p->backing,4096);changed=true; }
    }
    if(changed)ResetInstructionCache(uc->machine);
    if(!to_guest)uc->guest_publication_pending=false;
    return UC_ERR_OK;
}
static uc_err synchronize_backing(uc_engine *uc,bool to_guest) {
    uint64_t began=clock_us();
    uc_err error=synchronize_backing_inner(uc,to_guest);
    uint64_t ended=clock_us();
    add_counter(&uc->execution_stats.backing_boundary_calls,1);
    if(ended>=began)add_counter(&uc->execution_stats.backing_microseconds,ended-began);
    return error;
}
static uint32_t get_flags(uc_engine *uc) {
    // ExportFlags injects Linux IOPL and carries a lazy parity byte. Keep only
    // architectural bits that the core actually maintains, then merge the
    // explicit IOPL/RF/VM/VIF/VIP shadow. Bit1 is architecturally fixed to one.
    return ((uint32_t)ExportFlags(uc->machine->flags)&RFLAGS_BLINK) |
        (uc->extra_flags&(RFLAGS_DEFINED&~RFLAGS_BLINK)) | 2U;
}
static void set_flags(uc_engine *uc,uint32_t flags) {
    ImportFlags(uc->machine,flags&RFLAGS_BLINK);
    uc->extra_flags=flags&(RFLAGS_DEFINED&~RFLAGS_BLINK);
}
static void state_save(uc_engine *uc,AdapterState *s) {
    struct Machine *m=uc->machine;
    for(unsigned i=0;i<16;i++)s->gpr[i]=Read64(m->weg[i]);
    s->ip=m->ip;s->flags=get_flags(uc);s->mxcsr=m->mxcsr;
    for(unsigned i=0;i<6;i++) { s->selector[i]=m->seg[i].sel;s->base[i]=m->seg[i].base; }
    s->cw=(uint16_t)m->fpu.cw;s->sw=(uint16_t)m->fpu.sw;s->tw=(uint16_t)m->fpu.tw;
    s->op=(uint16_t)m->fpu.op;s->fp_ip=(uint64_t)m->fpu.ip;s->fp_dp=(uint64_t)m->fpu.dp;
    memcpy(s->fp,uc->raw_fp,sizeof(s->fp));memcpy(s->xmm,m->xmm,sizeof(s->xmm));
}
static void state_restore(uc_engine *uc,const AdapterState *s) {
    struct Machine *m=uc->machine;
    for(unsigned i=0;i<16;i++)Write64(m->weg[i],s->gpr[i]);
    m->ip=s->ip;set_flags(uc,s->flags);m->mxcsr=s->mxcsr;
    for(unsigned i=0;i<6;i++) { m->seg[i].sel=s->selector[i];m->seg[i].base=s->base[i]; }
    m->fpu.cw=s->cw;m->fpu.sw=s->sw;m->fpu.tw=s->tw;m->fpu.op=s->op;
    m->fpu.ip=(i64)s->fp_ip;m->fpu.dp=(i64)s->fp_dp;
    memcpy(uc->raw_fp,s->fp,sizeof(s->fp));memcpy(m->xmm,s->xmm,sizeof(s->xmm));
    m->oplen=0;m->stashaddr=0;ResetInstructionCache(m);
}
static int gpr_index(int reg) {
    switch(reg) {
    case UC_X86_REG_RAX:return 0;case UC_X86_REG_RCX:return 1;
    case UC_X86_REG_RDX:return 2;case UC_X86_REG_RBX:return 3;
    case UC_X86_REG_RSP:return 4;case UC_X86_REG_RBP:return 5;
    case UC_X86_REG_RSI:return 6;case UC_X86_REG_RDI:return 7;
    case UC_X86_REG_R8:return 8;case UC_X86_REG_R9:return 9;
    case UC_X86_REG_R10:return 10;case UC_X86_REG_R11:return 11;
    case UC_X86_REG_R12:return 12;case UC_X86_REG_R13:return 13;
    case UC_X86_REG_R14:return 14;case UC_X86_REG_R15:return 15;
    default:return -1;
    }
}
static int selector_index(int reg) {
    switch(reg) {
    case UC_X86_REG_ES:return SREG_ES;case UC_X86_REG_CS:return SREG_CS;
    case UC_X86_REG_SS:return SREG_SS;case UC_X86_REG_DS:return SREG_DS;
    case UC_X86_REG_FS:return SREG_FS;case UC_X86_REG_GS:return SREG_GS;
    default:return -1;
    }
}
static uc_err state_register(AdapterState *s,int reg,void *value,bool write) {
    if(!value)return UC_ERR_ARG;
    void *field=NULL;size_t size=0;int index=gpr_index(reg);
    if(index>=0) { field=&s->gpr[index];size=8; }
    else if((index=selector_index(reg))>=0) { field=&s->selector[index];size=2; }
    else if(reg>=UC_X86_REG_XMM0 && reg<=UC_X86_REG_XMM15) { field=s->xmm[reg-UC_X86_REG_XMM0];size=16; }
    else if(reg>=UC_X86_REG_FP0 && reg<=UC_X86_REG_FP7) { field=s->fp[reg-UC_X86_REG_FP0];size=10; }
    else switch(reg) {
    case UC_X86_REG_RIP:field=&s->ip;size=8;break;
    case UC_X86_REG_EFLAGS:field=&s->flags;size=4;break;
    case UC_X86_REG_FS_BASE:field=&s->base[SREG_FS];size=8;break;
    case UC_X86_REG_GS_BASE:field=&s->base[SREG_GS];size=8;break;
    case UC_X86_REG_MXCSR:field=&s->mxcsr;size=4;break;
    case UC_X86_REG_FPCW:field=&s->cw;size=2;break;
    case UC_X86_REG_FPSW:field=&s->sw;size=2;break;
    case UC_X86_REG_FPTAG:field=&s->tw;size=2;break;
    case UC_X86_REG_FOP:field=&s->op;size=2;break;
    case UC_X86_REG_FIP:field=&s->fp_ip;size=8;break;
    case UC_X86_REG_FDP:field=&s->fp_dp;size=8;break;
    default:return UC_ERR_ARG;
    }
    if(write) {
        if(reg==UC_X86_REG_MXCSR) { uint32_t v;memcpy(&v,value,4);if(v&~0xffffU)return UC_ERR_ARG; }
        memcpy(field,value,size);
    } else memcpy(value,field,size);
    return UC_ERR_OK;
}

static pthread_once_t_ adapter_once=PTHREAD_ONCE_INIT_;
static uc_err adapter_init_error=UC_ERR_RESOURCE;
static void adapter_initialize(void) {
        // InitMap probes host address width using MAP_FIXED. An embedded
        // software MMU never needs that destructive host-address probe, which
        // can collide with sanitizers. Restrict guest VAs to canonical low47
        // bits, and initialize the original allocator's ordinary size flags.
        long page=sysconf(_SC_PAGESIZE);
        if(page<4096 || (page&(page-1)))return;
        FLAG_nolinear=true;FLAG_pagesize=page;FLAG_vabits=48;
        FLAG_vaspace=(UINT64_C(1)<<47)-(uint64_t)page;
        FLAG_aslrmask=kAslrMask;FLAG_imagestart=kImageStart;
        FLAG_automapstart=kAutomapStart;FLAG_automapend=kAutomapEnd;
        FLAG_dyninterpaddr=kDynInterpAddr;FLAG_stacktop=kStackTop;
        // Original Blink's CLI initializes this process-wide bus before any
        // Machine. LOCK-prefixed operations otherwise dereference a NULL
        // g_bus. Keep its genuine mutex/futex allocation for process lifetime;
        // engines must not free a bus still shared by other engines.
        InitBus();
        adapter_init_error=UC_ERR_OK;
}
uc_err uc_open(uc_arch arch,uc_mode mode,uc_engine **out) {
    if(!out)return UC_ERR_ARG;*out=NULL;
    if(arch!=UC_ARCH_X86)return UC_ERR_ARCH;
    if(mode!=UC_MODE_64)return UC_ERR_MODE;
    if(pthread_once_(&adapter_once,adapter_initialize))return UC_ERR_RESOURCE;
    if(adapter_init_error)return adapter_init_error;
    uc_engine *uc=calloc(1,sizeof(*uc));if(!uc)return UC_ERR_NOMEM;
    // calloc: the OS supplies zero pages lazily (a memset of the whole cache
    // on every uc_open made engine creation several times slower).
    uc->blocks_allocation=calloc(1,sizeof(AdapterBlock)*BLOCK_CACHE+64);
    if(!uc->blocks_allocation) { free(uc);return UC_ERR_NOMEM; }
    uc->blocks=(AdapterBlock *)(((uintptr_t)uc->blocks_allocation+63)&~(uintptr_t)63);
    uc->system=NewSystem(XED_MACHINE_MODE_LONG);
    if(!uc->system) { free(uc->blocks_allocation);free(uc);return UC_ERR_NOMEM; }
    uc->machine=NewMachine(uc->system,NULL);
    if(!uc->machine) { FreeSystem(uc->system);free(uc->blocks_allocation);free(uc);return UC_ERR_NOMEM; }
    uc->magic=ADAPTER_MAGIC;uc->next_hook=1;uc->page_generation=1;uc->hook_generation=1;
    { const char *disabled=getenv("PC_BLINK_DISABLE_FORMS");if(disabled)uc->disabled_forms=(unsigned)strtoul(disabled,NULL,0); }
    uc->system->cr0=CR0_PE|CR0_MP|CR0_ET|CR0_PG|CR0_WP;
    uc->system->cr3=AllocatePageTable(uc->system);
    if(uc->system->cr3==(u64)-1) { uc_close(uc);return UC_ERR_NOMEM; }
    uc->machine->cs.sel=0x33;uc->machine->ss.sel=0x2b;
    uc->machine->fpu.cw=0x37f;uc->machine->fpu.tw=0xffff;uc->machine->mxcsr=0x1f80;
    set_flags(uc,0x202);
#ifdef PC_BLINK_BLOCK_PROFILE
    uc->profile=profile_create();if(!uc->profile) { uc_close(uc);return UC_ERR_NOMEM; }
#endif
    *out=uc;return UC_ERR_OK;
}
uc_err uc_close(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->depth)return record(uc,UC_ERR_RESOURCE);
    // All completed execution already published guest writes. Do not replace
    // newer caller bytes with a stale mirror when destruction happens stopped.
    uc_err error=UC_ERR_OK;
    for(size_t i=0;i<uc->page_count;i++)detach_backing(uc,&uc->pages[i]);
    FreeMachine(uc->machine); // The last original Machine owns its System.
#ifdef PC_BLINK_BLOCK_PROFILE
    free(uc->profile);
#endif
    free(uc->pages);free(uc->blocks_allocation);uc->magic=0;free(uc);return error;
}
uc_err uc_reg_read(uc_engine *uc,int reg,void *value) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    AdapterState s;state_save(uc,&s);return record(uc,state_register(&s,reg,value,false));
}
uc_err uc_reg_write(uc_engine *uc,int reg,const void *value) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    AdapterState s;state_save(uc,&s);uc_err error=state_register(&s,reg,(void *)value,true);
    if(!error)state_restore(uc,&s);return record(uc,error);
}
// At a native API boundary caller backing is authoritative: gate entry/run
// completion published guest writes, and direct caller mutations can happen
// before any subsequent API call. Read only the requested pages rather than
// importing every image merely to inspect a stack cell. CPU-side guest_copy
// deliberately continues reading the guest mirror, including nested runs.
static uc_err read_native_pages(uc_engine *uc,uint64_t address,void *bytes,uint64_t size) {
    if(!bytes && size)return record(uc,UC_ERR_ARG);
    if(!size)return record(uc,UC_ERR_OK);
    if(!mapped_range(uc,address,size,0))return record(uc,UC_ERR_READ_UNMAPPED);
    uintptr_t output=(uintptr_t)bytes;
    if(size>SIZE_MAX || size>UINTPTR_MAX-output)return record(uc,UC_ERR_ARG);

    // The API destination may itself point into caller backing. A pagewise
    // memmove alone would corrupt later source pages on an overlapping read.
    // Snapshot only that exceptional case, before modifying any output byte.
    bool overlap=false;
    uint64_t end=address+size;
    for(uint64_t page=address&~UINT64_C(4095);page<end;page+=4096) {
        AdapterPage *mapped=find_page(uc,page);
        if(!mapped->backing)continue;
        uint64_t first=page<address?address:page;
        uint64_t last=page+4096<end?page+4096:end;
        uintptr_t source=(uintptr_t)mapped->backing+(uintptr_t)(first-page);
        size_t count=(size_t)(last-first);
        if(output<source+count && source<output+(uintptr_t)size) { overlap=true;break; }
    }
    uint8_t *snapshot=overlap?malloc((size_t)size):NULL;
    if(overlap && !snapshot)return record(uc,UC_ERR_NOMEM);
    uint8_t *out=snapshot?snapshot:bytes;
    uint64_t remaining=size;
    while(remaining) {
        size_t count=4096-(size_t)(address&4095);
        if(count>remaining)count=(size_t)remaining;
        AdapterPage *page=find_page(uc,address);
        const uint8_t *source=page->backing?page->backing:page_data(uc,page);
        if(!source) { free(snapshot);return record(uc,UC_ERR_NOMEM); }
        source+=address&4095;
        memmove(out,source,count);
        address+=count;out+=count;remaining-=count;
    }
    if(snapshot) { memmove(bytes,snapshot,(size_t)size);free(snapshot); }
    return record(uc,UC_ERR_OK);
}
uc_err uc_mem_read(uc_engine *uc,uint64_t address,void *bytes,uint64_t size) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(!uc->depth || uc->callback_depth)return read_native_pages(uc,address,bytes,size);
    return copy_debug(uc,address,bytes,size,false);
}
uc_err uc_mem_write(uc_engine *uc,uint64_t address,const void *bytes,uint64_t size) {
    return copy_debug(uc,address,(void *)bytes,size,true);
}
static uc_err map_memory(uc_engine *uc,uint64_t address,uint64_t size,uint32_t perms,void *backing) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(!page_range(address,size) || (perms&~UC_PROT_ALL) ||
       ((perms&UC_PROT_WRITE) && !(perms&UC_PROT_READ)))return record(uc,UC_ERR_ARG);
    invalidate_page_range(uc,address,size);
    size_t pages=(size_t)(size/4096),at=page_index(uc,address);
    if(pages>MAX_PAGES-uc->page_count)return record(uc,UC_ERR_NOMEM);
    if((at<uc->page_count && uc->pages[at].base<address+size) ||
       (at && uc->pages[at-1].base+4096>address))return record(uc,UC_ERR_MAP);
    size_t needed=uc->page_count+pages;
    if(needed>uc->page_capacity) {
        size_t capacity=uc->page_capacity?uc->page_capacity:64;
        while(capacity<needed)capacity*=2;
        AdapterPage *p=realloc(uc->pages,capacity*sizeof(*p));
        if(!p)return record(uc,UC_ERR_NOMEM);uc->pages=p;uc->page_capacity=capacity;
    }
    if(ReserveVirtual(uc->system,(i64)address,(i64)size,PAGE_U|PAGE_RW|PAGE_XD,-1,0,false,false)!=(i64)address)
        return record(uc,UC_ERR_NOMEM);
    memmove(uc->pages+at+pages,uc->pages+at,(uc->page_count-at)*sizeof(*uc->pages));
    for(size_t i=0;i<pages;i++)uc->pages[at+i]=(AdapterPage){
        .base=address+i*4096,.backing=backing?(uint8_t *)backing+i*4096:NULL,
        .permission=perms,.publication_required=(perms&UC_PROT_WRITE)!=0};
    uc->page_count=needed;uc->ever_mapped=true;
    if(backing) {
        uc->mirrored_backing_pages+=pages;
        for(size_t i=0;i<pages;i++)if(borrow_backing(uc,&uc->pages[at+i]))uc->mirrored_backing_pages--;
        // Initially RW for copying. Host pages remain non-executable.
        if(copy_debug(uc,address,backing,size,true)) { uc_mem_unmap(uc,address,size);return record(uc,UC_ERR_NOMEM); }
    }
    int prot=((perms&UC_PROT_READ)?1:0)|((perms&UC_PROT_WRITE)?2:0)|((perms&UC_PROT_EXEC)?4:0);
    if(ProtectVirtual(uc->system,(i64)address,(i64)size,prot,false)) {
        uc_mem_unmap(uc,address,size);return record(uc,UC_ERR_NOMEM);
    }
    return record(uc,UC_ERR_OK);
}
uc_err uc_mem_map(uc_engine *uc,uint64_t address,uint64_t size,uint32_t perms) {
    return map_memory(uc,address,size,perms,NULL);
}
uc_err uc_blink_require_api_backing_updates(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->ever_mapped || uc->depth || uc->callback_depth)return record(uc,UC_ERR_ARG);
    uc->api_backing_updates=true;return record(uc,UC_ERR_OK);
}
uc_err uc_blink_enable_idle_publication_skip(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->ever_mapped || uc->depth || uc->callback_depth)return record(uc,UC_ERR_ARG);
    uc->idle_publication_skip=true;return record(uc,UC_ERR_OK);
}
uc_err uc_mem_map_ptr(uc_engine *uc,uint64_t address,uint64_t size,uint32_t perms,void *ptr) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    uintptr_t start=(uintptr_t)ptr;
    if(!ptr || size>UINTPTR_MAX-start)return record(uc,UC_ERR_ARG);
    for(size_t i=0;i<uc->page_count;i++)if(uc->pages[i].backing) {
        uintptr_t other=(uintptr_t)uc->pages[i].backing;
        // Unique caller-owned views only. Shared backing aliases would need
        // immediate per-access coherence rather than a gate synchronization.
        if(start<other+4096 && other<start+size)return record(uc,UC_ERR_ARG);
    }
    return map_memory(uc,address,size,perms,ptr);
}
uc_err uc_blink_enable_direct_backing(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->depth || uc->callback_depth || uc->ever_mapped || HasLinearMapping())return record(uc,UC_ERR_ARG);
    uc->direct_backing=true;return record(uc,UC_ERR_OK);
}
int uc_blink_is_direct_backed(uc_engine *uc,uint64_t address,size_t length) {
    if(!engine_valid(uc) || !uc->direct_backing || !page_range(address,length))return 0;
    size_t at=page_index(uc,address),count=length/4096;
    if(at>uc->page_count || count>uc->page_count-at)return 0;
    for(size_t i=0;i<count;i++) {
        AdapterPage *p=&uc->pages[at+i];
        if(p->base!=address+i*4096 || !p->original_data || p->native_data!=p->backing)return 0;
    }
    return 1;
}
int uc_blink_mapped(uc_engine *uc,uint64_t address,uint64_t bytes,uint32_t permission) {
    if(!engine_valid(uc))return 0;
    if(!bytes)return 1;
    if(!valid_range(address,bytes))return 0;
    uint64_t at=address&~UINT64_C(4095),end=address+bytes;
    for(size_t i=page_index(uc,at);at<end;at+=4096,i++)
        if(i>=uc->page_count || uc->pages[i].base!=at || (uc->pages[i].permission&permission)!=permission)return 0;
    return 1;
}
uc_err uc_mem_protect(uc_engine *uc,uint64_t address,uint64_t size,uint32_t perms) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(!page_range(address,size) || (perms&~UC_PROT_ALL) ||
       ((perms&UC_PROT_WRITE) && !(perms&UC_PROT_READ)))return record(uc,UC_ERR_ARG);
    if(!mapped_range(uc,address,size,0))return record(uc,UC_ERR_MAP);
    invalidate_page_range(uc,address,size);
    size_t first=page_index(uc,address),pages=(size_t)(size/4096);
    if(!(perms&UC_PROT_WRITE) && uc->depth && !uc->callback_depth) {
        // Retire pending writable-page contents before a protection downgrade
        // makes that page ineligible for future outgoing publication. Native
        // callbacks entered after publication and stopped callers already own
        // backing: copying there would overwrite their newer direct edits.
        for(size_t i=0;i<pages;i++) {
            uc_err error=publish_page(uc,&uc->pages[first+i]);if(error)return record(uc,error);
        }
    }
    int prot=((perms&1)?1:0)|((perms&2)?2:0)|((perms&4)?4:0);
    if(ProtectVirtual(uc->system,(i64)address,(i64)size,prot,false))return record(uc,UC_ERR_NOMEM);
    for(size_t i=0;i<pages;i++) {
        uc->pages[first+i].permission=perms;
        uc->pages[first+i].publication_required=(perms&UC_PROT_WRITE)!=0;
    }
    return record(uc,UC_ERR_OK);
}
uc_err uc_mem_unmap(uc_engine *uc,uint64_t address,uint64_t size) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(!page_range(address,size))return record(uc,UC_ERR_ARG);
    invalidate_page_range(uc,address,size);
    if(!mapped_range(uc,address,size,0))return record(uc,UC_ERR_MAP);
    // A live native gate must publish pending guest writes before relinquishing
    // backing. When stopped the caller's buffer is already authoritative.
    uc_err error=uc->depth && !uc->callback_depth?synchronize_backing(uc,false):UC_ERR_OK;
    if(error)return record(uc,error);
    size_t first=page_index(uc,address),pages=(size_t)(size/4096);
    size_t removed_mirrors=0,detached_pages=0;
    for(size_t i=0;i<pages;i++) {
        AdapterPage *page=&uc->pages[first+i];
        if(page->original_data)detached_pages++;
        else if(page->backing)removed_mirrors++;
        detach_backing(uc,page);
    }
    if(FreeVirtual(uc->system,(i64)address,(i64)size)) {
        // A pinned-core teardown failure is explicit; do not keep stale cache
        // pointers or let a subsequent call free caller-owned storage.
        for(size_t i=0;i<pages;i++)if(uc->pages[first+i].backing) {
            memcpy(uc->pages[first+i].native_data,uc->pages[first+i].backing,4096);
        }
        uc->mirrored_backing_pages+=detached_pages;
        return record(uc,UC_ERR_MAP);
    }
    uc->mirrored_backing_pages-=removed_mirrors;
    memmove(uc->pages+first,uc->pages+first+pages,(uc->page_count-first-pages)*sizeof(*uc->pages));
    uc->page_count-=pages;return record(uc,UC_ERR_OK);
}
uc_err uc_mem_regions(uc_engine *uc,uc_mem_region **regions,uint32_t *count) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(!regions || !count)return record(uc,UC_ERR_ARG);
    *regions=NULL;*count=0;if(!uc->page_count)return record(uc,UC_ERR_OK);
    uc_mem_region *r=malloc(uc->page_count*sizeof(*r));if(!r)return record(uc,UC_ERR_NOMEM);
    uint32_t n=0;
    for(size_t i=0;i<uc->page_count;i++) {
        AdapterPage *p=&uc->pages[i];
        if(n && r[n-1].end+1==p->base && r[n-1].perms==p->permission)r[n-1].end=p->base+4095;
        else r[n++]=(uc_mem_region){p->base,p->base+4095,p->permission};
    }
    *regions=r;*count=n;return record(uc,UC_ERR_OK);
}
uc_err uc_context_alloc(uc_engine *uc,uc_context **context) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(!context)return record(uc,UC_ERR_ARG);
    *context=calloc(1,sizeof(**context));if(!*context)return record(uc,UC_ERR_NOMEM);
    (*context)->magic=CONTEXT_MAGIC;return record(uc,UC_ERR_OK);
}
uc_err uc_context_save(uc_engine *uc,uc_context *context) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(!context || context->magic!=CONTEXT_MAGIC)return record(uc,UC_ERR_ARG);
    state_save(uc,&context->state);return record(uc,UC_ERR_OK);
}
uc_err uc_context_restore(uc_engine *uc,uc_context *context) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(!context || context->magic!=CONTEXT_MAGIC)return record(uc,UC_ERR_ARG);
    state_restore(uc,&context->state);return record(uc,UC_ERR_OK);
}
uc_err uc_context_reg_write(uc_context *context,int reg,const void *value) {
    if(!context || context->magic!=CONTEXT_MAGIC)return UC_ERR_ARG;
    return state_register(&context->state,reg,(void *)value,true);
}
uc_err uc_context_reg_read(uc_context *context,int reg,void *value) {
    if(!context || context->magic!=CONTEXT_MAGIC)return UC_ERR_ARG;
    return state_register(&context->state,reg,value,false);
}
uc_err uc_context_free(uc_context *context) {
    if(!context || context->magic!=CONTEXT_MAGIC)return UC_ERR_ARG;
    context->magic=0;free(context);return UC_ERR_OK;
}
uc_err uc_free(void *memory) { free(memory);return UC_ERR_OK; }
uc_err uc_errno(uc_engine *uc) { return engine_valid(uc)?uc->error:UC_ERR_HANDLE; }
uc_err uc_ctl(uc_engine *uc,uc_control_type control,...) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    unsigned type=(unsigned)control&0xffffU;
    if(type==UC_CTL_TB_FLUSH || type==UC_CTL_TB_REMOVE_CACHE || type==UC_CTL_TLB_FLUSH) {
        ResetInstructionCache(uc->machine);ResetTlb(uc->machine);return record(uc,UC_ERR_OK);
    }
    return record(uc,UC_ERR_ARG);
}
uc_err uc_hook_add(uc_engine *uc,uc_hook *handle,int type,void *callback,void *opaque,uint64_t begin,uint64_t end,...) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(!handle || !callback || !type || (type!=UC_HOOK_CODE && (type&~UC_HOOK_MEM_INVALID)))return record(uc,UC_ERR_HOOK);
    if(uc->hook_count==MAX_HOOKS)return record(uc,UC_ERR_RESOURCE);
    *handle=uc->next_hook++;
    uc->hook_page_valid=false;if(!++uc->hook_generation)uc->hook_generation=1;
    uc->hooks[uc->hook_count++]=(AdapterHook){*handle,type,callback,opaque,begin,end};
    return record(uc,UC_ERR_OK);
}
uc_err uc_hook_del(uc_engine *uc,uc_hook handle) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    for(size_t i=0;i<uc->hook_count;i++)if(uc->hooks[i].handle==handle) {
        uc->hook_page_valid=false;if(!++uc->hook_generation)uc->hook_generation=1;
        memmove(uc->hooks+i,uc->hooks+i+1,(uc->hook_count-i-1)*sizeof(*uc->hooks));
        --uc->hook_count;return record(uc,UC_ERR_OK);
    }
    return record(uc,UC_ERR_ARG);
}
uc_err uc_emu_stop(uc_engine *uc) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->depth)uc->stop[uc->depth-1]=true;
    return record(uc,UC_ERR_OK);
}
const char *uc_strerror(uc_err error) {
    switch(error) {
    case UC_ERR_OK:return "OK (test-only Blink interpreter)";
    case UC_ERR_ARG:return "unsupported or invalid adapter argument";
    case UC_ERR_NOMEM:return "Blink memory allocation failed";
    case UC_ERR_INSN_INVALID:return "unsupported guest instruction or x87 precision";
    case UC_ERR_EXCEPTION:return "guest CPU exception";
    case UC_ERR_FETCH_UNMAPPED:return "guest instruction fetch unmapped";
    case UC_ERR_FETCH_PROT:return "guest instruction fetch denied";
    case UC_ERR_READ_UNMAPPED:return "guest read unmapped";
    case UC_ERR_READ_PROT:return "guest read denied";
    case UC_ERR_WRITE_UNMAPPED:return "guest write unmapped";
    case UC_ERR_WRITE_PROT:return "guest write denied";
    case UC_ERR_RESOURCE:return "bounded interpreter resource limit";
    default:return "Blink adapter error";
    }
}

static uc_err guest_access(uc_engine *uc,uint64_t address,size_t size,bool write) {
    if(!size)return UC_ERR_OK;
    if(write) { uc->machine->writeaddr=(i64)address;uc->machine->writesize=(i64)size; }
    else { uc->machine->readaddr=(i64)address;uc->machine->readsize=(i64)size; }
    if(!valid_range(address,size)) {
        uc->machine->faultaddr=(i64)address;
        return write?UC_ERR_WRITE_UNMAPPED:UC_ERR_READ_UNMAPPED;
    }
    uint64_t end=address+size;
    for(uint64_t page=address&~UINT64_C(4095);page<end;page+=4096) {
        AdapterPage *mapped=find_page(uc,page);
        if(!mapped || !(mapped->permission&(write?UC_PROT_WRITE:UC_PROT_READ))) {
            uc->machine->faultaddr=(i64)(page<address?address:page);
            return write?(mapped?UC_ERR_WRITE_PROT:UC_ERR_WRITE_UNMAPPED):
                (mapped?UC_ERR_READ_PROT:UC_ERR_READ_UNMAPPED);
        }
    }
    return UC_ERR_OK;
}
static uc_err guest_copy(uc_engine *uc,uint64_t address,void *bytes,size_t size,bool write) {
    uc_err error=guest_access(uc,address,size,write);
    return error?error:copy_debug(uc,address,bytes,size,write);
}
static uint64_t string_value(const uint8_t *bytes,unsigned log2) {
    switch(log2) {
    case 0:return bytes[0];case 1:return Read16(bytes);
    case 2:return Read32(bytes);default:return Read64(bytes);
    }
}
static void string_index(uint8_t *reg,u64 rde,uint64_t delta) {
    uint64_t value=Read64(reg)+delta;
    Write64(reg,Eamode(rde)==XED_MODE_LEGACY?(uint32_t)value:value);
}
#ifndef PC_BLINK_REP_CHUNKS
#define PC_BLINK_REP_CHUNKS 1
#endif
#if PC_BLINK_REP_CHUNKS
// Only forward, long-mode MOVS/STOS. Never cross a checked guest page or the
// next 1024-element deadline checkpoint. Overlapping host ranges fall back to
// scalar execution: REP propagation is not memmove semantics. Map aliases are
// checked using native pointers too. Other strings retain the original path.
static unsigned string_chunk(uc_engine *uc,u64 rde,unsigned op,size_t unit,
                             uint64_t remaining,unsigned checkpoint_budget) {
    struct Machine *m=uc->machine;
    bool copy=op==0xa4 || op==0xa5;
    if(Eamode(rde)!=XED_MODE_LONG || GetFlag(m->flags,FLAGS_DF) ||
       (!copy && op!=0xaa && op!=0xab))return 0;
    uint64_t dst=(uint64_t)AddressDi(m,rde,0,0),src=copy ? (uint64_t)AddressSi(m,rde,0,0) : 0;
    uint64_t count=(4096-(dst&4095))/unit;
    if(copy && count>(4096-(src&4095))/unit)count=(4096-(src&4095))/unit;
    if(count>remaining)count=remaining;
    if(count>checkpoint_budget)count=checkpoint_budget;
    if(count<16)return 0;
    size_t bytes=(size_t)count*unit;
    if(!valid_range(dst,bytes) || (copy && !valid_range(src,bytes)))return 0;
    AdapterPage *destination=find_page(uc,dst),*source=copy ? find_page(uc,src) : NULL;
    if(!destination || !(destination->permission&UC_PROT_WRITE) ||
       (copy && (!source || !(source->permission&UC_PROT_READ))))return 0;
    uint8_t *d=page_data(uc,destination),*s=copy ? page_data(uc,source) : NULL;
    if(!d || (copy && !s))return 0;
    d+=(dst&4095);if(copy)s+=(src&4095);
    if(copy && d!=s) {
        uintptr_t left=(uintptr_t)d,right=(uintptr_t)s;
        if(left<right ? right-left<bytes : left-right<bytes)return 0;
    }
    m->writeaddr=(i64)dst;m->writesize=bytes;
    if(copy) {
        m->readaddr=(i64)src;m->readsize=bytes;
        if(d!=s)memcpy(d,s,bytes);
        string_index(m->si,rde,bytes);
    } else if(unit==1)memset(d,m->ax[0],bytes);
    else {
        memcpy(d,m->ax,unit);
        for(size_t filled=unit;filled<bytes;) {
            size_t next=bytes-filled;if(next>filled)next=filled;
            memcpy(d+filled,d,next);filled+=next;
        }
    }
    string_index(m->di,rde,bytes);Write64(m->cx,remaining-count);
    add_counter(&uc->execution_stats.rep_chunk_calls,1);
    add_counter(&uc->execution_stats.rep_chunk_bytes,bytes);
    return (unsigned)count;
}
#endif
// Blink's ROM-friendly string helpers deliberately discard stores to RO
// pages. Windows needs a fault, with completed REP elements retained. Check
// each entire element before touching it and bound the loop independently of
// the outer instruction count, which counts a REP as one instruction.
// 0 ordinary instruction; 1 complete; 2 interrupted; -1 genuine guest fault.
static int checked_string(uc_engine *uc,u64 rde,uint64_t deadline,unsigned level,
                          bool explicit_timeout,uc_err *error) {
    unsigned op=(unsigned)Mopcode(rde);
    if(!((op>=0xa4&&op<=0xa7)||(op>=0xaa&&op<=0xaf)))return 0;
    struct Machine *m=uc->machine;
    if(Lock(rde) || Eamode(rde)==XED_MODE_REAL) { *error=UC_ERR_INSN_INVALID;return -1; }
    unsigned log2=(unsigned)RegLog2(rde);size_t bytes=(size_t)1U<<log2;
    bool repeated=Rep(rde)!=0,compare=op==0xa6||op==0xa7||op==0xae||op==0xaf;
    uint32_t entry_flags=get_flags(uc);
    uint64_t delta=GetFlag(m->flags,FLAGS_DF)?0-(uint64_t)bytes:bytes;
    unsigned iterations=0;
    for(;;) {
        uint64_t remaining=Eamode(rde)==XED_MODE_LEGACY?Read32(m->cx):Read64(m->cx);
        if(repeated&&!remaining)return 1;
        if(!(iterations++&1023U) && (uc->stop[level] || clock_us()>=deadline)) {
            if(!uc->stop[level]&&!explicit_timeout)*error=UC_ERR_RESOURCE;
            return 2;
        }
#if PC_BLINK_REP_CHUNKS
        if(repeated) {
            unsigned chunk=string_chunk(uc,rde,op,bytes,remaining,1024-((iterations-1)&1023U));
            if(chunk) { iterations+=chunk-1;continue; }
        }
#endif
        uint64_t source=(uint64_t)AddressSi(m,rde,0,0),destination=(uint64_t)AddressDi(m,rde,0,0);
        bool reads_source=op==0xa4||op==0xa5||op==0xa6||op==0xa7||op==0xac||op==0xad;
        bool reads_destination=compare,writes_destination=op==0xa4||op==0xa5||op==0xaa||op==0xab;
        if(reads_source) { *error=guest_access(uc,source,bytes,false);if(*error)goto fault; }
        if(reads_destination) { *error=guest_access(uc,destination,bytes,false);if(*error)goto fault; }
        if(writes_destination) { *error=guest_access(uc,destination,bytes,true);if(*error)goto fault; }
        uint8_t first[8],second[8],scratch[8];void *pages[2];
        if(reads_source)memcpy(first,Load(m,(i64)source,bytes,scratch),bytes);
        if(reads_destination)memcpy(second,Load(m,(i64)destination,bytes,scratch),bytes);
        if(writes_destination) {
            memmove(BeginStore(m,(i64)destination,bytes,pages,scratch),reads_source?first:m->ax,bytes);
            EndStore(m,(i64)destination,bytes,pages,scratch);
        } else if(op==0xac||op==0xad) {
            if(log2==2)Write64(m->ax,Read32(first));else memcpy(m->ax,first,bytes);
        } else if(compare) {
            uint64_t left=reads_source?string_value(first,log2):string_value(m->ax,log2);
            kAlu[ALU_SUB][log2](m,left,string_value(second,log2));
        }
        if(reads_source)string_index(m->si,rde,delta);
        if(reads_destination||writes_destination)string_index(m->di,rde,delta);
        if(!repeated)return 1;
        Write64(m->cx,Eamode(rde)==XED_MODE_LEGACY?(uint32_t)(remaining-1):remaining-1);
        if(compare && ((Rep(rde)==2&&GetFlag(m->flags,FLAGS_ZF)) ||
                       (Rep(rde)==3&&!GetFlag(m->flags,FLAGS_ZF))))return 1;
    }
fault:
    // Intel specifies entry EFLAGS restoration on a repeated compare/search
    // fault, while successful indexes/count remain committed for restart.
    if(repeated&&compare)set_flags(uc,entry_flags);
    return -1;
}
static unsigned fp_top(uc_engine *uc) { return (uc->machine->fpu.sw>>11)&7U; }
static unsigned fp_tag(uc_engine *uc,unsigned index) { return ((unsigned)uc->machine->fpu.tw>>(index*2))&3U; }
static void fp_set_tag(uc_engine *uc,unsigned index,unsigned tag) {
    uc->machine->fpu.tw=(uc->machine->fpu.tw&~(3U<<(index*2)))|(tag<<(index*2));
}
static void fp_set_top(uc_engine *uc,unsigned top) {
    uc->machine->fpu.sw=(uc->machine->fpu.sw&~0x3800U)|((top&7U)<<11);
}
static uc_err fp_push(uc_engine *uc,const uint8_t raw[10]) {
    unsigned top=(fp_top(uc)+7)&7U;
    if(fp_tag(uc,top)!=3)return UC_ERR_EXCEPTION;
    memcpy(uc->raw_fp[top],raw,10);fp_set_tag(uc,top,pc_blink_f80_tag(raw));fp_set_top(uc,top);
    uc->machine->fpu.sw&=~0x200U; // Successful stack/load operation clears C1.
    return UC_ERR_OK;
}
static void fp_pop(uc_engine *uc) {
    unsigned top=fp_top(uc);fp_set_tag(uc,top,3);fp_set_top(uc,(top+1)&7U);
}
static uc_err fx_state(uc_engine *uc,u64 rde,i64 displacement,u64 immediate,bool restore) {
    struct Machine *m=uc->machine;
    uint64_t address=(uint64_t)ComputeAddress(m,rde,displacement,immediate);
    if(address&15)return UC_ERR_EXCEPTION;
    uint8_t bytes[512];
    if(restore) {
        uc_err error=guest_copy(uc,address,bytes,sizeof(bytes),false);if(error)return error;
        uint32_t mxcsr=Read32(bytes+24);
        if(mxcsr&~0xffffU)return UC_ERR_EXCEPTION;
        AdapterState state;state_save(uc,&state);
        state.cw=Read16(bytes);state.sw=Read16(bytes+2);state.op=Read16(bytes+6)&0x7ffU;
        state.fp_ip=Read64(bytes+8);state.fp_dp=Read64(bytes+16);state.mxcsr=mxcsr;state.tw=0;
        unsigned top=(state.sw>>11)&7U,tag_mask=bytes[4];
        for(unsigned i=0;i<8;i++) {
            unsigned physical=(top+i)&7U;
            memcpy(state.fp[physical],bytes+32+i*16,10);
            unsigned tag=(tag_mask&(1U<<physical))?pc_blink_f80_tag(state.fp[physical]):3;
            state.tw|=(uint16_t)(tag<<(physical*2));
        }
        memcpy(state.xmm,bytes+160,sizeof(state.xmm));state_restore(uc,&state);
        return UC_ERR_OK;
    }
    memset(bytes,0,sizeof(bytes));
    Write16(bytes,(uint16_t)m->fpu.cw);Write16(bytes+2,(uint16_t)m->fpu.sw);
    Write16(bytes+6,(uint16_t)m->fpu.op&0x7ffU);
    // This Windows AMD64 test bridge uses the pinned Unicorn convention:
    // FIP/FDP are 64-bit in its CONTEXT, including RtlCaptureContext's FXSAVE.
    Write64(bytes+8,(uint64_t)m->fpu.ip);Write64(bytes+16,(uint64_t)m->fpu.dp);
    Write32(bytes+24,m->mxcsr);Write32(bytes+28,0xffffU);
    unsigned top=fp_top(uc);
    for(unsigned i=0;i<8;i++) {
        if(fp_tag(uc,i)!=3)bytes[4]|=(uint8_t)(1U<<i);
        memcpy(bytes+32+i*16,uc->raw_fp[(top+i)&7U],10);
    }
    memcpy(bytes+160,m->xmm,256);return guest_copy(uc,address,bytes,sizeof(bytes),true);
}
// Return1 if handled exactly,0 if an ordinary non-x87 instruction,-1 on fault.
static int special_instruction(uc_engine *uc,uint64_t instruction,u64 rde,i64 displacement,u64 immediate,uc_err *error) {
    struct Machine *m=uc->machine;
    unsigned opcode=(unsigned)Mopcode(rde),modrm=(unsigned)Modrm(rde),reg=(unsigned)ModrmReg(rde);
    if(opcode==0x1a2) {
        uint32_t leaf=Read32(m->ax);
        OpCpuid(m,rde,displacement,immediate);
        if(leaf==1 && (Read32(m->dx)&(1U<<19))) {
            // CPUID.01H:EBX[15:8] is the CLFLUSH line size in eight-byte
            // units. Pinned Blink advertises CLFLUSH but leaves this zero.
            // Report the virtual cache line size; retain all other features.
            uint32_t ebx=Read32(m->bx);
            Write64(m->bx,(ebx&~UINT32_C(0xff00))|((CPUID_CLFLUSH_LINE_BYTES/8U)<<8));
            add_counter(&uc->execution_stats.cpuid_leaf1_calls,1);
            uc->execution_stats.cpuid_cache_line_bytes=CPUID_CLFLUSH_LINE_BYTES;
        }
        return 1;
    }
    if(opcode==0x1c7 && reg==1 && !IsModrmRegister(rde)) {
        uint64_t address=(uint64_t)ComputeAddress(m,rde,displacement,immediate);
        size_t size=Rexw(rde)?16:8;
        // CMPXCHG performs a destination write cycle even when comparison
        // fails. Upstream's read-pointer helper alone cannot enforce that.
        // Preflight both complete accesses before it can change ZF/registers.
        if(size==16 && (address&15)) { *error=UC_ERR_EXCEPTION;return -1; }
        *error=guest_access(uc,address,size,false);if(*error)return -1;
        *error=guest_access(uc,address,size,true);if(*error)return -1;
        return 0; // Genuine Blink compare and optional global bus lock.
    }
    if(opcode==0x9f) { m->ah=(uint8_t)((get_flags(uc)&0xd5U)|2U);return 1; } // LAHF.
    if(opcode==0x9c || opcode==0x9d) {
        if(Osz(rde)) { *error=UC_ERR_INSN_INVALID;return -1; }
        uint64_t sp=Read64(m->sp),flags=get_flags(uc);
        if(opcode==0x9c) {
            if(sp<8) { *error=UC_ERR_WRITE_UNMAPPED;return -1; }
            *error=guest_copy(uc,sp-8,&flags,8,true);if(*error)return -1;
            Write64(m->sp,sp-8);
        } else {
            *error=guest_copy(uc,sp,&flags,8,false);if(*error)return -1;
            // No VM/virtual-interrupt/trace emulation in this user-mode probe.
            if(flags&((1U<<8)|(1U<<17)|(1U<<19)|(1U<<20))) { *error=UC_ERR_INSN_INVALID;return -1; }
            set_flags(uc,(uint32_t)flags);Write64(m->sp,sp+8);
        }
        return 1;
    }
    if(opcode==0x1ae && !IsModrmRegister(rde) && reg<=1) {
        *error=fx_state(uc,rde,displacement,immediate,reg==1);return *error?-1:1;
    }
    if(opcode==0x1ae && !IsModrmRegister(rde) && reg==7) {
        // CLFLUSH m8: byte-load permission/fault checks, no register/flag or
        // guest-byte changes. Guest memory is coherent interpreted data;
        // publish borrowed data and invalidate decoded instruction caches.
        // CLFLUSHOPT/XSAVE prefixes remain unsupported, not aliased to this.
        uint64_t address=(uint64_t)ComputeAddress(m,rde,displacement,immediate);
        *error=guest_access(uc,address,1,false);
        if(*error) {
#ifdef PC_JSNOW_NATIVE_MAIN
            fprintf(stderr,"[native-clflush-fault] pc=%llx address=%llx error=%d rax=%llx rcx=%llx rdx=%llx r8=%llx r9=%llx r10=%llx r11=%llx\n",
                (unsigned long long)instruction,(unsigned long long)address,(int)*error,
                (unsigned long long)Read64(m->ax),(unsigned long long)Read64(m->cx),
                (unsigned long long)Read64(m->dx),(unsigned long long)Read64(m->r8),
                (unsigned long long)Read64(m->r9),(unsigned long long)Read64(m->r10),
                (unsigned long long)Read64(m->r11));
            // Capture the actually executed, possibly loader-generated code.
            // The on-disk PE can differ; disassembling it is not evidence for
            // this fault. Bounded read-only snapshot, only on the fatal path.
            uint64_t window=instruction>=256 ? instruction-256 : 0;
            uint8_t code_window[384];
            if(mapped_range(uc,window,sizeof(code_window),UC_PROT_READ|UC_PROT_EXEC) &&
               !copy_debug(uc,window,code_window,sizeof(code_window),false)) {
                fprintf(stderr,"[native-clflush-code] base=%llx bytes=",(unsigned long long)window);
                for(unsigned i=0;i<sizeof(code_window);i++)fprintf(stderr,"%02x",code_window[i]);
                fputc('\n',stderr);
            }
            uint64_t sp=Read64(m->sp),bp=Read64(m->bp),words[16]={0};
            if(mapped_range(uc,sp,sizeof(words),UC_PROT_READ) && !copy_debug(uc,sp,words,sizeof(words),false)) {
                fprintf(stderr,"[native-clflush-stack] rsp=%llx rbp=%llx",
                    (unsigned long long)sp,(unsigned long long)bp);
                for(unsigned i=0;i<16;i++)fprintf(stderr," %llx",(unsigned long long)words[i]);
                fputc('\n',stderr);
                // Only a bounded read-only diagnostic window around possible
                // code pointers. No guest state, protection or return changes.
                for(unsigned i=0;i<16;i++) {
                    uint64_t pc=words[i];AdapterPage *page=find_page(uc,pc);
                    if(pc<32 || !page || !(page->permission&UC_PROT_EXEC) ||
                       !mapped_range(uc,pc-32,64,UC_PROT_READ))continue;
                    uint8_t code[64];if(copy_debug(uc,pc-32,code,sizeof(code),false))continue;
                    fprintf(stderr,"[native-clflush-caller] slot=%u return=%llx bytes=",i,(unsigned long long)pc);
                    for(unsigned j=0;j<sizeof(code);j++)fprintf(stderr,"%02x",code[j]);
                    fputc('\n',stderr);
                }
            }
#endif
            return -1;
        }
        *error=publish_page(uc,find_page(uc,address));if(*error)return -1;
        atomic_thread_fence(memory_order_seq_cst);
        ResetInstructionCache(m);
        return 1;
    }
    if(opcode==0x9b) {
        *error=(m->fpu.sw&(~m->fpu.cw&0x3fU))?UC_ERR_EXCEPTION:UC_ERR_OK;
        return *error?-1:1;
    }
    if(opcode<0xd8 || opcode>0xdf)return 0;
    bool memory=!IsModrmRegister(rde);
    uint64_t address=memory?(uint64_t)ComputeAddress(m,rde,displacement,immediate):0;
    unsigned top=fp_top(uc);
    uint8_t raw[10]={0},bits[8]={0};
    if(opcode==0xdb && modrm==0xe3) { // FNINIT, preserving physical payloads.
        m->fpu.cw=0x37f;m->fpu.sw=0;m->fpu.tw=0xffff;m->fpu.op=0;m->fpu.ip=0;m->fpu.dp=0;
        return 1;
    }
    if(opcode==0xdb && modrm==0xe2) { m->fpu.sw&=~0xffU;return 1; } // FNCLEX.
    if(opcode==0xd9 && memory && (reg==5 || reg==7)) { // FLDCW/FNSTCW.
        if(reg==5 && (m->fpu.sw&(~m->fpu.cw&0x3fU))) { *error=UC_ERR_EXCEPTION;return -1; }
        uint16_t cw=(uint16_t)m->fpu.cw;
        *error=guest_copy(uc,address,&cw,2,reg==7);if(*error)return -1;
        if(reg==5)m->fpu.cw=cw;return 1;
    }
    if(opcode==0xdf && modrm==0xe0) { Write16(m->ax,(uint16_t)m->fpu.sw);return 1; }
    if(opcode==0xdd && memory && reg==7) {
        uint16_t sw=(uint16_t)m->fpu.sw;*error=guest_copy(uc,address,&sw,2,true);return *error?-1:1;
    }
    if(opcode==0xd9 && memory && reg==6) { // FNSTENV32, no FIP/FDP updates.
        if(Osz(rde)) { *error=UC_ERR_INSN_INVALID;return -1; }
        uint8_t env[28]={0};
        Write16(env,(uint16_t)m->fpu.cw);Write16(env+4,(uint16_t)m->fpu.sw);
        Write16(env+8,(uint16_t)m->fpu.tw);Write32(env+12,(uint32_t)m->fpu.ip);
        Write16(env+16,m->cs.sel);Write16(env+18,(uint16_t)m->fpu.op&0x7ffU);
        Write32(env+20,(uint32_t)m->fpu.dp);Write16(env+24,m->ds.sel);
        *error=guest_copy(uc,address,env,sizeof(env),true);if(*error)return -1;
        m->fpu.cw|=0x3fU;return 1;
    }
    // Data instructions are waiting x87 operations. Do not execute through a
    // pending unmasked exception; no-wait state operations were handled above.
    if(m->fpu.sw&(~m->fpu.cw&0x3fU)) { *error=UC_ERR_EXCEPTION;return -1; }
    if(opcode==0xdd && memory && reg==0) { // FLD64 exact binary encoding.
        *error=guest_copy(uc,address,bits,8,false);if(*error)return -1;
        uint64_t value=Read64(bits);
        if(!(value&UINT64_C(0x7ff0000000000000)) && (value&UINT64_C(0xfffffffffffff))) {
            *error=UC_ERR_INSN_INVALID;return -1; // Denormal operand exception semantics are not implemented.
        }
        if((value&UINT64_C(0x7ff0000000000000))==UINT64_C(0x7ff0000000000000) &&
           (value&UINT64_C(0xfffffffffffff)) && !(value&UINT64_C(0x8000000000000))) {
            *error=UC_ERR_INSN_INVALID;return -1; // signalling-NaN exception semantics not implemented.
        }
        pc_blink_f64_bits_to_f80(bits,raw);*error=fp_push(uc,raw);if(*error)return -1;
    } else if(opcode==0xdb && memory && reg==5) { // FLD m80, without narrowing.
        *error=guest_copy(uc,address,raw,10,false);if(*error)return -1;
        uint64_t significand=Read64(raw);unsigned exponent=Read16(raw+8)&0x7fffU;
        // Canonical normals, signed zero, infinities and quiet NaNs are exact.
        // Denormal, unsupported and signaling encodings require exception
        // semantics beyond this adapter; never silently canonicalize them.
        if((!exponent && significand) || (exponent && !(significand>>63)) ||
           (exponent==0x7fff && (significand&UINT64_C(0x7fffffffffffffff)) &&
            !(significand&UINT64_C(0x4000000000000000)))) {
            *error=UC_ERR_INSN_INVALID;return -1;
        }
        *error=fp_push(uc,raw);if(*error)return -1;
    } else if(opcode==0xd9 && (modrm==0xee || modrm==0xe8)) { // FLDZ/FLD1.
        if(modrm==0xe8) { Write64(raw,UINT64_C(0x8000000000000000));Write16(raw+8,0x3fff); }
        *error=fp_push(uc,raw);if(*error)return -1;
    } else if(opcode==0xd9 && !memory && reg==0) { // FLD ST(i), exact raw80 copy.
        unsigned source=(top+ModrmRm(rde))&7U;
        if(fp_tag(uc,source)==3) { *error=UC_ERR_EXCEPTION;return -1; }
        memcpy(raw,uc->raw_fp[source],10);*error=fp_push(uc,raw);if(*error)return -1;
    } else if(opcode==0xdd && memory && (reg==2 || reg==3)) { // FST/FSTP64.
        if(fp_tag(uc,top)==3) { *error=UC_ERR_EXCEPTION;return -1; }
        if(!pc_blink_f80_to_f64_bits(uc->raw_fp[top],bits)) { *error=UC_ERR_INSN_INVALID;return -1; }
        uint64_t value=Read64(bits),exponent=value&UINT64_C(0x7ff0000000000000),fraction=value&UINT64_C(0xfffffffffffff);
        if((!exponent && fraction) || (exponent==UINT64_C(0x7ff0000000000000) &&
           fraction && !(fraction&UINT64_C(0x8000000000000)))) {
            *error=UC_ERR_INSN_INVALID;return -1; // Denormal/sNaN result exception semantics are not implemented.
        }
        *error=guest_copy(uc,address,bits,8,true);if(*error)return -1;
        m->fpu.sw&=~0x200U;
        if(reg==3)fp_pop(uc);
    } else if(opcode==0xdb && memory && reg==7) { // FSTP m80: no precision conversion.
        if(fp_tag(uc,top)==3) { *error=UC_ERR_EXCEPTION;return -1; }
        // The 80-bit store preserves the raw extended encoding (including
        // payload bits). Preflight all ten bytes before modifying TOP/tags.
        *error=guest_copy(uc,address,uc->raw_fp[top],10,true);if(*error)return -1;
        m->fpu.sw&=~0x200U;fp_pop(uc);
    } else if(opcode==0xdd && !memory && reg==3) { // FSTP ST(i), exact raw80 copy.
        if(fp_tag(uc,top)==3) { *error=UC_ERR_EXCEPTION;return -1; }
        unsigned destination=(top+ModrmRm(rde))&7U;
        memmove(uc->raw_fp[destination],uc->raw_fp[top],10);fp_set_tag(uc,destination,fp_tag(uc,top));fp_pop(uc);
    } else { *error=UC_ERR_INSN_INVALID;return -1; }
    m->fpu.ip=(i64)instruction;m->fpu.dp=(i64)address;
    m->fpu.op=((opcode&7U)<<8)|modrm;return 1;
}
static bool hook_range(const AdapterHook *hook,uint64_t address) {
    return hook->begin>hook->end || (address>=hook->begin && address<=hook->end);
}
static bool reject_privileged(u64 rde) {
    unsigned op=(unsigned)Mopcode(rde);
    if(op==0x105 || op==0x107 || op==0xcd || op==0xcc || op==0xce || op==0xf1 ||
       (op>=0x6c&&op<=0x6f) ||
       op==0xf4 || op==0xfa || op==0xfb || op==0x134 || op==0x135 ||
       op==0x130 || op==0x132 || (op>=0x120 && op<=0x123) ||
       (op>=0xe4 && op<=0xe7) || (op>=0xec && op<=0xef))return true;
    // XSTATE and MMX/x87 aliasing are not implemented. Keep an explicit error
    // rather than run upstream's distinct MMX proxy or no-op XSAVE implementation.
    if(op==0x177)return true; // EMMS.
    if(op==0x1ae && !IsModrmRegister(rde) && ModrmReg(rde)>=4) {
        if(ModrmReg(rde)!=7 || Lock(rde) || Osz(rde) || Rep(rde))return true;
    }
    if(!Osz(rde) && !Rep(rde) &&
       ((op>=0x160 && op<=0x176) || (op>=0x17e && op<=0x17f) ||
        (op>=0x1d1 && op<=0x1fe)))return true;
    return false;
}
// Memoize only pure decoding metadata and addresses of already signed native
// handlers. Original Blink still fetches/compares the current guest bytes on
// every instruction. No guest code/block/native instruction is generated or
// cached here, and no memory/hook/permission decision is cached by this table.
static void adapter_increment(P) {
    // Pinned Blink's Inc* computes AF from its second operand, but its unary
    // dispatcher passes zero. Hardware INC sets AF when the low nibble wraps.
    // Preserve its checked/locked operation, then correct only that defined
    // flag from the resulting byte. Publish a split-page write before reading.
    GetOp((long)Mopcode(rde))(A);
    if(m->stashaddr)CommitStash(m);
    const uint8_t *value=Mopcode(rde)==0xfe ? GetModrmRegisterBytePointerRead1(A) :
        GetModrmRegisterWordPointerRead(A,1);
    m->flags=(m->flags&~AF)|((*value&15) ? 0 : AF);
}
static nexgen32e_f adapter_operation(u64 rde) {
    unsigned op=(unsigned)Mopcode(rde);
    return ((op==0xff || op==0xfe) && !ModrmReg(rde)) ? adapter_increment : GetOp((long)op);
}
static const AdapterDispatch *dispatch_for(uc_engine *uc,u64 rde) {
    unsigned key=(unsigned)((rde^(rde>>12)^(rde>>24))&255U);
    AdapterDispatch *entry=&uc->dispatch[key];
    if(!(entry->flags&DISPATCH_VALID) || entry->key!=rde) {
        unsigned opcode=(unsigned)Mopcode(rde),flags=DISPATCH_VALID;
        if(reject_privileged(rde))flags|=DISPATCH_REJECT;
        if((opcode>=0xa4&&opcode<=0xa7)||(opcode>=0xaa&&opcode<=0xaf))flags|=DISPATCH_STRING;
        if((opcode>=0xd8&&opcode<=0xdf) || opcode==0x9b || opcode==0x9c ||
           opcode==0x9d || opcode==0x9f || opcode==0x1a2 || opcode==0x1ae || opcode==0x1c7)flags|=DISPATCH_SPECIAL;
        entry->key=rde;entry->flags=flags;entry->operation=adapter_operation(rde);
    }
    return entry;
}
// PAUSE is F3 90 (REP NOP).
static bool is_pause(u64 rde) { return Mopcode(rde)==0x90 && Rep(rde)==3; }
static bool block_terminal(u64 rde) {
    unsigned op=(unsigned)Mopcode(rde);
    // Relative branches, near CALL/RET and near indirect CALL/JMP. The next
    // RIP is fetched, permission and hook checked by the ordinary outer loop.
    return (op>=0x70&&op<=0x7f) || (op>=0x180&&op<=0x18f) || op==0xe9 || op==0xeb ||
        op==0xe8 || op==0xc2 || op==0xc3 || (op==0xff && (ModrmReg(rde)==2 || ModrmReg(rde)==4));
}
// 0F-map instructions that stay on the single-instruction path: system and
// descriptor instructions, control/debug registers, MSR/TSC/SYSENTER, FS/GS
// push/pop and segment loads, CPUID, RSM, group 15 and 9 (DISPATCH_SPECIAL),
// and undefined encodings (UD0/UD1/UD2, 0F A6/A7, JMPE).
static bool two_byte_block_operation(unsigned op,u64 rde) {
    if(op<=0x10f || (op>=0x120 && op<=0x127) || (op>=0x130 && op<=0x13f))return false;
    switch(op) {
    case 0x1a0:case 0x1a1:case 0x1a2:case 0x1a6:case 0x1a7:case 0x1a8:case 0x1a9:case 0x1aa:
    case 0x1ae:case 0x1b2:case 0x1b4:case 0x1b5:case 0x1b9:case 0x1c7:case 0x1ff:
        return false;
    case 0x1b8:return Rep(rde)!=0; // POPCNT; without F3 it is JMPE
    default:return true;
    }
}
static bool block_operation(u64 rde) {
    unsigned op=(unsigned)Mopcode(rde);
    // A conservative allowlist: no callback, string, x87, special context/flag
    // handler, privileged instruction or host-system operation. Ordinary
    // relative branches are eligible only as the block's LAST operation; their
    // destination is fetched/permission checked by the ordinary outer loop.
    if(reject_privileged(rde))return false;
    if(block_terminal(rde))return true;
    if((op==0xc6 || op==0xc7) && ModrmReg(rde)!=0)return false;
    if(op<=0x3d && (op&7U)<=5)return true; // ordinary ALU encodings
    // SSE/SSE2 and other 0F data instructions; SSSE3/SSE4 (0F38, 0F3A maps).
    // MMX-register forms are refused by reject_privileged above.
    if(op>=0x100 && op<=0x1ff)return two_byte_block_operation(op,rde);
    if(op>=0x200 && op<=0x3ff)return true;
    if(op==0x8f)return ModrmReg(rde)==0; // POP r/m
    return (op>=0x50&&op<=0x5f) || op==0x63 || op==0x69 || op==0x6b ||
        op==0x68 || op==0x6a || op==0x86 || op==0x87 || op==0xa8 || op==0xa9 || op==0xc9 ||
        (op>=0x80&&op<=0x85) || (op>=0x88&&op<=0x8b) || op==0x8d ||
        (op>=0x90&&op<=0x99) || (op>=0xb0&&op<=0xbf) || op==0xc0 || op==0xc1 ||
        op==0xc6 || op==0xc7 || (op>=0xd0&&op<=0xd3) || op==0xf6 || op==0xf7 ||
        (op==0xff && ModrmReg(rde)<=1) || op==0x11f || (op>=0x140&&op<=0x14f) ||
        (op>=0x190&&op<=0x19f) || op==0x1af || op==0x1b6 || op==0x1b7 ||
        (op>=0x1bc&&op<=0x1bf) || (op>=0x1c8&&op<=0x1cf);
}
enum { INTEGER_NONE, INTEGER_MOV, INTEGER_MOV_IMMEDIATE, INTEGER_ALU,
       INTEGER_ALU_IMMEDIATE, INTEGER_TEST, INTEGER_SHIFT, INTEGER_MOV_BYTE, INTEGER_MOVZX_BYTE,
       INTEGER_MOVSX_BYTE, INTEGER_IMUL32, INTEGER_INCDEC };
static unsigned integer_kind(u64 rde) {
    if(Lock(rde) || Rep(rde) || Eamode(rde)!=XED_MODE_LONG)return INTEGER_NONE;
    unsigned op=(unsigned)Mopcode(rde),width=(unsigned)RegLog2(rde);
    if((op==0x89 || op==0x8b) && (width==2 || width==3))return INTEGER_MOV;
    if(op==0x88 || op==0x8a)return INTEGER_MOV_BYTE;
    if(op==0x1b6 && !Osz(rde))return INTEGER_MOVZX_BYTE;
    if(op==0x1be && !Osz(rde))return INTEGER_MOVSX_BYTE;
    if(width!=2 && width!=3)return INTEGER_NONE;
    if(width==2 && (op==0x69 || op==0x6b || op==0x1af))return INTEGER_IMUL32;
    if(op==0xff && ModrmReg(rde)<=1)return INTEGER_INCDEC;
    if(width==2 && op==0xc7 && ModrmReg(rde)==0)return INTEGER_MOV_IMMEDIATE;
    if(op<=0x3b && ((op&7)==1 || (op&7)==3))return INTEGER_ALU;
    if(op==0x81 || op==0x83)return INTEGER_ALU_IMMEDIATE;
    if(op==0x85)return INTEGER_TEST;
    if(width==2 && op==0xc1 && ModrmReg(rde)>=4)return INTEGER_SHIFT;
    return INTEGER_NONE;
}
// Further 64-bit-mode operations on the pre-decoded path that are not integer
// kinds: LEA, MOV r,imm, Jcc (not JP/JNP: lazy parity), 64-bit IMUL and
// immediate SHL/SHR/SAR. No operand-size, LOCK or REP prefix.
static bool extra_integer(u64 rde) {
    if(Lock(rde) || Rep(rde) || Osz(rde) || Eamode(rde)!=XED_MODE_LONG || Mode(rde)!=XED_MODE_LONG)return false;
    unsigned op=(unsigned)Mopcode(rde);
    if(op==0x8d)return !IsModrmRegister(rde);
    if(op>=0xb8 && op<=0xbf)return true;
    if((op>=0x70 && op<=0x7f) || (op>=0x180 && op<=0x18f))return (op&15)!=10 && (op&15)!=11;
    if((op>=0x50 && op<=0x5f) || op==0xe8 || op==0xc3 || op==0xe9 || op==0xeb)return true;
    if(op==0x1b7 || op==0x63)return true;
    if((op==0xd1 || op==0xd3) && ModrmReg(rde)>=4)return true;
    if(!Rexw(rde))return false;
    if(op==0x69 || op==0x6b || op==0x1af)return true;
    return op==0xc1 && ModrmReg(rde)>=4;
}
static unsigned vector_move(u64 rde) {
    if(Lock(rde) || Eamode(rde)!=XED_MODE_LONG || Mode(rde)!=XED_MODE_LONG)return 0;
    unsigned op=(unsigned)Mopcode(rde),rep=Rep(rde),osz=Osz(rde);
    switch(op) {
    case 0x128:return rep ? 0 : 1;                       // MOVAPS/MOVAPD xmm,xmm/m128
    case 0x129:return rep ? 0 : 3;                       // MOVAPS/MOVAPD xmm/m128,xmm
    case 0x110:return rep ? 0 : 2;                       // MOVUPS/MOVUPD load (not MOVSS/MOVSD)
    case 0x111:return rep ? 0 : 4;                       // MOVUPS/MOVUPD store
    case 0x16f:return osz && !rep ? 1 : rep==3 && !osz ? 2 : 0; // MOVDQA / MOVDQU load
    case 0x17f:return osz && !rep ? 3 : rep==3 && !osz ? 4 : 0; // MOVDQA / MOVDQU store
    default:return 0;
    }
}
enum { SSE_PADDB, SSE_PADDW, SSE_PADDD, SSE_PADDQ, SSE_PSUBB, SSE_PSUBW, SSE_PSUBD, SSE_PSUBQ, SSE_PADDSB, SSE_PADDSW, SSE_PADDUSB, SSE_PADDUSW, SSE_PSUBSB, SSE_PSUBSW, SSE_PSUBUSB, SSE_PSUBUSW, SSE_PMULLW, SSE_PMULHW, SSE_PMULHUW, SSE_PMADDWD, SSE_PMAXSW, SSE_PMINSW, SSE_PMAXUB, SSE_PMINUB, SSE_PAND, SSE_PANDN, SSE_POR, SSE_PXOR, SSE_PCMPEQB, SSE_PCMPEQW, SSE_PCMPEQD, SSE_PCMPGTB, SSE_PCMPGTW, SSE_PCMPGTD, SSE_PUNPCKLBW, SSE_PUNPCKLWD, SSE_PUNPCKLDQ, SSE_PUNPCKLQDQ, SSE_PUNPCKHBW, SSE_PUNPCKHWD, SSE_PUNPCKHDQ, SSE_PUNPCKHQDQ, SSE_PACKSSWB, SSE_PACKUSWB, SSE_PACKSSDW, SSE_PAVGB, SSE_PAVGW, SSE_PSHUFD, SSE_PSRLW, SSE_PSRAW, SSE_PSLLW, SSE_PSRLD, SSE_PSRAD, SSE_PSLLD, SSE_PSRLQ, SSE_PSRLDQ, SSE_PSLLQ, SSE_PSLLDQ, SSE_COUNT };
// 1 + the SSE2 integer operation of a 66-prefixed xmm instruction; 0 otherwise.
static unsigned sse_integer(u64 rde) {
    if(Lock(rde) || Rep(rde) || !Osz(rde) || Eamode(rde)!=XED_MODE_LONG || Mode(rde)!=XED_MODE_LONG)return 0;
    unsigned op=(unsigned)Mopcode(rde),reg=ModrmReg(rde);
    if(op==0x170)return SSE_PSHUFD+1;
    if(op>=0x171 && op<=0x173) {
        if(!IsModrmRegister(rde))return 0;
        if(op==0x171 && reg==2)return SSE_PSRLW+1;
        if(op==0x171 && reg==4)return SSE_PSRAW+1;
        if(op==0x171 && reg==6)return SSE_PSLLW+1;
        if(op==0x172 && reg==2)return SSE_PSRLD+1;
        if(op==0x172 && reg==4)return SSE_PSRAD+1;
        if(op==0x172 && reg==6)return SSE_PSLLD+1;
        if(op==0x173 && reg==2)return SSE_PSRLQ+1;
        if(op==0x173 && reg==3)return SSE_PSRLDQ+1;
        if(op==0x173 && reg==6)return SSE_PSLLQ+1;
        if(op==0x173 && reg==7)return SSE_PSLLDQ+1;
        return 0;
    }
    switch(op) {
    case 0x160:return SSE_PUNPCKLBW+1;
    case 0x161:return SSE_PUNPCKLWD+1;
    case 0x162:return SSE_PUNPCKLDQ+1;
    case 0x163:return SSE_PACKSSWB+1;
    case 0x164:return SSE_PCMPGTB+1;
    case 0x165:return SSE_PCMPGTW+1;
    case 0x166:return SSE_PCMPGTD+1;
    case 0x167:return SSE_PACKUSWB+1;
    case 0x168:return SSE_PUNPCKHBW+1;
    case 0x169:return SSE_PUNPCKHWD+1;
    case 0x16a:return SSE_PUNPCKHDQ+1;
    case 0x16b:return SSE_PACKSSDW+1;
    case 0x16c:return SSE_PUNPCKLQDQ+1;
    case 0x16d:return SSE_PUNPCKHQDQ+1;
    case 0x174:return SSE_PCMPEQB+1;
    case 0x175:return SSE_PCMPEQW+1;
    case 0x176:return SSE_PCMPEQD+1;
    case 0x1d4:return SSE_PADDQ+1;
    case 0x1d5:return SSE_PMULLW+1;
    case 0x1d8:return SSE_PSUBUSB+1;
    case 0x1d9:return SSE_PSUBUSW+1;
    case 0x1da:return SSE_PMINUB+1;
    case 0x1db:return SSE_PAND+1;
    case 0x1dc:return SSE_PADDUSB+1;
    case 0x1dd:return SSE_PADDUSW+1;
    case 0x1de:return SSE_PMAXUB+1;
    case 0x1df:return SSE_PANDN+1;
    case 0x1e0:return SSE_PAVGB+1;
    case 0x1e3:return SSE_PAVGW+1;
    case 0x1e4:return SSE_PMULHUW+1;
    case 0x1e5:return SSE_PMULHW+1;
    case 0x1e8:return SSE_PSUBSB+1;
    case 0x1e9:return SSE_PSUBSW+1;
    case 0x1ea:return SSE_PMINSW+1;
    case 0x1eb:return SSE_POR+1;
    case 0x1ec:return SSE_PADDSB+1;
    case 0x1ed:return SSE_PADDSW+1;
    case 0x1ee:return SSE_PMAXSW+1;
    case 0x1ef:return SSE_PXOR+1;
    case 0x1f5:return SSE_PMADDWD+1;
    case 0x1f8:return SSE_PSUBB+1;
    case 0x1f9:return SSE_PSUBW+1;
    case 0x1fa:return SSE_PSUBD+1;
    case 0x1fb:return SSE_PSUBQ+1;
    case 0x1fc:return SSE_PADDB+1;
    case 0x1fd:return SSE_PADDW+1;
    case 0x1fe:return SSE_PADDD+1;
    default:return 0;
    }
}
static void prepare_integer_address(AdapterBlockOperation *operation) {
    u64 rde=operation->decoded.op.rde;
    operation->address_fast=(operation->integer_kind || extra_integer(rde) || vector_move(rde) || sse_integer(rde)) &&
        !IsModrmRegister(rde) && !Sego(rde);
    operation->address_base=-1;operation->address_index=-1;
    operation->address_scale=0;operation->address_rip=0;operation->address_stack=0;
    if(!operation->address_fast)return;
    if(SibExists(rde)) {
        if(SibHasBase(rde))operation->address_base=(int8_t)RexbBase(rde);
        if(SibHasIndex(rde))operation->address_index=(int8_t)(Rexx(rde)*8+SibIndex(rde));
        operation->address_scale=(uint8_t)SibScale(rde);
    } else if(IsRipRelative(rde))operation->address_rip=1;
    else operation->address_base=(int8_t)RexbRm(rde);
    operation->address_stack=operation->address_base==4 || operation->address_base==5;
}
enum { FORM_NONE, FORM_ALU64, // + ADD OR ADC SBB AND SUB XOR CMP TEST (0..8)
       FORM_ALU32=FORM_ALU64+9, FORM_MOV64=FORM_ALU32+9, FORM_MOV32, FORM_MOV_BYTE, FORM_MOVZX_BYTE,
       FORM_MOVSX_BYTE64, FORM_MOVSX_BYTE32, FORM_IMUL32, FORM_INC64, FORM_DEC64, FORM_INC32, FORM_DEC32,
       FORM_SHL32, FORM_SHR32, FORM_SAR32, FORM_SHL64, FORM_SHR64, FORM_SAR64, FORM_IMUL64,
       FORM_LEA64, FORM_LEA32, FORM_MOVE128, FORM_MOVZX_WORD, FORM_MOVSXD, FORM_PUSH, FORM_POP, FORM_CALL,
       FORM_RET, FORM_JMP, FORM_SSE, // FORM_SSE + SSE2 integer operation
       FORM_JCC=FORM_SSE+SSE_COUNT }; // FORM_JCC + condition code (0..15)
_Static_assert(FORM_JCC+16<=256,"forms fit integer_form");
// Decodes an integer kind's operands once, exactly as the kinds use them:
// Gb/Ev register choice, direction, immediate source, store, 32-bit result
// width (a register destination is zero-extended) and memory access.
static void prepare_integer(AdapterBlockOperation *operation,struct Machine *m) {
    u64 rde=operation->decoded.op.rde;
    unsigned kind=operation->integer_kind,op=(unsigned)Mopcode(rde),form=FORM_NONE;
    bool wide=RegLog2(rde)==3,register_rm=IsModrmRegister(rde),write=false;
    bool byte=kind==INTEGER_MOV_BYTE || kind==INTEGER_MOVZX_BYTE || kind==INTEGER_MOVSX_BYTE;
    operation->integer_form=FORM_NONE;operation->memory_bytes=0;operation->memory_write=0;operation->memory_aligned=0;
    operation->to_reg=0;operation->src_imm=0;operation->dst_register=0;
    operation->reg_offset=0;operation->rm_offset=0;
    const uint8_t *base=(const uint8_t *)m;
    if(!kind && sse_integer(rde)) {
        unsigned sse=sse_integer(rde)-1;
        bool shift=sse>=SSE_PSRLW;
        const uint8_t *xreg=XmmRexrReg(m,rde),*xrm=XmmRexbRm(m,rde);
        if(xreg<base || xreg-base>UINT16_MAX || xrm<base || xrm-base>UINT16_MAX)return;
        // Immediate shifts change the r/m register; the rest change reg.
        operation->reg_offset=(uint16_t)((shift ? xrm : xreg)-base);
        if(register_rm)operation->rm_offset=(uint16_t)(xrm-base);
        else { operation->memory_bytes=16;operation->memory_aligned=sse!=SSE_PSHUFD; }
        operation->integer_form=(uint8_t)(FORM_SSE+sse);
        return;
    }
    if(!kind && vector_move(rde)) {
        unsigned move=vector_move(rde);bool store=move>=3;
        const uint8_t *xreg=XmmRexrReg(m,rde),*xrm=XmmRexbRm(m,rde);
        if(xreg<base || xreg-base>UINT16_MAX || xrm<base || xrm-base>UINT16_MAX)return;
        operation->reg_offset=(uint16_t)(xreg-base);operation->to_reg=!store;
        if(register_rm)operation->rm_offset=(uint16_t)(xrm-base);
        else { operation->memory_bytes=16;operation->memory_write=store;operation->memory_aligned=move==1 || move==3; }
        operation->integer_form=FORM_MOVE128;
        return;
    }
    if(!kind && !extra_integer(rde))return;
    if(!kind) {
        const uint8_t *target=(op>=0xb8 && op<=0xbf) || (op>=0x50 && op<=0x5f) ? RegRexbSrm(m,rde) : RegRexrReg(m,rde);
        if(target<base || target-base>UINT16_MAX)return;
        operation->reg_offset=(uint16_t)(target-base);
        if(op==0x8d)form=Rexw(rde) ? FORM_LEA64 : FORM_LEA32;
        else if(op>=0xb8 && op<=0xbf) {
            form=Rexw(rde) ? FORM_MOV64 : FORM_MOV32;
            operation->to_reg=1;operation->src_imm=1;operation->dst_register=1;
        } else if((op>=0x70 && op<=0x7f) || (op>=0x180 && op<=0x18f))form=FORM_JCC+(op&15);
        else if(op>=0x50 && op<=0x5f)form=op<0x58 ? FORM_PUSH : FORM_POP;
        else if(op==0xe8 || op==0xc3 || op==0xe9 || op==0xeb)form=op==0xe8 ? FORM_CALL : op==0xc3 ? FORM_RET : FORM_JMP;
        else {
            unsigned bytes=8;
            if(op==0xc1 || op==0xd1 || op==0xd3) {
                // c1 reaches here with REX.W only; d1/d3 in both widths. The count
                // is the immediate (1 for d1) or CL, as Blink's handlers pass it.
                unsigned shift=ModrmReg(rde)==5 ? 1 : ModrmReg(rde)==7 ? 2 : 0;
                bool wide64=Rexw(rde);
                form=(wide64 ? FORM_SHL64 : FORM_SHL32)+shift;write=true;
                operation->src_imm=op!=0xd3;if(op==0xd1)operation->immediate=1;
                operation->dst_register=register_rm;bytes=wide64 ? 8 : 4;
            } else if(op==0x1b7) { form=FORM_MOVZX_WORD;bytes=2; }
            else if(op==0x63) {
                if(Rexw(rde))form=FORM_MOVSXD;
                else { form=FORM_MOV32;operation->to_reg=1;operation->dst_register=1; }
                bytes=4;
            } else { form=FORM_IMUL64;operation->src_imm=op!=0x1af; }
            if(register_rm) {
                const uint8_t *rm=RegRexbRm(m,rde);
                if(rm<base || rm-base>UINT16_MAX)return;
                operation->rm_offset=(uint16_t)(rm-base);
            } else { operation->memory_bytes=(uint8_t)bytes;operation->memory_write=write; }
        }
        operation->integer_form=(uint8_t)form;
        return;
    }
    switch(kind) {
    case INTEGER_MOV_BYTE:form=FORM_MOV_BYTE;operation->to_reg=op==0x8a;write=op==0x88;break;
    case INTEGER_MOVZX_BYTE:form=FORM_MOVZX_BYTE;break;
    case INTEGER_MOVSX_BYTE:form=Rexw(rde) ? FORM_MOVSX_BYTE64 : FORM_MOVSX_BYTE32;break;
    case INTEGER_IMUL32:form=FORM_IMUL32;operation->src_imm=op!=0x1af;break;
    case INTEGER_INCDEC:
        form=wide ? (ModrmReg(rde) ? FORM_DEC64 : FORM_INC64) : (ModrmReg(rde) ? FORM_DEC32 : FORM_INC32);
        write=true;operation->dst_register=register_rm;break;
    case INTEGER_MOV:case INTEGER_MOV_IMMEDIATE:
        form=wide ? FORM_MOV64 : FORM_MOV32;
        operation->to_reg=op==0x8b;operation->src_imm=kind==INTEGER_MOV_IMMEDIATE;
        write=op!=0x8b;operation->dst_register=op==0x8b || register_rm;break;
    case INTEGER_SHIFT:
        form=ModrmReg(rde)==5 ? FORM_SHR32 : ModrmReg(rde)==7 ? FORM_SAR32 : FORM_SHL32;
        write=true;operation->dst_register=register_rm;operation->src_imm=1;break;
    default: { // INTEGER_ALU, INTEGER_ALU_IMMEDIATE, INTEGER_TEST
        unsigned alu=kind==INTEGER_TEST ? 8 : kind==INTEGER_ALU ? (op>>3)&7 : ModrmReg(rde);
        operation->to_reg=kind==INTEGER_ALU && (op&2);operation->src_imm=kind==INTEGER_ALU_IMMEDIATE;
        write=!operation->to_reg && alu!=7 && alu!=8;
        operation->dst_register=operation->to_reg || register_rm;
        form=(wide ? FORM_ALU64 : FORM_ALU32)+alu;
    } }
    const uint8_t *reg=kind==INTEGER_MOV_BYTE ? ByteRexrReg(m,rde) : RegRexrReg(m,rde);
    const uint8_t *rm=byte ? ByteRexbRm(m,rde) : RegRexbRm(m,rde);
    if(reg<base || reg-base>UINT16_MAX || rm<base || rm-base>UINT16_MAX)return;
    operation->reg_offset=(uint16_t)(reg-base);
    if(register_rm)operation->rm_offset=(uint16_t)(rm-base);
    else { operation->memory_bytes=byte ? 1 : wide ? 8 : 4;operation->memory_write=write; }
    operation->integer_form=(uint8_t)form;
}
// Cache only checked native DATA addresses in this one VM. Map/protect/unmap
// invalidate every entry BEFORE changing its mappings or permissions. Native
// API writes/imports change the same owned data, not its allocation lifetime;
// effective addresses are recomputed from CURRENT registers on every use.
// A cross-page/invalid/unsupported operand uses the original CPU path.
// Checked DATA page via the direct-mapped cache (invalidated with every
// map/protect/unmap). NULL when unmapped or its storage is not yet known.
// Two-way sets, most recently used first.
static inline __attribute__((always_inline)) const IntegerPage *data_page(uc_engine *uc,uint64_t page) {
    IntegerPage *set=&uc->integer_pages[((page>>12)&(INTEGER_PAGE_CACHE/2-1))*2];
    if(__builtin_expect(set[0].generation==uc->page_generation && set[0].address==page,1))return set;
    IntegerPage other=set[1];
    if(other.generation!=uc->page_generation || other.address!=page) {
        add_counter(&uc->execution_stats.operand_page_misses,1);
        // Storage of a page that is not caller-backed is recorded on first
        // use here (as block_for and the specialised loops do): otherwise every
        // operand on such a page, stacks included, took the generic handler.
        AdapterPage *mapped=find_page(uc,page);
        if(!mapped || ((uc->disabled_forms&1) && !mapped->native_data) || !page_data(uc,mapped))return NULL;
        other=(IntegerPage){page,mapped->native_data,mapped->permission,uc->page_generation};
    }
    set[1]=set[0];set[0]=other;
    return set;
}
// The same cached lookup for the specialised loops, falling back to the page
// map while a page's storage is not yet recorded. False when unmapped.
static bool cached_page(uc_engine *uc,uint64_t base,uint32_t *permission,uint8_t **data) {
    const IntegerPage *cached=data_page(uc,base);
    if(cached) { *permission=cached->permission;*data=cached->data;return true; }
    AdapterPage *page=find_page(uc,base);if(!page)return false;
    *permission=page->permission;*data=page_data(uc,page);return *data!=NULL;
}
// Memory operand of a pre-decoded integer operation. Inlined into the block
// loop: as a call it was 17% of all phone CPU time.
static inline __attribute__((always_inline)) uint8_t *integer_memory(uc_engine *uc,struct Machine *m,
    const AdapterBlockOperation *operation) {
    unsigned bytes=operation->memory_bytes;
    uint64_t address;
    if(operation->address_fast) {
        address=(uint64_t)operation->address_disp;
        if(operation->address_base>=0)address+=Read64(m->weg[operation->address_base]);
        if(operation->address_index>=0)address+=Read64(m->weg[operation->address_index])<<operation->address_scale;
        address+=operation->address_stack ? m->ss.base : m->ds.base;
    } else {
        m->ip=operation->next_ip; // ComputeAddress reads RIP; run_block keeps RIP in a register
        address=(uint64_t)ComputeAddress(m,operation->decoded.op.rde,operation->decoded.op.disp,operation->decoded.op.uimm0);
    }
    // In-page and below 2^47 (pages are 4 KiB): the operand is a valid range.
    if((address>>47) || (address&4095)>4096-bytes)return NULL;
    if(operation->memory_aligned && (address&15))return NULL; // Blink raises the fault
    const IntegerPage *cached=data_page(uc,address&~UINT64_C(4095));
    if(!cached)return NULL;
    if(!(cached->permission&UC_PROT_READ) || (operation->memory_write && !(cached->permission&UC_PROT_WRITE)))return NULL;
    return cached->data+(address&4095);
}

static inline int16_t sat16(int32_t v) { return v>32767 ? 32767 : v<-32768 ? -32768 : (int16_t)v; }
static inline int8_t sat8(int32_t v) { return v>127 ? 127 : v<-128 ? -128 : (int8_t)v; }
static inline uint8_t usat8(int32_t v) { return v>255 ? 255 : v<0 ? 0 : (uint8_t)v; }
// The x86 definition of each SSE2 integer operation, x = x op y (y: the
// source operand; for immediate shifts x is the r/m register and k the count).
static inline __attribute__((always_inline)) void sse_integer_kernel(unsigned op,uint8_t *x,const uint8_t *y,unsigned k) {
    uint8_t r[16];
    switch(op) {
#define LANES(n,type,expr) for(unsigned i=0;i<16/n;i++) { type a,b;memcpy(&a,x+i*n,n);memcpy(&b,y+i*n,n);type v=(type)(expr);memcpy(r+i*n,&v,n); } break;
    case SSE_PADDB:LANES(1,uint8_t,a+b)
    case SSE_PADDW:LANES(2,uint16_t,a+b)
    case SSE_PADDD:LANES(4,uint32_t,a+b)
    case SSE_PADDQ:LANES(8,uint64_t,a+b)
    case SSE_PSUBB:LANES(1,uint8_t,a-b)
    case SSE_PSUBW:LANES(2,uint16_t,a-b)
    case SSE_PSUBD:LANES(4,uint32_t,a-b)
    case SSE_PSUBQ:LANES(8,uint64_t,a-b)
    case SSE_PADDSB:LANES(1,int8_t,sat8((int32_t)a+b))
    case SSE_PADDSW:LANES(2,int16_t,sat16((int32_t)a+b))
    case SSE_PADDUSB:LANES(1,uint8_t,a+b>255 ? 255 : a+b)
    case SSE_PADDUSW:LANES(2,uint16_t,(uint32_t)a+b>65535 ? 65535 : a+b)
    case SSE_PSUBSB:LANES(1,int8_t,sat8((int32_t)a-b))
    case SSE_PSUBSW:LANES(2,int16_t,sat16((int32_t)a-b))
    case SSE_PSUBUSB:LANES(1,uint8_t,a>b ? a-b : 0)
    case SSE_PSUBUSW:LANES(2,uint16_t,a>b ? a-b : 0)
    case SSE_PMULLW:LANES(2,uint16_t,(uint32_t)a*b)
    case SSE_PMULHW:LANES(2,int16_t,((int32_t)a*b)>>16)
    case SSE_PMULHUW:LANES(2,uint16_t,((uint32_t)a*b)>>16)
    case SSE_PMAXSW:LANES(2,int16_t,a>b ? a : b)
    case SSE_PMINSW:LANES(2,int16_t,a<b ? a : b)
    case SSE_PMAXUB:LANES(1,uint8_t,a>b ? a : b)
    case SSE_PMINUB:LANES(1,uint8_t,a<b ? a : b)
    case SSE_PAND:LANES(8,uint64_t,a&b)
    case SSE_PANDN:LANES(8,uint64_t,~a&b)
    case SSE_POR:LANES(8,uint64_t,a|b)
    case SSE_PXOR:LANES(8,uint64_t,a^b)
    case SSE_PCMPEQB:LANES(1,uint8_t,a==b ? 0xff : 0)
    case SSE_PCMPEQW:LANES(2,uint16_t,a==b ? 0xffff : 0)
    case SSE_PCMPEQD:LANES(4,uint32_t,a==b ? 0xffffffffu : 0)
    case SSE_PCMPGTB:LANES(1,int8_t,a>b ? -1 : 0)
    case SSE_PCMPGTW:LANES(2,int16_t,a>b ? -1 : 0)
    case SSE_PCMPGTD:LANES(4,int32_t,a>b ? -1 : 0)
    case SSE_PAVGB:LANES(1,uint8_t,((uint32_t)a+b+1)>>1)
    case SSE_PAVGW:LANES(2,uint16_t,((uint32_t)a+b+1)>>1)
#undef LANES
    case SSE_PMADDWD:
        for(unsigned i=0;i<4;i++) {
            int16_t a0,a1,b0,b1;memcpy(&a0,x+i*4,2);memcpy(&a1,x+i*4+2,2);memcpy(&b0,y+i*4,2);memcpy(&b1,y+i*4+2,2);
            uint32_t v=(uint32_t)((int32_t)a0*b0)+(uint32_t)((int32_t)a1*b1);memcpy(r+i*4,&v,4);
        }
        break;
#define UNPACK(n,half) for(unsigned i=0;i<8/n;i++) { memcpy(r+i*2*n,x+half*8+i*n,n);memcpy(r+i*2*n+n,y+half*8+i*n,n); } break;
    case SSE_PUNPCKLBW:UNPACK(1,0)
    case SSE_PUNPCKLWD:UNPACK(2,0)
    case SSE_PUNPCKLDQ:UNPACK(4,0)
    case SSE_PUNPCKLQDQ:UNPACK(8,0)
    case SSE_PUNPCKHBW:UNPACK(1,1)
    case SSE_PUNPCKHWD:UNPACK(2,1)
    case SSE_PUNPCKHDQ:UNPACK(4,1)
    case SSE_PUNPCKHQDQ:UNPACK(8,1)
#undef UNPACK
    case SSE_PACKSSWB:
        for(unsigned i=0;i<8;i++) { int16_t a,b;memcpy(&a,x+i*2,2);memcpy(&b,y+i*2,2);r[i]=(uint8_t)sat8(a);r[i+8]=(uint8_t)sat8(b); }
        break;
    case SSE_PACKUSWB:
        for(unsigned i=0;i<8;i++) { int16_t a,b;memcpy(&a,x+i*2,2);memcpy(&b,y+i*2,2);r[i]=usat8(a);r[i+8]=usat8(b); }
        break;
    case SSE_PACKSSDW:
        for(unsigned i=0;i<4;i++) {
            int32_t a,b;memcpy(&a,x+i*4,4);memcpy(&b,y+i*4,4);
            int16_t sa=sat16(a),sb=sat16(b);memcpy(r+i*2,&sa,2);memcpy(r+8+i*2,&sb,2);
        }
        break;
    case SSE_PSHUFD:
        for(unsigned i=0;i<4;i++)memcpy(r+i*4,y+((k>>(2*i))&3)*4,4);
        break;
#define SHIFT(n,type,expr) for(unsigned i=0;i<16/n;i++) { type a;memcpy(&a,x+i*n,n);type v=(type)(expr);memcpy(r+i*n,&v,n); } break;
    case SSE_PSRLW:SHIFT(2,uint16_t,k>15 ? 0 : a>>k)
    case SSE_PSRAW:SHIFT(2,int16_t,a>>(k>15 ? 15 : k))
    case SSE_PSLLW:SHIFT(2,uint16_t,k>15 ? 0 : (uint32_t)a<<k)
    case SSE_PSRLD:SHIFT(4,uint32_t,k>31 ? 0 : a>>k)
    case SSE_PSRAD:SHIFT(4,int32_t,a>>(k>31 ? 31 : k))
    case SSE_PSLLD:SHIFT(4,uint32_t,k>31 ? 0 : a<<k)
    case SSE_PSRLQ:SHIFT(8,uint64_t,k>63 ? 0 : a>>k)
    case SSE_PSLLQ:SHIFT(8,uint64_t,k>63 ? 0 : a<<k)
#undef SHIFT
    case SSE_PSRLDQ:
        for(unsigned i=0;i<16;i++)r[i]=k<16 && i+k<16 ? x[i+k] : 0;
        break;
    case SSE_PSLLDQ:
        for(unsigned i=0;i<16;i++)r[i]=k<16 && i>=k ? x[i-k] : 0;
        break;
    default:return;
    }
    memcpy(x,r,16);
}
static inline __attribute__((always_inline)) uint8_t *stack_slot(uc_engine *uc,uint64_t address,bool write) {
    if((address>>47) || (address&4095)>4096-8)return NULL;
    const IntegerPage *cached=data_page(uc,address&~UINT64_C(4095));
    if(!cached || !(cached->permission&UC_PROT_READ) || (write && !(cached->permission&UC_PROT_WRITE)))return NULL;
    return cached->data+(address&4095);
}
static inline __attribute__((always_inline)) uint32_t integer_alu32(struct Machine *m,unsigned kind,uint32_t x,uint32_t y) {
    uint32_t z=0,carry=0,overflow=0,auxiliary=0;
    uint64_t wide;
    switch(kind) {
    case 0:case 2:
        wide=(uint64_t)x+y+(kind==2 && (m->flags&CF));z=(uint32_t)wide;
        carry=(uint32_t)(wide>>32);overflow=((z^x)&(z^y))>>31;auxiliary=((x^y^z)>>4)&1;break;
    case 3:case 5:case 7:
        wide=(uint64_t)y+(kind==3 && (m->flags&CF));z=x-(uint32_t)wide;
        carry=(uint64_t)x<wide;overflow=((x^y)&(x^z))>>31;auxiliary=((x^y^z)>>4)&1;break;
    case 1:z=x|y;break;
    case 4:z=x&y;break;
    case 6:z=x^y;break;
    }
    // Preserve Blink's lazy parity representation and unrelated flag bits.
    m->flags=(m->flags&~(CF|ZF|SF|OF|AF|UINT32_C(0xff000000))) |
        (carry<<FLAGS_CF) | ((z==0)<<FLAGS_ZF) | ((z>>31)<<FLAGS_SF) |
        (overflow<<FLAGS_OF) | (auxiliary<<FLAGS_AF) | ((z&255)<<24);
    return z;
}
// Blink's Add64/Or64/Adc64/Sbb64/And64/Sub64/Xor64, inlined with their exact
// flag formulas (they were out-of-line calls on the hottest path).
static inline __attribute__((always_inline)) uint64_t integer_alu64(struct Machine *m,unsigned kind,uint64_t x,uint64_t y) {
    uint64_t z=0,t;uint32_t carry=0,overflow=0,auxiliary=0;
    switch(kind) {
    case 0:z=x+y;carry=z<y;auxiliary=(z&15)<(y&15);overflow=((z^x)&(z^y))>>63;break;
    case 2:
        t=x+!!(m->flags&CF);z=t+y;
        carry=(t<x)|(z<y);overflow=((z^x)&(z^y))>>63;auxiliary=((t&15)<(x&15))|((z&15)<(y&15));break;
    case 3:
        t=x-!!(m->flags&CF);z=t-y;
        carry=(x<t)|(t<z);overflow=((z^x)&(x^y))>>63;auxiliary=((x&15)<(t&15))|((t&15)<(z&15));break;
    case 5:case 7:z=x-y;carry=x<z;auxiliary=(x&15)<(z&15);overflow=((x^y)&(z^x))>>63;break;
    case 1:z=x|y;break;
    case 4:z=x&y;break;
    case 6:z=x^y;break;
    }
    m->flags=(m->flags&~(CF|ZF|SF|OF|AF|UINT32_C(0xff000000))) |
        (carry<<FLAGS_CF) | ((uint32_t)(z==0)<<FLAGS_ZF) | ((uint32_t)(z>>63)<<FLAGS_SF) |
        (overflow<<FLAGS_OF) | (auxiliary<<FLAGS_AF) | ((uint32_t)(z&255)<<24);
    return z;
}
// Pending flags of the last pre-decoded ADD/OR/AND/SUB/XOR/CMP/TEST: op is
// 1 + its ALU number (TEST = 8), plus LAZY_WIDE for 64-bit; 0 when m->flags
// is current. While pending, CF/PF/AF/ZF/SF/OF in m->flags are stale.
typedef struct { uint64_t x,y,z;unsigned op; } LazyFlags;
enum { LAZY_WIDE=16 };
#ifdef PC_JSNOW_COMPACT_IR
enum { LAZY_SHIFT=32, LAZY_CF_OVERRIDE=64, LAZY_CF_SET=128 };
// SHIFT: 1/2/3 SHL/SHR/SAR, nonzero masked count. INC/DEC retain old CF.
#endif
// Exactly integer_alu32/integer_alu64's flags for the same x, y and result.
static inline __attribute__((always_inline)) void lazy_flags_write(struct Machine *m,LazyFlags *lazy) {
    unsigned op=lazy->op;if(!op)return;
    unsigned alu=(op&15)-1;uint64_t x=lazy->x,y=lazy->y,z=lazy->z;
    uint32_t carry=0,overflow=0,auxiliary=0,zero,sign;
    if(op&LAZY_WIDE) {
        if(alu==0) { carry=z<y;auxiliary=(z&15)<(y&15);overflow=(uint32_t)(((z^x)&(z^y))>>63); }
        else if(alu==5 || alu==7) { carry=x<z;auxiliary=(x&15)<(z&15);overflow=(uint32_t)(((x^y)&(z^x))>>63); }
        zero=z==0;sign=(uint32_t)(z>>63);
    } else {
        uint32_t a=(uint32_t)x,b=(uint32_t)y,c=(uint32_t)z;
        if(alu==0) { carry=c<a;overflow=((c^a)&(c^b))>>31;auxiliary=((a^b^c)>>4)&1; }
        else if(alu==5 || alu==7) { carry=a<b;overflow=((a^b)&(a^c))>>31;auxiliary=((a^b^c)>>4)&1; }
        zero=c==0;sign=c>>31;
    }
    m->flags=(m->flags&~(CF|ZF|SF|OF|AF|UINT32_C(0xff000000))) |
        (carry<<FLAGS_CF) | (zero<<FLAGS_ZF) | (sign<<FLAGS_SF) |
        (overflow<<FLAGS_OF) | (auxiliary<<FLAGS_AF) | ((uint32_t)(z&255)<<24);
    lazy->op=0;
}
// A condition code decided from pending CMP/SUB or logical flags without
// writing them; -1 when the flags must be written first.
static inline __attribute__((always_inline)) int lazy_condition(const LazyFlags *lazy,unsigned code) {
    unsigned op=lazy->op,alu=(op&15)-1;bool wide=op&LAZY_WIDE;
    uint64_t x=lazy->x,y=lazy->y,z=lazy->z;
    if(!wide) { x=(uint32_t)x;y=(uint32_t)y;z=(uint32_t)z; }
    bool negative=wide ? (int64_t)z<0 : (int32_t)z<0;
    if(alu==5 || alu==7) {
        int64_t sx=wide ? (int64_t)x : (int32_t)x,sy=wide ? (int64_t)y : (int32_t)y;
        switch(code) {
        case 2:return x<y;case 3:return x>=y;case 4:return x==y;case 5:return x!=y;
        case 6:return x<=y;case 7:return x>y;case 8:return negative;case 9:return !negative;
        case 12:return sx<sy;case 13:return sx>=sy;case 14:return sx<=sy;case 15:return sx>sy;
        default:return -1;
        }
    }
    if(alu==1 || alu==4 || alu==6 || alu==8) { // OR AND XOR TEST: CF=OF=0
        switch(code) {
        case 0:case 2:return 0;case 1:case 3:return 1;
        case 4:case 6:return z==0;case 5:case 7:return z!=0;
        case 8:case 12:return negative;case 9:case 13:return !negative;
        case 14:return z==0 || negative;case 15:return z!=0 && !negative;
        default:return -1;
        }
    }
    if(code==4 || code==5)return (z==0)==(code==4);
    if(code==8 || code==9)return negative==(code==8);
    return -1;
}
// One switch on the operation's pre-decoded form (a single jump table) instead
// of re-decoding rde and testing kinds on every execution. Same semantics,
// operands, access checks and register widths as the decoded kinds.
// 0: not handled (generic handler), 1: done, 2: done and a branch was taken
// (RIP set). RIP is otherwise not read or written here: it is kept by run_block.
static inline __attribute__((always_inline)) int execute_integer(uc_engine *uc,const AdapterBlockOperation *operation,
    LazyFlags *lazy) {
    unsigned form=operation->integer_form;if(!form)return 0;
    struct Machine *m=uc->machine;
    uint8_t *reg=(uint8_t *)m+operation->reg_offset,*operand=(uint8_t *)m+operation->rm_offset;
    if(operation->memory_bytes) { operand=integer_memory(uc,m,operation);if(!operand)return 0; }
    const uint8_t *immediate=(const uint8_t *)&operation->immediate;
    uint8_t *destination=operation->to_reg ? reg : operand;
    const uint8_t *source=operation->src_imm ? immediate : operation->to_reg ? operand : reg;
    switch(form) {
    // ADC/SBB read CF: write pending flags, then compute eagerly.
#define CARRY_FORM(n) \
    case FORM_ALU64+n: { \
        lazy_flags_write(m,lazy); \
        Write64(destination,integer_alu64(m,n,Read64(destination),Read64(source))); \
        return 1; } \
    case FORM_ALU32+n: { \
        lazy_flags_write(m,lazy); \
        uint32_t value=integer_alu32(m,n,Read32(destination),Read32(source)); \
        if(operation->dst_register)Write64(destination,value);else Write32(destination,value); \
        return 1; }
    CARRY_FORM(2) CARRY_FORM(3)
#undef CARRY_FORM
    // The rest define every arithmetic flag from x, y and the result alone.
#define LAZY_FORM(n,expr64,expr32) \
    case FORM_ALU64+n: { \
        uint64_t x=Read64(destination),y=Read64(source),z=(expr64); \
        *lazy=(LazyFlags){x,y,z,(n+1)|LAZY_WIDE}; \
        if(n!=7 && n!=8)Write64(destination,z); \
        return 1; } \
    case FORM_ALU32+n: { \
        uint32_t x=Read32(destination),y=Read32(source),z=(expr32); \
        *lazy=(LazyFlags){x,y,z,n+1}; \
        if(n!=7 && n!=8) { if(operation->dst_register)Write64(destination,z);else Write32(destination,z); } \
        return 1; }
    LAZY_FORM(0,x+y,x+y) LAZY_FORM(1,x|y,x|y) LAZY_FORM(4,x&y,x&y) LAZY_FORM(5,x-y,x-y)
    LAZY_FORM(6,x^y,x^y) LAZY_FORM(7,x-y,x-y) LAZY_FORM(8,x&y,x&y)
#undef LAZY_FORM
    case FORM_MOV64:Write64(destination,Read64(source));return 1;
    case FORM_MOV32:
        if(operation->dst_register)Write64(destination,Read32(source));else Write32(destination,Read32(source));
        return 1;
    case FORM_MOV_BYTE:*destination=*source;return 1;
    case FORM_MOVZX_WORD:Write64(reg,Read16(operand));return 1;
    case FORM_SSE+SSE_PADDB:sse_integer_kernel(SSE_PADDB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PADDW:sse_integer_kernel(SSE_PADDW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PADDD:sse_integer_kernel(SSE_PADDD,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PADDQ:sse_integer_kernel(SSE_PADDQ,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSUBB:sse_integer_kernel(SSE_PSUBB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSUBW:sse_integer_kernel(SSE_PSUBW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSUBD:sse_integer_kernel(SSE_PSUBD,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSUBQ:sse_integer_kernel(SSE_PSUBQ,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PADDSB:sse_integer_kernel(SSE_PADDSB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PADDSW:sse_integer_kernel(SSE_PADDSW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PADDUSB:sse_integer_kernel(SSE_PADDUSB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PADDUSW:sse_integer_kernel(SSE_PADDUSW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSUBSB:sse_integer_kernel(SSE_PSUBSB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSUBSW:sse_integer_kernel(SSE_PSUBSW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSUBUSB:sse_integer_kernel(SSE_PSUBUSB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSUBUSW:sse_integer_kernel(SSE_PSUBUSW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PMULLW:sse_integer_kernel(SSE_PMULLW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PMULHW:sse_integer_kernel(SSE_PMULHW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PMULHUW:sse_integer_kernel(SSE_PMULHUW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PMADDWD:sse_integer_kernel(SSE_PMADDWD,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PMAXSW:sse_integer_kernel(SSE_PMAXSW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PMINSW:sse_integer_kernel(SSE_PMINSW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PMAXUB:sse_integer_kernel(SSE_PMAXUB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PMINUB:sse_integer_kernel(SSE_PMINUB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PAND:sse_integer_kernel(SSE_PAND,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PANDN:sse_integer_kernel(SSE_PANDN,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_POR:sse_integer_kernel(SSE_POR,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PXOR:sse_integer_kernel(SSE_PXOR,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PCMPEQB:sse_integer_kernel(SSE_PCMPEQB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PCMPEQW:sse_integer_kernel(SSE_PCMPEQW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PCMPEQD:sse_integer_kernel(SSE_PCMPEQD,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PCMPGTB:sse_integer_kernel(SSE_PCMPGTB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PCMPGTW:sse_integer_kernel(SSE_PCMPGTW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PCMPGTD:sse_integer_kernel(SSE_PCMPGTD,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PUNPCKLBW:sse_integer_kernel(SSE_PUNPCKLBW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PUNPCKLWD:sse_integer_kernel(SSE_PUNPCKLWD,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PUNPCKLDQ:sse_integer_kernel(SSE_PUNPCKLDQ,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PUNPCKLQDQ:sse_integer_kernel(SSE_PUNPCKLQDQ,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PUNPCKHBW:sse_integer_kernel(SSE_PUNPCKHBW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PUNPCKHWD:sse_integer_kernel(SSE_PUNPCKHWD,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PUNPCKHDQ:sse_integer_kernel(SSE_PUNPCKHDQ,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PUNPCKHQDQ:sse_integer_kernel(SSE_PUNPCKHQDQ,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PACKSSWB:sse_integer_kernel(SSE_PACKSSWB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PACKUSWB:sse_integer_kernel(SSE_PACKUSWB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PACKSSDW:sse_integer_kernel(SSE_PACKSSDW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PAVGB:sse_integer_kernel(SSE_PAVGB,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PAVGW:sse_integer_kernel(SSE_PAVGW,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSHUFD:sse_integer_kernel(SSE_PSHUFD,reg,operand,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSRLW:sse_integer_kernel(SSE_PSRLW,reg,reg,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSRAW:sse_integer_kernel(SSE_PSRAW,reg,reg,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSLLW:sse_integer_kernel(SSE_PSLLW,reg,reg,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSRLD:sse_integer_kernel(SSE_PSRLD,reg,reg,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSRAD:sse_integer_kernel(SSE_PSRAD,reg,reg,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSLLD:sse_integer_kernel(SSE_PSLLD,reg,reg,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSRLQ:sse_integer_kernel(SSE_PSRLQ,reg,reg,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSRLDQ:sse_integer_kernel(SSE_PSRLDQ,reg,reg,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSLLQ:sse_integer_kernel(SSE_PSLLQ,reg,reg,(unsigned)operation->immediate);return 1;
    case FORM_SSE+SSE_PSLLDQ:sse_integer_kernel(SSE_PSLLDQ,reg,reg,(unsigned)operation->immediate);return 1;

    case FORM_MOVSXD:Write64(reg,(uint64_t)(int64_t)(int32_t)Read32(operand));return 1;
    case FORM_JMP:m->ip=operation->jump_target;return 2;
    case FORM_PUSH:case FORM_CALL: {
        // The pushed value is read before RSP changes (PUSH RSP pushes the old RSP).
        uint64_t value=form==FORM_PUSH ? Read64(reg) : operation->next_ip,sp=Read64(m->sp)-8;
        uint8_t *slot=stack_slot(uc,sp,true);if(!slot)return 0;
        Write64(m->sp,sp);Write64(slot,value);
        if(form==FORM_CALL) { m->ip=operation->jump_target;return 2; }
        return 1;
    }
    case FORM_POP:case FORM_RET: {
        // RSP advances first; POP RSP then leaves the loaded value.
        uint64_t sp=Read64(m->sp);
        const uint8_t *slot=stack_slot(uc,sp,false);if(!slot)return 0;
        uint64_t value=Read64(slot);
        Write64(m->sp,sp+8);
        if(form==FORM_RET) { m->ip=value;return 2; }
        Write64(reg,value);return 1;
    }
    case FORM_MOVE128:memmove(destination,source,16);return 1;
    case FORM_MOVZX_BYTE:Write64(reg,*operand);return 1;
    case FORM_MOVSX_BYTE64:Write64(reg,(uint64_t)(int64_t)(int8_t)*operand);return 1;
    case FORM_MOVSX_BYTE32:Write64(reg,(uint32_t)(int32_t)(int8_t)*operand);return 1;
    case FORM_IMUL32: {
        lazy_flags_write(m,lazy);
        int64_t product=(int64_t)(int32_t)Read32(operand)*(int32_t)Read32(source);
        unsigned overflow=product!=(int32_t)product;
        // Match the pinned interpreter's undefined-flag policy: only CF/OF
        // change. The 32-bit result clears the complete destination register.
        m->flags=(m->flags&~(CF|OF)) | (overflow<<FLAGS_CF) | (overflow<<FLAGS_OF);
        Write64(reg,(uint32_t)product);return 1;
    }
    case FORM_INC64:case FORM_DEC64: {
        lazy_flags_write(m,lazy);
        uint32_t carry=m->flags&CF;
        uint64_t value=integer_alu64(m,form==FORM_DEC64 ? 5 : 0,Read64(operand),1);
        m->flags=(m->flags&~CF)|carry;Write64(operand,value);return 1;
    }
    case FORM_INC32:case FORM_DEC32: {
        lazy_flags_write(m,lazy);
        uint32_t carry=m->flags&CF;
        uint32_t value=integer_alu32(m,form==FORM_DEC32 ? 5 : 0,Read32(operand),1);
        m->flags=(m->flags&~CF)|carry;
        if(operation->dst_register)Write64(operand,value);else Write32(operand,value);
        return 1;
    }
    case FORM_SHL64:case FORM_SHR64:case FORM_SAR64: {
        lazy_flags_write(m,lazy);
        uint64_t x=Read64(operand),y=operation->src_imm ? Read64(immediate) : m->cl;
        Write64(operand,(uint64_t)(form==FORM_SHR64 ? Shr64(m,x,y) : form==FORM_SAR64 ? Sar64(m,x,y) : Shl64(m,x,y)));
        return 1;
    }
    case FORM_IMUL64: {
        lazy_flags_write(m,lazy);
        // Blink: the 128-bit product's overflow sets CF and OF only.
        int64_t product;
        unsigned overflow=__builtin_mul_overflow((int64_t)Read64(operand),(int64_t)Read64(source),&product);
        m->flags=(m->flags&~(CF|OF)) | (overflow<<FLAGS_CF) | (overflow<<FLAGS_OF);
        Write64(reg,(uint64_t)product);return 1;
    }
    case FORM_LEA64:case FORM_LEA32: {
        // LoadEffectiveAddress: no segment base; 64-bit address size.
        uint64_t address=(uint64_t)operation->address_disp;
        if(operation->address_base>=0)address+=Read64(m->weg[operation->address_base]);
        if(operation->address_index>=0)address+=Read64(m->weg[operation->address_index])<<operation->address_scale;
        Write64(reg,form==FORM_LEA64 ? address : (uint32_t)address);
        return 1;
    }
#define JCC_FORM(n,taken) case FORM_JCC+n: { \
        int decided=lazy->op ? lazy_condition(lazy,n) : -1; \
        if(decided<0) { lazy_flags_write(m,lazy);uint32_t f=m->flags;(void)f;decided=(taken)!=0; } \
        if(decided) { m->ip=operation->jump_target;return 2; } return 1; }
    // Blink's condition codes (uop.c, flags.h), on the same flags word.
    JCC_FORM(0,f&OF) JCC_FORM(1,!(f&OF)) JCC_FORM(2,f&CF) JCC_FORM(3,!(f&CF))
    JCC_FORM(4,f&ZF) JCC_FORM(5,!(f&ZF)) JCC_FORM(6,((f>>6)|f)&1) JCC_FORM(7,((~f>>6)&~f)&1)
    JCC_FORM(8,f&SF) JCC_FORM(9,!(f&SF))
    JCC_FORM(12,(int8_t)(f^(f>>4))<0) JCC_FORM(13,(int8_t)(~(f^(f>>4)))<0)
    JCC_FORM(14,(int8_t)((f^(f>>4))|(f<<1))<0) JCC_FORM(15,(int8_t)(~(f^(f>>4))&~(f<<1))<0)
#undef JCC_FORM
    case FORM_SHL32:case FORM_SHR32:case FORM_SAR32: {
        lazy_flags_write(m,lazy);
        // Reuse original signed shift handlers, including their count-zero and
        // undefined-flag behaviour. No rotate/carry or 8/16-bit shortcut.
        uint32_t x=Read32(operand),y=operation->src_imm ? Read32(immediate) : m->cl;
        uint32_t value=(uint32_t)(form==FORM_SHR32 ? Shr32(m,x,y) : form==FORM_SAR32 ? Sar32(m,x,y) : Shl32(m,x,y));
        if(operation->dst_register)Write64(operand,value);else Write32(operand,value);
        return 1;
    }
    }
    return 0;
}
#ifdef PC_JSNOW_COMPACT_IR
#include "../jsnow/CPU/IRLowering.inc"
#include "../jsnow/CPU/IRFlags.inc"
#include "../jsnow/CPU/IRExecute.inc"
#ifdef PC_JSNOW_LINKED_IR
#include "../jsnow/CPU/IRRun.inc"
#endif
#endif
#include "BlinkFrameCopy.inc"
#include "BlinkMemorySearch.inc"
static bool conditional_branch(u64 rde) {
    unsigned op=(unsigned)Mopcode(rde);
    return (op>=0x70 && op<=0x7f) || (op>=0x180 && op<=0x18f);
}
#ifdef PC_BLINK_AOT_BLOCKS
static size_t signed_block_count(void) {
    return pc_aot_replay_count
#ifdef PC_JSNOW_SIGNED_BLOCKS
        +pc_jsnow_signed_block_count
#endif
        ;
}
static const PCAotReplayBlock *signed_block_at(size_t i) {
    if(i<pc_aot_replay_count)return &pc_aot_replay_blocks[i];
#ifdef PC_JSNOW_SIGNED_BLOCKS
    return &pc_jsnow_signed_blocks[i-pc_aot_replay_count];
#else
    return NULL;
#endif
}
#endif
// A block ends where its decoded prefix is exactly a compiled replay block or
// a specialised loop body, as it did before blocks continued through calls,
// SSE instructions and untaken conditional branches.
static bool compiled_prefix(uc_engine *uc,const AdapterBlock *block,const uint8_t *bytes) {
    if(uc->frame_copy && frame_copy_prefix(block,bytes))return true;
    if(uc->memory_search && memory_search_prefix(block,bytes))return true;
#ifdef PC_BLINK_AOT_BLOCKS
#ifdef PC_JSNOW_SIGNED_BLOCKS
    bool matched=false;
#endif
    if(uc->aot_dispatch)for(size_t i=0;i<signed_block_count();i++) {
        const PCAotReplayBlock *candidate=signed_block_at(i);
#ifdef PC_JSNOW_SIGNED_BLOCKS
        // An added short trace must not cut off a longer existing native
        // loop. Look ahead only within this already-owned executable page.
        if(candidate->code_bytes>block->bytes && candidate->instructions>block->count &&
           candidate->code_bytes<=4096-(block->address&4095) &&
           !memcmp(candidate->code,bytes,candidate->code_bytes))return false;
#endif
        if(candidate->code_bytes==block->bytes && candidate->instructions==block->count &&
           !memcmp(candidate->code,bytes,block->bytes)) {
#ifdef PC_JSNOW_SIGNED_BLOCKS
            matched=true;
#else
            return true;
#endif
        }
    }
#ifdef PC_JSNOW_SIGNED_BLOCKS
    if(matched)return true;
#endif
#else
    (void)uc;(void)block;(void)bytes;
#endif
    return false;
}
// Whole-block revalidation on every dispatch: 8-byte words, no early exit
// and no library call (blocks are at most 64 instructions).
static inline bool block_bytes_equal(const uint8_t *a,const uint8_t *b,unsigned length) {
    uint64_t difference=0;unsigned i=0;
    for(;i+8<=length;i+=8) { uint64_t x,y;memcpy(&x,a+i,8);memcpy(&y,b+i,8);difference|=x^y; }
    for(;i<length;i++)difference|=(uint64_t)(a[i]^b[i]);
    return !difference;
}
static const AdapterBlock *block_for(uc_engine *uc,uint64_t pc,const uint8_t **current_bytes) {
    if(!uc->block_dispatch || possible_code_hook(uc,pc))return NULL;
    struct Machine *m=uc->machine;
    // A block never crosses a page or grants permissions. The caller just
    // checked this current fetch. No eligible instruction can change the page
    // mapping/permissions or call a native hook. A borrowed native page pointer
    // is valid for this synchronous use only. Writable code is rechecked before
    // every operation, so stores can rewrite later/current code normally.
    // Same storage SpyAddress resolves (the page's recorded native data);
    // only valid for the page fetch_access has just checked.
    const uint8_t *bytes=uc->fetch_page_valid && uc->fetch_page_base==(pc&~UINT64_C(4095)) && uc->fetch_page_data ?
        uc->fetch_page_data+(pc&4095) : SpyAddress(m,(i64)pc);
    if(!bytes)return NULL;
    *current_bytes=bytes;
    AdapterBlock *block=&uc->blocks[(pc^(pc>>6))&(BLOCK_CACHE-1)];
    unsigned available=4096-(unsigned)(pc&4095);
    // On a writable page run_block compares every instruction's bytes before
    // executing it (and discards a stale block); frame copy, memory search and
    // AOT blocks still need the whole block current here.
    bool checked_per_instruction=(uc->fetch_page_permission&UC_PROT_WRITE) && !block->specialised;
    if(block->count && block->address==pc && block->bytes<=available &&
       (checked_per_instruction || block_bytes_equal(block->original,bytes,block->bytes)))return block;
    block->address=pc;block->count=0;block->bytes=0;
#ifdef PC_BLINK_AOT_BLOCKS
    block->aot_compiled=NULL;
#endif
    while(block->count<BLOCK_OPERATIONS && block->bytes<available) {
        AdapterBlockOperation *operation=&block->operations[block->count];
        unsigned remaining=available-block->bytes;
        if(DecodeInstruction(&operation->decoded,bytes+block->bytes,remaining<15 ? remaining : 15,m->mode.omode) ||
           !operation->decoded.length || !block_operation(operation->decoded.op.rde))break;
        operation->operation=adapter_operation(operation->decoded.op.rde);
        operation->integer_kind=integer_kind(operation->decoded.op.rde);
        operation->pause=is_pause(operation->decoded.op.rde);
        // Untaken conditional branches continue the block (fewer dispatches);
        // the block ends at a taken one, and at every other control transfer.
        operation->side_exit=conditional_branch(operation->decoded.op.rde);
        operation->exits=operation->side_exit || operation->pause;
        operation->offset=(uint16_t)block->bytes;
        operation->length=operation->decoded.length;
        operation->immediate=operation->decoded.op.uimm0;
        operation->next_ip=pc+block->bytes+operation->decoded.length;
        prepare_integer_address(operation);
        prepare_integer(operation,m);
        if(uc->disabled_forms) {
            // 1 page storage on miss, 2 PUSH/POP, 4 CALL/RET, 8 JMP, 16 MOVZX16/63,
            // 32 shifts by 1/CL, 64 SSE2 integer, 128 128-bit moves, 256 LEA/MOV imm/Jcc/IMUL64/SHIFT64.
            unsigned form=operation->integer_form,code=(unsigned)Mopcode(operation->decoded.op.rde),bit=0;
            if(form==FORM_PUSH || form==FORM_POP)bit=2;
            else if(form==FORM_CALL || form==FORM_RET)bit=4;
            else if(form==FORM_JMP)bit=8;
            else if(code==0x1b7 || code==0x63)bit=16;
            else if(code==0xd1 || code==0xd3)bit=32;
            else if(form>=FORM_SSE && form<FORM_JCC)bit=64;
            else if(form==FORM_MOVE128)bit=128;
            else if(form && !operation->integer_kind)bit=256;
            if(bit && (uc->disabled_forms&bit))operation->integer_form=FORM_NONE;
        }
        operation->address_disp=operation->decoded.op.disp+(operation->address_rip ? (int64_t)operation->next_ip : 0);
        operation->jump_target=operation->next_ip+(uint64_t)operation->decoded.op.disp;
#ifdef PC_JSNOW_COMPACT_IR
        block->compact[block->count]=jsnow_lower_ir(operation);
#endif
        block->bytes+=operation->decoded.length;block->count++;
        if((block_terminal(operation->decoded.op.rde) && !operation->side_exit) || compiled_prefix(uc,block,bytes))break;
    }
    if(!block->count)return NULL;
    memcpy(block->original,bytes,block->bytes);
#ifdef PC_JSNOW_LINKED_IR
    block->compact_prefix=0;
    while(block->compact_prefix<block->count && block->compact[block->compact_prefix].form)
        block->compact_prefix++;
    // Only exact decoded backward targets within this immutable block can
    // reuse its checked views. Forward/external branches use normal fetching.
    for(unsigned i=0;i<block->count;i++) {
        JSnowIROperation *op=&block->compact[i];
        if(op->form!=FORM_JMP && !(op->form>=FORM_JCC && op->form<FORM_JCC+16))continue;
        for(unsigned j=0;j<=i;j++)if(op->value==block->address+block->operations[j].offset) {
            op->flags|=JSNOW_IR_BACK_EDGE;op->reserved=(uint8_t)j;break;
        }
    }
#endif
    block->specialised=(uc->frame_copy && frame_copy_prefix(block,block->original)) ||
        (uc->memory_search && memory_search_prefix(block,block->original));
#ifdef PC_BLINK_AOT_BLOCKS
    if(uc->aot_dispatch)for(size_t i=0;i<signed_block_count();i++) {
        const PCAotReplayBlock *candidate=signed_block_at(i);
        if(candidate->code_bytes==block->bytes && candidate->instructions==block->count &&
           !memcmp(candidate->code,block->original,block->bytes)) { block->aot_compiled=candidate;break; }
    }
    if(block->aot_compiled)block->specialised=true;
#endif
    return block;
}
static bool block_instruction_equal(const uint8_t *actual,const uint8_t *expected,unsigned length,unsigned remaining) {
    if(length<=8 && remaining>=8) {
        uint64_t a,b;memcpy(&a,actual,8);memcpy(&b,expected,8);
        uint64_t difference=a^b;
        return !difference || (length<8 && !(difference&((UINT64_C(1)<<(length*8))-1)));
    }
    return !memcmp(actual,expected,length);
}
#ifdef PC_BLINK_BLOCK_PROFILE
#include "BlinkBlockProfile.inc"
#endif
#ifdef PC_BLINK_AOT_BLOCKS
#include "BlinkAotDispatch.inc"
#include "BlinkSignedRegions.inc"
#endif
enum { BLOCK_RUN_NEXT=0, BLOCK_RUN_DEADLINE=1, BLOCK_RUN_CAP=2 };
// Counts a completed PAUSE; true when this top-level run should now end.
static bool pause_yield(uc_engine *uc,unsigned level) {
    add_counter(&uc->execution_stats.pause_instructions,1);
    if(level || !uc->pause_yield_threshold || ++uc->pause_count<uc->pause_yield_threshold)return false;
    uc->stop[level]=true;add_counter(&uc->execution_stats.pause_yields,1);
    return true;
}
// Executes one decoded block with the same per-instruction checks as the
// generic loop. It is kept out of uc_emu_start, whose sigsetjmp state is
// volatile: inlined there, every guest instruction reloaded and spilled the
// loop counters (~100 host instructions of bookkeeping on the iPhone
// profile). A fault still unwinds to uc_emu_start, which needs only the
// current instruction and the retired count; both are published by plain
// stores at the same points as before (before / after each operation).
// First operation index >= from at which one of the generic loop's exits can
// fire, `start` instructions having retired before operation 0: a 1024-
// instruction deadline checkpoint, the instruction budget, the run cap, or
// reaching `until`. UINT_MAX when none can within this block.
static unsigned block_checkpoint(const AdapterBlock *block,size_t start,size_t count,uint64_t until,unsigned from) {
    size_t at=from+(size_t)((0-(start+from))&1023U);
    if(count) { if(count-start<at)at=count-start; }
    else if(50000000U-start<at)at=50000000U-start;
    if(until>block->address && until-block->address<block->bytes)
        for(unsigned i=from;i<block->count && i<at;i++)if(block->operations[i-1].next_ip==until) { at=i;break; }
    return at<block->count ? (unsigned)at : UINT_MAX;
}
// The next cached block when execution continues on the current block's code
// page: that page's fetch permission and code-hook state cannot change inside
// run_block (no callback runs there), and its bytes are revalidated exactly as
// block_for does. NULL: return to uc_emu_start's ordinary dispatch.
static const AdapterBlock *chained_block(uc_engine *uc,const AdapterBlock *block,uint64_t pc,const uint8_t **bytes) {
#ifdef PC_BLINK_BLOCK_PROFILE
    (void)uc;(void)block;(void)pc;(void)bytes;return NULL;
#else
    if(((pc^block->address)&~UINT64_C(4095)) || !uc->fetch_page_valid || !uc->fetch_page_data ||
       uc->fetch_page_base!=(pc&~UINT64_C(4095)))return NULL;
    const AdapterBlock *next=&uc->blocks[(pc^(pc>>6))&(BLOCK_CACHE-1)];
    const uint8_t *current=uc->fetch_page_data+(pc&4095);
    if(!next->count || next->address!=pc || next->specialised || next->bytes>4096-(unsigned)(pc&4095) ||
       (!(uc->fetch_page_permission&UC_PROT_WRITE) && !block_bytes_equal(next->original,current,next->bytes)))return NULL;
    *bytes=current;return next;
#endif
}
static __attribute__((noinline)) int run_block(uc_engine *uc,struct Machine *m,const AdapterBlock *block,
    const uint8_t *block_bytes,uint64_t until,size_t count,uint64_t deadline,unsigned level,
    volatile uint64_t *instruction,volatile size_t *executed) {
    size_t done=*executed;uint64_t fast=0,ip=m->ip;
#if defined(PC_JSNOW_COMPACT_IR) && !defined(PC_JSNOW_LINKED_IR)
    uint64_t compact_completed=0;
#endif
    LazyFlags lazy={0};
    bool writable_code=(uc->fetch_page_permission&UC_PROT_WRITE)!=0;
    int result=BLOCK_RUN_NEXT;
    for(;;) {
        size_t start=done;
        unsigned page_remaining=4096-(unsigned)(ip&4095);
        // Every exit was checked for the first operation (by uc_emu_start, or
        // below before chaining). No block operation runs a callback (nothing
        // can call uc_emu_stop) or moves RIP other than by its length, a taken
        // side exit or the final transfer, so the exits are checked only at
        // the operations where one can fire.
        unsigned check=block_checkpoint(block,start,count,until,1);
        for(unsigned i=0;i<block->count;) {
            if(i==check) {
                if(uc->stop[level] || ip==until || (count && done>=count))goto leave;
                if(!(done&1023U) && clock_us()>=deadline) { result=BLOCK_RUN_DEADLINE;goto leave; }
                if(!count && done>=50000000U) { result=BLOCK_RUN_CAP;goto leave; }
                check=block_checkpoint(block,start,count,until,i+1);
            }
            const AdapterBlockOperation *operation=&block->operations[i];
            if(writable_code && !block_instruction_equal(block_bytes+operation->offset,operation->decoded.bytes,
                operation->length,page_remaining-operation->offset)) {
                // Stale: decode afresh (blocks on writable pages are not
                // compared as a whole before dispatch).
                ((AdapterBlock *)block)->count=0;goto leave;
            }
            // Pre-decoded operations never fault: RIP and the counts stay in
            // registers. A taken branch has set RIP.
            int handled;
#if defined(PC_JSNOW_COMPACT_IR) && !defined(PC_JSNOW_LINKED_IR)
            const JSnowIROperation *compact=&block->compact[i];
            handled=compact->form ? jsnow_execute_ir(m,compact,&lazy) : 0;
            if(handled) {
                compact_completed++;done++;fast++;
                if(handled==2) { ip=m->ip;break; }
                ip+=compact->length;i++;continue;
            }
#endif
#if defined(PC_JSNOW_COMPACT_IR) && !defined(PC_JSNOW_LINKED_IR)
            if(lazy.op&(LAZY_SHIFT|LAZY_CF_OVERRIDE))jsnow_ir_flags_write(m,&lazy);
#endif
            handled=operation->integer_form ? execute_integer(uc,operation,&lazy) : 0;
            if(handled) {
                done++;fast++;
                if(handled==2) { ip=m->ip;break; }
                ip=operation->next_ip;
                i++;
                continue;
            }
            // A generic handler may fault (uc_emu_start unwinds with the current
            // instruction and retired count) and may use RIP, xedd and oplen.
            lazy_flags_write(m,&lazy);
            *instruction=ip;*executed=done;m->readsize=0;m->writesize=0;
            if(fast) { add_counter(&uc->execution_stats.integer_dispatch_instructions,fast);fast=0; }
#if defined(PC_JSNOW_COMPACT_IR) && !defined(PC_JSNOW_LINKED_IR)
            if(compact_completed) { add_counter(&uc->execution_stats.compact_ir_instructions,compact_completed);compact_completed=0; }
#endif
            m->xedd=(struct XedDecodedInst *)&operation->decoded;
            m->oplen=operation->length;m->ip=operation->next_ip;
#ifdef PC_BLINK_OPCODE_HISTOGRAM
            uc->opcode_histogram[Mopcode(operation->decoded.op.rde)&2047]++;
#endif
            operation->operation(m,operation->decoded.op.rde,operation->decoded.op.disp,operation->decoded.op.uimm0);
            if(m->stashaddr)CommitStash(m);
            m->oplen=0;done++;ip=m->ip;
            if(operation->exits) {
                if(operation->side_exit && ip!=operation->next_ip)break; // branch taken
                if(operation->pause && pause_yield(uc,level))goto leave;
            }
            i++;
        }
        // uc_emu_start's own loop checks before its next dispatch: any exit
        // that could fire now (including every 1024-instruction deadline
        // checkpoint) returns there.
        if(uc->stop[level] || ip==until || (count && done>=count) || !(done&1023U) ||
           (!count && done>=50000000U))break;
        const AdapterBlock *next=chained_block(uc,block,ip,&block_bytes);
        if(!next)break;
        add_counter(&uc->execution_stats.block_dispatch_attempts,1);
        add_counter(&uc->execution_stats.chained_blocks,1);
        block=next;
    }
leave:
#if defined(PC_JSNOW_COMPACT_IR) && !defined(PC_JSNOW_LINKED_IR)
    if(compact_completed)add_counter(&uc->execution_stats.compact_ir_instructions,compact_completed);
    jsnow_ir_flags_write(m,&lazy);
#else
    lazy_flags_write(m,&lazy);
#endif
    m->ip=ip;*executed=done;
    if(fast)add_counter(&uc->execution_stats.integer_dispatch_instructions,fast);
    return result;
}
static uc_err fault_error(uc_engine *uc,struct Machine *m,int fault,bool fetching) {
    if(fault==kMachineDecodeError || fault==kMachineUndefinedInstruction)return UC_ERR_INSN_INVALID;
    if(fault!=kMachineSegmentationFault && fault!=kMachineProtectionFault)return UC_ERR_EXCEPTION;
    uint64_t address=(uint64_t)m->faultaddr;
    bool mapped=find_page(uc,address)!=NULL;
    if(fetching)return mapped?UC_ERR_FETCH_PROT:UC_ERR_FETCH_UNMAPPED;
    bool writing=m->writesize>0 && address>=(uint64_t)m->writeaddr &&
        address-(uint64_t)m->writeaddr<(uint64_t)m->writesize;
    return writing?(mapped?UC_ERR_WRITE_PROT:UC_ERR_WRITE_UNMAPPED):
        (mapped?UC_ERR_READ_PROT:UC_ERR_READ_UNMAPPED);
}
static uc_err report_fault_hook(uc_engine *uc,uc_err error,uint64_t address) {
    uc_mem_type type=error==UC_ERR_READ_UNMAPPED?UC_MEM_READ_UNMAPPED:
        error==UC_ERR_WRITE_UNMAPPED?UC_MEM_WRITE_UNMAPPED:
        error==UC_ERR_FETCH_UNMAPPED?UC_MEM_FETCH_UNMAPPED:
        error==UC_ERR_READ_PROT?UC_MEM_READ_PROT:
        error==UC_ERR_WRITE_PROT?UC_MEM_WRITE_PROT:UC_MEM_FETCH_PROT;
    int mask=type==UC_MEM_READ_UNMAPPED?UC_HOOK_MEM_READ_UNMAPPED:
        type==UC_MEM_WRITE_UNMAPPED?UC_HOOK_MEM_WRITE_UNMAPPED:
        type==UC_MEM_FETCH_UNMAPPED?UC_HOOK_MEM_FETCH_UNMAPPED:
        type==UC_MEM_READ_PROT?UC_HOOK_MEM_READ_PROT:
        type==UC_MEM_WRITE_PROT?UC_HOOK_MEM_WRITE_PROT:UC_HOOK_MEM_FETCH_PROT;
    // A fault can happen after many successful guest stores. Establish the
    // same ownership boundary as a normal native gate before exposing memory
    // or allowing view lifetimes to change in its diagnostic callback.
    uc_err sync=synchronize_backing(uc,false);if(sync)return sync;
    int size=1;
    if(type==UC_MEM_WRITE_PROT || type==UC_MEM_WRITE_UNMAPPED) {
        if(uc->machine->writesize>0 && uc->machine->writesize<=INT_MAX)size=(int)uc->machine->writesize;
    } else if(type==UC_MEM_READ_PROT || type==UC_MEM_READ_UNMAPPED) {
        if(uc->machine->readsize>0 && uc->machine->readsize<=INT_MAX)size=(int)uc->machine->readsize;
    }
    for(size_t i=0;i<uc->hook_count;i++) {
        AdapterHook h=uc->hooks[i];
        if((h.type&mask) && hook_range(&h,address)) {
            ++uc->callback_depth;
            (void)((uc_cb_eventmem_t)h.callback)(uc,type,address,size,0,h.opaque);
            --uc->callback_depth;
        }
    }
    // This diagnostic reports faults but does not retry partially executed
    // instructions. Demand-mapping fault hooks are outside its current subset.
    return synchronize_backing(uc,true);
}
uc_err uc_emu_start(uc_engine *uc,uint64_t begin,uint64_t until,uint64_t timeout,size_t count) {
    if(!engine_valid(uc))return UC_ERR_HANDLE;
    if(uc->depth>=MAX_RUN_DEPTH)return record(uc,UC_ERR_RESOURCE);
    struct Machine *previous_tls=g_machine,*outer=uc->machine,*m=outer;
    if(uc->depth) {
        AdapterState state;state_save(uc,&state);
        m=NewMachine(uc->system,NULL);if(!m)return record(uc,UC_ERR_NOMEM);
        uc->machine=m;state_restore(uc,&state);
    }
    unsigned level=uc->depth++;
    add_counter(&uc->execution_stats.run_calls,1);
    uc->stop[level]=false;g_machine=m;m->ip=begin;m->canhalt=false;
    if(!level)uc->pause_count=0;
    uint64_t started=clock_us(),budget=timeout?timeout:10000000U;
    if(budget>UINT64_MAX-started)budget=UINT64_MAX-started;
    uint64_t deadline=started+budget;
    volatile uint64_t instruction=begin;
    volatile bool fetching=true;
    volatile size_t executed=0;
    uc_err error=synchronize_backing(uc,true);
    if(error)goto done;
    int fault=sigsetjmp(m->onhalt,1);
    if(fault) {
        error=fault_error(uc,m,fault,fetching);m->ip=instruction;m->oplen=0;
        if(error==UC_ERR_READ_UNMAPPED || error==UC_ERR_WRITE_UNMAPPED || error==UC_ERR_FETCH_UNMAPPED ||
           error==UC_ERR_READ_PROT || error==UC_ERR_WRITE_PROT || error==UC_ERR_FETCH_PROT)
            { uc_err sync=report_fault_hook(uc,error,(uint64_t)m->faultaddr);if(sync)error=sync; }
        goto done;
    }
    m->canhalt=true;
#ifdef PC_BLINK_OPCODE_HISTOGRAM
    size_t ip_sampled=0;
#endif
    while(!uc->stop[level] && m->ip!=until) {
#ifdef PC_BLINK_OPCODE_HISTOGRAM
        if((executed>>10)!=ip_sampled) { ip_sample(uc,m->ip,(executed>>10)-ip_sampled);ip_sampled=executed>>10; }
#endif
        if(count && executed>=count)break;
        if(!(executed&1023U) && clock_us()>=deadline) {
            if(!timeout)error=UC_ERR_RESOURCE;
            break;
        }
        if(!count && executed>=50000000U) { error=UC_ERR_RESOURCE;break; }
        instruction=m->ip;fetching=true;m->readsize=0;m->writesize=0;
        error=fetch_access(uc,instruction,1);
        if(error) {
            uc_err sync=report_fault_hook(uc,error,instruction);if(sync)error=sync;break;
        }
        const uint8_t *block_bytes=NULL;
        const AdapterBlock *block=block_for(uc,instruction,&block_bytes);
        if(block) {
            add_counter(&uc->execution_stats.block_dispatch_attempts,1);
            size_t copy_budget=1024U-(executed&1023U);
            if(count && copy_budget>count-executed)copy_budget=count-executed;
            if(!count && copy_budget>50000000U-executed)copy_budget=50000000U-executed;
            // Conservatively include all instructions in every fast path,
            // even a rejected specialization and partially faulting operation.
            uc->guest_publication_pending=true;
#ifdef PC_JSNOW_LINKED_IR
            if(!block->specialised && block->compact_prefix>=4 && !(uc->fetch_page_permission&UC_PROT_WRITE)) {
                LazyFlags compact_flags={0};unsigned compact_index=0;uint64_t compact_ip=m->ip;
                unsigned n=jsnow_run_ir(m,block,&compact_index,&compact_ip,(unsigned)copy_budget,until,&compact_flags);
                if(n) {
                    jsnow_ir_flags_write(m,&compact_flags);m->ip=compact_ip;executed+=n;
                    add_counter(&uc->execution_stats.integer_dispatch_instructions,n);
                    add_counter(&uc->execution_stats.compact_ir_instructions,n);
                    continue;
                }
            }
#endif
            size_t frame_budget=copy_budget;
#ifdef PC_BLINK_BULK_FRAME_COPY
            if(uc->frame_copy && frame_copy_prefix(block,block_bytes)) {
                // One fully guarded native data page per batch. Always check
                // time here: a page-bounded batch need not end at a multiple
                // of1024 retired instructions. No callback runs while borrowed.
                if(clock_us()>=deadline) { if(!timeout)error=UC_ERR_RESOURCE;break; }
                frame_budget=11U*4096U;
                if(count && frame_budget>count-executed)frame_budget=count-executed;
                if(!count && frame_budget>50000000U-executed)frame_budget=50000000U-executed;
            }
#endif
            unsigned copy_count=execute_frame_copy(uc,block,until,frame_budget);
            if(copy_count) { executed+=copy_count;continue; }
            unsigned search_count=execute_memory_search(uc,block,until,copy_budget);
            if(search_count) { executed+=search_count;continue; }
#ifdef PC_JSNOW_SIGNED_REGIONS
            // Preserve the existing specialized copy/search paths. Regions
            // only replace the remaining ordinary block/AOT work.
            bool region_deadline=false;
            unsigned region_count=execute_signed_region(uc,block,until,copy_budget,deadline,&region_deadline);
            executed+=region_count;
            if(region_deadline) { if(!timeout)error=UC_ERR_RESOURCE;break; }
            if(region_count)continue;
#endif
#ifdef PC_BLINK_AOT_BLOCKS
            // The default preserves ordinary1024-instruction checkpoints.
            // Opt-in repeated borrowing checks time between <=1024-instruction
            // signed chunks and still respects the caller's exact budget.
            size_t native_budget=uc->aot_chunked ? 16384U : 1024U-(executed&1023U);
            if(count && native_budget>count-executed)native_budget=count-executed;
            if(!count && native_budget>50000000U-executed)native_budget=50000000U-executed;
            bool native_deadline=false;
            unsigned native_count=execute_aot(uc,block,until,native_budget,deadline,&native_deadline);
            if(native_count) {
                executed+=native_count;
                if(native_deadline) { if(!timeout)error=UC_ERR_RESOURCE;break; }
                continue;
            }
#endif
#ifdef PC_BLINK_BLOCK_PROFILE
            AdapterProfileEntry *sample=profile_begin(uc,block);
            size_t block_started=executed;
#endif
            fetching=false;
            int block_end=run_block(uc,m,block,block_bytes,until,count,deadline,level,&instruction,&executed);
            if(block_end) {
                if(block_end==BLOCK_RUN_CAP || !timeout)error=UC_ERR_RESOURCE;
                goto done;
            }
#ifdef PC_BLINK_BLOCK_PROFILE
            profile_finish(uc,sample,(unsigned)(executed-block_started),block->count);
#endif
            continue;
        }
        size_t first_page_bytes=4096-(instruction&4095);
        if(first_page_bytes<15) {
            // Upstream reports a short boundary decode as #UD when the next
            // page is NX. x64 first fetches that next byte: preserve its real
            // fetch fault without denying a shorter valid instruction here.
            struct XedDecodedInst prefix;
            const void *bytes=SpyAddress(m,(i64)instruction);
            if(bytes && DecodeInstruction(&prefix,bytes,first_page_bytes,m->mode.omode)==XED_ERROR_BUFFER_TOO_SHORT) {
                error=fetch_access(uc,instruction+first_page_bytes,1);
                if(error) {
                    uc_err sync=report_fault_hook(uc,error,instruction+first_page_bytes);if(sync)error=sync;break;
                }
            }
        }
        LoadInstruction(m,GetPc(m));
        u64 rde=m->xedd->op.rde;
        size_t length=(size_t)Oplength(rde);
        error=fetch_access(uc,instruction,length);if(error)break;
        bool called=false;
        for(size_t i=0,possible=possible_code_hook(uc,instruction);possible && i<uc->hook_count;i++) {
            AdapterHook h=uc->hooks[i];
            if(h.type==UC_HOOK_CODE && hook_range(&h,instruction)) {
                if(!called) { error=synchronize_backing(uc,false);if(error)break;called=true; }
                ++uc->callback_depth;
                ((uc_cb_hookcode_t)h.callback)(uc,instruction,(uint32_t)length,h.opaque);
                --uc->callback_depth;
                if(uc->stop[level] || m->ip!=instruction)break;
            }
        }
        // Import native mutations even when that callback requested a stop.
        // The final run publication must never replace newer caller bytes.
        if(called && !error)error=synchronize_backing(uc,true);
        if(error || uc->stop[level])break;
        if(m->ip!=instruction)continue; // NtContinue and nested callbacks may change RIP.
        // A callback can patch code without changing RIP. Decode afresh before
        // fetching an operation; never execute a stale gate RET or cached bytes.
        if(called) { LoadInstruction(m,GetPc(m));rde=m->xedd->op.rde;length=(size_t)Oplength(rde); }
        const AdapterDispatch *dispatch=dispatch_for(uc,rde);
        if(dispatch->flags&DISPATCH_REJECT) { error=UC_ERR_INSN_INVALID;break; }
        fetching=false;
        i64 displacement=m->xedd->op.disp;u64 immediate=m->xedd->op.uimm0;
        m->oplen=(u8)length;m->ip+=length;
        uc->guest_publication_pending=true;
        int special=(dispatch->flags&DISPATCH_STRING) ? checked_string(uc,rde,deadline,level,timeout!=0,&error) : 0;
        if(special==2) { m->ip=instruction;m->oplen=0;break; }
        if(!special && (dispatch->flags&DISPATCH_SPECIAL))special=special_instruction(uc,instruction,rde,displacement,immediate,&error);
        if(special<0) {
            m->ip=instruction;m->oplen=0;
            if(error==UC_ERR_READ_UNMAPPED || error==UC_ERR_WRITE_UNMAPPED || error==UC_ERR_FETCH_UNMAPPED ||
               error==UC_ERR_READ_PROT || error==UC_ERR_WRITE_PROT || error==UC_ERR_FETCH_PROT)
                { uc_err sync=report_fault_hook(uc,error,(uint64_t)m->faultaddr);if(sync)error=sync; }
            break;
        }
        if(!special)dispatch->operation(m,rde,displacement,immediate);
#ifdef PC_BLINK_OPCODE_HISTOGRAM
        uc->opcode_histogram[2048+(Mopcode(rde)&2047)]++;
#endif
        if(Mopcode(rde)==0x1c7 && ModrmReg(rde)==1 && !IsModrmRegister(rde)) {
            // CMPXCHG8B's memory helper reserves a read-only split-page stash,
            // although the instruction writes on both comparison outcomes.
            // This checked single-thread/cooperative embedding must publish
            // that whole prevalidated operand, rather than discard the stash.
            if(m->stashaddr)m->opcache->writable=true;
            if(!Rexw(rde) && !GetFlag(m->flags,FLAGS_ZF)) {
                Write64(m->ax,Read32(m->ax));Write64(m->dx,Read32(m->dx));
            }
        }
        if(m->stashaddr)CommitStash(m);
        m->oplen=0;++executed;
        if(is_pause(rde) && pause_yield(uc,level))break;
    }
done:
    if(count && executed>=count)add_counter(&uc->execution_stats.budget_exhausted_runs,1);
    add_counter(&uc->execution_stats.retired_instructions,executed);
    m->canhalt=false;m->oplen=0;m->stashaddr=0;m->reserving=false;
    uc_err sync=synchronize_backing(uc,false);if(!error)error=sync;
    --uc->depth;
    if(m!=outer) {
        AdapterState state;state_save(uc,&state);uc->machine=outer;state_restore(uc,&state);FreeMachine(m);
    }
    g_machine=previous_tls;return record(uc,error);
}

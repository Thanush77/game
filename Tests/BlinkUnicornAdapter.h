// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_BLINK_UNICORN_ADAPTER_H
#define PC_BLINK_UNICORN_ADAPTER_H
#include <unicorn/unicorn.h>

// Experimental engine-wide ownership contract. Enable only before the first
// successful guest mapping, outside every active/nested run or callback.
// After uc_mem_map_ptr, callers must make every mapped backing update through
// uc_mem_write (including RX/RO pages); direct writes to caller buffers are no
// longer imported into the VM. Initial contents are still imported by mapping.
// Other API output buffers (including uc_mem_read) must not alias any mapped
// backing allocation: that would be another direct caller-buffer mutation.
// Guest writes still publish at every existing callback/fault/run boundary;
// protection changes and view lifetimes retain their ordinary semantics.
// Default engines preserve direct caller edits and compare/import all pages.
// There is deliberately no way to change this contract on an existing view.
uc_err uc_blink_require_api_backing_updates(uc_engine *);
// Opt in before mapping. Skip a second outgoing publication only when no
// guest instruction was attempted since the completed publication. Every
// attempted instruction, including faulting stores/REP/native batches, marks
// a fresh conservative boundary; this is not per-page dirty tracking.
uc_err uc_blink_enable_idle_publication_skip(uc_engine *);
// Explicit serialized-runtime experiment. Aligned caller-owned pages are
// borrowed by Blink's software page table; no host executable mapping/JIT.
// Caller storage stays alive through unmap/close. Other maps retain mirrors.
uc_err uc_blink_enable_direct_backing(uc_engine *);
// Read-only serialized query: every page uses its caller-owned storage
// directly (no mirror). Required before exposing GPU-written storage.
int uc_blink_is_direct_backed(uc_engine *, uint64_t address, size_t length);
// 1 when every page of [address, address+bytes) is mapped with at least
// `permission` (always 1 for zero bytes). One page-map search, then the
// following pages in order: no region list is built or allocated.
int uc_blink_mapped(uc_engine *, uint64_t address, uint64_t bytes, uint32_t permission);

typedef struct {
    uint64_t retired_instructions, run_calls;
    uint64_t backing_boundary_calls, backing_bytes_published, backing_microseconds;
    uint64_t backing_idle_publications_skipped;
    uint64_t direct_backing_pages_mapped, direct_backing_pages_detached;
    uint64_t block_dispatch_attempts,integer_dispatch_instructions;
    uint64_t aot_dispatch_instructions,aot_dispatch_blocks;
    uint64_t frame_copy_instructions,frame_copy_blocks;
    uint64_t frame_copy_candidates,frame_copy_frame_alias_rejections;
    uint64_t memory_search_instructions,memory_search_blocks,memory_search_candidates;
    uint64_t pause_instructions,pause_yields,budget_exhausted_runs;
    uint64_t rep_chunk_calls,rep_chunk_bytes;
    // Operand page cache lookups that missed (page-map search), whole-cache
    // invalidations (map/protect/unmap), and blocks entered by chaining.
    uint64_t operand_page_misses,page_cache_invalidations,chained_blocks;
    // Optional jsnow compact decoded-data executor; subset of integer count.
    uint64_t compact_ir_instructions;
    uint64_t cpuid_leaf1_calls,cpuid_cache_line_bytes;
    // Optional connected native regions. Subset of AOT instruction counts.
    uint64_t signed_region_instructions,signed_region_entries;
    uint64_t frame_copy_control_alias_instructions;
} PCBlinkExecutionStats;
// Serialized caller, outside runs/callbacks only. Counts completed guest
// instructions (a completed REP counts once); interrupted/faulting instructions
// are excluded. Native hook work is not counted as guest instructions. Nested
// runs contribute their own retired instructions, without double counting.
// Timing covers backing synchronization only, including no-op boundaries.
// Diagnostic data, not CPU cycles or game/display qualification.
uc_err uc_blink_execution_stats(const uc_engine *, PCBlinkExecutionStats *);
#ifdef PC_BLINK_OPCODE_HISTOGRAM
// Diagnostic: generic-handler executions by Mopcode. [0,2048) inside decoded
// blocks, [2048,4096) on the single-instruction path. Serialized caller.
#define PC_BLINK_OPCODE_HISTOGRAM_ENTRIES 4096
uc_err uc_blink_opcode_histogram(const uc_engine *, uint64_t *output, size_t entries);
// Diagnostic: retired 1024-instruction chunks by guest RIP>>16 (open table).
#define PC_BLINK_IP_HISTOGRAM_ENTRIES 4096
uc_err uc_blink_ip_histogram(const uc_engine *, uint32_t *buckets, uint64_t *counts, size_t entries);
#endif
// Experimental decoded-data block dispatch. Enable before the first mapping.
// Ordinary instructions on a currently executable, unhooked page qualify.
// Relative JMP/Jcc may terminate a block; targets use normal checked fetching.
// Signed ordinary integer handlers use checked native data operands; other
// instructions use the original signed handler. No initialization is skipped.
// Writable code is checked again before EVERY instruction; a changed byte
// returns to ordinary fetching at the exact current RIP. No host code is emitted.
uc_err uc_blink_enable_block_dispatch(uc_engine *);
// Exact ordinary AMD64 byte-copy loop specialization. Opt in before mapping
// after block dispatch; all current code bytes, data pages and budgets checked.
// Forward overlapping copy semantics are preserved. Faulting/partial cycles,
// hooked code and aliases of the frame/code use the original interpreter.
uc_err uc_blink_enable_frame_copy(uc_engine *);
// Signed semantics for a checked qword comparison/byte-cursor loop. Only
// unequal comparisons are batched; the original match path always executes.
// Opt in before mapping, after block dispatch. No guest code is generated.
uc_err uc_blink_enable_memory_search(uc_engine *);
// Pause-loop exit. After `threshold` PAUSE instructions within one top-level
// run, that run stops after the PAUSE (as uc_emu_stop would). Nested runs are
// unaffected. Opt in before mapping. A scheduling hint only: no instruction
// is skipped or changed.
uc_err uc_blink_enable_pause_yield(uc_engine *,unsigned threshold);
#ifdef PC_BLINK_AOT_BLOCKS
// Opt-in before mapping only. Calls build-time-compiled, byte-matched signed
// functions with checked VM-owned data. No executable memory/code generation.
uc_err uc_blink_enable_aot_dispatch(uc_engine *);
// Optional repeated signed batches borrow the same checked data views for up
// to16,384 instructions. Each <=1,024-instruction chunk checks the deadline;
// hooks, caller budgets, current bytes and changed branch targets still stop
// native eligibility. Serialized execution only, enabled before mapping.
uc_err uc_blink_enable_chunked_aot_dispatch(uc_engine *);
// Experimental connected, build-time native regions. Requires a component
// built with PC_JSNOW_SIGNED_REGIONS and enabled AOT dispatch, before mapping.
// Default off; normal CPU fallback remains active for every rejected region.
uc_err uc_blink_enable_signed_regions(uc_engine *);
#endif

#ifdef PC_BLINK_BLOCK_PROFILE
#include <stdio.h>
// Diagnostic builds only: serialized caller outside runs/callbacks. Bounded
// sampled estimates and a representative input snapshot; no execution change.
uc_err uc_blink_write_block_profile(const uc_engine *,FILE *);
#endif

#endif

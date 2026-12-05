// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_PROCESS_LIFECYCLE_H
#define PC_JIT_FREE_PROCESS_LIFECYCLE_H
#include "JitFreeWineBridge.h"
#include "JitFreeMetalBridge.h"

typedef struct PCJitFreeProcess PCJitFreeProcess;
enum { PC_JF_PROCESS_MAX_SLICE_INSTRUCTIONS=10000000 };
enum {
    PC_JF_PROCESS_READY=0, PC_JF_PROCESS_RUNNABLE=1,
    PC_JF_PROCESS_BLOCKED=2, PC_JF_PROCESS_EXITED=3,
    PC_JF_PROCESS_FAILED=4, PC_JF_PROCESS_CANCELLED=5
};

// Genuine normal Wine loader only. Creation executes no guest instructions.
// Initial PE images and their metadata are copied and owned by the new process;
// input strings/NLS/root descriptors are consumed or duplicated during create.
// Clock callbacks are copied. The result storage and optional Metal/native
// memory providers remain caller-owned until successful destroy. A native
// memory helper must not be attached to more than one live process.
// A failed create returns no process and records the failure in result.
int32_t pc_jf_process_create(const PCJitFreeModule *,size_t,size_t,
    const PCJitFreeClockProvider *,const PCJitFreeProcessConfig *,
    PCJitFreeResult *,PCJitFreeProcess **);
int32_t pc_jf_process_resume(PCJitFreeProcess *);
// One bounded cooperative guest slice, serialized by the caller. The optional
// absolute monotonic deadline can only shorten the original process deadline;
// it never resets at resume/step. Wake time is advisory for blocked processes.
// instruction_budget is 1...PC_JF_PROCESS_MAX_SLICE_INSTRUCTIONS. Larger
// startup slices reduce publication overhead; interactive callers can choose
// smaller slices. CPU deadline polls and native/fault publication remain live.
// No concurrent step/read/cancel/destroy calls on the same process are allowed.
uint32_t pc_jf_process_step(PCJitFreeProcess *,uint32_t instruction_budget,
    uint64_t absolute_deadline_us,uint64_t *next_wake_us);
uint32_t pc_jf_process_state(const PCJitFreeProcess *);
uint64_t pc_jf_process_monotonic_us(void);
// Checked guest read, including after exit and before destroy. No guest pointer
// or native engine is exposed. Invalid reads do not terminate the process.
int32_t pc_jf_process_read(PCJitFreeProcess *,uint64_t,void *,size_t);
// Read-only provider diagnostics; no engine or native resource handle escapes.
int32_t pc_jf_process_metal_stats(const PCJitFreeProcess *,PCJitFreeMetalStats *);
int32_t pc_jf_process_image_name(const PCJitFreeProcess *,uint16_t *,size_t capacity_chars,size_t *name_chars);
enum { PC_JF_THREAD_WAIT_OBJECT_LIMIT=64 };
typedef struct {
    uint32_t type,value,maximum,handle_open,target_process_id,target_thread_id;
    // Only mutants have a thread owner. Zero for other object types.
    uint32_t owner_thread_id,recursion,abandoned;
} PCJitFreeWaitObjectSnapshot;
typedef struct {
    uint32_t process_state,thread_index,thread_count,thread_id;
    uint32_t waiting,exited,suspend_count,reserved;
    uint64_t instruction_pointer,stack_pointer,repeat_count;
    uint64_t base_pointer,accumulator,data_register;
    uint64_t entry_point,nt_syscall_calls,wait_deadline_us,alert_address;
    uint32_t last_nt_syscall,wait_count,wait_all,delay_only,alert_waiting,alert_pending;
    PCJitFreeWaitObjectSnapshot wait_objects[PC_JF_THREAD_WAIT_OBJECT_LIMIT];
    uint64_t retired_instructions; // diagnostic builds only; otherwise 0
} PCJitFreeThreadSnapshot;
// Sole serialized owner only, between slices. Reads the saved real thread
// context; runs no guest/native callbacks and changes no scheduling state.
// Failure leaves output untouched. Register values are diagnostic data only,
// never a host memory capability or evidence that a frame was presented.
int32_t pc_jf_process_thread_snapshot(const PCJitFreeProcess *,uint32_t thread_index,
    PCJitFreeThreadSnapshot *);
typedef struct {
    uint32_t available,reserved;
    uint64_t retired_instructions,run_calls,backing_boundary_calls;
    uint64_t backing_bytes_published,backing_microseconds;
    uint64_t backing_idle_publications_skipped;
    uint64_t direct_backing_pages_mapped,direct_backing_pages_detached;
    uint64_t block_dispatch_attempts,integer_dispatch_instructions;
    uint64_t aot_dispatch_instructions,aot_dispatch_blocks;
    uint64_t frame_copy_instructions,frame_copy_blocks;
    uint64_t cpuid_leaf1_calls,cpuid_cache_line_bytes;
    uint64_t frame_copy_candidates,frame_copy_frame_alias_rejections;
    uint64_t frame_copy_control_alias_instructions;
    uint64_t memory_search_instructions,memory_search_blocks,memory_search_candidates;
    uint64_t pause_instructions,pause_yields,budget_exhausted_runs;
    uint64_t rep_chunk_calls,rep_chunk_bytes;
    uint64_t operand_page_misses,page_cache_invalidations,chained_blocks;
} PCJitFreeExecutionSnapshot;
// Read-only, between slices; availability is zero for engines without genuine
// execution counters. Failure leaves output untouched. No timing qualification.
int32_t pc_jf_process_execution_snapshot(const PCJitFreeProcess *,PCJitFreeExecutionSnapshot *);
#ifdef PC_BLINK_OPCODE_HISTOGRAM
#ifndef PC_BLINK_OPCODE_HISTOGRAM_ENTRIES
#define PC_BLINK_OPCODE_HISTOGRAM_ENTRIES 4096
#endif
// Diagnostic: 4096 counters (see uc_blink_opcode_histogram).
int32_t pc_jf_process_opcode_histogram(const PCJitFreeProcess *,uint64_t *output);
#ifndef PC_BLINK_IP_HISTOGRAM_ENTRIES
#define PC_BLINK_IP_HISTOGRAM_ENTRIES 4096
#endif
int32_t pc_jf_process_ip_histogram(const PCJitFreeProcess *,uint32_t *buckets,uint64_t *counts);
#endif
#ifdef PC_BLINK_BLOCK_PROFILE
#include <stdio.h>
int32_t pc_jf_process_write_block_profile(const PCJitFreeProcess *,FILE *);
#endif
int32_t pc_jf_process_cancel(PCJitFreeProcess *);
// Destroy consumes *process on success and accepts an already-null pointer.
// On native-hook detach failure it retains the owner for a later cleanup retry.
int32_t pc_jf_process_destroy(PCJitFreeProcess **);
#endif

// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_SESSION_H
#define PC_JIT_FREE_SESSION_H
#include "JitFreeProcessLifecycle.h"
#define PC_JF_SESSION_PROCESS_LIMIT 8
typedef struct PCJitFreeSession PCJitFreeSession;
typedef struct {
    uint32_t process_id,parent_process_id,initial_thread_id;
} PCJitFreeProcessIdentity;
typedef struct {
    uint16_t image_path[1024],command_line[1024],current_directory[1024],environment[2048];
    uint32_t image_path_chars,command_line_chars,current_directory_chars,environment_chars;
    uint32_t parent_process_id,process_access,thread_access,create_suspended;
} PCJitFreeChildRequest;
// Trusted host loader: maps the requested original PE and prepares its genuine
// Wine loader, but executes nothing and does not adopt it. Return an NTSTATUS;
// success requires a READY owner. It receives copied UTF-16 data, never guest
// pointers. Context/providers must outlive the session and be private per child.
typedef uint32_t (*PCJitFreeChildProvider)(void *,const PCJitFreeChildRequest *,uint64_t,
    PCJitFreeResult *,PCJitFreeProcess **);
int32_t pc_jf_session_set_child_provider(PCJitFreeSession *,PCJitFreeChildProvider,void *);
// Built-in read-only C: PE loader. Copies the original NTDLL template, clocks,
// NLS/API namespace and duplicates the root; original inputs may then be freed.
// Optional validated native-memory helpers and dynamically bound Metal bridges
// are cloned into independent per-child owners. The Metal callback context is
// borrowed and must outlive the session. Static guest Metal binding is rejected.
int32_t pc_jf_session_set_wine_child_loader(PCJitFreeSession *,const PCJitFreeModule *ntdll,
    const PCJitFreeClockProvider *,const PCJitFreeProcessConfig *);
// One absolute deadline for every process. No child/adoption/resume may extend
// it. Owners are serialized on one worker; this API never sleeps or drives UI.
int32_t pc_jf_session_create(uint64_t absolute_deadline_us,uint32_t capacity,PCJitFreeSession **);
// Transfers a READY process only on success. Assigns real session identities
// before any guest instruction runs. Parent must exist in this session (or 0).
// This is host adoption, not a substitute for guest NtCreateUserProcess.
int32_t pc_jf_session_adopt(PCJitFreeSession *,PCJitFreeProcess **,uint32_t parent_id,PCJitFreeProcessIdentity *);
// Borrowed owner, valid until session destroy. The caller may resume/read it,
// but must not destroy it separately or step concurrently with the session.
PCJitFreeProcess *pc_jf_session_process(PCJitFreeSession *,uint32_t process_id);
const PCJitFreeResult *pc_jf_session_result(PCJitFreeSession *,uint32_t process_id);
uint32_t pc_jf_session_process_count(const PCJitFreeSession *);
uint32_t pc_jf_session_state(const PCJitFreeSession *);
uint64_t pc_jf_session_deadline_us(const PCJitFreeSession *);
// One round-robin slice. READY owners remain suspended. If all live owners
// are blocked, next_wake_us lets the caller wait instead of busy polling.
uint32_t pc_jf_session_step(PCJitFreeSession *,uint32_t instruction_budget,uint64_t *next_wake_us);
int32_t pc_jf_session_cancel(PCJitFreeSession *);
// Consumes on success; retains any owner whose native cleanup must be retried.
int32_t pc_jf_session_destroy(PCJitFreeSession **);
#endif

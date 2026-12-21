#ifndef JSNOW_PREPARED_PE_H
#define JSNOW_PREPARED_PE_H
#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

enum { JN_PREPARED_OK=0, JN_PREPARED_INPUT=1, JN_PREPARED_MEMORY=2,
       JN_PREPARED_ACCESS=3, JN_PREPARED_ABI=4, JN_PREPARED_BUDGET=5,
       JN_PREPARED_CONTROL=6, JN_PREPARED_CANCELLED=7, JN_PREPARED_BUSY=8,
       JN_PREPARED_UNSUPPORTED=9, JN_PREPARED_CODE_CHANGED=10,
       JN_PREPARED_INITIALIZATION_FAILED=11 };
enum { JN_PREPARED_MAX_SLICE=1000000 };
typedef struct {
    uint64_t native_instructions, interpreter_instructions, api_calls;
    uint32_t status, exit_code, exited, last_error;
    size_t output_bytes;
    uint8_t output[4096];
    uint64_t stop_address,stop_target;
    uint32_t tls_callbacks_completed;
    /* Internal worker entry returned; distinct from process exit. */
    uint32_t worker_returned;
    /* Body return only: deferred cleanup and thread exit are separate. */
    uint32_t callback_returned;
} JNPreparedResult;
typedef struct { uint32_t rva,size,permissions; } JNPreparedSection;
typedef struct {
    uint64_t base,allocation,bytes;
    uint32_t initial,state,protection,type;
} JNPreparedMemoryRegion;
typedef struct { uint32_t rva,function; const char *library,*name; } JNPreparedImport;
typedef struct { uint32_t type,identifier,language,rva,bytes; } JNPreparedResource;
typedef struct { uint64_t target,arguments[4]; } JNPreparedCallback;
typedef struct JNPreparedContext JNPreparedContext;
typedef struct JNPreparedSession JNPreparedSession;
/* Explicit, immutable reference CPU model; outputs are EAX,EBX,ECX,EDX.
 * Version1 admits leaf0/1 (ECX ignored) and leaf7/subleaf0 only. Other queries
 * stop; there is no native-host passthrough, fabricated fallback or speed claim.
 * A model specifies the intended guest machine, not proof that this partial
 * compiler already implements every instruction advertised by that machine.
 * Complete instruction coverage and an iOS CPU model need separate qualification. */
typedef struct {
    uint32_t version;
    uint32_t leaf0[4],leaf1[4],leaf7[4];
} JNPreparedCPUProfile;
/* Guest-only inspection after a slice; never exposes host data/context pointers. */
typedef struct { uint64_t ip,reg[16];uint32_t flags; } JNPreparedGuestSnapshot;
typedef struct JNPreparedCPU {
    uint64_t reg[16],ip,data_address,aux_address,gs_base;
    uint8_t xmm[16][16];
    uint32_t mxcsr;
    uint16_t x87_control;
    uint32_t flags,data_bytes,aux_bytes,completed;
    uint8_t *data,*aux;
    JNPreparedContext *context;
} JNPreparedCPU;
typedef struct {
    void *context;
    uint8_t *(*memory)(void *,uint64_t,size_t,int);
    int (*accepts)(void *,uint64_t);
    /* Trusted synchronous service: preserve entry RSP/return token. Nonzero
     * means the operation was handled, including a Win32 FALSE result in RAX.
     * Rejection may set a precise terminal jn_prepared_stop reason/target.
     * BUDGET is reserved for instruction slicing, not backend suspension.
     * No queued guest callback starts after rejection/error or process exit. */
    int (*invoke)(void *,JNPreparedCPU *,uint64_t);
} JNPreparedBackend;
/* Trusted internal worker-service contract, not guest DLL/TLS notifications.
 * Context must match the parent's backend. Declared memory ranges are enforced
 * by the core. Hooks reserve/release native per-thread bookkeeping under the
 * process execution lease; they must be failure-atomic and cannot run guest code.
 * The backend owner must outlive every session in its process. */
typedef struct {
    JNPreparedBackend backend;
    struct { uint64_t base,bytes; } ranges[4];
    size_t range_count;
    int (*reserve)(void *,uint32_t,uint32_t);
    int (*release)(void *,uint32_t,uint32_t);
} JNPreparedWorkerServices;

/* Immutable compiler-owned auxiliary image descriptor. Native code and metadata
 * must remain alive for the whole process. Mapping is at the prepared base only;
 * no downloaded native code, relocation/JIT or Windows loader API is implied. */
typedef struct { uint32_t rva,ordinal,kind;const char *name; } JNPreparedExport;
typedef struct {
    uint32_t template_rva,bytes,zeros,index_rva,alignment,callback_rva;
    const uint64_t *callbacks;size_t callback_count;
} JNPreparedStaticTLS;
enum { JN_PREPARED_EXPORT_HOLE=0,JN_PREPARED_EXPORT_CODE=1,
       JN_PREPARED_EXPORT_DATA=2,JN_PREPARED_EXPORT_FORWARDER=3 };
typedef struct {
    uint32_t version,guard_version,has_static_tls;
    const char *module;
    const uint8_t *original,*image;
    size_t original_bytes,image_bytes;
    uint64_t base,entry;
    const JNPreparedSection *sections;size_t section_count;
    const JNPreparedImport *imports;size_t import_count;
    const uint64_t *return_sites;size_t return_count;
    const uint64_t *code_targets;size_t code_count;
    const JNPreparedExport *exports;size_t export_count;
    int (*execute)(JNPreparedCPU *);
    JNPreparedStaticTLS tls; /* descriptor version2; version1 has no tail */
} JNPreparedImageProgram;
/* Explicit offline placement profile. Descriptor3 does not add fields to the
 * legacy descriptor ABI. Both byte views and the complete DIR64 list remain
 * immutable for the process lifetime. Initial subset: small DLLs, data-only
 * in-image pointers, no static TLS or delay loading. No runtime code generation
 * or runtime-chosen address is provided. */
typedef struct { uint32_t rva;uint64_t before,after; } JNPreparedDataRelocation;
typedef struct {
    uint32_t version;
    const JNPreparedImageProgram *program;
    const uint8_t *preferred_image;
    uint64_t preferred_base;
    const JNPreparedDataRelocation *records;size_t record_count;
} JNPreparedRelocatedImageProgram;
typedef int (*JNPreparedImportResolver)(void *,const char *,const char *,uint64_t *);

extern const uint8_t jn_prepared_original[],jn_prepared_image[];
extern const size_t jn_prepared_original_size,jn_prepared_image_size;
extern const uint64_t jn_prepared_base,jn_prepared_entry;
/* ABI1 binds original bytes; ABI2 also supports compiler-bound code versions.
 * Both require guards. Unguarded programs and unknown versions are rejected. */
extern const uint32_t jn_prepared_guard_version;
extern const JNPreparedSection jn_prepared_sections[];
extern const size_t jn_prepared_section_count;
extern const JNPreparedImport jn_prepared_imports[];
extern const size_t jn_prepared_import_count;
extern const char jn_prepared_input_sha256[];
extern const uint64_t jn_prepared_return_sites[];
extern const size_t jn_prepared_return_site_count;
extern const uint64_t jn_prepared_code_targets[];
extern const size_t jn_prepared_code_target_count;
extern const uint32_t jn_prepared_tls_template,jn_prepared_tls_bytes,jn_prepared_tls_zeros,jn_prepared_tls_index;
extern const uint64_t jn_prepared_tls_callbacks[];
extern const size_t jn_prepared_tls_callback_count;
extern const JNPreparedResource jn_prepared_resources[];
extern const size_t jn_prepared_resource_count;

uint8_t *jn_prepared_memory(JNPreparedCPU *,uint64_t,size_t,int);
/* Runtime-owned guest identities; not host IDs or mutable guest TEB fields. */
uint32_t jn_prepared_process_id(const JNPreparedCPU *);
uint32_t jn_prepared_thread_id(const JNPreparedCPU *);
int jn_prepared_cpuid(JNPreparedCPU *);
int jn_prepared_xgetbv(JNPreparedCPU *);
/* F2 JAE/JNE rel8 / F2 C3 use ordinary control semantics only in the explicitly
 * configured x87/SSE-only OS state (XCR0=3). Unknown MPX state stops. */
int jn_prepared_inactive_mpx_branch(JNPreparedCPU *);
/* Returns1 for a configured profile,0 otherwise. Guest SYSTEM_INFO identity. */
int jn_prepared_cpu_version(const JNPreparedCPU *,uint16_t *level,uint16_t *revision);
int jn_prepared_query_memory(JNPreparedCPU *,uint64_t,JNPreparedMemoryRegion *);
/* Returns a Win32 error code, zero on success; only core-owned committed pages. */
uint32_t jn_prepared_protect_memory(JNPreparedCPU *,uint64_t,uint64_t,uint32_t,uint32_t *);
/* Trusted service calls under the process lease. Data-only VirtualAlloc subset:
 * RESERVE, COMMIT, or both; NOACCESS/READONLY/READWRITE. Recommit preserves bytes;
 * a differing protection on an already committed page is explicitly unsupported.
 * Free supports whole-reservation MEM_RELEASE only, not decommit/placeholders.
 * Return Windows error (50 = unimplemented request), zero on success. Output
 * unchanged on failure. No native executable memory or new translation path. */
uint32_t jn_prepared_allocate_memory(JNPreparedCPU *,uint64_t,uint64_t,uint32_t,uint32_t,uint64_t *);
uint32_t jn_prepared_free_memory(JNPreparedCPU *,uint64_t,uint64_t,uint32_t);
int jn_prepared_instruction_guard(JNPreparedCPU *,uint64_t,unsigned);
/* expected is immutable compiler-emitted host data, never guest-supplied bytes.
 * Always compares the exact version, including on initially clean pages. */
int jn_prepared_instruction_guard_expected(JNPreparedCPU *,uint64_t,unsigned,const uint8_t *expected);
int jn_prepared_import_call(JNPreparedCPU *,uint64_t,uint64_t);
int jn_prepared_import_tail_call(JNPreparedCPU *,uint64_t);
int jn_prepared_account(JNPreparedCPU *,unsigned);
int jn_prepared_budget(JNPreparedCPU *,unsigned);
int jn_prepared_stack_push(JNPreparedCPU *,uint64_t);
int jn_prepared_stack_pop(JNPreparedCPU *,unsigned);
int jn_prepared_stack_call(JNPreparedCPU *,uint64_t,uint64_t);
int jn_prepared_stack_return(JNPreparedCPU *);
int jn_prepared_finish_gate(JNPreparedCPU *);
int jn_prepared_indirect_call(JNPreparedCPU *,uint64_t,uint64_t);
int jn_prepared_indirect_jump(JNPreparedCPU *,uint64_t);
int jn_prepared_execute(JNPreparedCPU *);
/* Generated dispatch yields to the process only for a checked other-image
 * instruction target. Unknown targets retain their explicit stop behavior. */
int jn_prepared_dispatch_transfer(JNPreparedCPU *);
int jn_prepared_stop(JNPreparedCPU *,unsigned,uint64_t);
int jn_prepared_queue_callbacks(JNPreparedCPU *,const JNPreparedCallback *,size_t,int);
/* Trusted serialized BOOL enumeration, not a guest threadpool. Fixed guest
 * target, one real callback at a time; a low-DWORD FALSE ends enumeration.
 * next supplies only guest arguments, returning 1/0/-1 for next/end/error.
 * limit bounds a broken producer; it does not change the ordinary 64-call
 * queue or native instruction ceiling. Hooks cannot execute/reenter guest code.
 * Success consumes context (including an empty enumeration); failure leaves
 * ownership with the caller. dispose runs exactly once, complete=1 on normal
 * exhaustion/early FALSE, 0 if an accepted enumeration is abandoned at release.
 * Owner/context must outlive all slices; hooks never expose host pointers. */
typedef struct {
    void *context;
    int (*next)(void *,JNPreparedCPU *,uint64_t arguments[4]);
    void (*dispose)(void *,int complete);
} JNPreparedBoolEnumerator;
int jn_prepared_enumerate_callbacks(JNPreparedCPU *,uint64_t target,size_t limit,const JNPreparedBoolEnumerator *);
void jn_prepared_exit(JNPreparedCPU *,uint32_t);
/* Trusted service lifetime guard, not a guest API or callback executor.
 * Installs one immutable guard on a primary-only process; existing/future
 * workers reject. pending returns zero, or the guest callback address whose
 * required cleanup cannot yet be performed. It may only inspect owner state;
 * it must not execute/reenter guest code. Owner context outlives the process.
 * Checked before process detach and again before committing process exit. */
typedef uint64_t (*JNPreparedPendingExit)(void *,const JNPreparedCPU *);
int jn_prepared_primary_exit_guard(JNPreparedCPU *,JNPreparedPendingExit,void *);
/* True only for an executable section of a currently mapped auxiliary image.
 * This validates retained addresses, not executable instruction boundaries. */
int jn_prepared_auxiliary_callback_address(JNPreparedCPU *,uint64_t);
int jn_prepared_has_exited(JNPreparedCPU *);
JNPreparedSession *jn_prepared_session_create(const uint8_t *,size_t,const JNPreparedBackend *,int *);
/* Trusted root-only setup, once before any step or worker creation. Copies the
 * profile under the process lease; shared workers see the same immutable copy.
 * Returns a JN_PREPARED status. Version1 requires max leaf7, one logical CPU,
 * initial APIC ID0, HTT clear, and no leaf7 subleaves. Default remains disabled. */
int jn_prepared_session_configure_cpu(JNPreparedSession *,const JNPreparedCPUProfile *);
/* Separate immutable virtual OS xstate choice; CPU-profile ABI1 is unchanged.
 * Configure once on the dormant primary process after its explicit CPU profile,
 * before any step/worker. Requires XSAVE+OSXSAVE; this subset admits XCR0=3
 * (x87+SSE) only. No host state is inferred, no AVX context state or XSAVE/
 * XRSTOR/XSETBV is implemented. Exact XGETBV ECX=0 reads the selected value;
 * other selectors and missing configuration stop unsupported, not fake #GP. */
int jn_prepared_session_configure_xcr0(JNPreparedSession *,uint64_t);
/* Defer primary-image TLS callbacks to the linked-image loader, preserving
 * their ordering after dependency initialization. Configure/map/link/init
 * before executing; stepping an uninitialized deferred process rejects. */
JNPreparedSession *jn_prepared_session_create_for_images(const uint8_t *,size_t,const JNPreparedBackend *,int *);
/* Isolated prepared DLL-image component, NOT LoadLibrary or a multi-image
 * process. Exact compiler-bound DLL bytes required; any static TLS rejects.
 * Owner is dormant: step rejects without running the entry as an EXE. Trusted
 * callers may invoke prepared entry/exports through the worker interface.
 * Attach success, dependencies, notifications and unload remain caller duties. */
JNPreparedSession *jn_prepared_library_image_create(const uint8_t *,size_t,const JNPreparedBackend *,int *);
/* Internal setup between slices, with only the root context alive. At most
 * three auxiliary DLLs; fixed prepared bases in [4GiB,64GiB). Descriptor v2
 * supports bounded static TLS; primary TLS callbacks require the deferred
 * constructor. All images are supplied before linking/initialization.
 * Linking validates ALL imports before mutating any IAT. Missing/forwarded
 * exports and unresolved services reject. The opt-in lifecycle below performs
 * actual initialization. Legacy explicit initialization remains caller-owned. */
int jn_prepared_image_map(JNPreparedSession *,const JNPreparedImageProgram *,const uint8_t *,size_t);
int jn_prepared_relocated_image_map(JNPreparedSession *,const JNPreparedRelocatedImageProgram *,const uint8_t *,size_t);
int jn_prepared_images_link(JNPreparedSession *,JNPreparedImportResolver,void *);
/* Opt-in bounded loader for the supplied linked DLL set. Schedule dynamic
 * PROCESS_ATTACH (reserved NULL) on the root's actual guest thread before EXE
 * entry. Worker notifications and ExitProcess detach then run automatically.
 * No LoadLibrary API, relocation or runtime additions. */
typedef struct { uint32_t enabled,initialized,failed,attached_mask,notifying_thread,
    pending_events,process_terminating; } JNPreparedLoaderState;
int jn_prepared_images_initialize(JNPreparedSession *);
int jn_prepared_images_loader_state(JNPreparedSession *,JNPreparedLoaderState *);
/* Borrowed auxiliary module/export namespace for the opt-in linked loader.
 * Call under the process lease, like the memory helpers. Host names are trusted
 * bounded strings; outputs stay unchanged unless FOUND. Complete known-image
 * metadata can establish MISSING; unqualified/changed metadata stays REJECTED.
 * No module reference is acquired and no unknown builtin feature is hidden. */
enum { JN_PREPARED_LOOKUP_REJECTED=-1,JN_PREPARED_LOOKUP_MISSING=0,JN_PREPARED_LOOKUP_FOUND=1 };
int jn_prepared_loaded_module(JNPreparedCPU *,const char *,uint64_t *);
int jn_prepared_loaded_symbol(JNPreparedCPU *,uint64_t,const char *,unsigned,uint64_t *);
/* Trusted native loader interface, not guest FreeLibrary. The owner must hold
 * the actual last-reference unload ticket. begin validates it without guest
 * side effects; detached/unmapped acknowledge real operations in that order.
 * Every callback runs under the process lease; context must outlive completion.
 * A callback failure is a terminal explicit stop, not a retry of guest detach.
 * Dependency edges, live instruction/return references and notifications block
 * unload. Root IAT addresses may remain dangling; later use rejects normally. */
typedef struct {
    void *context;
    int (*begin)(void *,JNPreparedCPU *,uint64_t);
    int (*detached)(void *,JNPreparedCPU *,uint64_t);
    int (*unmapped)(void *,JNPreparedCPU *,uint64_t);
} JNPreparedImageUnloadHooks;
int jn_prepared_image_unload(JNPreparedSession *,uint64_t,const JNPreparedImageUnloadHooks *);
/* Trusted native TP_SIMPLE_CALLBACK dispatcher, not a guest queue API. The
 * entry receives (opaque instance, context); environments/finalizers are not
 * admitted by this bounded interface. entered runs at the real guarded entry;
 * defer records an existing module reference for that instance. finishing must
 * reject outstanding callback/lifetime/unmap obligations. Body return leaves
 * an idle LIVE thread, allowing cleanup on that caller before explicit finish
 * schedules thread-detach notifications. Retain hooks/context until release.
 * Process cancellation or an exception is not normal callback completion. */
typedef struct {
    void *context;
    int (*entered)(void *,JNPreparedCPU *,uint64_t);
    int (*defer_release)(void *,JNPreparedCPU *,uint64_t,uint64_t);
    int (*finishing)(void *,JNPreparedCPU *,uint64_t);
} JNPreparedSimpleCallbackHooks;
JNPreparedSession *jn_prepared_simple_callback_create(JNPreparedSession *,uint64_t,uint64_t,const JNPreparedWorkerServices *,const JNPreparedSimpleCallbackHooks *,int *);
int jn_prepared_simple_callback_defer(JNPreparedCPU *,uint64_t,uint64_t);
int jn_prepared_simple_callback_finish(JNPreparedSession *);
/* Internal, bounded serialized worker entry, NOT CreateThread/TP_WORK.
 * Shared image/protection state; distinct CPU, stack, TEB and static TLS.
 * Backend-free workers or explicitly restricted services are admitted. Linked
 * initialized processes receive real DLL/TLS notifications on these workers.
 * Call between slices. The caller owns scheduling/cancellation/join; no host
 * thread or Windows callback-instance/module lifetime is fabricated here. */
JNPreparedSession *jn_prepared_worker_create(JNPreparedSession *,const JNPreparedCallback *,int *);
JNPreparedSession *jn_prepared_worker_create_with_services(JNPreparedSession *,const JNPreparedCallback *,const JNPreparedWorkerServices *,int *);
/* Trusted, opt-in sized worker stack: page-aligned reserve/commit, 4KiB..1MiB,
 * 0 < commit <= reserve. Only the top commit bytes are accessible initially.
 * No guard-page growth or Windows CreateThread/suspension/handle semantics.
 * Legacy worker APIs retain their fully committed64KiB layout. The caller
 * retains the same between-slices scheduling and restricted-service duties. */
typedef struct { size_t reserve_bytes,commit_bytes; } JNPreparedWorkerStack;
JNPreparedSession *jn_prepared_worker_create_with_stack(JNPreparedSession *,const JNPreparedCallback *,const JNPreparedWorkerStack *,const JNPreparedWorkerServices *,int *);
int jn_prepared_session_step(JNPreparedSession *,unsigned,JNPreparedResult *);
int jn_prepared_session_inspect(JNPreparedSession *,JNPreparedGuestSnapshot *);
void jn_prepared_session_cancel(JNPreparedSession *);
void jn_prepared_session_destroy(JNPreparedSession *);
/* Checked teardown. BUSY preserves the session while any process slice runs
 * or a worker has not returned, failed, exited or been explicitly cancelled.
 * All callers must retain session ownership until this operation completes. */
int jn_prepared_session_release(JNPreparedSession *);
int jn_prepared_run(const uint8_t *,size_t,JNPreparedResult *);
int jn_prepared_run_with_backend(const uint8_t *,size_t,JNPreparedResult *,const JNPreparedBackend *);
#ifdef __cplusplus
}
#endif
#endif

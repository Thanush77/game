// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_WINE_BRIDGE_H
#define PC_JIT_FREE_WINE_BRIDGE_H
#include <stddef.h>
#include <stdint.h>

// One compiled process/session layout; defaults stay compatible with older
// diagnostics. Exit records retain their handles and identities until teardown.
#ifndef PC_JF_THREAD_LIMIT
#define PC_JF_THREAD_LIMIT 16
#endif
#if PC_JF_THREAD_LIMIT<16 || PC_JF_THREAD_LIMIT>256
#error Owned guest thread capacity must be from16 to256
#endif

enum {
    PC_JF_COUNTER = 1, PC_JF_SYSTEM_TIME = 2,
    PC_JF_VIRTUAL_ALLOC = 3, PC_JF_VIRTUAL_PROTECT = 4, PC_JF_VIRTUAL_FREE = 5,
    PC_JF_FLUSH_INSTRUCTION_CACHE = 6, PC_JF_GET_LAST_ERROR = 7,
    PC_JF_SET_LAST_ERROR = 8, PC_JF_CURRENT_PROCESS = 9
};
enum {
    PC_JF_OK = 0, PC_JF_INPUT = 1, PC_JF_ENGINE = 2,
    PC_JF_ABI = 3, PC_JF_BUDGET = 4, PC_JF_CLEANUP = 5, PC_JF_INITIALIZATION = 6,
    PC_JF_GUEST_EXCEPTION = 7
};
typedef struct { uint32_t offset, size, protection; } PCJitFreeSection;
typedef struct { uint32_t iat_rva, function; } PCJitFreeImport;
typedef struct {
    uint32_t template_rva, template_bytes, zero_fill_bytes, index_rva;
    uint32_t slot_index, callback_reason;
    const uint32_t *callback_rvas;
    size_t callback_count;
} PCJitFreeTLS;
typedef struct {
    int32_t (*counter)(int64_t *, int64_t *);
    int32_t (*system_time)(int64_t *);
} PCJitFreeClockProvider;
// Signed native Wine clock exports for durable processes and child sessions.
PCJitFreeClockProvider pc_jit_free_wine_clock_provider(void);
// Bounded copy of the guest's actual Windows exception context. Diagnostic
// only: captured before dispatch changes registers or handler code changes bytes.
typedef struct {
    uint32_t valid, source, sequence, thread_id; // source: 1 hardware, 2 second chance
    uint32_t exception_code, access_type, instruction_byte_count;
    uint64_t instruction_pointer, fault_address;
    uint8_t amd64_context[0x4d0], instruction_bytes[32];
} PCJitFreeFaultContext;
typedef struct {
    int32_t status, engine_error;
    uint32_t counter_calls, system_time_calls, rejected_pointers, returned;
    uint64_t return_value;
    uint32_t tls_initialized, tls_callbacks_executed, tls_bytes, tls_slot;
    uint32_t tls_detach_callbacks_executed;
    uint32_t mapped_modules, dll_attach_calls, dll_detach_calls, failed_module;
    uint32_t memory_api_calls, memory_allocations, memory_releases, instruction_cache_flushes;
    uint64_t peak_guest_reserved_bytes, outstanding_guest_reserved_bytes;
    uint64_t private_memory_limit_bytes;
    uint64_t last_failed_allocation_base, last_failed_allocation_bytes;
    uint64_t reserved_bytes_at_allocation_failure;
    uint32_t memory_allocation_failures, last_allocation_error;
    uint32_t shared_mapping_failures, last_shared_mapping_error;
    uint64_t last_failed_shared_mapping_bytes, shared_reserved_bytes_at_failure;
    uint32_t reservation_slot_limit,peak_guest_reservation_count;
    uint32_t last_shared_mapping_stage,last_shared_reservation_count,shared_reservation_slot_failures;
    uint32_t last_failed_allocation_flags, last_failed_allocation_protect;
    uint64_t fault_instruction_pointer, fault_address;
    uint32_t fault_access_type;
    uint32_t exceptions_dispatched, exceptions_continued, unhandled_exceptions, last_exception_code;
    uint32_t shader_object_capacity,shader_live_objects,shader_peak_objects,shader_capacity_failures;
    uint64_t shader_live_bytes,shader_peak_bytes;
    uint32_t nt_syscall_calls, nt_unimplemented_calls, last_nt_syscall;
    uint32_t native_call_limit,native_call_budget_kind; // 1 NT, 2 Unix, 3 primitive; 0 not exhausted.
    uint32_t process_bootstrap_calls;
    uint64_t process_bootstrap_value;
    uint32_t file_api_calls, file_opens, file_closes, outstanding_file_handles;
    uint64_t file_bytes_read;
    uint32_t last_nt_status;
    uint32_t section_api_calls, section_creates, section_closes, section_maps, section_unmaps;
    uint32_t outstanding_section_handles, outstanding_section_views;
    uint64_t section_bytes_loaded, peak_guest_mapped_bytes;
    uint32_t image_sections_created, image_views_mapped, image_information_queries;
    uint32_t unix_library_bindings, unix_library_calls, unix_unimplemented_calls;
    uint32_t threads_created, threads_exited, thread_context_switches, thread_waits;
    uint32_t thread_slot_limit;
    uint32_t thread_attach_calls, outstanding_threads, kernel_handles_created, outstanding_kernel_handles;
    uint32_t user_kernel_calls, user_windows_created, user_windows_destroyed;
    uint32_t user_callbacks_completed, user_callback_max_depth;
    uint32_t outstanding_user_windows, outstanding_user_classes;
    uint32_t main_entry_started;
    uint32_t anonymous_sections_created, anonymous_views_mapped, anonymous_views_unmapped;
    uint32_t outstanding_anonymous_section_handles, outstanding_anonymous_section_views;
    PCJitFreeFaultContext fault_context;
} PCJitFreeResult;

typedef struct PCJitFreeMetalBridge PCJitFreeMetalBridge;
typedef struct PCJitFreeNativeMemory PCJitFreeNativeMemory;
typedef struct PCJitFreeWinsockBridge PCJitFreeWinsockBridge;
typedef struct PCJitFreeCrypt32Bridge PCJitFreeCrypt32Bridge;
typedef struct PCJitFreeOpenGLLifecycle PCJitFreeOpenGLLifecycle;
typedef struct {
    void *context;
    // The caller owns and synchronizes this real input source until destroy.
    // Return Win32 GetAsyncKeyState bits: 0x8000 held, 1 newly pressed.
    // This is not thread-message-queue keyboard state, raw input or XInput.
    uint16_t (*read_async_key)(void *,int32_t virtual_key);
} PCJitFreeKeyboardProvider;

typedef struct {
    uint8_t *image;
    size_t length;
    uint64_t base;
    uint32_t entry_rva, is_dll;
    const PCJitFreeImport *api_imports;
    size_t api_import_count;
    const PCJitFreeSection *sections;
    size_t section_count;
    const PCJitFreeTLS *tls;
} PCJitFreeModule;

// Explicit process data; no executable allocations or arbitrary callbacks.
// UTF-16 lengths exclude a terminator, except environment_chars includes its
// final double NUL. The caller owns these buffers for the synchronous run.
typedef struct {
    uint32_t type, id;
    const uint8_t *bytes;
    size_t length;
} PCJitFreeNlsData;
#ifndef PC_JF_MAX_SESSION_MS
// Diagnostics stop after 180 seconds. The PC Games product build plays a real
// session, so PC_JF_LONG_SESSION allows a deadline of up to 24 hours.
#ifdef PC_JF_LONG_SESSION
#define PC_JF_MAX_SESSION_MS 86400000U
#else
#define PC_JF_MAX_SESSION_MS 180000U
#endif
#endif
typedef struct {
    const uint16_t *image_path, *command_line, *current_directory, *environment;
    size_t image_path_chars, command_line_chars, current_directory_chars, environment_chars;
    const char *const *module_names;
    size_t module_name_count;
    const PCJitFreeNlsData *nls;
    size_t nls_count;
    uint32_t locale_id;
    // Private interpreted DATA reservation budget per process. Zero retains
    // the 64 MiB diagnostic default; explicit page-aligned limits up to
    // 512 MiB are accepted. Engine mapping/host resource limits still apply.
    // Children inherit this limit; it never grants native executable memory.
    uint64_t private_memory_limit_bytes;
    // Optional original x64 setup routine, called after this DLL attaches.
    // It must return zero; no DLL entry point is skipped or replaced.
    uint32_t bootstrap_after_module;
    uint64_t bootstrap_entry;
    // Opt-in read-only C: drive. The caller supplies an already-open directory
    // descriptor, retained only for the synchronous call. The backend duplicates
    // it and refuses symlinks, traversal, file writes, devices and async I/O.
    // File-backed data/private copies and bounded AMD64 SEC_IMAGE views use
    // ordinary host data. The opt-in original Wine loader owns imports and
    // initialization; shared writes and asynchronous I/O remain unsupported.
    uint32_t file_access_enabled;
    int32_t file_root_fd;
    // Opt-in original winemetal wrapper -> signed native Metal research path.
    // The caller validates the complete DLLs and owns the bridge until this
    // synchronous run ends, then destroys it and checks resource cleanup.
    PCJitFreeMetalBridge *metal_bridge;
    uint64_t metal_module_base;
    // Normal-loader mode binds only a live SEC_IMAGE whose backing file is
    // this caller-reviewed descriptor. No guest filename or pointer grants
    // native-library access. Zero leaves the static component mode unchanged.
    uint32_t metal_dynamic_binding;
    int32_t metal_library_fd;
    uint32_t unix_dispatcher_rva; // NTDLL's reviewed DATA export, not code.
    // Opt-in TCI scheduling: guest Wine startup thunk (0, start, argument).
    // It owns DLL notifications and ends through original RtlExitUserThread.
    // This adapter path rejects process-initializer thread creation; its
    // supplied guest loader must own the module lists and adopted static TLS.
    uint64_t thread_start_thunk;
    // Opt-in existing module TLS owned by a guest Wine heap adapter. Zero
    // rejects static TLS with threads; current integration supports 32 slots.
    uint32_t thread_tls_slots;
    // Zero retains the 2-second default. Longer, bounded diagnostics do not
    // change the product's 60-second startup qualification requirement.
    uint32_t execution_timeout_ms; // Explicit maximum PC_JF_MAX_SESSION_MS.
    // Per-category native call budget per owned process. Zero retains4096;
    // Explicit1..UINT32_MAX permits long sessions. Admission stops before a
    // counter can wrap; the independent monotonic deadline remains active.
    uint32_t native_call_limit;
    // Opt-in normal Wine process initialization. Only NTDLL and the main image
    // are mapped initially; Wine owns all import loading, TLS and DLL entry
    // points. These are verified exports LdrInitializeThunk/RtlUserThreadStart.
    // Mutually exclusive with the component bootstrap and startup adapter.
    uint64_t wine_loader_entry, wine_user_thread_entry;
    uint32_t wine_main_file_size;
    const uint8_t *api_set_schema;
    size_t api_set_schema_bytes;
    // Original KiUserCallbackDispatcher, validated as executable guest data.
    // Synchronous bounded USER callbacks, without native execution or timers.
    uint64_t wine_callback_entry;
    // Optional original KiUserExceptionDispatcher. Delivers CPU access faults
    // through Windows handlers; never skips a faulting instruction itself.
    uint64_t wine_exception_entry;
    // Opt-in headless USER lifecycle/geometry backend. Does not provide GDI,
    // queued/raw input, desktop composition or a visible display. Optional
    // asynchronous key polling is supplied separately below. All three must be zero
    // (disabled) or caller-supplied valid dimensions/DPI. Original user32 stays
    // responsible for callback unpacking and WNDPROC dispatch.
    uint32_t user_screen_width, user_screen_height, user_screen_dpi;
    // Optional exact entry observation. Does not skip or alter any loader,
    // imports, TLS or guest instruction. Supported only for the Wine loader.
    uint32_t observe_main_entry;
    // Experimental signed native replacements for reviewed original NTDLL
    // memory routines. Caller owns the validated helper until return; builds
    // without PC_JF_NATIVE_MEMORY reject this opt-in instead of ignoring it.
    PCJitFreeNativeMemory *native_memory;
    // Interpreter-only diagnostic ownership contract: after mapping, every
    // native change to shared image/view backing must use uc_mem_write. This
    // permits skipping incoming scans; outgoing guest writes stay published.
    // Engines/builds without PC_JF_API_BACKING reject the opt-in explicitly.
    uint32_t api_backing_updates;
    // Optional checked offline Wine Winsock Unix adapter. Live SEC_IMAGE
    // backing must match this reviewed file capability. Disabled builds reject
    // an offered provider; the caller owns it until process destruction.
    PCJitFreeWinsockBridge *winsock_bridge;
    int32_t winsock_library_fd;
    // Reviewed Crypt32 SEC_IMAGE capability; per-process native store state.
    PCJitFreeCrypt32Bridge *crypt32_bridge;
    int32_t crypt32_library_fd;
    // Headless GL lifecycle; no GL context or renderer is supplied.
    PCJitFreeOpenGLLifecycle *opengl_bridge;
    int32_t opengl_library_fd;
    // Optional read-only D: game root, independent of the trusted C: Wine root.
    // Explicit enable preserves zero-initialized configurations and avoids
    // treating fd 0 as a capability. Caller holds descriptors until create.
    uint32_t game_file_access_enabled;
    int32_t game_file_root_fd;
    PCJitFreeKeyboardProvider keyboard;
} PCJitFreeProcessConfig;

// Optional Windows process metadata and read-only supplied NLS files. This
// does not initialize Wine's internal loader trees, process heap or scheduler.
void pc_jit_free_run_process(const PCJitFreeModule *modules, size_t module_count,
                            size_t main_index, const PCJitFreeClockProvider *provider,
                            const PCJitFreeProcessConfig *config, PCJitFreeResult *result);
void pc_jit_free_wine_run_process(const PCJitFreeModule *modules, size_t module_count,
                                 size_t main_index, const PCJitFreeProcessConfig *config,
                                 PCJitFreeResult *result);

// One guest thread, multiple already-linked x64 PE modules in dependency
// initialization order. All guest code is TCI data. DLL/TLS initialization
// and detach are bounded. Native clocks and interpreted PRIVATE memory gates
// exist; file-backed data views are opt-in with process config. Image loading,
// guard pages and Windows scheduling are not integrated.
// This is not yet a full Windows process, scheduler or Direct3D backend.
void pc_jit_free_run_modules(const PCJitFreeModule *modules, size_t module_count,
                             size_t main_index, const PCJitFreeClockProvider *provider,
                             PCJitFreeResult *result);
void pc_jit_free_wine_run_modules(const PCJitFreeModule *modules, size_t module_count,
                                  size_t main_index, PCJitFreeResult *result);

// Single-threaded, bounded x64 function execution. Exactly two NT clock
// imports are supported. This is not a general Wine/FEX replacement.
// Guest pages (including guest EXEC) remain ordinary RW host data in TCI.
void pc_jit_free_run(uint8_t *image, size_t length, uint64_t base,
                     uint32_t entry, const PCJitFreeImport *imports, size_t import_count,
                     const PCJitFreeSection *sections, size_t section_count,
                     const PCJitFreeClockProvider *provider, PCJitFreeResult *result);
// Optional static TLS for one guest thread/module. A fresh template is copied
// and callbacks execute as x64 guest code before the entry function. This is
// bounded TLS conformance, not a Windows thread scheduler or DLL loader.
void pc_jit_free_run_with_tls(uint8_t *image, size_t length, uint64_t base,
                              uint32_t entry, const PCJitFreeImport *imports, size_t import_count,
                              const PCJitFreeSection *sections, size_t section_count,
                              const PCJitFreeTLS *tls, const PCJitFreeClockProvider *provider,
                              PCJitFreeResult *result);

// Uses the real, statically linked Wine Unix NTDLL clock implementations.
// Does not start Wine, allocate its RX pool, attach a debugger or contact a service.
void pc_jit_free_wine_run(uint8_t *image, size_t length, uint64_t base,
                          uint32_t entry, const PCJitFreeImport *imports, size_t import_count,
                          const PCJitFreeSection *sections, size_t section_count,
                          PCJitFreeResult *result);
void pc_jit_free_wine_run_with_tls(uint8_t *image, size_t length, uint64_t base,
                                  uint32_t entry, const PCJitFreeImport *imports, size_t import_count,
                                  const PCJitFreeSection *sections, size_t section_count,
                                  const PCJitFreeTLS *tls, PCJitFreeResult *result);
#endif

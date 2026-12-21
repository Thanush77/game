#ifndef JSNOW_PREPARED_WIN32_H
#define JSNOW_PREPARED_WIN32_H
#include "PreparedPE.h"
#include "PreparedGDI.h"
#include "PreparedFiles.h"
#include "PreparedRegistry.h"

typedef struct JNPreparedWin32 JNPreparedWin32;
/* JSNOW's own immutable builtin image, not a Microsoft DLL or host mapping. */
#define JN_PREPARED_KERNEL32_BASE UINT64_C(0x76000000)
#define JN_PREPARED_KERNEL32_BYTES UINT64_C(0x3000)
/* Own one instance per guest process; destroy after all of its sessions. This
 * backend is serialized, with a bounded 4MiB/256-record shared backing arena.
 * CRT and process-heap allocations have separate checked ownership. Reusing
 * an instance for another process is unsupported. */
JNPreparedWin32 *jn_prepared_win32_create(void);
/* Transfer a sealed catalog/provider before the first guest API call. On
 * failure the caller retains ownership. A successful install consumes it;
 * destroy only the Win32 owner. The borrowed accessor is for serialized native
 * filesystem operations/observation, never a pointer exposed to the guest. */
int jn_prepared_win32_install_files(JNPreparedWin32 *,JNPreparedFiles *);
JNPreparedFiles *jn_prepared_win32_files(JNPreparedWin32 *);
/* Opt-in sealed, read-only virtual registry, configured before any guest API.
 * A successful install transfers ownership; failure leaves it with the caller.
 * No host registry, guessed publisher/license entries, writes or notification
 * service. Admits static RegOpenKeyExW/RegCloseKey imports only; unknown modes
 * remain explicit stops. Dynamic advapi32 loading/exports are not implemented. */
int jn_prepared_win32_install_registry(JNPreparedWin32 *,JNPreparedRegistry *);
/* Snapshot actual owner-selected virtual Windows user/system locale defaults
 * before the first guest API call. Names must belong to the admitted immutable
 * NLS model. Failure preserves the prior pair. Without this configuration,
 * default-locale comparisons stop unsupported; no host locale is guessed. */
int jn_prepared_win32_configure_locales(JNPreparedWin32 *,const char *user,const char *system);
/* Trusted owner declares a genuinely unpackaged virtual Windows process before
 * any guest API call. Enables only GetCurrentPackageId's zero-length/NULL-buffer
 * query, which returns APPMODEL_ERROR_NO_PACKAGE directly without output writes.
 * Default identity is unknown, not silently borrowed from iOS or guessed from
 * the executable. Packaged identity/output modes remain unsupported. */
int jn_prepared_win32_configure_unpacked_process(JNPreparedWin32 *);
/* Declare the bounded modern no-debug critical-section representation before
 * any guest API. One virtual processor means zero effective spin. The profile
 * admits64live sections; capacity stops are runtime errors, not fabricated
 * failure from InitializeCriticalSectionAndSpinCount. Cross-thread contention
 * still stops unsupported before granting ownership or changing the object. */
int jn_prepared_win32_configure_modern_critical_sections(JNPreparedWin32 *);
/* Trusted pre-dispatch OS schema, once; requires modern critical sections.
 * Dynamic LoadLibraryExW only: exact api-ms-win-core-synch-l1-2-0 contract,
 * case insensitive with/without .dll, NULL hFile and SYSTEM32-only flags.
 * Returns the actual mapped builtin kernel32 host and acquires a reference.
 * FreeLibrary releases only those acquired references, retaining the initial
 * process host reference. GetModuleHandleW is borrowed. Other contracts,
 * files/search flags, static API-set imports and unowned releases stay stops;
 * this does not claim every synchronization export is implemented. */
int jn_prepared_win32_configure_synch_api_set(JNPreparedWin32 *);
/* Separate exact fibers-l1-1-1 mapping to the same existing host. Requires
 * primary-only FLS and the same pre-dispatch/once restriction. Acquired host
 * references are shared with synch loads. This changes only name routing;
 * existing FLS callback/cleanup/worker stops remain, and no fiber switching
 * or IsThreadAFiber implementation is claimed. */
int jn_prepared_win32_configure_fibers_api_set(JNPreparedWin32 *);
/* Exact localization-l1-2-1 dynamic alias to the existing kernel32 host;
 * configure once before dispatch. Uses the same acquired-reference accounting
 * as synch/fibers. Existing LCMapStringEx behavior is retained; unimplemented
 * exports (including LocaleNameToLCID) remain explicit stops. No full API-set
 * schema, new physical DLL, static import routing or NLS service is invented. */
int jn_prepared_win32_configure_localization_api_set(JNPreparedWin32 *);
/* Separate pre-dispatch, once-only exact LoadLibraryExW lookup of our already
 * mapped kernel32 host: kernel32/kernel32.dll, case-insensitive, NULL hFile,
 * flags SYSTEM32 only. Shares actual acquired references with API-set aliases;
 * borrowed lookups acquire none. No generic DLL search, new image loading,
 * path aliases or bypass of original image initialization. Default stays off. */
int jn_prepared_win32_configure_kernel32_loads(JNPreparedWin32 *);
/* Select our contemporary x64 opaque SLIST_HEADER representation before any
 * API dispatch, once. InitializeSListHead resets exactly 16 writable, aligned
 * bytes: empty depth/sequence/next and reserved zero. No legacy header selector
 * or exact native Windows byte-result claim. Misaligned, unowned, read-only or
 * short objects stop explicitly, without pretending to return a Win32 error.
 * Subsequent push/pop/flush/depth APIs remain unsupported. */
int jn_prepared_win32_configure_modern_slist(JNPreparedWin32 *);
/* Explicit primary-thread-only FLS registration subset. Retains non-NULL
 * callbacks, but stops before nonzero-value cleanup/free/exit rather than
 * discarding required callbacks. Mapped DLL callbacks are retained as well;
 * guarded sessions conservatively reject DLL unload. No guest fibers/worker creation in this mode.
 * Configure before the first API; not general FLS callback execution. */
int jn_prepared_win32_configure_primary_fls(JNPreparedWin32 *);
/* Trusted owner chooses the virtual date environment before any guest API.
 * This profile has immutable locale calendar/pattern defaults and no date user
 * overrides. A supplied source returns a snapshot of actual local SYSTEMTIME
 * fields; it is a native provider, never guest code or an async callback.
 * A NULL source permits explicit-date calls only. Missing environment or local
 * date source stays unsupported when required; no Mac timezone/date is guessed.
 * Configuration is atomic and rejected after the first guest API call. */
typedef int (*JNPreparedLocalDateSource)(void *,uint16_t fields[8]);
int jn_prepared_win32_configure_date_environment(JNPreparedWin32 *,JNPreparedLocalDateSource,void *);
/* Independent virtual time profile: pinned immutable patterns/markers, no time
 * user overrides. Date/NLS configuration does not enable this profile. Optional
 * native source returns one actual local SYSTEMTIME snapshot; date members are
 * ignored, time members must be valid. NULL source permits explicit times only.
 * Configure under serialized ownership before any guest API; failure is atomic.
 * No host timezone, preferences or fixed dummy clock is substituted. */
typedef int (*JNPreparedLocalTimeSource)(void *,uint16_t fields[8]);
int jn_prepared_win32_configure_time_environment(JNPreparedWin32 *,JNPreparedLocalTimeSource,void *);
/* Trusted filesystem-search stage, NOT LoadLibrary/GetModuleHandle. Configure
 * actual guest application/System32 directories before any API invocation.
 * Only ASCII C: paths and simple .dll names are admitted. Call under serialized
 * session ownership, after loaded modules/KnownDLLs/API sets/redirection have
 * been handled by the owner. User directories are empty: Add/SetDllDirectory
 * remain unsupported. A candidate is not a loaded/verified executable image.
 * Read its exact bytes through Files and use normal prepared-image admission;
 * never execute a path merely because this search found it. No native paths. */
typedef struct { char path[JN_FILES_PATH_BYTES];uint32_t file;uint64_t bytes; } JNPreparedDllCandidate;
int jn_prepared_win32_configure_dll_search(JNPreparedWin32 *,const char *application,const char *system32);
/* flags=0 uses SetDefaultDllDirectories; before a successful setter, the
 * standard Windows search is unimplemented and explicitly rejects. Explicit
 * APPLICATION/USER/SYSTEM32/DEFAULT search flags override the process policy.
 * Result is JN_FILES_OK, 126 for no candidate, or a negative unsupported/error
 * status. Output is unchanged unless OK; no file payload is fetched here. */
int jn_prepared_win32_dll_candidate(JNPreparedWin32 *,const char *name,uint32_t flags,JNPreparedDllCandidate *);
int jn_prepared_win32_program(JNPreparedWin32 *,const char *);
/* Snapshot the exact owner-selected raw process launch line before the first
 * guest API call. At most1023 ASCII bytes plus NUL; tab is admitted, other
 * control/non-ASCII bytes reject atomically. Preserve quotes/spacing/arguments
 * verbatim; this setter does not parse/requote or alter CRT argv/cmdline cells.
 * Enables GetCommandLineA and the exact UTF-16 view via GetCommandLineW.
 * Both returned guest strings are process-owned and stable until destruction;
 * applications must not free/modify them. W storage is separately allocated on
 * its first query, read-only to the guest and independent of mutable CRT/A
 * cells. Resource exhaustion remains an explicit unsupported stop. This does
 * not add a Unicode input profile or non-ASCII/code-page conversion. */
int jn_prepared_win32_configure_command_line(JNPreparedWin32 *,const char *);
/* Declare the loaded primary image's virtual Windows path before any guest
 * API call. ASCII C:\ paths up to259 bytes, preserving spelling/case; basename
 * must match the already selected program. No host path is inferred. Enables
 * GetModuleFileNameA/W for NULL/the primary base only. W returns the exact
 * UTF-16 view of that selected ASCII identity; sizes/results use WCHARs.
 * Nonzero buffer sizes use
 * modern Windows NUL-terminated truncation and ERROR_INSUFFICIENT_BUFFER.
 * Unknown/DLL handles, zero-size and non-ASCII/extended paths remain unsupported.
 * This sets loader identity, not a filesystem entry or a loaded dependency. */
int jn_prepared_win32_configure_module_path(JNPreparedWin32 *,const char *);
/* Explicit pre-launch environment block, including exactly two trailing UTF-16
 * zero units. Up to4096 units; ASCII names only, sorted uniquely by folded
 * ASCII name; values are valid UTF-16 and may include '='. Empty is {0,0}.
 * No hidden drive aliases, Unicode names, inherited host values or guessed
 * default. Invalid/late configuration is atomic. GetEnvironmentStringsW returns
 * a separate read-only guest copy with matching FreeEnvironmentStringsW lifetime;
 * invalid releases stop explicitly. It is not a HeapFree/CRT allocation. */
#define JN_PREPARED_ENVIRONMENT_UNITS 4096U
int jn_prepared_win32_configure_environment(JNPreparedWin32 *,const uint16_t *,size_t);
/* GetEnvironmentVariableA queries that snapshot after ANSI page1252 is selected.
 * Bounded ASCII names and nonempty ASCII values only: exact/oversize output,
 * DWORD sizing/short-buffer results and missing-variable error203 are supported.
 * Input/output aliasing snapshots the name first. Empty/non-ASCII values and
 * invalid name/output pointers remain explicit unsupported stops. No host
 * environment is inherited and successful/sizing queries preserve LastError. */
/* Select the virtual process ANSI code page before any API. Currently1252 only;
 * atomic rejection of unknown pages/late changes. No host encoding is used.
 * WideCharToMultiByte supports only ASCII input, flags/default pointers zero,
 * bounded4096-unit exact or -1 terminated lengths, sizing and sufficient output.
 * Other encodings/characters/flags/fallback/short-output modes stop explicitly.
 * No other conversion API or complete1252 mapping is implied. */
int jn_prepared_win32_configure_ansi_code_page(JNPreparedWin32 *,uint32_t);
/* File API filename-mode queries/setters have real shared process state:
 * AreFileApisANSI defaults TRUE; SetFileApisToANSI/SetFileApisToOEM switch it
 * for the primary and registered worker services. This selects filenames,
 * not ACP, console encoding, command line or general conversion behavior.
 * Current filename profiles remain ASCII-only (invariant in either mode);
 * this does not admit extended ANSI/OEM filenames or implement an OEM page. */
/* Trusted pre-API selection, default disabled. Enables only aligned 8-byte
 * reads that start inside a live process-heap requested object and end within
 * its actual rounded backing allocation. This is an explicit bounded memory
 * compatibility policy, not a Windows allocator-layout guarantee. No writes,
 * padding-only starts, freed/CRT/environment/foreign allocations or whole-arena
 * accesses are added; HeapSize and requested lengths remain unchanged. */
int jn_prepared_win32_configure_heap_word_reads(JNPreparedWin32 *,unsigned);
void jn_prepared_win32_destroy(JNPreparedWin32 *);
JNPreparedBackend jn_prepared_win32_backend(JNPreparedWin32 *);
/* Opt-in worker subset: dynamic TLS, NULL-callback FLS, guest IDs, LastError
 * and shared file API filename-mode state, plus serialized write fence and
 * deferred module release only from a live
 * typed runtime callback, plus borrowed loaded-module/export lookup. No
 * graphics/CRT or guest pool scheduling is admitted.
 * The owner remains process-owned and must outlive all workers. */
int jn_prepared_win32_worker_services(JNPreparedWin32 *,JNPreparedWorkerServices *);
/* Trusted linker: resolve only actually callable builtin kernel32 entries. */
int jn_prepared_win32_resolve_import(void *,const char *,const char *,uint64_t *);
/* Builtin CreateEventExW/SetEvent/ResetEvent share immediate waits/CloseHandle
 * with owned semaphores.32 unnamed, non-inheritable events; manual/auto reset,
 * initial signal and bounded explicit access masks. Empty nonzero-timeout and
 * alertable waits stop until a scheduler exists. Naming/security/generic rights
 * are unsupported; handles never expose pointers or revive after close. */
unsigned jn_prepared_win32_critical_count(const JNPreparedWin32 *);
void jn_prepared_win32_hooks(JNPreparedWin32 *,const JNPreparedGDIHooks *);
int jn_prepared_win32_key(JNPreparedWin32 *,unsigned);
int jn_prepared_win32_key_state(JNPreparedWin32 *,unsigned,int);
int jn_prepared_win32_close(JNPreparedWin32 *);
unsigned jn_prepared_win32_frames(const JNPreparedWin32 *);
#endif

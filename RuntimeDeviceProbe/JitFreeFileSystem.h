// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_FILE_SYSTEM_H
#define PC_JIT_FREE_FILE_SYSTEM_H
#include "JitFreeProcessEnvironment.h"
#include "JitFreeGuestMemory.h"
typedef struct PCJitFreeFileSystem PCJitFreeFileSystem;
uc_err pc_jf_files_create(uc_engine *, int, PCJitFreeResult *, PCJitFreeFileSystem **);
// Optional independently owned D: game capability; -1 leaves D: unavailable.
// Both capabilities are duplicated and validated before guest instructions run.
uc_err pc_jf_files_create_with_game_root(uc_engine *, int c_root, int d_root,
    PCJitFreeResult *, PCJitFreeFileSystem **);
void pc_jf_files_destroy(PCJitFreeFileSystem *);
int pc_jf_files_access(const PCJitFreeFileSystem *, uint64_t, size_t, uint32_t);
// Host-only live mapped-section ownership. Same 1/0/-1 contract as PRIVATE
// query_region; no syscall output, guest memory or handle state is mutated.
int pc_jf_files_query_region(const PCJitFreeFileSystem *, uint64_t address,
    PCJitFreeMemoryRegion *, uint64_t *next_base);
// Exact live SEC_IMAGE base and retained backing identity, even after the
// guest closes its section/file handles. fd is a trusted host capability.
int pc_jf_files_image_matches_fd(const PCJitFreeFileSystem *, uint64_t, int);
// Trusted host child loader only: returns an owned read-only regular-file fd
// beneath an already-open C: root. Absolute DOS path, no symlinks/traversal.
// The path is copied UTF-16 data, never a guest pointer; caller closes the fd.
uint32_t pc_jf_files_open_executable_at(int root,const uint16_t *,size_t chars,int *);
uint32_t pc_jf_files_open_executable_at_roots(int c_root,int d_root,
    const uint16_t *,size_t chars,int *);
// 1 when a live file handle was opened with OBJ_INHERIT, 0 when it was not,
// -1 for no such file handle. Metadata for a future process-creation hook only;
// child processes do not inherit file handles through this module.
int pc_jf_files_handle_inheritable(const PCJitFreeFileSystem *, uint64_t handle);
// Diagnostic/test hook: largest host read per NtReadFile chunk. 0 restores the
// 1 MiB default; larger values are clamped to it. Request lengths are unaffected.
void pc_jf_files_set_read_chunk(PCJitFreeFileSystem *, size_t bytes);
// Optional process-wide hook, called before the engine reads a host file range
// (ordinary reads, file-backed section views, PE images), so storage filled on
// demand (cloud-backed game files) can supply those bytes first. It returns 0
// or the NTSTATUS the read then fails with. Set once before engines start; it
// may be called from any engine thread.
typedef uint32_t (*PCJitFreeFileReadHook)(void *context,int fd,uint64_t offset,uint64_t length);
void pc_jf_files_set_read_hook(PCJitFreeFileReadHook hook,void *context);
#ifdef PC_BLINK_OPCODE_HISTOGRAM
// Diagnostic: every PE image view mapped so far (all processes, first 512).
typedef struct { char name[64];uint64_t base,size; } PCJitFreeImageRecord;
unsigned pc_jf_image_records(const PCJitFreeImageRecord **records);
#endif
// IDs and argument counts follow the pinned pure-x64 Wine NTDLL ABI. Unsupported
// syscall IDs return 0; unsupported options return a real failing NTSTATUS.
int pc_jf_files_nt_call(PCJitFreeFileSystem *, uint32_t, const uint64_t[11],
                        PCJitFreeGuestAccess, void *, uint32_t *, uc_err *);
#endif

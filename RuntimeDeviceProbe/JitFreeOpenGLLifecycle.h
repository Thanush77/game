// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_OPENGL_LIFECYCLE_H
#define PC_JIT_FREE_OPENGL_LIFECYCLE_H
#include "JitFreeMetalBridge.h"
#define PC_JF_OPENGL_MODULE_TOKEN UINT64_C(0x50434f474c000001)
typedef struct PCJitFreeOpenGLLifecycle PCJitFreeOpenGLLifecycle;
typedef struct { uint32_t calls,native_calls,unsupported_calls,rejected_pointers,provider_failures; } PCJitFreeOpenGLStats;
// Headless no-context Wine OpenGL lifecycle only. Mirrors process/thread
// initialization and the original null_opengl_funcs glGetError/glGetString.
// Does not create or claim a GL context, driver, pixel format or renderer.
// Guest TEBs get an opaque null-table identity, never native function pointers.
// All other GL/WSI calls are explicitly unsupported.
PCJitFreeOpenGLLifecycle *pc_jf_opengl_create(void);
PCJitFreeOpenGLLifecycle *pc_jf_opengl_create_peer(const PCJitFreeOpenGLLifecycle *);
void pc_jf_opengl_destroy(PCJitFreeOpenGLLifecycle *);
void pc_jf_opengl_stats(const PCJitFreeOpenGLLifecycle *,PCJitFreeOpenGLStats *);
struct PCJitFreeProcess;
int32_t pc_jf_process_opengl_stats(const struct PCJitFreeProcess *,PCJitFreeOpenGLStats *);
int32_t pc_jf_opengl_call(PCJitFreeOpenGLLifecycle *,uint64_t,uint32_t,uint64_t,
    uint64_t current_teb,const PCJitFreeMetalGuestMemory *,uint32_t *);
#endif

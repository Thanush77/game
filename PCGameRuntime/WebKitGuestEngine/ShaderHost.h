// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_WEBKIT_SHADER_HOST_H
#define PC_WEBKIT_SHADER_HOST_H
#include "../../RuntimeDeviceProbe/JitFreeShaderBridge.h"
// One process owns a serialized parser session. JSON carries private copies;
// Windows addresses and opaque IDs never become native pointers. The caller
// must also enforce its shared Metal request sequence before dispatch here.
void *pc_webkit_shader_create(const PCJitFreeMetalProvider *);
char *pc_webkit_shader_handle(void *,const char *);
char *pc_webkit_shader_stats(void *);
// A failed native cleanup keeps *host alive for retry; successful cleanup frees it.
uint32_t pc_webkit_shader_destroy(void **);
// Genuine original iOS parser entries; macOS returns NOT_IMPLEMENTED.
PCJitFreeMetalProvider pc_webkit_shader_parser_provider(void);
#endif

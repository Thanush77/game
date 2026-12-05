// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeWinsockBridge.h"
// The hash-reviewed original Wine Unix object is already linked into the
// signed native runtime. These are native C entry points, not guest PE code.
extern int32_t (*const ws2_32_unix_call_funcs[5])(void *);
static int32_t original_winsock(void *context,uint32_t code,void *arguments,size_t bytes) {
    (void)context;
    const size_t sizes[]={40,32,24,16,48};
    if(code>=5 || bytes!=sizes[code] || !arguments)return (int32_t)0xc000000dU;
    return ws2_32_unix_call_funcs[code](arguments);
}
PCJitFreeWinsockProvider pc_jf_winsock_ios_provider(void) {
    return (PCJitFreeWinsockProvider){NULL,original_winsock};
}

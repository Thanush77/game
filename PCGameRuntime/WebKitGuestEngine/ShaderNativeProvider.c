// SPDX-License-Identifier: GPL-2.0-or-later
#include "ShaderHost.h"
#include <TargetConditionals.h>
#include <stdint.h>
#if TARGET_OS_IOS && defined(PC_WK_ORIGINAL_SHADERS)
extern const void *dxmt_winemetal_unix_call_funcs[];
#endif
static int32_t parser_call(void *context,uint32_t code,void *arguments,size_t bytes) {
    (void)context;
    if(!arguments || bytes!=pc_jf_shader_argument_bytes(code))return (int32_t)UINT32_C(0xc000000d);
    switch(code){case 74:case 75:case 76:case 77:case 78:case 79:case 80:case 88:break;default:return (int32_t)UINT32_C(0xc0000002);}
#if TARGET_OS_IOS && defined(PC_WK_ORIGINAL_SHADERS)
    int32_t (*entry)(void *)=(int32_t (*)(void *))dxmt_winemetal_unix_call_funcs[code];
    return entry?entry(arguments):(int32_t)UINT32_C(0xc0000002);
#else
    return (int32_t)UINT32_C(0xc0000002);
#endif
}
PCJitFreeMetalProvider pc_webkit_shader_parser_provider(void) {
    return (PCJitFreeMetalProvider){NULL,parser_call,NULL};
}

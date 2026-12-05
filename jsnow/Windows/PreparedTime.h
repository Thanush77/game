#ifndef JSNOW_PREPARED_TIME_H
#define JSNOW_PREPARED_TIME_H
#include <stddef.h>
#include <stdint.h>
#ifndef JN_TIME_API
#define JN_TIME_API extern
#endif
#define JN_TIME_MAX_PICTURE 4096U
#define JN_TIME_MAX_OUTPUT 65536U
#define JN_TIME_NOMINUTESORSECONDS 1U
#define JN_TIME_NOSECONDS 2U
#define JN_TIME_NOTIMEMARKER 4U
#define JN_TIME_FORCE24HOURFORMAT 8U
#define JN_TIME_FLAGS UINT32_C(0xc000000f)
/* Native trusted arrays only. Windows SYSTEMTIME order; date members ignored.
 * Row identity is the existing pinned date model (not a shared sort ID).
 * Errors:87 parameters/time range,1004 flags,122 capacity,50 bounded subset.
 * Count includes NUL. Errors leave output/count unchanged. Capacity0 ignores
 * output. Native picture/output overlap is rejected; guest adapter copies first. */
JN_TIME_API unsigned jn_time_valid(const uint16_t fields[8]);
JN_TIME_API unsigned jn_time_format(unsigned row,uint32_t flags,const uint16_t fields[8],
    const uint16_t *picture,size_t units,uint16_t *output,size_t capacity,size_t *required);
#endif

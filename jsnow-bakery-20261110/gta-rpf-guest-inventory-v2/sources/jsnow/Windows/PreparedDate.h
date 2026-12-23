#ifndef JSNOW_PREPARED_DATE_H
#define JSNOW_PREPARED_DATE_H
#include <stddef.h>
#include <stdint.h>
#ifndef JN_DATE_API
#define JN_DATE_API extern
#endif
#define JN_DATE_MAX_PICTURE 4096U
#define JN_DATE_MAX_OUTPUT 65536U
#define JN_DATE_SHORTDATE 1U
#define JN_DATE_LONGDATE 2U
#define JN_DATE_ALT_CALENDAR 4U
#define JN_DATE_YEARMONTH 8U
#define JN_DATE_LTRREADING 0x10U
#define JN_DATE_RTLREADING 0x20U
#define JN_DATE_AUTOLAYOUT 0x40U
#define JN_DATE_MONTHDAY 0x80U
#define JN_DATE_FLAGS UINT32_C(0xc00000ff)
/* Trusted native callers supply actual bounded arrays, not guest pointers.
 * Errors: 87 parameter,1004 flags,122 capacity,50 explicit unsupported subset.
 * Output and required count remain unchanged on any error. */
JN_DATE_API int jn_date_locale(const char *,unsigned *row);
JN_DATE_API unsigned jn_date_weekday(const uint16_t fields[8],unsigned *sunday_zero);
JN_DATE_API unsigned jn_date_format(unsigned row,uint32_t flags,const uint16_t fields[8],
    const uint16_t *picture,size_t units,uint16_t *output,size_t capacity,size_t *required);
#endif

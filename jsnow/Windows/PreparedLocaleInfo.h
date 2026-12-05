#ifndef JSNOW_PREPARED_LOCALE_INFO_H
#define JSNOW_PREPARED_LOCALE_INFO_H
#include <stddef.h>
#include <stdint.h>
#ifndef JN_LOCALE_INFO_API
#define JN_LOCALE_INFO_API extern
#endif
#define JN_LI_NOUSEROVERRIDE UINT32_C(0x80000000)
#define JN_LI_RETURN_NUMBER UINT32_C(0x20000000)
#define JN_LI_USE_CP_ACP UINT32_C(0x40000000)
#define JN_LI_GENITIVE UINT32_C(0x10000000)
#define JN_LI_MAX_UNITS 512U
/* One deliberate selector table, bound to the real Windows SDK by the PE fixture.
 * field indexes belong to the generator; preference fields require NOUSEROVERRIDE.
 * No UI-localized names, registry/user overrides, calendars or sort-name aliases. */
#define JN_LI_TEXT_SELECTORS(X) \
 X(SNAME,0x5c,0,0) X(SPARENT,0x6d,1,0) \
 X(SISO639LANGNAME,0x59,2,0) X(SISO3166CTRYNAME,0x5a,3,0) \
 X(SENGLISHLANGUAGENAME,0x1001,4,0) X(SNATIVELANGUAGENAME,0x04,5,0) \
 X(SENGLISHCOUNTRYNAME,0x1002,6,0) X(SNATIVECOUNTRYNAME,0x08,7,0) \
 X(SENGLISHDISPLAYNAME,0x72,8,0) X(SNATIVEDISPLAYNAME,0x73,9,0) \
 X(SABBREVLANGNAME,0x03,10,0) X(SABBREVCTRYNAME,0x07,11,0) \
 X(SDECIMAL,0x0e,12,1) X(STHOUSAND,0x0f,13,1) X(SCURRENCY,0x14,14,1) \
 X(SPOSITIVESIGN,0x50,15,1) X(SNEGATIVESIGN,0x51,16,1) \
 X(SSCRIPTS,0x6c,17,0) X(SLIST,0x0c,18,1)
#define JN_LI_NUMBER_SELECTORS(X) \
 X(ILANGUAGE,0x01,0,0) X(IDEFAULTLANGUAGE,0x09,1,0) \
 X(ICOUNTRY,0x05,2,1) X(IDEFAULTCOUNTRY,0x0a,2,0) \
 X(IDEFAULTANSICODEPAGE,0x1004,3,0) X(IDEFAULTCODEPAGE,0x0b,4,0) \
 X(IDEFAULTMACCODEPAGE,0x1011,5,0) X(IDEFAULTEBCDICCODEPAGE,0x1012,6,0) \
 X(IDIGITS,0x11,7,1) X(ICURRDIGITS,0x19,8,1) X(IMEASURE,0x0d,9,1) \
 X(ILZERO,0x12,10,1) X(INEUTRAL,0x71,11,0) \
 X(IFIRSTDAYOFWEEK,0x100c,12,1) X(IFIRSTWEEKOFYEAR,0x100d,13,1) \
 X(IREADINGLAYOUT,0x70,14,0) X(IGEOID,0x5b,15,0)
#define JN_LI_FONTSIGNATURE 0x58U
/* Native-only checked materialization. Errors:87 invalid row/pointer,1004 flags,
 * 122 short buffer,50 unsupported selector/preferences/genitive request.
 * Counts are WCHAR units. Output/count untouched on error. Capacity0 is a query.
 * row identity is the existing immutable date-row index (not a sort ID/LCID). */
JN_LOCALE_INFO_API unsigned jn_locale_info(unsigned row,uint32_t type,uint16_t *output,
    size_t capacity,size_t *required);
#endif

#ifndef JSNOW_PREPARED_COLLATION_H
#define JSNOW_PREPARED_COLLATION_H
#include <stddef.h>
#include <stdint.h>
#ifndef JN_COLLATION_API
#define JN_COLLATION_API extern
#endif
/* Pinned, immutable NLS model. No host locale API or file access. Native owner
 * chooses defaults separately; NULL is not a locale name here. */
#define JN_COLLATION_MAX_UNITS 65536U
#define JN_COLLATION_FLAGS UINT32_C(0x0803103f)
#define JN_COLLATION_VERSION UINT32_C(0x60305)
JN_COLLATION_API int jn_collation_locale(const char *name,unsigned *sort);
/* On failure output is unchanged: 87 invalid input,1004 flags,8 allocation,
 * 50 unsupported length/workspace. Success supplies CSTR 1/2/3. */
JN_COLLATION_API unsigned jn_collation_compare(unsigned sort,uint32_t flags,const uint16_t *a,size_t na,
                              const uint16_t *b,size_t nb,int *output);
#endif

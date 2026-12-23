#ifndef JSNOW_PREPARED_CASING_H
#define JSNOW_PREPARED_CASING_H
#include <stddef.h>
#include <stdint.h>
#ifndef JN_CASING_API
#define JN_CASING_API extern
#endif
#define JN_CASING_MAX_UNITS 65536U
#define JN_CASING_SUPPORTED_FLAGS UINT32_C(0x01000b00)
/* Immutable pinned NLS model; sort indices are the existing collation GUID
 * indices. Implements upper/lower, optional linguistic casing and byte reversal.
 * UTF-16 lengths are explicit, including any NUL supplied by the caller.
 * Other transformations stop unsupported; this is not Unicode full case-fold.
 * Query with capacity zero ignores output. A write requires non-overlapping
 * source/output; the guest adapter snapshots input to support in-place calls.
 * On any failure output and *required remain unchanged. Errors:87invalid,
 * 1004invalid flags,50unsupported/limit/overlap,122short buffer. No allocation,
 * host locale, file access or mutable cache in this core. */
JN_CASING_API unsigned jn_casing_flags(uint32_t flags);
JN_CASING_API unsigned jn_casing_transform(unsigned sort_index,uint32_t flags,
    const uint16_t *source,size_t units,uint16_t *output,size_t capacity,size_t *required);
#endif

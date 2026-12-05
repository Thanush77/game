/* SPDX-License-Identifier: LGPL-2.1-or-later */
#ifndef PC_WINE_IOS_PAGE_RANGE_H
#define PC_WINE_IOS_PAGE_RANGE_H
#include <stdint.h>
#include <stddef.h>

/* Darwin mincore returns one byte per page intersecting the address range,
 * including partial first/last pages. Reject overflowing rounded ranges. */
static inline int pc_wine_page_span(uintptr_t address, size_t length,
    size_t page_size, uintptr_t *base, size_t *span, size_t *pages)
{
    if (!length || !page_size || (page_size & (page_size - 1)) ||
        length > UINTPTR_MAX - address) return 0;
    uintptr_t mask = page_size - 1;
    uintptr_t end = address + length;
    if (end > UINTPTR_MAX - mask) return 0;
    end = (end + mask) & ~mask;
    *base = address & ~mask;
    *span = end - *base;
    *pages = *span / page_size;
    return 1;
}
#endif

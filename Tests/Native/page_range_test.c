#include "WineIOSPageRange.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    uintptr_t base;
    size_t span, pages;
    assert(pc_wine_page_span(0x7c0e001000ull, 0x1000000, 16384, &base, &span, &pages));
    assert(base == 0x7c0e000000ull && span == 0x1004000 && pages == 1025);
    /* Model Darwin's vector write for the observed unaligned callret range.
     * With the old 1024-byte vector ASan reports a stack-buffer overflow. */
#ifdef REPRODUCE_OLD_BUFFER
    char vector[1024];
#else
    char vector[1025];
#endif
    memset(vector, 1, pages);
    assert(vector[pages - 1] == 1);
    assert(pc_wine_page_span(0x7c0e000000ull, 0x1000000, 16384, &base, &span, &pages));
    assert(pages == 1024 && span == 0x1000000);
    assert(pc_wine_page_span(0x4001, 16383, 16384, &base, &span, &pages));
    assert(base == 0x4000 && span == 16384 && pages == 1);
    assert(pc_wine_page_span(0x4001, 16384, 16384, &base, &span, &pages));
    assert(pages == 2);
    assert(pc_wine_page_span(0x1001, 4096, 4096, &base, &span, &pages));
    assert(pages == 2);
    assert(!pc_wine_page_span(0, 0, 16384, &base, &span, &pages));
    assert(!pc_wine_page_span(0, 1, 0, &base, &span, &pages));
    assert(!pc_wine_page_span(0, 1, 3, &base, &span, &pages));
    assert(!pc_wine_page_span(UINTPTR_MAX - 10, 20, 16384, &base, &span, &pages));
    assert(!pc_wine_page_span(UINTPTR_MAX - 10, 1, 16384, &base, &span, &pages));
    puts("PASS: unaligned 16MiB range, aligned/partial pages, invalid sizes, overflow; ASan clean");
}

#include "WineIOSCooperativeContext.h"
#include <stdatomic.h>
#include <stdlib.h>

/* Only wineserver publishes. The target threads consume independently.
 * No allocation or locks on either the stopped-thread or exception path. */
static _Atomic(uintptr_t) pending[256];
_Static_assert(ATOMIC_POINTER_LOCK_FREE == 2, "context requests must be lock free");

int pc_wine_cooperative_context_enabled(void)
{
    const char *value = getenv("PC_WINE_COOPERATIVE_CONTEXT");
    return value && value[0] == '1' && !value[1];
}

int pc_wine_context_publish(uintptr_t teb)
{
    if (!teb) return 0;
    for (unsigned i = 0; i < 256; ++i)
        if (atomic_load_explicit(&pending[i], memory_order_acquire) == teb) return 1;
    for (unsigned i = 0; i < 256; ++i) {
        uintptr_t empty = 0;
        if (atomic_compare_exchange_strong_explicit(&pending[i], &empty, teb,
                memory_order_release, memory_order_relaxed)) return 1;
    }
    return 0;
}

int pc_wine_context_claim(uintptr_t teb)
{
    if (!teb) return 0;
    for (unsigned i = 0; i < 256; ++i) {
        uintptr_t expected = teb;
        if (atomic_compare_exchange_strong_explicit(&pending[i], &expected, 0,
                memory_order_acq_rel, memory_order_relaxed)) return 1;
    }
    return 0;
}

void pc_wine_context_cancel(uintptr_t teb)
{
    (void)pc_wine_context_claim(teb);
}

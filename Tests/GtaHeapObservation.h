/* Offline, post-stop diagnostics only. Never a guest memory-access service. */
#ifndef JSNOW_GTA_HEAP_OBSERVATION_H
#define JSNOW_GTA_HEAP_OBSERVATION_H
#include "PreparedWin32.h"
enum { JN_HEAP_OBSERVATION_ROWS=256, JN_HEAP_OBSERVATION_RANGES=6, JN_HEAP_OBSERVATION_BYTES=128 };
typedef struct {
    uint64_t address,capacity,requested;
    uint32_t active,kind;
} JNHeapObservedAllocation;
typedef struct {
    uint64_t address;
    uint32_t raw_bytes,guest_read1,guest_read8,guest_read32;
    uint8_t raw[JN_HEAP_OBSERVATION_BYTES];
} JNHeapObservedRange;
typedef struct {
    uint64_t heap_end;
    uint32_t allocations,ranges,owner_unchanged;
    JNHeapObservedAllocation allocation[JN_HEAP_OBSERVATION_ROWS];
    JNHeapObservedRange range[JN_HEAP_OBSERVATION_RANGES];
} JNHeapObservation;
/* Copies only guest addresses, allocation metadata and explicitly bounded raw
 * private arena windows after execution stops. Raw bytes can include padding;
 * guest-read admission is recorded separately and is never broadened. Host
 * pointers/process secrets are not output. Output changes only on success;
 * the owner and its entire backing heap remain unchanged. */
int jn_gta_heap_snapshot(JNPreparedWin32 *,const uint64_t *,size_t,JNHeapObservation *);
int jn_gta_heap_write(JNPreparedWin32 *,const uint64_t *,size_t,const char *);
#endif

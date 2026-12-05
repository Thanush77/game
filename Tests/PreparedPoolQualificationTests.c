// SPDX-License-Identifier: GPL-2.0-or-later
#include "PreparedPoolQualification.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned tests;
// Mach-O's Intel linker caps BSS alignment at 4 KiB. Align within owned
// storage at runtime so these validation tests still use real 16-KiB bounds.
static uint8_t rwStorage[2 * PC_PP_PAGE_BYTES], rxStorage[2 * PC_PP_PAGE_BYTES];
static uint8_t *rwBytes, *rxBytes;
static uint8_t originalRW[PC_PP_PAGE_BYTES];
static uint8_t originalRX[PC_PP_PAGE_BYTES];

static void check(const char *name, int passed) {
    if (!passed) {
        fprintf(stderr, "FAILED: %s\n", name);
        exit(1);
    }
    tests++;
}

static PCPreparedPoolRequest request(void) {
    PCPreparedPoolRequest value = {0};
    value.rw = rwBytes;
    value.rx = rxBytes;
    value.rwLength = PC_PP_PAGE_BYTES;
    value.rxLength = PC_PP_PAGE_BYTES;
    value.poolBytes = PC_PP_PAGE_BYTES;
    value.pageBytes = PC_PP_PAGE_BYTES;
    value.expectedPages = 1;
    value.debuggerDetached = 1;
    value.isolatedOwnedEmptyPool = 1;
    return value;
}

static void rejected(const char *name, PCPreparedPoolRequest value,
                     PCPreparedPoolValidation reason) {
    const PCPreparedPoolResult result = pc_prepared_pool_qualify(value);
    check(name, result.schemaVersion == 1 &&
          result.status == PC_PP_STATUS_INVALID_REQUEST && result.validation == reason &&
          result.passed == 0 && result.pageCount == 0 && result.pageWrites == 0 &&
          result.writtenBytes == 0 && result.pagesReturning42 == 0 &&
          result.pagesReturning43 == 0 && result.checksum == 0 &&
          result.expectedChecksum == 0 && result.failedPass == 0 &&
          result.failedPage == UINT32_MAX && result.actualReturnValue == 0 &&
          result.gtaTested == 0 && result.independentStartupTested == 0 &&
          memcmp(rwBytes, originalRW, PC_PP_PAGE_BYTES) == 0 &&
          memcmp(rxBytes, originalRX, PC_PP_PAGE_BYTES) == 0);
}

int main(void) {
    rwBytes = (uint8_t *)(((uintptr_t)rwStorage + PC_PP_PAGE_BYTES - 1) & ~(uintptr_t)(PC_PP_PAGE_BYTES - 1));
    rxBytes = (uint8_t *)(((uintptr_t)rxStorage + PC_PP_PAGE_BYTES - 1) & ~(uintptr_t)(PC_PP_PAGE_BYTES - 1));
    memset(rwBytes, 0xa5, PC_PP_PAGE_BYTES);
    memset(rxBytes, 0x5a, PC_PP_PAGE_BYTES);
    memcpy(originalRW, rwBytes, PC_PP_PAGE_BYTES);
    memcpy(originalRX, rxBytes, PC_PP_PAGE_BYTES);
    PCPreparedPoolRequest value = request();
    check("one page structurally accepted without mapping access",
          pc_prepared_pool_validate(value) == PC_PP_VALIDATION_OK);

#define REJECT(name, field, replacement, reason) do { \
    value = request(); value.field = replacement; rejected(name, value, reason); \
} while (0)
    REJECT("null RW", rw, NULL, PC_PP_INVALID_NULL_ALIAS);
    REJECT("null RX", rx, NULL, PC_PP_INVALID_NULL_ALIAS);
    REJECT("zero page size", pageBytes, 0, PC_PP_INVALID_PAGE_SIZE);
    REJECT("host 4-KiB pages cannot substitute for iPhone pages", pageBytes, 4096,
           PC_PP_INVALID_PAGE_SIZE);
    REJECT("larger page size", pageBytes, 32768, PC_PP_INVALID_PAGE_SIZE);
    REJECT("zero pool", poolBytes, 0, PC_PP_INVALID_POOL_SIZE);
    REJECT("pool below one page", poolBytes, PC_PP_PAGE_BYTES - 1, PC_PP_INVALID_POOL_SIZE);
    REJECT("partial final page", poolBytes, PC_PP_PAGE_BYTES + 4, PC_PP_INVALID_POOL_SIZE);
    REJECT("pool above cap", poolBytes, (size_t)PC_PP_MAX_POOL_BYTES + PC_PP_PAGE_BYTES,
           PC_PP_INVALID_POOL_SIZE);
    REJECT("size overflow candidate", poolBytes, SIZE_MAX, PC_PP_INVALID_POOL_SIZE);
    REJECT("short RW view", rwLength, PC_PP_PAGE_BYTES - 1, PC_PP_INVALID_VIEW_LENGTH);
    REJECT("long RX view", rxLength, 2 * PC_PP_PAGE_BYTES, PC_PP_INVALID_VIEW_LENGTH);
    REJECT("misaligned RW", rw, rwBytes + 4, PC_PP_INVALID_ALIGNMENT);
    REJECT("misaligned RX", rx, rxBytes + 4, PC_PP_INVALID_ALIGNMENT);
    REJECT("same pointer is not a distinct alias", rx, rwBytes,
           PC_PP_INVALID_OVERLAPPING_ALIASES);
    REJECT("zero expected pages", expectedPages, 0, PC_PP_INVALID_PAGE_COUNT);
    REJECT("wrong expected pages", expectedPages, 2, PC_PP_INVALID_PAGE_COUNT);
    REJECT("debugger still attached", debuggerDetached, 0, PC_PP_INVALID_DETACH_ASSERTION);
    REJECT("detach must be an explicit true assertion", debuggerDetached, 2,
           PC_PP_INVALID_DETACH_ASSERTION);
    REJECT("running or shared pool is forbidden", isolatedOwnedEmptyPool, 0,
           PC_PP_INVALID_OWNERSHIP_ASSERTION);
    REJECT("ownership must be an explicit true assertion", isolatedOwnedEmptyPool, 2,
           PC_PP_INVALID_OWNERSHIP_ASSERTION);
    REJECT("RX end address overflow", rx,
           (const void *)(UINTPTR_MAX & ~(uintptr_t)(PC_PP_PAGE_BYTES - 1)),
           PC_PP_INVALID_ADDRESS_RANGE);
    REJECT("RW end address overflow", rw,
           (void *)(UINTPTR_MAX & ~(uintptr_t)(PC_PP_PAGE_BYTES - 1)),
           PC_PP_INVALID_ADDRESS_RANGE);
#undef REJECT

    value = request();
    value.rw = (void *)(uintptr_t)0x10000000;
    value.rx = (const void *)(uintptr_t)0x10004000;
    value.poolBytes = value.rwLength = value.rxLength = 2 * PC_PP_PAGE_BYTES;
    value.expectedPages = 2;
    rejected("partially overlapping views", value, PC_PP_INVALID_OVERLAPPING_ALIASES);

    value.rw = (void *)(uintptr_t)0x10000000;
    value.rx = (const void *)(uintptr_t)0x80000000;
    value.poolBytes = value.rwLength = value.rxLength = PC_PP_MAX_POOL_BYTES;
    value.expectedPages = PC_PP_MAX_POOL_BYTES / PC_PP_PAGE_BYTES;
    check("512-MiB cap structurally accepted without accessing fake addresses",
          pc_prepared_pool_validate(value) == PC_PP_VALIDATION_OK);

    uint8_t encoded[16];
    memset(encoded, 0xaa, sizeof(encoded));
    const uint8_t code42[8] = {0x40, 0x05, 0x80, 0x52, 0xc0, 0x03, 0x5f, 0xd6};
    const uint8_t code43[8] = {0x60, 0x05, 0x80, 0x52, 0xc0, 0x03, 0x5f, 0xd6};
    check("original MOV W0 42 and RET encode correctly",
          pc_prepared_pool_encode_return(42, encoded + 4, 8) == 1 &&
          memcmp(encoded + 4, code42, sizeof(code42)) == 0 &&
          encoded[0] == 0xaa && encoded[3] == 0xaa &&
          encoded[12] == 0xaa && encoded[15] == 0xaa);
    check("original rewrite MOV W0 43 and RET encode correctly",
          pc_prepared_pool_encode_return(43, encoded + 4, 8) == 1 &&
          memcmp(encoded + 4, code43, sizeof(code43)) == 0);
    uint8_t previous[sizeof(encoded)];
    memcpy(previous, encoded, sizeof(encoded));
    check("unsupported return value does not write",
          pc_prepared_pool_encode_return(44, encoded + 4, 8) == 0 &&
          memcmp(encoded, previous, sizeof(encoded)) == 0);
    check("short encoding output does not write",
          pc_prepared_pool_encode_return(42, encoded + 4, 7) == 0 &&
          memcmp(encoded, previous, sizeof(encoded)) == 0);
    check("long encoding output does not write",
          pc_prepared_pool_encode_return(42, encoded + 4, 9) == 0 &&
          memcmp(encoded, previous, sizeof(encoded)) == 0);
    check("null encoding output is rejected",
          pc_prepared_pool_encode_return(42, NULL, 8) == 0);

    /* Never execute either of these host data arrays, including on ARM Macs. */
    if (!pc_prepared_pool_architecture_supported()) {
        const PCPreparedPoolResult result = pc_prepared_pool_qualify(request());
        check("non-ARM qualification is unsupported and never writes or executes",
              result.status == PC_PP_STATUS_UNSUPPORTED_ARCHITECTURE &&
              result.validation == PC_PP_VALIDATION_OK && result.passed == 0 &&
              result.pageCount == 1 && result.expectedChecksum == 85 &&
              result.pageWrites == 0 && result.writtenBytes == 0 &&
              result.pagesReturning42 == 0 && result.pagesReturning43 == 0 &&
              result.checksum == 0 && result.gtaTested == 0 &&
              result.independentStartupTested == 0 &&
              memcmp(rwBytes, originalRW, PC_PP_PAGE_BYTES) == 0 &&
              memcmp(rxBytes, originalRX, PC_PP_PAGE_BYTES) == 0);
    }
    printf("{\"workload\":\"prepared-pool-host-validation\",\"passed\":true,"
           "\"testCases\":%u,\"arm64PoolExecution\":false,\"gtaTested\":false,"
           "\"independentStartupTested\":false}\n", tests);
    return 0;
}

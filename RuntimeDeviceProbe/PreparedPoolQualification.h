// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_PREPARED_POOL_QUALIFICATION_H
#define PC_PREPARED_POOL_QUALIFICATION_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

enum {
    PC_PP_PAGE_BYTES = 16384,
    PC_PP_MAX_POOL_BYTES = 512 * 1024 * 1024,
    PC_PP_CODE_OFFSET = 64,
    PC_PP_CODE_BYTES = 8
};

typedef enum {
    PC_PP_STATUS_PASSED = 0,
    PC_PP_STATUS_INVALID_REQUEST = 1,
    PC_PP_STATUS_UNSUPPORTED_ARCHITECTURE = 2,
    PC_PP_STATUS_ALIAS_MISMATCH = 3,
    PC_PP_STATUS_WRONG_RETURN_VALUE = 4
} PCPreparedPoolStatus;

typedef enum {
    PC_PP_VALIDATION_OK = 0,
    PC_PP_INVALID_NULL_ALIAS = 1,
    PC_PP_INVALID_PAGE_SIZE = 2,
    PC_PP_INVALID_POOL_SIZE = 3,
    PC_PP_INVALID_VIEW_LENGTH = 4,
    PC_PP_INVALID_ALIGNMENT = 5,
    PC_PP_INVALID_ADDRESS_RANGE = 6,
    PC_PP_INVALID_OVERLAPPING_ALIASES = 7,
    PC_PP_INVALID_PAGE_COUNT = 8,
    PC_PP_INVALID_DETACH_ASSERTION = 9,
    PC_PP_INVALID_OWNERSHIP_ASSERTION = 10
} PCPreparedPoolValidation;

typedef struct {
    void *rw;
    const void *rx;
    size_t rwLength;
    size_t rxLength;
    size_t poolBytes;
    size_t pageBytes;
    uint32_t expectedPages;
    uint32_t debuggerDetached;
    uint32_t isolatedOwnedEmptyPool;
} PCPreparedPoolRequest;

typedef struct {
    uint32_t schemaVersion;
    PCPreparedPoolStatus status;
    PCPreparedPoolValidation validation;
    uint32_t passed;
    uint32_t pageCount;
    uint32_t codeOffset;
    uint32_t pageWrites;
    uint32_t pagesReturning42;
    uint32_t pagesReturning43;
    uint32_t failedPass; /* 1 = return 42; 2 = rewrite and return 43; 0 = none. */
    uint32_t failedPage; /* UINT32_MAX when no page failed. */
    uint32_t actualReturnValue;
    uint64_t writtenBytes;
    uint64_t checksum; /* Sum of actual return values from all executed pages. */
    uint64_t expectedChecksum; /* pageCount * (42 + 43). */
    size_t poolBytes;
    size_t pageBytes;
    uint32_t gtaTested; /* Always zero: this is an original ARM64 fixture. */
    uint32_t independentStartupTested; /* Always zero: preparation is external. */
} PCPreparedPoolResult;

/* Pure structural validation: never reads or writes either mapping. */
PCPreparedPoolValidation pc_prepared_pool_validate(PCPreparedPoolRequest request);

/* Returns 1 for little-endian ARM64, 0 elsewhere. No mapping access. */
int pc_prepared_pool_architecture_supported(void);

/* Original MOV W0,#42|43; RET encoding, usable in non-executing host tests.
 * Returns 1 on success. Unsupported values, NULL or lengths other than eight
 * return 0 without writing any output bytes.
 */
int pc_prepared_pool_encode_return(uint32_t value, uint8_t *bytes, size_t length);

/* Caller MUST supply its own isolated, empty, externally prepared RW/RX pool.
 * Never call this with the running Wine/FEX pool or any native code/data view.
 * Both view lengths must exactly equal poolBytes; aliases must not overlap.
 * Caller must verify debugger detach immediately before this synchronous call,
 * assert both flags as 1, keep the mappings alive and exclude concurrent users.
 * Those assertions are obligations, not independent debugger/ownership proof.
 *
 * On supported ARM64, writes eight original instruction bytes at offset 64 of
 * every 16-KiB page, flushes caches through public platform/compiler APIs,
 * verifies alias readback and executes every page. It repeats with return 43.
 * A write or execution fault remains a real process fault; no signal handlers
 * hide it. The physical runner must retain its pre-execution stage externally.
 * Invalid requests and unsupported architectures do not access either alias.
 * The result is only prepared-page qualification, never GTA/no-Mac startup.
 */
PCPreparedPoolResult pc_prepared_pool_qualify(PCPreparedPoolRequest request);

#ifdef __cplusplus
}
#endif
#endif

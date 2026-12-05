// SPDX-License-Identifier: GPL-2.0-or-later
#include "PreparedPoolQualification.h"

#include <string.h>

#if (defined(__aarch64__) || defined(__arm64__)) && !defined(__AARCH64EB__)
#define PC_PP_ARM64 1
#else
#define PC_PP_ARM64 0
#endif

#if PC_PP_ARM64 && defined(__APPLE__)
#include <libkern/OSCacheControl.h>
#if defined(__arm64e__)
#include <ptrauth.h>
#endif
#endif

PCPreparedPoolValidation pc_prepared_pool_validate(PCPreparedPoolRequest request) {
    if (!request.rw || !request.rx) return PC_PP_INVALID_NULL_ALIAS;
    if (request.pageBytes != PC_PP_PAGE_BYTES) return PC_PP_INVALID_PAGE_SIZE;
    if (request.poolBytes < PC_PP_PAGE_BYTES ||
        request.poolBytes > PC_PP_MAX_POOL_BYTES ||
        request.poolBytes % PC_PP_PAGE_BYTES != 0) return PC_PP_INVALID_POOL_SIZE;
    if (request.rwLength != request.poolBytes ||
        request.rxLength != request.poolBytes) return PC_PP_INVALID_VIEW_LENGTH;

    const uintptr_t rw = (uintptr_t)request.rw;
    const uintptr_t rx = (uintptr_t)request.rx;
    if (rw % PC_PP_PAGE_BYTES != 0 || rx % PC_PP_PAGE_BYTES != 0)
        return PC_PP_INVALID_ALIGNMENT;
    if (request.poolBytes > UINTPTR_MAX - rw ||
        request.poolBytes > UINTPTR_MAX - rx) return PC_PP_INVALID_ADDRESS_RANGE;
    if (rw < rx + request.poolBytes && rx < rw + request.poolBytes)
        return PC_PP_INVALID_OVERLAPPING_ALIASES;
    if (request.expectedPages != request.poolBytes / PC_PP_PAGE_BYTES)
        return PC_PP_INVALID_PAGE_COUNT;
    if (request.debuggerDetached != 1) return PC_PP_INVALID_DETACH_ASSERTION;
    if (request.isolatedOwnedEmptyPool != 1) return PC_PP_INVALID_OWNERSHIP_ASSERTION;
    return PC_PP_VALIDATION_OK;
}

int pc_prepared_pool_architecture_supported(void) {
    return PC_PP_ARM64;
}

int pc_prepared_pool_encode_return(uint32_t value, uint8_t *bytes, size_t length) {
    if (!bytes || length != PC_PP_CODE_BYTES || (value != 42 && value != 43)) return 0;
    const uint32_t words[2] = { UINT32_C(0x52800000) | (value << 5), UINT32_C(0xd65f03c0) };
    for (size_t instruction = 0; instruction < 2; instruction++) {
        for (size_t byte = 0; byte < 4; byte++) {
            bytes[instruction * 4 + byte] = (uint8_t)(words[instruction] >> (byte * 8));
        }
    }
    return 1;
}

#if PC_PP_ARM64
static void flush_code(void *rw, const void *rx) {
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
#if defined(__APPLE__)
    sys_dcache_flush(rw, PC_PP_CODE_BYTES);
    sys_icache_invalidate((void *)rx, PC_PP_CODE_BYTES);
#else
    __builtin___clear_cache((char *)rw, (char *)rw + PC_PP_CODE_BYTES);
    __builtin___clear_cache((char *)rx, (char *)rx + PC_PP_CODE_BYTES);
#endif
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
}

static uint32_t execute_code(const void *rx) {
    typedef uint32_t (*Entry)(void);
#if defined(__APPLE__) && defined(__arm64e__)
    void *signedAddress = ptrauth_sign_unauthenticated((void *)rx,
                                                     ptrauth_key_function_pointer, 0);
    Entry entry;
    _Static_assert(sizeof(entry) == sizeof(signedAddress), "ARM64 function pointer size");
    memcpy(&entry, &signedAddress, sizeof(entry));
#else
    Entry entry = (Entry)(uintptr_t)rx;
#endif
    return entry();
}
#endif

PCPreparedPoolResult pc_prepared_pool_qualify(PCPreparedPoolRequest request) {
    PCPreparedPoolResult result = {0};
    result.schemaVersion = 1;
    result.status = PC_PP_STATUS_INVALID_REQUEST;
    result.codeOffset = PC_PP_CODE_OFFSET;
    result.failedPage = UINT32_MAX;
    result.poolBytes = request.poolBytes;
    result.pageBytes = request.pageBytes;
    result.validation = pc_prepared_pool_validate(request);
    if (result.validation != PC_PP_VALIDATION_OK) return result;

    result.pageCount = request.expectedPages;
    result.expectedChecksum = (uint64_t)result.pageCount * 85;
#if !PC_PP_ARM64
    result.status = PC_PP_STATUS_UNSUPPORTED_ARCHITECTURE;
    return result;
#else
    for (uint32_t pass = 1; pass <= 2; pass++) {
        const uint32_t expected = pass == 1 ? 42 : 43;
        uint8_t code[PC_PP_CODE_BYTES];
        (void)pc_prepared_pool_encode_return(expected, code, sizeof(code));

        for (uint32_t page = 0; page < result.pageCount; page++) {
            const size_t offset = (size_t)page * PC_PP_PAGE_BYTES + PC_PP_CODE_OFFSET;
            void *rw = (uint8_t *)request.rw + offset;
            const void *rx = (const uint8_t *)request.rx + offset;
            memcpy(rw, code, sizeof(code));
            result.pageWrites++;
            result.writtenBytes += sizeof(code);
            flush_code(rw, rx);
        }

        for (uint32_t page = 0; page < result.pageCount; page++) {
            const size_t offset = (size_t)page * PC_PP_PAGE_BYTES + PC_PP_CODE_OFFSET;
            const void *rx = (const uint8_t *)request.rx + offset;
            if (memcmp(rx, code, sizeof(code)) != 0) {
                result.status = PC_PP_STATUS_ALIAS_MISMATCH;
                result.failedPass = pass;
                result.failedPage = page;
                return result;
            }
            const uint32_t actual = execute_code(rx);
            result.checksum += actual;
            if (actual != expected) {
                result.status = PC_PP_STATUS_WRONG_RETURN_VALUE;
                result.failedPass = pass;
                result.failedPage = page;
                result.actualReturnValue = actual;
                return result;
            }
            if (pass == 1) result.pagesReturning42++;
            else result.pagesReturning43++;
        }
    }
    result.status = PC_PP_STATUS_PASSED;
    result.passed = 1;
    return result;
#endif
}

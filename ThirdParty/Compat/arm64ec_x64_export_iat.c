/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Original replacement for the missing Madeira Wine loader helper.
 * Input is a readable, PE-mapped image, not a file-layout buffer. This is
 * an import-slot classifier, not a substitute for Wine's image validation.
 * Only direct exported x64 FF 25 disp32 thunks are recognized. The CHPE
 * code map must explicitly cover the whole instruction as AMD64 code.
 */
#include <stddef.h>
#include <stdint.h>

static int ec_iat_span(size_t image_size, size_t rva, size_t count, size_t width)
{
    return rva <= image_size && count <= (image_size - rva) / width;
}

static uint32_t ec_iat_u32(const unsigned char *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static int ec_iat_x64_instruction(const unsigned char *map, size_t count, uint32_t rva)
{
    size_t lo = 0, hi = count;
    while (lo < hi)
    {
        size_t mid = lo + (hi - lo) / 2;
        uint32_t encoded = ec_iat_u32(map + mid * 8);
        uint32_t start = encoded & ~UINT32_C(3);
        uint32_t length = ec_iat_u32(map + mid * 8 + 4);
        if (rva < start) hi = mid;
        else if (rva - start >= length) lo = mid + 1;
        else return (encoded & 3) == 2 && length - (rva - start) >= 6;
    }
    return 0;
}

static int arm64ec_iat_slot_is_x64_export(const void *module, size_t image_size,
        size_t slot_rva, size_t export_rva, size_t export_size,
        size_t map_rva, size_t map_count)
{
    const unsigned char *image = module, *map;
    uint32_t functions, function_count;
    size_t i;
    uint64_t previous_end = 0;

    if (!image || image_size > UINT32_MAX || !export_rva || export_size < 40 ||
        !map_rva || !map_count || !ec_iat_span(image_size, slot_rva, 1, 8) ||
        !ec_iat_span(image_size, export_rva, export_size, 1) ||
        !ec_iat_span(image_size, map_rva, map_count, 8)) return 0;

    function_count = ec_iat_u32(image + export_rva + 20);
    functions = ec_iat_u32(image + export_rva + 28);
    if (!functions || !function_count ||
        !ec_iat_span(image_size, functions, function_count, 4)) return 0;

    /* Validate ordering/non-overlap before the binary searches. Byte reads
     * support unaligned metadata without aliasing or alignment violations. */
    map = image + map_rva;
    for (i = 0; i < map_count; ++i)
    {
        uint32_t encoded = ec_iat_u32(map + i * 8);
        uint32_t start = encoded & ~UINT32_C(3);
        uint32_t length = ec_iat_u32(map + i * 8 + 4);
        if ((encoded & 3) == 3 || !length || start < previous_end ||
            !ec_iat_span(image_size, start, length, 1)) return 0;
        previous_end = (uint64_t)start + length;
    }

    /* Inspect all address-table entries, including ordinal-only exports. */
    for (i = 0; i < function_count; ++i)
    {
        uint32_t rva = ec_iat_u32(image + functions + i * 4), displacement;
        int64_t target;
        if (!rva || (rva >= export_rva && rva - export_rva < export_size) ||
            !ec_iat_x64_instruction(map, map_count, rva)) continue;
        if (image[rva] != 0xff || image[rva + 1] != 0x25) continue;
        displacement = ec_iat_u32(image + rva + 2);
        /* Explicit sign extension avoids implementation-defined uint32->int32. */
        target = (int64_t)rva + 6 + displacement;
        if (displacement & UINT32_C(0x80000000)) target -= INT64_C(0x100000000);
        if (target >= 0 && (uint64_t)target == slot_rva) return 1;
    }
    return 0;
}

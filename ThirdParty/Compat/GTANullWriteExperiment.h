/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Exact, opt-in experimental suppression of ONE observed GTA null store.
 * This is not a Windows compatibility fix or a gameplay acceptance check.
 */
#ifndef PC_GTA_NULL_WRITE_EXPERIMENT_H
#define PC_GTA_NULL_WRITE_EXPERIMENT_H
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define PC_GTA_EXPERIMENT_SHA256 "e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7"
#define PC_GTA_NULL_WRITE_RVA UINT64_C(0x12e3ef8)

typedef struct {
    bool enabled, target_process, already_used, write_fault;
    uint64_t image_base, guest_pc, native_pc, pool_base, pool_size, fault_address, x6;
    uint32_t native_instruction;
    uint8_t guest_instruction[11];
} PCGTANullWriteObservation;

static inline bool pc_gta_null_write_matches(const PCGTANullWriteObservation *o) {
    static const uint8_t instruction[11] = {0xc7,0x04,0x25,0,0,0,0,0,0,0,0};
    if (!o || !o->enabled || !o->target_process || o->already_used || !o->write_fault ||
        o->fault_address || o->x6 || !o->image_base || !o->pool_base ||
        o->native_pc % 4 || o->native_pc < o->pool_base || o->pool_size < 8 ||
        o->pool_size > UINT64_MAX - o->pool_base ||
        o->native_pc - o->pool_base > o->pool_size - 8 ||
        o->guest_pc < o->image_base || o->guest_pc - o->image_base != PC_GTA_NULL_WRITE_RVA)
        return false;
    // The captured translated instruction is exactly STLR WZR, [X6].
    // It changes neither registers nor flags. Skipping any other native
    // operation is deliberately unsupported.
    return o->native_instruction == UINT32_C(0x889ffcdf) &&
           memcmp(o->guest_instruction, instruction, sizeof(instruction)) == 0;
}
#endif

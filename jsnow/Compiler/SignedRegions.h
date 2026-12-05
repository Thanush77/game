// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef JSNOW_SIGNED_REGIONS_H
#define JSNOW_SIGNED_REGIONS_H
#include "SignedBlocks.h"

// Build-time code only. Every piece is revalidated before the synchronous run;
// these are identities of guest bytes, never downloaded executable functions.
typedef struct {
    uint64_t address;
    const uint8_t *code;
    uint16_t code_bytes, instructions;
} PCJsnowRegionPiece;
typedef struct {
    uint64_t next_ip;
    int64_t displacement;
    int8_t base,index;
    uint8_t scale,rip_relative,bytes;
} PCJsnowRegionRead;
typedef struct {
    uint64_t address;
    const PCJsnowRegionPiece *pieces;
    uint16_t piece_count;
    uint16_t read_count;
    const PCJsnowRegionRead *reads;
    PCAotReplayEffects effects;
    PCAotReplayBatchFunction execute;
} PCJsnowSignedRegion;
extern const PCJsnowSignedRegion pc_jsnow_signed_regions[];
extern const size_t pc_jsnow_signed_region_count;
#endif

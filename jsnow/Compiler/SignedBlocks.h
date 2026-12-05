// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef JSNOW_SIGNED_BLOCKS_H
#define JSNOW_SIGNED_BLOCKS_H
#include "../../Tests/AotBlockReplay.h"
// Optional, build-time generated native functions linked before app signing.
// Each entry still requires source-byte, memory-view, hook and deadline guards.
extern const PCAotReplayBlock pc_jsnow_signed_blocks[];
extern const size_t pc_jsnow_signed_block_count;
extern const PCAotReplayEffects pc_jsnow_signed_effects[];
#endif

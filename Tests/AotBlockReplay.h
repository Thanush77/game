// SPDX-License-Identifier: GPL-2.0-or-later
// Isolated, build-time-compiled CPU block replays. Not a guest runtime or port.
#ifndef PC_AOT_BLOCK_REPLAY_H
#define PC_AOT_BLOCK_REPLAY_H
#include <stdint.h>
#include <stddef.h>
typedef struct {
    uint64_t reg[16],ip,data_address,aux_address;
    uint32_t flags,data_bytes,aux_bytes,completed;
    uint8_t *data,*aux;
} PCAotReplayState;
typedef int (*PCAotReplayFunction)(PCAotReplayState *);
typedef unsigned (*PCAotReplayBatchFunction)(PCAotReplayState *,unsigned,unsigned *);
// Optional effects derived from emitted native code, not captured CPU state.
// Existing registry entries keep their ABI and conservatively transfer all GPRs.
typedef struct {
    uint16_t accessed_registers,written_registers;
    uint8_t writes_flags;
} PCAotReplayEffects;
typedef struct {
    uint64_t address,registers[16],data_address,sample_lower_bound;
    uint32_t flags,instructions,code_bytes,data_bytes;
    const uint8_t *code,*data;
    PCAotReplayFunction execute;
    uint64_t aux_address;
    uint32_t aux_bytes,pointer_slot_count;
    const uint8_t *aux;
    uint16_t pointer_slots[4];
    int8_t pointer_bases[4];
    int32_t pointer_displacements[4];
    PCAotReplayBatchFunction execute_batch;
} PCAotReplayBlock;
extern const PCAotReplayBlock pc_aot_replay_blocks[];
extern const size_t pc_aot_replay_count;
int pc_aot_block_replay_main(int,char **);
#endif

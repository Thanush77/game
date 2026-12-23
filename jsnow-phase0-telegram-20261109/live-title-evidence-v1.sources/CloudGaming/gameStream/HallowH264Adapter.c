// SPDX-License-Identifier: GPL-3.0-or-later
#include "HallowH264Adapter.h"
#include <limits.h>
#include <string.h>

void HallowH264Initialize(HallowH264State *state) {
    if (state) { memset(state, 0, sizeof(*state)); state->needsIdr = true; }
}
void HallowH264RequireIdr(HallowH264State *state) {
    if (state) state->needsIdr = true;
}
static bool overlap(const void *a, size_t an, const void *b, size_t bn) {
    uintptr_t x = (uintptr_t)a, y = (uintptr_t)b;
    if (an > UINTPTR_MAX - x || bn > UINTPTR_MAX - y) return true;
    return x < y + bn && y < x + an;
}
static size_t startCode(const unsigned char *data, size_t size, size_t at, size_t *prefix) {
    for (size_t i = at; i + 3 <= size; i++) {
        if (data[i] || data[i + 1]) continue;
        if (i + 4 <= size && !data[i + 2] && data[i + 3] == 1) { *prefix = 4; return i; }
        if (data[i + 2] == 1) { *prefix = 3; return i; }
    }
    *prefix = 0; return size;
}
static int reject(HallowH264State *state) {
    HallowH264RequireIdr(state); return DR_NEED_IDR;
}

int HallowH264Convert(HallowH264State *state, const DECODE_UNIT *unit,
                     unsigned char *scratch, size_t scratchCapacity,
                     unsigned char *avcc, size_t avccCapacity,
                     HallowH264Frame *result) {
    if (result) memset(result, 0, sizeof(*result));
    if (!state || !unit || !result || !scratch || !avcc || unit->fullLength <= 0 ||
        unit->fullLength > HALLOW_H264_MAX_FRAME || !unit->bufferList || unit->hdrActive ||
        unit->presentationTimeUs > INT64_MAX ||
        (unit->frameType != FRAME_TYPE_IDR && unit->frameType != FRAME_TYPE_PFRAME) ||
        (size_t)unit->fullLength > scratchCapacity ||
        overlap(scratch, scratchCapacity, avcc, avccCapacity)) return reject(state);
    size_t total = 0, fragments = 0;
    for (const LENTRY *entry = unit->bufferList; entry; entry = entry->next) {
        if (++fragments > HALLOW_H264_MAX_FRAGMENTS || !entry->data || entry->length <= 0 ||
            entry->bufferType < BUFFER_TYPE_PICDATA || entry->bufferType > BUFFER_TYPE_PPS ||
            (size_t)entry->length > (size_t)unit->fullLength - total ||
            overlap(entry->data, (size_t)entry->length, scratch, scratchCapacity) ||
            overlap(entry->data, (size_t)entry->length, avcc, avccCapacity)) return reject(state);
        memcpy(scratch + total, entry->data, (size_t)entry->length);
        total += (size_t)entry->length;
    }
    if (total != (size_t)unit->fullLength) return reject(state);
    bool keyframe = unit->frameType == FRAME_TYPE_IDR;
    if (state->needsIdr && !keyframe) return reject(state);
    HallowH264State candidate = *state;
    bool gotSps = false, gotPps = false, gotIdr = false, gotPframe = false;
    size_t prefix = 0, position = startCode(scratch, total, 0, &prefix), written = 0;
    if (!prefix) return reject(state);
    for (size_t i = 0; i < position; i++) if (scratch[i]) return reject(state);
    while (position < total) {
        size_t begin = position + prefix, nextPrefix;
        size_t next = startCode(scratch, total, begin, &nextPrefix), end = next;
        // Annex B trailing_zero_8bits are outside the NAL payload.
        while (end > begin && !scratch[end - 1]) end--;
        if (end <= begin || (scratch[begin] & 0x80)) return reject(state);
        size_t size = end - begin;
        unsigned type = scratch[begin] & 0x1f;
        if (type == 7 || type == 8) {
            if (!keyframe || size > HALLOW_H264_MAX_PARAMETERS || size < (type == 7 ? 4u : 2u)) return reject(state);
            if (type == 7) {
                if (gotSps) return reject(state);
                memcpy(candidate.sps, scratch + begin, size); candidate.spsLength = size; gotSps = true;
            } else {
                if (gotPps) return reject(state);
                memcpy(candidate.pps, scratch + begin, size); candidate.ppsLength = size; gotPps = true;
            }
        } else {
            if (type == 5) gotIdr = true;
            else if (type == 1) gotPframe = true;
            else if (type != 6 && type != 9 && type != 12) return reject(state);
            if (size > HALLOW_H264_MAX_FRAME - 4u || written > HALLOW_H264_MAX_FRAME - 4u - size ||
                written > avccCapacity || avccCapacity - written < 4u || size > avccCapacity - written - 4u) return reject(state);
            avcc[written++] = (unsigned char)(size >> 24); avcc[written++] = (unsigned char)(size >> 16);
            avcc[written++] = (unsigned char)(size >> 8); avcc[written++] = (unsigned char)size;
            memcpy(avcc + written, scratch + begin, size); written += size;
        }
        position = next; prefix = nextPrefix;
    }
    if (!candidate.spsLength || !candidate.ppsLength || !written ||
        (keyframe && (!gotSps || !gotPps || !gotIdr || gotPframe)) ||
        (!keyframe && (!gotPframe || gotIdr))) return reject(state);
    candidate.needsIdr = false; *state = candidate;
    result->sps = state->sps; result->pps = state->pps;
    result->spsLength = state->spsLength; result->ppsLength = state->ppsLength;
    result->avccLength = written; result->presentationTimeUs = unit->presentationTimeUs;
    result->frameNumber = (uint32_t)unit->frameNumber; result->keyframe = keyframe;
    return DR_OK;
}

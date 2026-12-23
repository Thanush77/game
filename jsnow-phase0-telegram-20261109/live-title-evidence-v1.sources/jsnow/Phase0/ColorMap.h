// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef JSNOW_PHASE0_COLOR_MAP_H
#define JSNOW_PHASE0_COLOR_MAP_H
#include <stddef.h>
#include <stdint.h>
/* Quake's 64-by-256 lookup table may have a trailing fullbright count.
 * When it does not, derive the contiguous invariant palette suffix from
 * the actual lookup data. Never read a nonexistent trailer or a row as int.
 */
static int jn_colormap_cutoff(const uint8_t *bytes, size_t length, int *cutoff) {
    if (!bytes || !cutoff || (length!=16384 && length!=16385)) return 0;
    if (length==16385) {
        *cutoff=256-bytes[16384]; return 1;
    }
    int first=256;
    for (int color=255;color>=0;color--) {
        int invariant=1;
        for (int row=0;row<64;row++)
            if (bytes[row*256+color]!=color) { invariant=0; break; }
        if (!invariant) break;
        first=color;
    }
    *cutoff=first; return 1;
}
#endif

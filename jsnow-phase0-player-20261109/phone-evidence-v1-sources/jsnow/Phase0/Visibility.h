// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef JSNOW_PHASE0_VISIBILITY_H
#define JSNOW_PHASE0_VISIBILITY_H
/* A brush model with an empty visibility lump has no compressed PVS. Both
 * the conventional -1 sentinel and its zero offset into an empty lump mean
 * NULL, which Mod_DecompressVis explicitly expands to all-visible. This
 * never permits a nonzero offset into an empty lump or relaxes real bounds.
 */
static int jn_visibility_is_absent(int offset, int byte_count) {
    return offset==-1 || (offset==0 && byte_count==0);
}
#endif

// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef JSNOW_PHASE0_SURFACE_BOUNDS_H
#define JSNOW_PHASE0_SURFACE_BOUNDS_H
#include <string.h>
/* Match Mod_LoadFaces' actual sky/water dispatch, not the untrusted TEX_SPECIAL
 * bit. Those renderer paths never use the fixed lightmapped-surface scratch.
 * All ordinary lightmapped surfaces retain the original 256-extent bound.
 */
static int jn_surface_extent_valid(const char *texture_name, int extent) {
    if (!texture_name || extent<0 || extent>32767) return 0;
    return extent<=256 || texture_name[0]=='*' || !strncmp(texture_name,"sky",3);
}
#endif

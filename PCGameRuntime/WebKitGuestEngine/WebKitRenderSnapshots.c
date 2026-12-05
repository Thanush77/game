/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "WebKitRenderSnapshots.h"
#include <string.h>
#define DXMT_NATIVE 1
#include "../../ThirdParty/downloads/madeira/research/dxmt/src/winemetal/winemetal.h"
#undef DXMT_NATIVE

_Static_assert(sizeof(struct wmtcmd_base) == 16, "Pinned WMT command ABI");
static size_t command_bytes(uint16_t op) {
    switch (op) {
    case 0: return sizeof(struct wmtcmd_render_nop);
    case 1: return sizeof(struct wmtcmd_render_useresource);
    case 2: case 4: return sizeof(struct wmtcmd_render_setbuffer);
    case 3: case 5: return sizeof(struct wmtcmd_render_setbufferoffset);
    case 10: return sizeof(struct wmtcmd_render_settexture);
    case 11: return sizeof(struct wmtcmd_render_setbytes);
    case 12: return sizeof(struct wmtcmd_render_setrasterizerstate);
    case 13: return sizeof(struct wmtcmd_render_setviewports);
    case 14: return sizeof(struct wmtcmd_render_setscissorrects);
    case 15: return sizeof(struct wmtcmd_render_setpso);
    case 16: return sizeof(struct wmtcmd_render_setdsso);
    case 17: return sizeof(struct wmtcmd_render_setblendcolor);
    case 19: return sizeof(struct wmtcmd_render_draw);
    case 20: return sizeof(struct wmtcmd_render_draw_indexed);
    case 21: return sizeof(struct wmtcmd_render_draw_indirect);
    case 22: return sizeof(struct wmtcmd_render_draw_indexed_indirect);
    case 35: return sizeof(struct wmtcmd_render_setviewport);
    case 36: return sizeof(struct wmtcmd_render_setscissorrect);
    default: return 0;
    }
}
static size_t blit_bytes(uint16_t op) {
    switch(op) {
    case 0:return sizeof(struct wmtcmd_blit_nop);
    case 1:return sizeof(struct wmtcmd_blit_copy_from_buffer_to_buffer);
    case 2:return sizeof(struct wmtcmd_blit_copy_from_buffer_to_texture);
    case 3:return sizeof(struct wmtcmd_blit_copy_from_texture_to_buffer);
    case 4:return sizeof(struct wmtcmd_blit_copy_from_texture_to_texture);
    case 5:return sizeof(struct wmtcmd_blit_generate_mipmaps);
    case 8:return sizeof(struct wmtcmd_blit_fillbuffer);
    default:return 0;
    }
}
static uint64_t word(const void *data, size_t offset) {
    uint64_t value; memcpy(&value, (const uint8_t *)data + offset, 8); return value;
}
static int validate(uint64_t arguments,
    const PCWKRenderInput *input, size_t count, int blit) {
    if (!input || !count || count > PC_WK_RENDER_MAX_INPUTS) return 0;
    size_t total = 0;
    for (size_t i = 0; i < count; i++) {
        const PCWKRenderInput *r = input + i;
        if (!r->address || !r->data || !r->bytes || r->address > UINT64_MAX-r->bytes ||
            r->bytes > PC_WK_RENDER_MAX_BYTES-total) return 0;
        total += r->bytes;
        for (size_t j = 0; j < i; j++)
            if (r->address < input[j].address+input[j].bytes &&
                input[j].address < r->address+r->bytes) return 0;
    }
    if (input[0].address != arguments || input[0].bytes != 16) return 0;
    uint64_t at = word(input[0].data, 8), seen[PC_WK_RENDER_MAX_NODES];
    size_t used = 1, nodes = 0;
    while (at) {
        if (used >= count || nodes == PC_WK_RENDER_MAX_NODES) return 0;
        for (size_t i = 0; i < nodes; i++) if (seen[i] == at) return 0;
        const PCWKRenderInput *r = input + used++;
        if (r->address != at || r->bytes < 16) return 0;
        uint16_t op; memcpy(&op, r->data, 2);
        size_t bytes = blit ? blit_bytes(op) : command_bytes(op);
        if (!bytes || r->bytes != bytes) return 0;
        seen[nodes++] = at;
        at = word(r->data, 8);
        if (!blit && (op == 11 || op == 13 || op == 14)) {
            uint64_t length;
            if (op == 11) {
                length = word(r->data, 24);
                if (!length || length > 4096) return 0;
            } else {
                unsigned n = ((const uint8_t *)r->data)[24];
                if (!n || n > 16) return 0;
                length = n * (op == 13 ? sizeof(struct WMTViewport) : sizeof(struct WMTScissorRect));
            }
            if (used >= count || input[used].address != word(r->data, 16) ||
                input[used].bytes != length) return 0;
            used++;
        }
    }
    return used == count;
}
int pc_wk_render_snapshots_validate(uint64_t arguments,const PCWKRenderInput *input,size_t count) {
    return validate(arguments,input,count,0);
}
int pc_wk_blit_snapshots_validate(uint64_t arguments,const PCWKRenderInput *input,size_t count) {
    return validate(arguments,input,count,1);
}

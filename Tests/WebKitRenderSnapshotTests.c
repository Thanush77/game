/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "../PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#define DXMT_NATIVE 1
#include "../ThirdParty/downloads/madeira/research/dxmt/src/winemetal/winemetal.h"
#undef DXMT_NATIVE
static unsigned checks;
static void check(int ok, const char *why) {
    checks++; if (!ok) { fprintf(stderr, "%s\n", why); exit(1); }
}
static void word(uint8_t *p, size_t offset, uint64_t n) { memcpy(p+offset, &n, 8); }
int main(void) {
    const struct { unsigned op; size_t bytes; } sizes[] = {
        {0,sizeof(struct wmtcmd_render_nop)}, {1,sizeof(struct wmtcmd_render_useresource)},
        {2,sizeof(struct wmtcmd_render_setbuffer)}, {3,sizeof(struct wmtcmd_render_setbufferoffset)},
        {4,sizeof(struct wmtcmd_render_setbuffer)}, {5,sizeof(struct wmtcmd_render_setbufferoffset)},
        {10,sizeof(struct wmtcmd_render_settexture)}, {11,sizeof(struct wmtcmd_render_setbytes)},
        {12,sizeof(struct wmtcmd_render_setrasterizerstate)}, {13,sizeof(struct wmtcmd_render_setviewports)},
        {14,sizeof(struct wmtcmd_render_setscissorrects)}, {15,sizeof(struct wmtcmd_render_setpso)},
        {16,sizeof(struct wmtcmd_render_setdsso)}, {17,sizeof(struct wmtcmd_render_setblendcolor)},
        {19,sizeof(struct wmtcmd_render_draw)}, {20,sizeof(struct wmtcmd_render_draw_indexed)},
        {21,sizeof(struct wmtcmd_render_draw_indirect)}, {22,sizeof(struct wmtcmd_render_draw_indexed_indirect)},
        {35,sizeof(struct wmtcmd_render_setviewport)}, {36,sizeof(struct wmtcmd_render_setscissorrect)}
    };
    uint8_t argument[16]={0}, node[80]={0}, side[4096]={0};
    word(argument,8,0x3000);
    PCWKRenderInput input[]={{0x1000,16,argument},{0x3000,0,node},{0x5000,0,side}};
    for (unsigned i=0;i<sizeof(sizes)/sizeof(*sizes);i++) {
        memset(node,0,sizeof(node)); node[0]=(uint8_t)sizes[i].op;
        input[1].bytes=sizes[i].bytes;
        size_t count=2;
        if (sizes[i].op==11 || sizes[i].op==13 || sizes[i].op==14) {
            word(node,16,0x5000); word(node,24,1); count=3;
            input[2].bytes=sizes[i].op==11?1:sizes[i].op==13?sizeof(struct WMTViewport):sizeof(struct WMTScissorRect);
        }
        check(pc_wk_render_snapshots_validate(0x1000,input,count),"Valid pinned ABI command closure");
        input[1].bytes--;
        check(!pc_wk_render_snapshots_validate(0x1000,input,count),"Truncated command rejected");
        input[1].bytes+=2;
        check(!pc_wk_render_snapshots_validate(0x1000,input,count),"Oversized command rejected");
        input[1].bytes--;
        word(node,8,0x3000);
        check(!pc_wk_render_snapshots_validate(0x1000,input,count),"Cyclic command rejected");
    }
    memset(node,0,sizeof(node)); input[1].bytes=16;
    check(!pc_wk_render_snapshots_validate(0x1000,NULL,1),"NULL closure");
    check(!pc_wk_render_snapshots_validate(0x1000,input,0),"Empty closure");
    check(!pc_wk_render_snapshots_validate(0x1000,input,PC_WK_RENDER_MAX_INPUTS+1),"Range limit checked before reading input");
    check(!pc_wk_render_snapshots_validate(0x1001,input,2),"Argument identity");
    input[1].address=0x1008;
    check(!pc_wk_render_snapshots_validate(0x1000,input,2),"Overlapping snapshots");
    input[1].address=UINT64_MAX-8;
    check(!pc_wk_render_snapshots_validate(0x1000,input,2),"Wrapping snapshot");
    input[1].address=0x3000; input[1].bytes=PC_WK_RENDER_MAX_BYTES;
    check(!pc_wk_render_snapshots_validate(0x1000,input,2),"Aggregate byte budget before reading body");
    input[1].bytes=16; input[1].data=NULL;
    check(!pc_wk_render_snapshots_validate(0x1000,input,2),"Missing copied bytes");
    input[1].data=node; node[0]=255;
    check(!pc_wk_render_snapshots_validate(0x1000,input,2),"Unsupported opcode");
    node[0]=11; input[1].bytes=sizeof(struct wmtcmd_render_setbytes); word(node,16,0x5000); word(node,24,4096); input[2].bytes=4096;
    check(pc_wk_render_snapshots_validate(0x1000,input,3),"Maximum inline payload");
    word(node,24,4097); input[2].bytes=4097;
    check(!pc_wk_render_snapshots_validate(0x1000,input,3),"Oversized inline payload");
    word(node,24,4096); input[2].bytes=4095;
    check(!pc_wk_render_snapshots_validate(0x1000,input,3),"Short copied payload");
    check(!pc_wk_render_snapshots_validate(0x1000,input,2),"Missing copied payload");
    input[2].bytes=4096; input[2].address=0x6000;
    check(!pc_wk_render_snapshots_validate(0x1000,input,3),"Foreign payload address");
    input[2].address=0x5000; node[0]=13; input[1].bytes=sizeof(struct wmtcmd_render_setviewports); word(node,24,16); input[2].bytes=16*sizeof(struct WMTViewport);
    check(pc_wk_render_snapshots_validate(0x1000,input,3),"Maximum viewport array");
    node[24]=17;
    check(!pc_wk_render_snapshots_validate(0x1000,input,3),"Oversized viewport array");
    word(argument,8,0);
    check(pc_wk_render_snapshots_validate(0x1000,input,1),"Empty command list");
    check(!pc_wk_render_snapshots_validate(0x1000,input,2),"Extraneous copied inputs");
    const struct { unsigned op; size_t bytes; } blit[] = {
        {0,sizeof(struct wmtcmd_blit_nop)}, {1,sizeof(struct wmtcmd_blit_copy_from_buffer_to_buffer)},
        {2,sizeof(struct wmtcmd_blit_copy_from_buffer_to_texture)}, {3,sizeof(struct wmtcmd_blit_copy_from_texture_to_buffer)},
        {4,sizeof(struct wmtcmd_blit_copy_from_texture_to_texture)}, {5,sizeof(struct wmtcmd_blit_generate_mipmaps)},
        {8,sizeof(struct wmtcmd_blit_fillbuffer)}
    };
    uint8_t blit_node[128]={0};input[1].data=blit_node;word(argument,8,0x3000);
    for(unsigned i=0;i<sizeof(blit)/sizeof(*blit);i++) {
        memset(blit_node,0,sizeof(blit_node));blit_node[0]=(uint8_t)blit[i].op;input[1].bytes=blit[i].bytes;
        check(pc_wk_blit_snapshots_validate(0x1000,input,2),"Pinned valid blit node");
        input[1].bytes--;check(!pc_wk_blit_snapshots_validate(0x1000,input,2),"Short blit node");input[1].bytes++;
        word(blit_node,8,0x3000);check(!pc_wk_blit_snapshots_validate(0x1000,input,2),"Cyclic blit graph");
    }
    PCWKRenderInput *large=calloc(PC_WK_RENDER_MAX_INPUTS,sizeof(*large));
    uint8_t (*large_nodes)[64]=calloc(PC_WK_RENDER_MAX_NODES+1,64);check(large&&large_nodes,"Large closure fixture allocation");
    word(argument,8,0x100000);large[0]=(PCWKRenderInput){0x1000,16,argument};
    for(unsigned i=0;i<PC_WK_RENDER_MAX_NODES;i++) {
        uint64_t a=0x100000+i*128;large_nodes[i][0]=11;
        word(large_nodes[i],8,i+1==PC_WK_RENDER_MAX_NODES?0:a+128);word(large_nodes[i],16,a+64);word(large_nodes[i],24,1);
        large[1+2*i]=(PCWKRenderInput){a,40,large_nodes[i]};large[2+2*i]=(PCWKRenderInput){a+64,1,large_nodes[i]+48};
    }
    check(pc_wk_render_snapshots_validate(0x1000,large,PC_WK_RENDER_MAX_INPUTS),"All 1024 commands and 1024 payloads accepted together");
    check(!pc_wk_render_snapshots_validate(0x1000,large,PC_WK_RENDER_MAX_INPUTS-1),"Large closure missing final payload rejected");
    large[PC_WK_RENDER_MAX_INPUTS-1].address++;check(!pc_wk_render_snapshots_validate(0x1000,large,PC_WK_RENDER_MAX_INPUTS),"Large closure foreign final payload rejected");
    for(unsigned i=0;i<=PC_WK_RENDER_MAX_NODES;i++) {
        memset(large_nodes[i],0,64);word(large_nodes[i],8,i==PC_WK_RENDER_MAX_NODES?0:0x100000+(i+1)*128);
        large[1+i]=(PCWKRenderInput){0x100000+i*128,16,large_nodes[i]};
    }
    check(!pc_wk_render_snapshots_validate(0x1000,large,PC_WK_RENDER_MAX_NODES+2),"1025th node rejected independently of range/byte limits");
    word(large_nodes[PC_WK_RENDER_MAX_NODES-1],8,0);
    check(pc_wk_blit_snapshots_validate(0x1000,large,PC_WK_RENDER_MAX_NODES+1),"1024-node blit closure accepted");
    free(large);free(large_nodes);
    printf("{\"passed\":true,\"checks\":%u,\"maximumNodes\":%u,\"maximumRanges\":%u,\"nativeExecuted\":false,\"gpuExecuted\":false,\"commandBytes\":{",checks,PC_WK_RENDER_MAX_NODES,PC_WK_RENDER_MAX_INPUTS);
    for (unsigned i=0;i<sizeof(sizes)/sizeof(*sizes);i++) printf("%s\"%u\":%zu",i?",":"",sizes[i].op,sizes[i].bytes);
    printf("},\"blitCommandBytes\":{");
    for(unsigned i=0;i<sizeof(blit)/sizeof(*blit);i++)printf("%s\"%u\":%zu",i?",":"",blit[i].op,blit[i].bytes);
    puts("}}"); return 0;
}

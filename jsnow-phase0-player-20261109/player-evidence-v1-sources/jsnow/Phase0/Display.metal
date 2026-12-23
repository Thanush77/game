// SPDX-License-Identifier: GPL-3.0-or-later
#include <metal_stdlib>
using namespace metal;
struct Output { float4 position [[position]]; float2 uv; };
vertex Output phase0_vertex(uint id [[vertex_id]]) {
    constexpr float2 positions[3]={{-1,-1},{3,-1},{-1,3}};
    float2 p=positions[id];
    return {float4(p,0,1),float2((p.x+1)*.5,1-(p.y+1)*.5)};
}
fragment float4 phase0_pixel(Output in [[stage_in]],texture2d<ushort,access::read> frame [[texture(0)]]) {
    uint2 size=uint2(frame.get_width(),frame.get_height());
    uint2 at=min(uint2(clamp(in.uv,0.0,1.0)*float2(size)),size-1);
    ushort value=frame.read(at).r;
    return float4(float((value>>11)&31)/31,float((value>>5)&63)/63,float(value&31)/31,1);
}

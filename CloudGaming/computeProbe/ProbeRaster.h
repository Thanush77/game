// SPDX-License-Identifier: GPL-3.0-or-later
// Original bounded compute rasterizer. Shared source for Metal/CUDA probes.
// Two triangles, integer edge coverage, nearest depth, barycentric checker UV.
// Not a graphics API implementation or a GTA renderer.
#pragma once
#ifndef HP_INLINE
#define HP_INLINE static inline
#endif
typedef unsigned int HP_U32;
struct HP_Sample { HP_U32 bgra; HP_U32 depth; };

HP_INLINE int hpEdge(int ax, int ay, int bx, int by, int px, int py) {
    return (bx-ax)*(py-ay)-(by-ay)*(px-ax);
}

// Host validates 64 <= width <= 1280, height=width*9/16 and |shift|<=width/4.
// All intermediate edge/UV products fit signed 32-bit in these bounds.
HP_INLINE HP_Sample hpPixel(int x, int y, int width, int height, int shift, int reverse) {
    HP_Sample out = {0xff080c18U, 0xffffffffU};
    for (int order=0; order<2; order++) {
        int id = reverse ? 1-order : order;
        int ax=(id ? width/4+shift : width/8)*2;
        int ay=(id ? height/4 : height/8)*2;
        int bx=(id ? 3*width/4+shift : 7*width/8)*2;
        int by=ay;
        int cx=(width/2+(id ? shift : 0))*2;
        int cy=(id ? 3*height/4 : 7*height/8)*2;
        int px=2*x+1, py=2*y+1;
        int a=hpEdge(bx,by,cx,cy,px,py);
        int b=hpEdge(cx,cy,ax,ay,px,py);
        int c=hpEdge(ax,ay,bx,by,px,py);
        int area=hpEdge(ax,ay,bx,by,cx,cy);
        HP_U32 depth=id ? 200U : 600U;
        if (a>=0 && b>=0 && c>=0 && depth<out.depth) {
            int u=b*8/area, v=c*8/area, light=(u^v)&1;
            out.depth=depth;
            out.bgra=id ? (light ? 0xff46dcaaU : 0xff236e55U)
                        : (light ? 0xffdc4b5fU : 0xff6e232dU);
        }
    }
    return out;
}

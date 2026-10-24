// SPDX-License-Identifier: GPL-3.0-or-later
// Sanitizer/oracle control only; explicitly not a GPU worker or fallback.
#include "ProbeRaster.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <initializer_list>

int main(int argc,char **argv) {
    if(argc!=3) return 2;
    const int shift=std::atoi(argv[1]),reverse=std::atoi(argv[2]);
    if(shift < -16 || shift>16 || reverse<0 || reverse>1) return 2;
    for(int y=0;y<36;y++) for(int x=0;x<64;x++) {
        HP_Sample sample=hpPixel(x,y,64,36,shift,reverse);
        if(std::fwrite(&sample,sizeof(sample),1,stdout)!=1) return 1;
    }
    // Exercise legal extreme coordinate/UV products under UBSan.
    for(int w:{640,1280}) for(int offset:{-w/4,w/4})
        for(int y=0;y<w*9/16;y+=7) for(int x=0;x<w;x+=7)
            assert(hpPixel(x,y,w,w*9/16,offset,0).bgra==hpPixel(x,y,w,w*9/16,offset,1).bgra);
    return 0;
}

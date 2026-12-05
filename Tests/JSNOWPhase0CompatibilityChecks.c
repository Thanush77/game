// SPDX-License-Identifier: GPL-3.0-or-later
#include "ColorMap.h"
#include "SurfaceBounds.h"
#include "Visibility.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
static unsigned checks;
#define CHECK(x) do { assert(x); checks++; } while (0)
int main(int argc,char **argv) {
    CHECK(argc==2);
    FILE *f=fopen(argv[1],"rb"); CHECK(f!=NULL);
    unsigned char *real=malloc(16384); CHECK(real!=NULL);
    CHECK(fread(real,1,16384,f)==16384); CHECK(fgetc(f)==EOF); fclose(f);
    int cutoff=-1;
    CHECK(jn_colormap_cutoff(real,16384,&cutoff) && cutoff==224);
    CHECK(!jn_colormap_cutoff(NULL,16384,&cutoff));
    CHECK(!jn_colormap_cutoff(real,16384,NULL));
    CHECK(!jn_colormap_cutoff(real,0,&cutoff));
    CHECK(!jn_colormap_cutoff(real,16383,&cutoff));
    CHECK(!jn_colormap_cutoff(real,16386,&cutoff));
    unsigned char *table=malloc(16385); CHECK(table!=NULL);
    const int edges[]={0,1,128,224,255,256};
    for (unsigned i=0;i<sizeof(edges)/sizeof(edges[0]);i++) {
        for (int row=0;row<64;row++) for (int color=0;color<256;color++)
            table[row*256+color]=(unsigned char)(color>=edges[i]?color:color+row+1);
        CHECK(jn_colormap_cutoff(table,16384,&cutoff) && cutoff==edges[i]);
    }
    table[16384]=32; CHECK(jn_colormap_cutoff(table,16385,&cutoff) && cutoff==224);
    table[16384]=0; CHECK(jn_colormap_cutoff(table,16385,&cutoff) && cutoff==256);
    table[16384]=255; CHECK(jn_colormap_cutoff(table,16385,&cutoff) && cutoff==1);
    CHECK(jn_surface_extent_valid("wall",256));
    CHECK(!jn_surface_extent_valid("wall",257));
    CHECK(!jn_surface_extent_valid("ordinary_TEX_SPECIAL",384));
    CHECK(jn_surface_extent_valid("sky1",384));
    CHECK(jn_surface_extent_valid("*water",384));
    CHECK(jn_surface_extent_valid("sky",32767));
    CHECK(!jn_surface_extent_valid("sky",32768));
    CHECK(!jn_surface_extent_valid("*water",-1));
    CHECK(!jn_surface_extent_valid("Sky",384));
    CHECK(!jn_surface_extent_valid(NULL,0));
    CHECK(jn_visibility_is_absent(-1,0));
    CHECK(jn_visibility_is_absent(-1,10));
    CHECK(jn_visibility_is_absent(0,0));
    CHECK(!jn_visibility_is_absent(0,10));
    CHECK(!jn_visibility_is_absent(1,0));
    CHECK(!jn_visibility_is_absent(-2,0));
    free(table);free(real);
    printf("{\"status\":\"PHASE0_COMPATIBILITY_HELPERS_VERIFIED\",\"checks\":%u}\n",checks);
    return 0;
}

/* Original JSNOW bounded UTF-16 mapper. Immutable data and its provenance are
 * retained in PreparedCasingData.inc and the associated generator/notice.
 * No host Unicode API substitutes for the virtual Windows NLS model. */
#include "PreparedCasing.h"
#include <limits.h>
#include "PreparedCasingData.inc"

JN_CASING_API unsigned jn_casing_flags(uint32_t flags) {
    /* TITLECASE is a valid operation (lower|upper), not an invalid pair.
     * Known transformations outside this subset remain explicit stops. */
    const uint32_t known=UINT32_C(0x6ff71f3f);
    if(flags&~known)return 1004;
    if(!flags)return 1004;
    if((flags&UINT32_C(0x00c00000))==UINT32_C(0x00c00000) ||
       (flags&UINT32_C(0x00300000))==UINT32_C(0x00300000) ||
       (flags&UINT32_C(0x06000000))==UINT32_C(0x06000000))return 1004;
    const uint32_t sort_only=UINT32_C(0x08031039);
    if((flags&sort_only) && !(flags&UINT32_C(0x20040400)))return 1004;
    if((flags&UINT32_C(0x01000000)) && !(flags&UINT32_C(0x300)))return 1004;
    /* Removing symbols/nonspacing distinctions is not a case/width/kana
     * transform. It combines only with other sorting options and BYTEREV. */
    if((flags&6U) && (flags&UINT32_C(0x07f00300)))return 1004;
    if((flags&UINT32_C(0x06000000)) && (flags&UINT32_C(0x00f00000)))return 1004;
    if(flags&~JN_CASING_SUPPORTED_FLAGS)return 50;
    uint32_t direction=flags&UINT32_C(0x300);
    if(direction==UINT32_C(0x300))return 50;
    if(!direction)return flags&UINT32_C(0x01000000)?1004:50;
    return 0;
}
static uint32_t jnm_lookup(const JNCasingMap *map,uint32_t scalar) {
    size_t first=map->first,last=first+map->count;
    while(first<last) {
        size_t middle=first+(last-first)/2;
        const JNCasingPair *pair=jn_casing_pairs+middle;
        if(pair->source==scalar)return pair->target;
        if(pair->source<scalar)first=middle+1;else last=middle;
    }
    return scalar;
}
static uint32_t jnm_next(const JNCasingMap *map,const uint16_t *source,size_t units,size_t *cursor) {
    uint32_t scalar=source[(*cursor)++];
    if(map->high_planes && scalar>=0xd800 && scalar<=0xdbff && *cursor<units) {
        uint32_t low=source[*cursor];
        if(low>=0xdc00 && low<=0xdfff) { (*cursor)++;scalar=0x10000+((scalar-0xd800)<<10)+(low-0xdc00); }
    }
    return jnm_lookup(map,scalar);
}
JN_CASING_API unsigned jn_casing_transform(unsigned index,uint32_t flags,
    const uint16_t *source,size_t units,uint16_t *output,size_t capacity,size_t *required) {
    if(!source || !required || !units || index>=sizeof(jn_casing_sort_map)/sizeof(*jn_casing_sort_map))return 87;
    unsigned error=jn_casing_flags(flags);if(error)return error;
    if(units>JN_CASING_MAX_UNITS)return 50;
    unsigned direction=(flags&UINT32_C(0x100))?1:0;
    unsigned map_index=(flags&UINT32_C(0x01000000))?jn_casing_sort_map[index][direction]:jn_casing_standard_map[direction];
    if(map_index>=sizeof(jn_casing_maps)/sizeof(*jn_casing_maps))return 50;
    const JNCasingMap *map=jn_casing_maps+map_index;size_t count=0;
    for(size_t cursor=0;cursor<units;) {
        uint32_t scalar=jnm_next(map,source,units,&cursor);
        if(scalar>0x10ffff)return 50;
        count+=scalar>0xffff?2:1;
        if(count>JN_CASING_MAX_UNITS)return 50;
    }
    if(!capacity) { *required=count;return 0; }
    if(!output || capacity<count)return 122;
    uintptr_t start=(uintptr_t)source,end=(uintptr_t)output;
    if(start>UINTPTR_MAX-units*2 || end>UINTPTR_MAX-count*2 ||
       (start<end+count*2 && end<start+units*2))return 50;
    size_t position=0;
    for(size_t cursor=0;cursor<units;) {
        uint32_t scalar=jnm_next(map,source,units,&cursor);uint16_t words[2];unsigned n=1;
        if(scalar>0xffff) { scalar-=0x10000;words[0]=(uint16_t)(0xd800+(scalar>>10));words[1]=(uint16_t)(0xdc00+(scalar&0x3ff));n=2; }
        else words[0]=(uint16_t)scalar;
        for(unsigned i=0;i<n;i++) {
            uint16_t word=words[i];
            if(flags&UINT32_C(0x800))word=(uint16_t)((word<<8)|(word>>8));
            output[position++]=word;
        }
    }
    *required=count;return 0;
}

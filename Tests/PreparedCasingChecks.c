/* Original independent reader of the pinned Wine NLS binary. Runtime sparse
 * data is never used to choose expected values. No host Unicode casing API.
 * The source binary's provenance/licences remain under ThirdParty/licenses. */
#include "../jsnow/Windows/PreparedCasing.inc"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint8_t *raw;static size_t raw_size;
static uint16_t word(size_t at) {
    assert(at<=raw_size && raw_size-at>=2);return (uint16_t)(raw[at]|((uint16_t)raw[at+1]<<8));
}
static uint32_t dword(size_t at) { return word(at)|((uint32_t)word(at+2)<<16); }
typedef struct { size_t start,words; } RawMap;
static uint16_t item(RawMap map,size_t at) { assert(at<map.words);return word(map.start+2*at); }
static uint32_t oracle(RawMap map,uint32_t scalar) {
    size_t first,second,last;
    if(scalar<=0xffff) {
        first=item(map,scalar>>8);second=item(map,first+((scalar>>4)&15));
        last=second+(scalar&15);return (uint16_t)(scalar+item(map,last));
    }
    assert(item(map,0)>=0x500);uint32_t value=scalar-0x10000;
    first=item(map,256+(value>>10));second=item(map,first+((value>>5)&31));
    last=second+2*(value&31);
    uint32_t delta=item(map,last)|((uint32_t)item(map,last+1)<<16);
    return scalar+delta; /* The raw delta is encoded modulo2^32. */
}
static unsigned encode(uint32_t scalar,uint16_t out[2]) {
    if(scalar<=0xffff) { out[0]=(uint16_t)scalar;return 1; }
    assert(scalar<=0x10ffff);scalar-=0x10000;
    out[0]=(uint16_t)(0xd800+(scalar>>10));out[1]=(uint16_t)(0xdc00+(scalar&1023));return 2;
}
int main(int argc,char **argv) {
    assert(argc==2);FILE *f=fopen(argv[1],"rb");assert(f);
    assert(!fseek(f,0,SEEK_END));long length=ftell(f);assert(length>16 && length<4000000);
    raw_size=(size_t)length;raw=malloc(raw_size);assert(raw&&!fseek(f,0,SEEK_SET));
    assert(fread(raw,1,raw_size,f)==raw_size&&!fclose(f));
    size_t cases=dword(4),end=dword(8),ids=dword(12);assert(cases<end&&end<ids&&dword(ids+4)==75);
    RawMap maps[6];size_t offsets[3],cursor=cases;
    for(unsigned block=0;block<3;block++) {
        assert(word(cursor)==1);offsets[block]=(cursor-cases)/2;
        size_t upper=word(cursor+2),lower=word(cursor+2*(upper+1));assert(upper>1&&lower>1);
        maps[2*block]=(RawMap){cursor+4,upper-1};
        maps[2*block+1]=(RawMap){cursor+2*(upper+2),lower-1};cursor+=2*(1+upper+lower);
        assert(cursor<=end);
    }
    for(size_t i=cursor;i<end;i++)assert(!raw[i]);
    uint64_t scalar_checks=0,guid_checks=0;unsigned width_changes=0;
    for(unsigned block=0;block<3;block++) {
        unsigned selected=0;
        if(block) {
            for(;selected<75;selected++)if(dword(ids+8+36*selected+32)==offsets[block])break;
            assert(selected<75);
        }
        for(unsigned lower=0;lower<2;lower++) {
            uint32_t flags=(lower?0x100U:0x200U)|(block?0x01000000U:0);
            for(uint32_t scalar=0;scalar<=0x10ffff;scalar++) {
                uint16_t source[2],expected[2],output[3]={0xa55a,0xa55a,0xa55a};size_t required=SIZE_MAX;
                unsigned ns=encode(scalar,source),ne=encode(oracle(maps[2*block+lower],scalar),expected);
                assert(!jn_casing_transform(selected,flags,source,ns,output,2,&required));
                assert(required==ne&&!memcmp(output,expected,2*ne)&&output[ne]==0xa55a);
                if(ns!=ne)width_changes++;scalar_checks++;
            }
        }
    }
    /* Check every raw GUID chooses its own linguistic block, independently of
     * locale names/runtime's selector arrays. Standard mapping ignores locale. */
    const uint32_t samples[]={0,'i','I',0x130,0x131,0x3c2,0x10428,0xd800,0x10ffff};
    for(unsigned index=0;index<75;index++)for(unsigned linguistic=0;linguistic<2;linguistic++) {
        size_t offset=linguistic?dword(ids+8+36*index+32):0;unsigned block=0;
        while(block<3&&offsets[block]!=offset)block++;assert(block<3);
        for(unsigned lower=0;lower<2;lower++)for(size_t i=0;i<sizeof(samples)/sizeof(*samples);i++) {
            uint16_t source[2],expected[2],output[2];size_t required=0;
            unsigned ns=encode(samples[i],source),ne=encode(oracle(maps[2*block+lower],samples[i]),expected);
            uint32_t flags=(lower?0x100U:0x200U)|(linguistic?0x01000000U:0)|0x800;
            for(unsigned j=0;j<ne;j++)expected[j]=(uint16_t)((expected[j]<<8)|(expected[j]>>8));
            assert(!jn_casing_transform(index,flags,source,ns,output,2,&required));
            assert(required==ne&&!memcmp(output,expected,2*ne));guid_checks++;
        }
    }
    uint16_t source[]={'a',0,'z'},output[]={0xaaaa,0xbbbb,0xcccc};size_t required=123;
    assert(!jn_casing_transform(0,0x200,source,3,NULL,0,&required)&&required==3);
    const uint32_t invalid[]={0,0x80000000,0xc00000,0x300000,0x6000000,0x1000000,
        0x204,0x102,0x1100,0x01100000,0x1,0x1000,0x08000000,0x02100000,0x04400000};
    const uint32_t unsupported[]={0x300,0x400,0x40000,0x100000,0x20000000,0x800,0x40000200,
        0x40001,0x20000001,0x40000002};
    for(unsigned family=0;family<2;family++) {
        const uint32_t *flags=family?unsupported:invalid;size_t n=family?sizeof(unsupported)/4:sizeof(invalid)/4;
        for(size_t i=0;i<n;i++) {
            required=123;assert(jn_casing_transform(0,flags[i],source,3,output,3,&required)==(family?50U:1004U));
            assert(required==123&&output[0]==0xaaaa&&output[1]==0xbbbb&&output[2]==0xcccc);
        }
    }
    required=123;assert(jn_casing_transform(0,0x200,source,3,output,2,&required)==122&&required==123);
    assert(jn_casing_transform(75,0x200,source,3,output,3,&required)==87);
    assert(jn_casing_transform(0,0x200,source,0,output,3,&required)==87);
    assert(jn_casing_transform(0,0x200,source,JN_CASING_MAX_UNITS+1,output,3,&required)==50);
    assert(jn_casing_transform(0,0x200,source,3,source,3,&required)==50&&!memcmp(source,(uint16_t[]){'a',0,'z'},6));
    assert(!jn_casing_transform(0,0x200,source,3,output,3,&required)&&required==3);
    assert(!memcmp(output,(uint16_t[]){'A',0,'Z'},6));
    free(raw);
    printf("{\"rawScalarComparisons\":%llu,\"rawGUIDSelectorComparisons\":%llu,\"rawMaps\":6,\"widthChanges\":%u,\"rejectedAndQueryContracts\":true,\"independentRawTrie\":true,\"gameplay\":false,\"phoneUsed\":false,\"windowsOracleExecuted\":false}\n",
        (unsigned long long)scalar_checks,(unsigned long long)guid_checks,width_changes);
}

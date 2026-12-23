/* Independent bounded arithmetic/range model for a small diagnostic window.
 * Does not execute/patch the game or export its rewritten image. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "rewrite-model-config.h"
static uint32_t word(const uint8_t *p) { uint32_t x;memcpy(&x,p,4);return x; }
static void transform(uint32_t state[2],const uint32_t key[4]) {
    uint32_t left=state[0],right=state[1],sum=0;
    for(unsigned round=0;round<64;round++) {
        left+=(((right<<4)^(right>>5))+right)^(sum+key[sum&3]);
        sum+=UINT32_C(0x9e3779b9);
        right+=(((left<<4)^(left>>5))+left)^(sum+key[(sum>>11)&3]);
    }
    state[0]=left;state[1]=right;
}
static uint32_t variable(const uint8_t *image,size_t bytes,size_t *at) {
    uint32_t value=0;
    for(unsigned shift=0;shift<35;shift+=7) {
        assert(*at<bytes);unsigned byte=image[(*at)++];
        value+=(uint32_t)(byte&127)<<(shift&31);
        if(byte<128)return value;
    }
    assert(!"Outside five-byte original range profile");return 0;
}
static int overlap(uint64_t start,uint64_t bytes,uint64_t other,uint64_t length) {
    return start<other+length && other<start+bytes;
}
static uint64_t address(unsigned index) {
    return index<WINDOW_BYTES ? (uint64_t)TARGET_RVA+index:(uint64_t)ANCHOR_RVA+index-WINDOW_BYTES;
}
int main(int argc,char **argv) {
    assert(argc==2);
    for(unsigned i=0;i<VECTOR_COUNT;i++) {
        uint32_t state[2];memcpy(state,vectors[i].seed,8);
        for(unsigned call=0;call<vectors[i].calls;call++)transform(state,vectors[i].key);
        assert(!memcmp(state,vectors[i].expected,8));
    }
    FILE *file=fopen(argv[1],"rb");assert(file);
    uint8_t *image=malloc(IMAGE_BYTES);assert(image);
    assert(fread(image,1,IMAGE_BYTES,file)==IMAGE_BYTES && fgetc(file)==EOF);fclose(file);
    _Static_assert(WINDOW_BYTES>=32 && WINDOW_BYTES<=4096,"bounded diagnostic window");
    assert((uint64_t)TARGET_RVA+WINDOW_BYTES<=IMAGE_BYTES);
    assert((uint64_t)ANCHOR_RVA+32<=IMAGE_BYTES);
    uint64_t selected[WINDOW_BYTES+32];uint8_t result[WINDOW_BYTES+32];
    for(unsigned i=0;i<WINDOW_BYTES+32;i++) { selected[i]=UINT64_MAX;result[i]=image[address(i)]; }
    size_t at=0x3774000;uint32_t offset=0,length=0;uint64_t total=0;unsigned ranges=0;
    for(;;) {
        uint32_t gap=variable(image,IMAGE_BYTES,&at),previous=offset+length;
        offset=previous+gap;if(offset==UINT32_MAX)break;
        length=variable(image,IMAGE_BYTES,&at);
        assert(length && offset>=previous && (uint64_t)offset+length<=IMAGE_BYTES);
        assert(!overlap(offset,length,0x369d801,16) && !overlap(offset,length,0x3bd5830,8));
        for(unsigned i=0;i<WINDOW_BYTES+32;i++)if(address(i)>=offset && address(i)<(uint64_t)offset+length)
            selected[i]=total+address(i)-offset;
        total+=length;assert(++ranges<=200000);
    }
    assert(total==37271153 && ranges==125150);
    uint64_t first=UINT64_MAX,last=0;
    for(unsigned i=0;i<WINDOW_BYTES+32;i++)if(selected[i]!=UINT64_MAX) {
        if(selected[i]/8<first)first=selected[i]/8;
        if(selected[i]/8>last)last=selected[i]/8;
    }
    assert(first!=UINT64_MAX && last<5000000);
    uint32_t key[4],state[2];
    for(unsigned i=0;i<4;i++)key[i]=word(image+0x369d801+4*i);
    state[0]=word(image+0x3bd5830);state[1]=word(image+0x3bd5834);
    for(uint64_t block=0;block<=last;block++) {
        transform(state,key);
        if(block>=first) {
            uint8_t stream[8];memcpy(stream,state,8);
            for(unsigned i=0;i<WINDOW_BYTES+32;i++)if(selected[i]!=UINT64_MAX && selected[i]/8==block)
                result[i]^=stream[selected[i]%8];
        }
    }
    printf("{\"fixtureVectorsMatched\":%u,\"ranges\":%u,\"selectedBytes\":%llu,\"modeledBlocksThroughWindow\":%llu,\"targetRVA\":%u,\"modelWindow\":\"",
        VECTOR_COUNT,ranges,(unsigned long long)total,(unsigned long long)(last+1),TARGET_RVA);
    for(unsigned i=0;i<WINDOW_BYTES;i++)printf("%02x",result[i]);
    printf("\",\"originalWindow\":\"");
    for(unsigned i=0;i<WINDOW_BYTES;i++)printf("%02x",image[TARGET_RVA+i]);
    printf("\",\"anchorWindow\":\"");
    for(unsigned i=0;i<32;i++)printf("%02x",result[WINDOW_BYTES+i]);
    puts("\",\"gameExecuted\":false,\"guestStateInjected\":false,\"wholeImageExported\":false}");
    free(image);return 0;
}

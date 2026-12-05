/* SPDX-License-Identifier: MIT
 * NG reference rounds adapted from GTACrypto.cs, Copyright(c) 2015 Neodymium.
 * Full notice: jsnow/Bakery/RPF-NG-NOTICE.txt. Test-only stdin/stdout oracle;
 * no key data is embedded, read from files, or emitted by this program.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int read_exact(void *p, size_t n) { return fread(p, 1, n, stdin) == n; }
static uint32_t le(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}
static int number(uint32_t *v) { uint8_t b[4]; if (!read_exact(b,4)) return 0; *v=le(b); return 1; }
static void put(uint32_t v) {
    uint8_t b[4]={(uint8_t)v,(uint8_t)(v>>8),(uint8_t)(v>>16),(uint8_t)(v>>24)};
    if (fwrite(b,1,4,stdout)!=4) exit(9);
}
static uint32_t at(const uint8_t *table, unsigned col, uint8_t byte) { return le(table + (col*256U + byte)*4U); }
static void round_ref(uint8_t *d, const uint8_t *key, const uint8_t *t, int mixed) {
    uint32_t a,b,c,e;
    if (mixed) {
        a=at(t,0,d[0])^at(t,7,d[7])^at(t,10,d[10])^at(t,13,d[13])^le(key);
        b=at(t,1,d[1])^at(t,4,d[4])^at(t,11,d[11])^at(t,14,d[14])^le(key+4);
        c=at(t,2,d[2])^at(t,5,d[5])^at(t,8,d[8])^at(t,15,d[15])^le(key+8);
        e=at(t,3,d[3])^at(t,6,d[6])^at(t,9,d[9])^at(t,12,d[12])^le(key+12);
    } else {
        a=at(t,0,d[0])^at(t,1,d[1])^at(t,2,d[2])^at(t,3,d[3])^le(key);
        b=at(t,4,d[4])^at(t,5,d[5])^at(t,6,d[6])^at(t,7,d[7])^le(key+4);
        c=at(t,8,d[8])^at(t,9,d[9])^at(t,10,d[10])^at(t,11,d[11])^le(key+8);
        e=at(t,12,d[12])^at(t,13,d[13])^at(t,14,d[14])^at(t,15,d[15])^le(key+12);
    }
    uint32_t words[4]={a,b,c,e};
    for (unsigned i=0;i<4;i++) for (unsigned j=0;j<4;j++) d[i*4+j]=(uint8_t)(words[i]>>(j*8));
}
int main(void) {
    enum { KEYS=101*272, TABLES=17*16*1024, LUT=256, MATERIAL=KEYS+TABLES+LUT };
    uint8_t magic[8];
    if (!read_exact(magic,8) || memcmp(magic,"RPFNGO1\0",8)) return 2;
    uint8_t *material=malloc(MATERIAL);
    if (!material) return 3;
    uint32_t records;
    if (!read_exact(material,MATERIAL) || !number(&records) || records>128) { free(material); return 4; }
    for (uint32_t i=0;i<records;i++) {
        uint32_t n,length,size; uint8_t name[255];
        if (!number(&n)||!number(&length)||!number(&size)||!n||n>255||size>2097152||!read_exact(name,n)) { free(material); return 5; }
        uint8_t *data=malloc(size?size:1);
        if (!data || !read_exact(data,size)) { free(data); free(material); return 6; }
        uint32_t hash=0;
        for (uint32_t j=0;j<n;j++) { hash+=material[KEYS+TABLES+name[j]]; hash+=hash<<10; hash^=hash>>6; }
        hash+=hash<<3; hash^=hash>>11; hash+=hash<<15;
        uint32_t index=(hash+length+61U)%101U;
        for (uint32_t pos=0;pos+16<=size;pos+=16) {
            const uint8_t *key=material+index*272U;
            round_ref(data+pos,key,material+KEYS,0);
            round_ref(data+pos,key+16,material+KEYS+16384,0);
            for (unsigned k=2;k<=15;k++) round_ref(data+pos,key+k*16U,material+KEYS+k*16384U,1);
            round_ref(data+pos,key+256,material+KEYS+16*16384,0);
        }
        put(hash); put(index); put(size);
        if (fwrite(data,1,size,stdout)!=size) { free(data); free(material); return 9; }
        free(data);
    }
    int extra=fgetc(stdin);
    /* Do not retain caller-supplied material past the oracle invocation. */
    volatile uint8_t *wipe=material;
    for (unsigned i=0;i<MATERIAL;i++) wipe[i]=0;
    free(material);
    return extra==EOF ? 0 : 7;
}

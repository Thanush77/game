
#include "AotBlockReplay.h"
#include <string.h>
static inline __attribute__((unused)) uint32_t read32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static inline __attribute__((unused)) uint64_t read64(const uint8_t *p) { uint64_t v;memcpy(&v,p,8);return v; }
static inline __attribute__((unused)) void write32(uint8_t *p,uint32_t v) { memcpy(p,&v,4); }
static inline __attribute__((unused)) void write64(uint8_t *p,uint64_t v) { memcpy(p,&v,8); }
static inline __attribute__((unused)) int separate_view(const PCAotReplayState *s,const uint8_t *p,unsigned bytes) {
    uintptr_t state=(uintptr_t)s,view=(uintptr_t)p;
    return !bytes || (view>=state ? view-state>=sizeof(*s) : state-view>=bytes);
}
static inline __attribute__((unused)) uint8_t *memory(PCAotReplayState *s,uint64_t address,unsigned bytes,int write) {
    if(bytes<=s->data_bytes && address>=s->data_address && address-s->data_address<=s->data_bytes-bytes)
        return s->data+(address-s->data_address);
    if(!write && s->aux && bytes<=s->aux_bytes && address>=s->aux_address && address-s->aux_address<=s->aux_bytes-bytes)
        return s->aux+(address-s->aux_address);
    return 0;
}
// Always inlined: every block works on a local state copy, so LLVM can then
// drop flag results that a later instruction overwrites before any reader.
static inline __attribute__((unused)) __attribute__((always_inline)) uint32_t flags32(uint32_t flags,uint32_t z,uint32_t cf,uint32_t of,uint32_t af) {
    uint32_t parity=(uint32_t)!(__builtin_popcount(z&255)&1);
    return (flags&~0x8d5U)|cf|(parity<<2)|(af<<4)|((z==0)<<6)|((z>>31)<<7)|(of<<11);
}
static inline __attribute__((unused)) __attribute__((always_inline)) uint32_t alu32(PCAotReplayState *s,unsigned op,uint32_t x,uint32_t y) {
    uint32_t z=0,cf=0,of=0,af=0;uint64_t wide;
    switch(op) {
    case 0:case 2:wide=(uint64_t)x+y+(op==2 && (s->flags&1));z=(uint32_t)wide;
        cf=(uint32_t)(wide>>32);of=((z^x)&(z^y))>>31;af=((x^y^z)>>4)&1;break;
    case 3:case 5:case 7:wide=(uint64_t)y+(op==3 && (s->flags&1));z=x-(uint32_t)wide;
        cf=(uint64_t)x<wide;of=((x^y)&(x^z))>>31;af=((x^y^z)>>4)&1;break;
    case 1:z=x|y;break;case 4:z=x&y;break;case 6:z=x^y;break;
    }
    s->flags=flags32(s->flags,z,cf,of,af);return z;
}
static inline __attribute__((unused)) __attribute__((always_inline)) uint32_t shift32(PCAotReplayState *s,unsigned op,uint32_t x,unsigned n) {
    n&=31;if(!n)return x;
    uint32_t z,cf,of;
    if(op==5) { cf=(x>>(n-1))&1;z=x>>n;of=((z<<1)^z)>>31; }
    else if(op==7) { cf=(x>>(n-1))&1;z=(x>>n)|((x>>31) ? (UINT32_MAX<<(32-n)) : 0);of=0; }
    else { cf=(x>>(32-n))&1;z=x<<n;of=(z>>31)^cf; }
    s->flags=flags32(s->flags,z,cf,of,0);return z;
}
static inline __attribute__((unused)) int condition(uint32_t f,unsigned cc) {
    unsigned cf=f&1,pf=(f>>2)&1,zf=(f>>6)&1,sf=(f>>7)&1,of=(f>>11)&1;
    switch(cc) {
    case 0:return of;case 1:return !of;case 2:return cf;case 3:return !cf;
    case 4:return zf;case 5:return !zf;case 6:return cf||zf;case 7:return !(cf||zf);
    case 8:return sf;case 9:return !sf;case 10:return pf;case 11:return !pf;
    case 12:return sf!=of;case 13:return sf==of;case 14:return zf||(sf!=of);case 15:return !zf&&(sf==of);
    }return 0;
}

static const uint8_t code_0[]={139,69,28,193,224,4,139,85,28,193,234,5,51,194,3,69,28,139,85,32,131,226,3,72,139,77,0,139,20,145,3,85,32,51,194,3,69,24,137,69,24,139,69,20,3,69,32,137,69,32,139,69,24,193,224,4,139,85,24,193,234,5,51,194,3,69,24,139,85,32,193,234,11,131,226,3,72,139,77,0,139,20,145,3,85,32,51,194,3,69,28,137,69,28,131,69,36,1,139,69,36,139,85,16,59,194,15,130,144,255,255,255};
static const uint8_t data_0[]={19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,1,216,105,67,1,0,0,0,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204,19,90,161,232,47,118,189,4,75,146,217,32,103,174,245,60,131,202,17,88,159,230,45,116,187,2,73,144,215,30,101,172,243,58,129,200,15,86,157,228,43,114,185,0,71,142,213,28,99,170,241,56,127,198,13,84,155,226,41,112,183,254,69,140,211,26,97,168,239,54,125,196,11,82,153,224,39,110,181,252,67,138,209,24,95,166,237,52,123,194,9,80,151,222,37,108,179,250,65,136,207,22,93,164,235,50,121,192,7,78,149,220,35,106,177,248,63,134,205,20,91,162,233,48,119,190,5,76,147,218,33,104,175,246,61,132,203,18,89,160,231,46,117,188,3,74,145,216,31,102,173,244,59,130,201,16,87,158,229,44,115,186,1,72,143,214,29,100,171,242,57,128,199,14,85,156,227,42,113,184,255,70,141,212,27,98,169,240,55,126,197,12,83,154,225,40,111,182,253,68,139,210,25,96,167,238,53,124,195,10,81,152,223,38,109,180,251,66,137,208,23,94,165,236,51,122,193,8,79,150,221,36,107,178,249,64,135,206,21,92,163,234,49,120,191,6,77,148,219,34,105,176,247,62,133,204};
static const uint8_t aux_0[]={17,46,75,104,133,162,191,220,249,22,51,80,109,138,167,196};
static inline __attribute__((unused)) __attribute__((always_inline)) int block_0(PCAotReplayState *out) {
    if(!out)return 0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;
    uint64_t address_0=s->reg[5]+UINT64_C(28);
    if(s->data_bytes<4 || address_0<s->data_address || address_0-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_0=s->data+(address_0-s->data_address);
    uint64_t address_2=s->reg[5]+UINT64_C(28);
    if(s->data_bytes<4 || address_2<s->data_address || address_2-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_2=s->data+(address_2-s->data_address);
    uint64_t address_5=s->reg[5]+UINT64_C(28);
    if(s->data_bytes<4 || address_5<s->data_address || address_5-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_5=s->data+(address_5-s->data_address);
    uint64_t address_6=s->reg[5]+UINT64_C(32);
    if(s->data_bytes<4 || address_6<s->data_address || address_6-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_6=s->data+(address_6-s->data_address);
    uint64_t address_8=s->reg[5]+UINT64_C(0);
    if(s->data_bytes<8 || address_8<s->data_address || address_8-s->data_address>s->data_bytes-8)return 0;
    uint8_t *mem_8=s->data+(address_8-s->data_address);
    uint64_t address_10=s->reg[5]+UINT64_C(32);
    if(s->data_bytes<4 || address_10<s->data_address || address_10-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_10=s->data+(address_10-s->data_address);
    uint64_t address_12=s->reg[5]+UINT64_C(24);
    if(s->data_bytes<4 || address_12<s->data_address || address_12-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_12=s->data+(address_12-s->data_address);
    uint64_t address_13=s->reg[5]+UINT64_C(24);
    if(s->data_bytes<4 || address_13<s->data_address || address_13-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_13=s->data+(address_13-s->data_address);
    uint64_t address_14=s->reg[5]+UINT64_C(20);
    if(s->data_bytes<4 || address_14<s->data_address || address_14-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_14=s->data+(address_14-s->data_address);
    uint64_t address_15=s->reg[5]+UINT64_C(32);
    if(s->data_bytes<4 || address_15<s->data_address || address_15-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_15=s->data+(address_15-s->data_address);
    uint64_t address_16=s->reg[5]+UINT64_C(32);
    if(s->data_bytes<4 || address_16<s->data_address || address_16-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_16=s->data+(address_16-s->data_address);
    uint64_t address_17=s->reg[5]+UINT64_C(24);
    if(s->data_bytes<4 || address_17<s->data_address || address_17-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_17=s->data+(address_17-s->data_address);
    uint64_t address_19=s->reg[5]+UINT64_C(24);
    if(s->data_bytes<4 || address_19<s->data_address || address_19-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_19=s->data+(address_19-s->data_address);
    uint64_t address_22=s->reg[5]+UINT64_C(24);
    if(s->data_bytes<4 || address_22<s->data_address || address_22-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_22=s->data+(address_22-s->data_address);
    uint64_t address_23=s->reg[5]+UINT64_C(32);
    if(s->data_bytes<4 || address_23<s->data_address || address_23-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_23=s->data+(address_23-s->data_address);
    uint64_t address_26=s->reg[5]+UINT64_C(0);
    if(s->data_bytes<8 || address_26<s->data_address || address_26-s->data_address>s->data_bytes-8)return 0;
    uint8_t *mem_26=s->data+(address_26-s->data_address);
    uint64_t address_28=s->reg[5]+UINT64_C(32);
    if(s->data_bytes<4 || address_28<s->data_address || address_28-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_28=s->data+(address_28-s->data_address);
    uint64_t address_30=s->reg[5]+UINT64_C(28);
    if(s->data_bytes<4 || address_30<s->data_address || address_30-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_30=s->data+(address_30-s->data_address);
    uint64_t address_31=s->reg[5]+UINT64_C(28);
    if(s->data_bytes<4 || address_31<s->data_address || address_31-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_31=s->data+(address_31-s->data_address);
    uint64_t address_32=s->reg[5]+UINT64_C(36);
    if(s->data_bytes<4 || address_32<s->data_address || address_32-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_32=s->data+(address_32-s->data_address);
    uint64_t address_33=s->reg[5]+UINT64_C(36);
    if(s->data_bytes<4 || address_33<s->data_address || address_33-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_33=s->data+(address_33-s->data_address);
    uint64_t address_34=s->reg[5]+UINT64_C(16);
    if(s->data_bytes<4 || address_34<s->data_address || address_34-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_34=s->data+(address_34-s->data_address);
    uint64_t next=s->ip+UINT64_C(112);
    uint64_t table_0_slot=s->reg[5]+UINT64_C(0);
    if(s->data_bytes<8 || table_0_slot<s->data_address || table_0_slot-s->data_address>s->data_bytes-8)return 0;
    uint8_t *table_0=memory(s,read64(s->data+(table_0_slot-s->data_address)),16,0);
    if(!table_0)return 0;
    s->ip=start+0;
    s->reg[0]=(uint32_t)(read32(mem_0));
    s->completed=1;
    s->ip=start+3;
    s->reg[0]=shift32(s,4,(uint32_t)(s->reg[0]),(uint32_t)(UINT64_C(4)));
    s->completed=2;
    s->ip=start+6;
    s->reg[2]=(uint32_t)(read32(mem_2));
    s->completed=3;
    s->ip=start+9;
    s->reg[2]=shift32(s,5,(uint32_t)(s->reg[2]),(uint32_t)(UINT64_C(5)));
    s->completed=4;
    s->ip=start+12;
    s->reg[0]=alu32(s,6,(uint32_t)(s->reg[0]),(uint32_t)(s->reg[2]));
    s->completed=5;
    s->ip=start+14;
    s->reg[0]=alu32(s,0,(uint32_t)(s->reg[0]),(uint32_t)(read32(mem_5)));
    s->completed=6;
    s->ip=start+17;
    s->reg[2]=(uint32_t)(read32(mem_6));
    s->completed=7;
    s->ip=start+20;
    s->reg[2]=alu32(s,4,(uint32_t)(s->reg[2]),(uint32_t)(UINT64_C(3)));
    s->completed=8;
    s->ip=start+23;
    s->reg[1]=read64(mem_8);
    s->completed=9;
    s->ip=start+27;
    uint8_t *mem_9=table_0+(s->reg[2]<<2);
    s->reg[2]=(uint32_t)(read32(mem_9));
    s->completed=10;
    s->ip=start+30;
    s->reg[2]=alu32(s,0,(uint32_t)(s->reg[2]),(uint32_t)(read32(mem_10)));
    s->completed=11;
    s->ip=start+33;
    s->reg[0]=alu32(s,6,(uint32_t)(s->reg[0]),(uint32_t)(s->reg[2]));
    s->completed=12;
    s->ip=start+35;
    s->reg[0]=alu32(s,0,(uint32_t)(s->reg[0]),(uint32_t)(read32(mem_12)));
    s->completed=13;
    s->ip=start+38;
    write32(mem_13,(uint32_t)(s->reg[0]));
    s->completed=14;
    s->ip=start+41;
    s->reg[0]=(uint32_t)(read32(mem_14));
    s->completed=15;
    s->ip=start+44;
    s->reg[0]=alu32(s,0,(uint32_t)(s->reg[0]),(uint32_t)(read32(mem_15)));
    s->completed=16;
    s->ip=start+47;
    write32(mem_16,(uint32_t)(s->reg[0]));
    s->completed=17;
    s->ip=start+50;
    s->reg[0]=(uint32_t)(read32(mem_17));
    s->completed=18;
    s->ip=start+53;
    s->reg[0]=shift32(s,4,(uint32_t)(s->reg[0]),(uint32_t)(UINT64_C(4)));
    s->completed=19;
    s->ip=start+56;
    s->reg[2]=(uint32_t)(read32(mem_19));
    s->completed=20;
    s->ip=start+59;
    s->reg[2]=shift32(s,5,(uint32_t)(s->reg[2]),(uint32_t)(UINT64_C(5)));
    s->completed=21;
    s->ip=start+62;
    s->reg[0]=alu32(s,6,(uint32_t)(s->reg[0]),(uint32_t)(s->reg[2]));
    s->completed=22;
    s->ip=start+64;
    s->reg[0]=alu32(s,0,(uint32_t)(s->reg[0]),(uint32_t)(read32(mem_22)));
    s->completed=23;
    s->ip=start+67;
    s->reg[2]=(uint32_t)(read32(mem_23));
    s->completed=24;
    s->ip=start+70;
    s->reg[2]=shift32(s,5,(uint32_t)(s->reg[2]),(uint32_t)(UINT64_C(11)));
    s->completed=25;
    s->ip=start+73;
    s->reg[2]=alu32(s,4,(uint32_t)(s->reg[2]),(uint32_t)(UINT64_C(3)));
    s->completed=26;
    s->ip=start+76;
    s->reg[1]=read64(mem_26);
    s->completed=27;
    s->ip=start+80;
    uint8_t *mem_27=table_0+(s->reg[2]<<2);
    s->reg[2]=(uint32_t)(read32(mem_27));
    s->completed=28;
    s->ip=start+83;
    s->reg[2]=alu32(s,0,(uint32_t)(s->reg[2]),(uint32_t)(read32(mem_28)));
    s->completed=29;
    s->ip=start+86;
    s->reg[0]=alu32(s,6,(uint32_t)(s->reg[0]),(uint32_t)(s->reg[2]));
    s->completed=30;
    s->ip=start+88;
    s->reg[0]=alu32(s,0,(uint32_t)(s->reg[0]),(uint32_t)(read32(mem_30)));
    s->completed=31;
    s->ip=start+91;
    write32(mem_31,(uint32_t)(s->reg[0]));
    s->completed=32;
    s->ip=start+94;
    write32(mem_32,alu32(s,0,(uint32_t)(read32(mem_32)),(uint32_t)(UINT64_C(1))));
    s->completed=33;
    s->ip=start+98;
    s->reg[0]=(uint32_t)(read32(mem_33));
    s->completed=34;
    s->ip=start+101;
    s->reg[2]=(uint32_t)(read32(mem_34));
    s->completed=35;
    s->ip=start+104;
    (void)alu32(s,7,(uint32_t)(s->reg[0]),(uint32_t)(s->reg[2]));
    s->completed=36;
    s->ip=start+106;
    if(condition(s->flags,2))next+=UINT64_C(18446744073709551504);
    s->completed=37;
    s->ip=next;accepted=1;
    out->reg[0]=s->reg[0];
    out->reg[1]=s->reg[1];
    out->reg[2]=s->reg[2];
    out->flags=s->flags;
    out->ip=s->ip;out->completed=s->completed;return accepted;
}
static unsigned batch_0(PCAotReplayState *out,unsigned budget,unsigned *blocks) {
    if(!out || !blocks)return 0;*blocks=0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    if(budget<37)return 0;
    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;
    do {
        int accepted=block_0(&local);
        total+=local.completed;if(accepted)full++;
        if(!accepted || !local.completed || local.ip!=start)break;
    } while(37<=budget-total);
    out->reg[0]=local.reg[0];
    out->reg[1]=local.reg[1];
    out->reg[2]=local.reg[2];
    out->flags=local.flags;
    out->ip=local.ip;out->completed=total;*blocks=full;return total;
}
static const uint8_t code_1[]={72,139,69,40,72,139,85,32,139,77,60,137,77,24,72,137,193,139,69,24,65,137,192};
static const uint8_t data_1[]={4,0,0,0,0,0,0,0,70,33,0,64,1,0,0,0,136,253,0,112,0,0,0,0,140,253,0,112,0,0,0,0,37,0,0,0,4,0,0,0};
static const uint8_t aux_1[]={0};
static inline __attribute__((unused)) __attribute__((always_inline)) int block_1(PCAotReplayState *out) {
    if(!out)return 0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;
    uint64_t address_0=s->reg[5]+UINT64_C(40);
    if(s->data_bytes<8 || address_0<s->data_address || address_0-s->data_address>s->data_bytes-8)return 0;
    uint8_t *mem_0=s->data+(address_0-s->data_address);
    uint64_t address_1=s->reg[5]+UINT64_C(32);
    if(s->data_bytes<8 || address_1<s->data_address || address_1-s->data_address>s->data_bytes-8)return 0;
    uint8_t *mem_1=s->data+(address_1-s->data_address);
    uint64_t address_2=s->reg[5]+UINT64_C(60);
    if(s->data_bytes<4 || address_2<s->data_address || address_2-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_2=s->data+(address_2-s->data_address);
    uint64_t address_3=s->reg[5]+UINT64_C(24);
    if(s->data_bytes<4 || address_3<s->data_address || address_3-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_3=s->data+(address_3-s->data_address);
    uint64_t address_5=s->reg[5]+UINT64_C(24);
    if(s->data_bytes<4 || address_5<s->data_address || address_5-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_5=s->data+(address_5-s->data_address);
    uint64_t next=s->ip+UINT64_C(23);
    s->ip=start+0;
    s->reg[0]=read64(mem_0);
    s->completed=1;
    s->ip=start+4;
    s->reg[2]=read64(mem_1);
    s->completed=2;
    s->ip=start+8;
    s->reg[1]=(uint32_t)(read32(mem_2));
    s->completed=3;
    s->ip=start+11;
    write32(mem_3,(uint32_t)(s->reg[1]));
    s->completed=4;
    s->ip=start+14;
    s->reg[1]=s->reg[0];
    s->completed=5;
    s->ip=start+17;
    s->reg[0]=(uint32_t)(read32(mem_5));
    s->completed=6;
    s->ip=start+20;
    s->reg[8]=(uint32_t)(s->reg[0]);
    s->completed=7;
    s->ip=next;accepted=1;
    out->reg[0]=s->reg[0];
    out->reg[1]=s->reg[1];
    out->reg[2]=s->reg[2];
    out->reg[8]=s->reg[8];
    out->ip=s->ip;out->completed=s->completed;return accepted;
}
static unsigned batch_1(PCAotReplayState *out,unsigned budget,unsigned *blocks) {
    if(!out || !blocks)return 0;*blocks=0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    if(budget<7)return 0;
    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;
    do {
        int accepted=block_1(&local);
        total+=local.completed;if(accepted)full++;
        if(!accepted || !local.completed || local.ip!=start)break;
    } while(7<=budget-total);
    out->reg[0]=local.reg[0];
    out->reg[1]=local.reg[1];
    out->reg[2]=local.reg[2];
    out->reg[8]=local.reg[8];
    out->ip=local.ip;out->completed=total;*blocks=full;return total;
}
static const uint8_t code_2[]={139,69,0,131,248,255,15,133,5,121,48,0};
static const uint8_t data_2[]={156,36,0,0};
static const uint8_t aux_2[]={0};
static inline __attribute__((unused)) __attribute__((always_inline)) int block_2(PCAotReplayState *out) {
    if(!out)return 0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;
    uint64_t address_0=s->reg[5]+UINT64_C(0);
    if(s->data_bytes<4 || address_0<s->data_address || address_0-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_0=s->data+(address_0-s->data_address);
    uint64_t next=s->ip+UINT64_C(12);
    s->ip=start+0;
    s->reg[0]=(uint32_t)(read32(mem_0));
    s->completed=1;
    s->ip=start+3;
    (void)alu32(s,7,(uint32_t)(s->reg[0]),(uint32_t)(UINT64_C(18446744073709551615)));
    s->completed=2;
    s->ip=start+6;
    if(condition(s->flags,5))next+=UINT64_C(3176709);
    s->completed=3;
    s->ip=next;accepted=1;
    out->reg[0]=s->reg[0];
    out->flags=s->flags;
    out->ip=s->ip;out->completed=s->completed;return accepted;
}
static unsigned batch_2(PCAotReplayState *out,unsigned budget,unsigned *blocks) {
    if(!out || !blocks)return 0;*blocks=0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    if(budget<3)return 0;
    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;
    do {
        int accepted=block_2(&local);
        total+=local.completed;if(accepted)full++;
        if(!accepted || !local.completed || local.ip!=start)break;
    } while(3<=budget-total);
    out->reg[0]=local.reg[0];
    out->flags=local.flags;
    out->ip=local.ip;out->completed=total;*blocks=full;return total;
}
static const uint8_t code_3[]={72,139,69,40,72,139,85,32,139,77,56,137,77,16,72,137,193,139,69,16,65,137,192};
static const uint8_t data_3[]={3,0,0,0,32,0,0,0,4,0,0,0,0,0,0,0,96,95,6,64,1,0,0,0,136,253,0,112,0,0,0,0,140,253,0,112,0,0,0,0,2,0,0,0};
static const uint8_t aux_3[]={0};
static inline __attribute__((unused)) __attribute__((always_inline)) int block_3(PCAotReplayState *out) {
    if(!out)return 0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;
    uint64_t address_0=s->reg[5]+UINT64_C(40);
    if(s->data_bytes<8 || address_0<s->data_address || address_0-s->data_address>s->data_bytes-8)return 0;
    uint8_t *mem_0=s->data+(address_0-s->data_address);
    uint64_t address_1=s->reg[5]+UINT64_C(32);
    if(s->data_bytes<8 || address_1<s->data_address || address_1-s->data_address>s->data_bytes-8)return 0;
    uint8_t *mem_1=s->data+(address_1-s->data_address);
    uint64_t address_2=s->reg[5]+UINT64_C(56);
    if(s->data_bytes<4 || address_2<s->data_address || address_2-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_2=s->data+(address_2-s->data_address);
    uint64_t address_3=s->reg[5]+UINT64_C(16);
    if(s->data_bytes<4 || address_3<s->data_address || address_3-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_3=s->data+(address_3-s->data_address);
    uint64_t address_5=s->reg[5]+UINT64_C(16);
    if(s->data_bytes<4 || address_5<s->data_address || address_5-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_5=s->data+(address_5-s->data_address);
    uint64_t next=s->ip+UINT64_C(23);
    s->ip=start+0;
    s->reg[0]=read64(mem_0);
    s->completed=1;
    s->ip=start+4;
    s->reg[2]=read64(mem_1);
    s->completed=2;
    s->ip=start+8;
    s->reg[1]=(uint32_t)(read32(mem_2));
    s->completed=3;
    s->ip=start+11;
    write32(mem_3,(uint32_t)(s->reg[1]));
    s->completed=4;
    s->ip=start+14;
    s->reg[1]=s->reg[0];
    s->completed=5;
    s->ip=start+17;
    s->reg[0]=(uint32_t)(read32(mem_5));
    s->completed=6;
    s->ip=start+20;
    s->reg[8]=(uint32_t)(s->reg[0]);
    s->completed=7;
    s->ip=next;accepted=1;
    out->reg[0]=s->reg[0];
    out->reg[1]=s->reg[1];
    out->reg[2]=s->reg[2];
    out->reg[8]=s->reg[8];
    out->ip=s->ip;out->completed=s->completed;return accepted;
}
static unsigned batch_3(PCAotReplayState *out,unsigned budget,unsigned *blocks) {
    if(!out || !blocks)return 0;*blocks=0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    if(budget<7)return 0;
    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;
    do {
        int accepted=block_3(&local);
        total+=local.completed;if(accepted)full++;
        if(!accepted || !local.completed || local.ip!=start)break;
    } while(7<=budget-total);
    out->reg[0]=local.reg[0];
    out->reg[1]=local.reg[1];
    out->reg[2]=local.reg[2];
    out->reg[8]=local.reg[8];
    out->ip=local.ip;out->completed=total;*blocks=full;return total;
}
static const uint8_t code_4[]={139,69,60,139,85,56,59,194,15,133,202,251,131,2};
static const uint8_t data_4[]={2,0,0,0,4,0,0,0};
static const uint8_t aux_4[]={0};
static inline __attribute__((unused)) __attribute__((always_inline)) int block_4(PCAotReplayState *out) {
    if(!out)return 0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;
    uint64_t address_0=s->reg[5]+UINT64_C(60);
    if(s->data_bytes<4 || address_0<s->data_address || address_0-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_0=s->data+(address_0-s->data_address);
    uint64_t address_1=s->reg[5]+UINT64_C(56);
    if(s->data_bytes<4 || address_1<s->data_address || address_1-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_1=s->data+(address_1-s->data_address);
    uint64_t next=s->ip+UINT64_C(14);
    s->ip=start+0;
    s->reg[0]=(uint32_t)(read32(mem_0));
    s->completed=1;
    s->ip=start+3;
    s->reg[2]=(uint32_t)(read32(mem_1));
    s->completed=2;
    s->ip=start+6;
    (void)alu32(s,7,(uint32_t)(s->reg[0]),(uint32_t)(s->reg[2]));
    s->completed=3;
    s->ip=start+8;
    if(condition(s->flags,5))next+=UINT64_C(42204106);
    s->completed=4;
    s->ip=next;accepted=1;
    out->reg[0]=s->reg[0];
    out->reg[2]=s->reg[2];
    out->flags=s->flags;
    out->ip=s->ip;out->completed=s->completed;return accepted;
}
static unsigned batch_4(PCAotReplayState *out,unsigned budget,unsigned *blocks) {
    if(!out || !blocks)return 0;*blocks=0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    if(budget<4)return 0;
    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;
    do {
        int accepted=block_4(&local);
        total+=local.completed;if(accepted)full++;
        if(!accepted || !local.completed || local.ip!=start)break;
    } while(4<=budget-total);
    out->reg[0]=local.reg[0];
    out->reg[2]=local.reg[2];
    out->flags=local.flags;
    out->ip=local.ip;out->completed=total;*blocks=full;return total;
}
static const uint8_t code_5[]={139,69,32,3,69,40,137,69,40,72,139,69,72,72,139,85,96,72,137,193};
static const uint8_t data_5[]={8,0,0,0,8,0,0,0,0,0,0,0,8,0,0,0,48,253,0,112,0,0,0,0,237,28,118,67,1,0,0,0,0,0,0,64,1,0,0,0,72,253,0,112,0,0,0,0,64,253,0,112,0,0,0,0,8,0,0,0,0,0,0,0,56,253,0,112,0,0,0,0};
static const uint8_t aux_5[]={0};
static inline __attribute__((unused)) __attribute__((always_inline)) int block_5(PCAotReplayState *out) {
    if(!out)return 0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;
    uint64_t address_0=s->reg[5]+UINT64_C(32);
    if(s->data_bytes<4 || address_0<s->data_address || address_0-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_0=s->data+(address_0-s->data_address);
    uint64_t address_1=s->reg[5]+UINT64_C(40);
    if(s->data_bytes<4 || address_1<s->data_address || address_1-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_1=s->data+(address_1-s->data_address);
    uint64_t address_2=s->reg[5]+UINT64_C(40);
    if(s->data_bytes<4 || address_2<s->data_address || address_2-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_2=s->data+(address_2-s->data_address);
    uint64_t address_3=s->reg[5]+UINT64_C(72);
    if(s->data_bytes<8 || address_3<s->data_address || address_3-s->data_address>s->data_bytes-8)return 0;
    uint8_t *mem_3=s->data+(address_3-s->data_address);
    uint64_t address_4=s->reg[5]+UINT64_C(96);
    if(s->data_bytes<8 || address_4<s->data_address || address_4-s->data_address>s->data_bytes-8)return 0;
    uint8_t *mem_4=s->data+(address_4-s->data_address);
    uint64_t next=s->ip+UINT64_C(20);
    s->ip=start+0;
    s->reg[0]=(uint32_t)(read32(mem_0));
    s->completed=1;
    s->ip=start+3;
    s->reg[0]=alu32(s,0,(uint32_t)(s->reg[0]),(uint32_t)(read32(mem_1)));
    s->completed=2;
    s->ip=start+6;
    write32(mem_2,(uint32_t)(s->reg[0]));
    s->completed=3;
    s->ip=start+9;
    s->reg[0]=read64(mem_3);
    s->completed=4;
    s->ip=start+13;
    s->reg[2]=read64(mem_4);
    s->completed=5;
    s->ip=start+17;
    s->reg[1]=s->reg[0];
    s->completed=6;
    s->ip=next;accepted=1;
    out->reg[0]=s->reg[0];
    out->reg[1]=s->reg[1];
    out->reg[2]=s->reg[2];
    out->flags=s->flags;
    out->ip=s->ip;out->completed=s->completed;return accepted;
}
static unsigned batch_5(PCAotReplayState *out,unsigned budget,unsigned *blocks) {
    if(!out || !blocks)return 0;*blocks=0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    if(budget<6)return 0;
    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;
    do {
        int accepted=block_5(&local);
        total+=local.completed;if(accepted)full++;
        if(!accepted || !local.completed || local.ip!=start)break;
    } while(6<=budget-total);
    out->reg[0]=local.reg[0];
    out->reg[1]=local.reg[1];
    out->reg[2]=local.reg[2];
    out->flags=local.flags;
    out->ip=local.ip;out->completed=total;*blocks=full;return total;
}
static const uint8_t code_6[]={199,69,8,0,0,0,0,233,181,114,152,255};
static const uint8_t data_6[]={7,0,0,0};
static const uint8_t aux_6[]={0};
static inline __attribute__((unused)) __attribute__((always_inline)) int block_6(PCAotReplayState *out) {
    if(!out)return 0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;
    uint64_t address_0=s->reg[5]+UINT64_C(8);
    if(s->data_bytes<4 || address_0<s->data_address || address_0-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_0=s->data+(address_0-s->data_address);
    uint64_t next=s->ip+UINT64_C(12);
    s->ip=start+0;
    write32(mem_0,(uint32_t)(UINT64_C(0)));
    s->completed=1;
    s->ip=start+7;
    next+=UINT64_C(18446744073702765237);
    s->completed=2;
    s->ip=next;accepted=1;
    out->ip=s->ip;out->completed=s->completed;return accepted;
}
static unsigned batch_6(PCAotReplayState *out,unsigned budget,unsigned *blocks) {
    if(!out || !blocks)return 0;*blocks=0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    if(budget<2)return 0;
    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;
    do {
        int accepted=block_6(&local);
        total+=local.completed;if(accepted)full++;
        if(!accepted || !local.completed || local.ip!=start)break;
    } while(2<=budget-total);
    out->ip=local.ip;out->completed=total;*blocks=full;return total;
}
static const uint8_t code_7[]={72,139,69,40,72,139,85,32,139,77,56,137,77,8,72,137,193,139,69,8,65,137,192};
static const uint8_t data_7[]={4,0,0,0,0,0,0,0,1,0,0,0,32,0,0,0,4,0,0,0,0,0,0,0,3,215,9,64,1,0,0,0,136,253,0,112,0,0,0,0,140,253,0,112,0,0,0,0,4,0,0,0};
static const uint8_t aux_7[]={0};
static inline __attribute__((unused)) __attribute__((always_inline)) int block_7(PCAotReplayState *out) {
    if(!out)return 0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;
    uint64_t address_0=s->reg[5]+UINT64_C(40);
    if(s->data_bytes<8 || address_0<s->data_address || address_0-s->data_address>s->data_bytes-8)return 0;
    uint8_t *mem_0=s->data+(address_0-s->data_address);
    uint64_t address_1=s->reg[5]+UINT64_C(32);
    if(s->data_bytes<8 || address_1<s->data_address || address_1-s->data_address>s->data_bytes-8)return 0;
    uint8_t *mem_1=s->data+(address_1-s->data_address);
    uint64_t address_2=s->reg[5]+UINT64_C(56);
    if(s->data_bytes<4 || address_2<s->data_address || address_2-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_2=s->data+(address_2-s->data_address);
    uint64_t address_3=s->reg[5]+UINT64_C(8);
    if(s->data_bytes<4 || address_3<s->data_address || address_3-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_3=s->data+(address_3-s->data_address);
    uint64_t address_5=s->reg[5]+UINT64_C(8);
    if(s->data_bytes<4 || address_5<s->data_address || address_5-s->data_address>s->data_bytes-4)return 0;
    uint8_t *mem_5=s->data+(address_5-s->data_address);
    uint64_t next=s->ip+UINT64_C(23);
    s->ip=start+0;
    s->reg[0]=read64(mem_0);
    s->completed=1;
    s->ip=start+4;
    s->reg[2]=read64(mem_1);
    s->completed=2;
    s->ip=start+8;
    s->reg[1]=(uint32_t)(read32(mem_2));
    s->completed=3;
    s->ip=start+11;
    write32(mem_3,(uint32_t)(s->reg[1]));
    s->completed=4;
    s->ip=start+14;
    s->reg[1]=s->reg[0];
    s->completed=5;
    s->ip=start+17;
    s->reg[0]=(uint32_t)(read32(mem_5));
    s->completed=6;
    s->ip=start+20;
    s->reg[8]=(uint32_t)(s->reg[0]);
    s->completed=7;
    s->ip=next;accepted=1;
    out->reg[0]=s->reg[0];
    out->reg[1]=s->reg[1];
    out->reg[2]=s->reg[2];
    out->reg[8]=s->reg[8];
    out->ip=s->ip;out->completed=s->completed;return accepted;
}
static unsigned batch_7(PCAotReplayState *out,unsigned budget,unsigned *blocks) {
    if(!out || !blocks)return 0;*blocks=0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    if(budget<7)return 0;
    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;
    do {
        int accepted=block_7(&local);
        total+=local.completed;if(accepted)full++;
        if(!accepted || !local.completed || local.ip!=start)break;
    } while(7<=budget-total);
    out->reg[0]=local.reg[0];
    out->reg[1]=local.reg[1];
    out->reg[2]=local.reg[2];
    out->reg[8]=local.reg[8];
    out->ip=local.ip;out->completed=total;*blocks=full;return total;
}
static const uint8_t code_8[]={133,192,15,132,244,0,0,0};
static const uint8_t data_8[]={0};
static const uint8_t aux_8[]={0};
static inline __attribute__((unused)) __attribute__((always_inline)) int block_8(PCAotReplayState *out) {
    if(!out)return 0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;
    uint64_t next=s->ip+UINT64_C(8);
    s->ip=start+0;
    (void)alu32(s,4,(uint32_t)(s->reg[0]),(uint32_t)(s->reg[0]));
    s->completed=1;
    s->ip=start+2;
    if(condition(s->flags,4))next+=UINT64_C(244);
    s->completed=2;
    s->ip=next;accepted=1;
    out->flags=s->flags;
    out->ip=s->ip;out->completed=s->completed;return accepted;
}
static unsigned batch_8(PCAotReplayState *out,unsigned budget,unsigned *blocks) {
    if(!out || !blocks)return 0;*blocks=0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    if(budget<2)return 0;
    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;
    do {
        int accepted=block_8(&local);
        total+=local.completed;if(accepted)full++;
        if(!accepted || !local.completed || local.ip!=start)break;
    } while(2<=budget-total);
    out->flags=local.flags;
    out->ip=local.ip;out->completed=total;*blocks=full;return total;
}
static const uint8_t code_9[]={133,246,117,7};
static const uint8_t data_9[]={0};
static const uint8_t aux_9[]={0};
static inline __attribute__((unused)) __attribute__((always_inline)) int block_9(PCAotReplayState *out) {
    if(!out)return 0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;
    uint64_t next=s->ip+UINT64_C(4);
    s->ip=start+0;
    (void)alu32(s,4,(uint32_t)(s->reg[6]),(uint32_t)(s->reg[6]));
    s->completed=1;
    s->ip=start+2;
    if(condition(s->flags,5))next+=UINT64_C(7);
    s->completed=2;
    s->ip=next;accepted=1;
    out->flags=s->flags;
    out->ip=s->ip;out->completed=s->completed;return accepted;
}
static unsigned batch_9(PCAotReplayState *out,unsigned budget,unsigned *blocks) {
    if(!out || !blocks)return 0;*blocks=0;out->completed=0;
    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||
       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;
    if(budget<2)return 0;
    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;
    do {
        int accepted=block_9(&local);
        total+=local.completed;if(accepted)full++;
        if(!accepted || !local.completed || local.ip!=start)break;
    } while(2<=budget-total);
    out->flags=local.flags;
    out->ip=local.ip;out->completed=total;*blocks=full;return total;
}
const PCAotReplayBlock pc_aot_replay_blocks[]={{UINT64_C(5421135421),{UINT64_C(33),UINT64_C(5425977345),UINT64_C(64),UINT64_C(1879113024),UINT64_C(1879112848),UINT64_C(1879112880),UINT64_C(1879113056),UINT64_C(0),UINT64_C(8),UINT64_C(1879113024),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0)},UINT64_C(1879109632),UINT64_C(290701),647,37,112,4096,code_0,data_0,block_0,UINT64_C(5425977345),16,1,aux_0,{3248,0,0,0},{5,0,0,0},{0,0,0,0},batch_0},
{UINT64_C(5424581842),{UINT64_C(4),UINT64_C(5368709120),UINT64_C(37),UINT64_C(1879113096),UINT64_C(1879112832),UINT64_C(1879112864),UINT64_C(1879113092),UINT64_C(0),UINT64_C(1879113068),UINT64_C(1879113096),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0)},UINT64_C(1879112888),UINT64_C(13712),659,7,23,40,code_1,data_1,block_1,UINT64_C(0),0,0,aux_1,{0,0,0,0},{0,0,0,0},{0,0,0,0},batch_1},
{UINT64_C(5426324382),{UINT64_C(1879113032),UINT64_C(5368719031),UINT64_C(1879113032),UINT64_C(1879113060),UINT64_C(1879112944),UINT64_C(1879113008),UINT64_C(1879113056),UINT64_C(0),UINT64_C(8),UINT64_C(8),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0)},UINT64_C(1879113008),UINT64_C(4539),582,3,12,4,code_2,data_2,block_2,UINT64_C(0),0,0,aux_2,{0,0,0,0},{0,0,0,0},{0,0,0,0},batch_2},
{UINT64_C(5424243589),{UINT64_C(4),UINT64_C(5368709120),UINT64_C(2),UINT64_C(1879113096),UINT64_C(1879112832),UINT64_C(1879112864),UINT64_C(1879113092),UINT64_C(0),UINT64_C(1879113068),UINT64_C(1879113096),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0)},UINT64_C(1879112880),UINT64_C(185),514,7,23,44,code_3,data_3,block_3,UINT64_C(0),0,0,aux_3,{0,0,0,0},{0,0,0,0},{0,0,0,0},batch_3},
{UINT64_C(5382039469),{UINT64_C(4),UINT64_C(5368709120),UINT64_C(2),UINT64_C(1879113096),UINT64_C(1879112832),UINT64_C(1879112864),UINT64_C(1879113092),UINT64_C(0),UINT64_C(1879113068),UINT64_C(1879113096),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0)},UINT64_C(1879112920),UINT64_C(268),514,4,14,8,code_4,data_4,block_4,UINT64_C(0),0,0,aux_4,{0,0,0,0},{0,0,0,0},{0,0,0,0},batch_4},
{UINT64_C(5390729096),{UINT64_C(8),UINT64_C(5369070569),UINT64_C(8),UINT64_C(1879113060),UINT64_C(1879112848),UINT64_C(1879112880),UINT64_C(1879113056),UINT64_C(0),UINT64_C(8),UINT64_C(8),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0)},UINT64_C(1879112912),UINT64_C(124),582,6,20,72,code_5,data_5,block_5,UINT64_C(0),0,0,aux_5,{0,0,0,0},{0,0,0,0},{0,0,0,0},batch_5},
{UINT64_C(5429441788),{UINT64_C(193444),UINT64_C(1879113104),UINT64_C(1879113068),UINT64_C(1879113096),UINT64_C(1879112752),UINT64_C(1879112784),UINT64_C(1879113092),UINT64_C(0),UINT64_C(4),UINT64_C(1879113096),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0)},UINT64_C(1879112792),UINT64_C(371),535,2,12,4,code_6,data_6,block_6,UINT64_C(0),0,0,aux_6,{0,0,0,0},{0,0,0,0},{0,0,0,0},batch_6},
{UINT64_C(5421365074),{UINT64_C(4),UINT64_C(5368709120),UINT64_C(4),UINT64_C(1879113096),UINT64_C(1879112832),UINT64_C(1879112864),UINT64_C(1879113092),UINT64_C(0),UINT64_C(1879113068),UINT64_C(1879113096),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0),UINT64_C(0)},UINT64_C(1879112872),UINT64_C(52),582,7,23,52,code_7,data_7,block_7,UINT64_C(0),0,0,aux_7,{0,0,0,0},{0,0,0,0},{0,0,0,0},batch_7},
{UINT64_C(6174224978),{UINT64_C(1),UINT64_C(6174597854),UINT64_C(6241772915),UINT64_C(77),UINT64_C(1879108880),UINT64_C(6174587540),UINT64_C(6241769240),UINT64_C(6241772912),UINT64_C(43702),UINT64_C(64),UINT64_C(0),UINT64_C(6174625280),UINT64_C(6241765776),UINT64_C(6174015488),UINT64_C(72),UINT64_C(68)},UINT64_C(0),UINT64_C(88),514,2,8,0,code_8,data_8,block_8,UINT64_C(0),0,0,aux_8,{0,0,0,0},{0,0,0,0},{0,0,0,0},batch_8},
{UINT64_C(6241383279),{UINT64_C(0),UINT64_C(18446744073709551615),UINT64_C(1879113184),UINT64_C(5401343264),UINT64_C(1879113136),UINT64_C(268435456),UINT64_C(0),UINT64_C(53248),UINT64_C(0),UINT64_C(1879113192),UINT64_C(18446744073709551615),UINT64_C(180),UINT64_C(0),UINT64_C(0),UINT64_C(5401359536),UINT64_C(0)},UINT64_C(0),UINT64_C(1),582,2,4,0,code_9,data_9,block_9,UINT64_C(0),0,0,aux_9,{0,0,0,0},{0,0,0,0},{0,0,0,0},batch_9}};
const size_t pc_aot_replay_count=10;

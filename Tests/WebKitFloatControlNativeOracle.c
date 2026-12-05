// Reuse the independent Intel instruction executor, not the emulator.
#define main scalar_reference_main
#include "WebKitScalarFloatNativeOracle.c"
#undef main
int main(void) {
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native flush-control scalar SSE\",\"cases\":[");
    const unsigned kinds[]={1,2,3,5,6,7};
    for(unsigned width=32;width<=64;width*=2)for(unsigned op=0;op<6;op++)for(unsigned mode=0;mode<4;mode++)for(unsigned i=0;i<128;i++) {
        vector a=random_vector(),b=random_vector();
        uint64_t av,bv;
        if(width==32){av=(random64()&UINT64_C(0x807fffff))|((120+i%16)<<23);bv=(random64()&UINT64_C(0x807fffff))|((120+(i*7)%16)<<23);}
        else{av=(random64()&UINT64_C(0x800fffffffffffff))|((uint64_t)(1000+i%40)<<52);bv=(random64()&UINT64_C(0x800fffffffffffff))|((uint64_t)(1000+(i*7)%40)<<52);}
        if(i<8)av=(i&1?UINT64_C(1)<<(width-1):0)|(i<4?0:i);
        if(i>=8&&i<16)bv=(i&1?UINT64_C(1)<<(width-1):0)|(i<12?0:i);
        memcpy(a.bytes,&av,width/8);memcpy(b.bytes,&bv,width/8);
        record(kinds[op],64,width,0,0,a,b,0x1f80|((mode&1)?0x40:0)|((mode&2)?0x8000:0)|(i&1?5:0),0xad7);
    }
    printf("],\"caseCount\":%u}\n",count);return 0;
}

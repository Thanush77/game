/* Independent Intel x64 scalar SSE oracle; authored inputs, real instructions.
 * Build with clang -arch x86_64 -O2. No executable allocation or guest engine. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <emmintrin.h>
#if !defined(__x86_64__)
#error This oracle must execute the x86_64 instruction set.
#endif
static uint64_t rng=UINT64_C(0x762f05b4a918ec3d);
static uint64_t random64(void){rng^=rng<<13;rng^=rng>>7;rng^=rng<<17;return rng;}
typedef struct {unsigned char bytes[16];} vector;
static void print_vector(vector v){for(unsigned i=0;i<16;i++)printf("%02x",v.bytes[i]);}
static void native(unsigned kind,unsigned width,unsigned precision,unsigned source,uint64_t integer,
                   vector a,vector b,uint32_t csr,uint64_t flags,vector *result,uint32_t *final_csr,uint64_t *final_flags,uint64_t *scalar_result) {
    vector out=a;uint32_t saved;uint64_t scalar=integer;
    __asm__ volatile("stmxcsr %0":"=m"(saved));
#define RUN(instruction,finish,constraint) __asm__ volatile( \
    "ldmxcsr %[csr];movdqu %[a],%%xmm4;movdqu %[b],%%xmm5;pushq %[flags];popfq;" instruction \
    ";pushfq;popq %[ff];stmxcsr %[fc];" finish \
    :[out]"+m"(out),[ff]"=&r"(*final_flags),[fc]"=m"(*final_csr),[scalar]"+&r"(scalar) \
    :[csr]"m"(csr),[a]"m"(a),[b]"m"(b),[flags]"r"(flags),[integer]constraint(integer) \
    :"xmm4","xmm5","cc","memory")
#define CVT(op) do { \
    if(source){if(width==64){RUN(op "q %[integer],%%xmm4","movdqu %%xmm4,%[out]","m");} \
        else {RUN(op "l %[integer],%%xmm4","movdqu %%xmm4,%[out]","m");}} \
    else {if(width==64){RUN(op "q %[integer],%%xmm4","movdqu %%xmm4,%[out]","r");} \
        else {RUN(op "l %k[integer],%%xmm4","movdqu %%xmm4,%[out]","r");}} \
}while(0)
#define BINARY(op) do {if(source){RUN(op " %[b],%%xmm4","movdqu %%xmm4,%[out]","r");} \
    else {RUN(op " %%xmm5,%%xmm4","movdqu %%xmm4,%[out]","r");}}while(0)
#define MOVE(op) do { \
    if(source==0){RUN(op " %%xmm5,%%xmm4","movdqu %%xmm4,%[out]","r");} \
    else if(source==1){RUN(op " %[b],%%xmm4","movdqu %%xmm4,%[out]","r");} \
    else if(source==2){RUN(op " %%xmm5,%%xmm4","movdqu %%xmm4,%[out]","r");} \
    else {RUN(op " %%xmm5,%[out]","","r");} \
}while(0)
#define CVTT(op) do { \
    if(source){if(width==64){RUN(op "q %[b],%[scalar]","movdqu %%xmm4,%[out]","r");} \
        else {RUN(op "l %[b],%k[scalar]","movdqu %%xmm4,%[out]","r");}} \
    else {if(width==64){RUN(op "q %%xmm5,%[scalar]","movdqu %%xmm4,%[out]","r");} \
        else {RUN(op "l %%xmm5,%k[scalar]","movdqu %%xmm4,%[out]","r");}} \
}while(0)
    if(kind==0){if(precision==32){CVT("cvtsi2ss");}else {CVT("cvtsi2sd");}}
    else if(kind==1){if(precision==32){BINARY("addss");}else {BINARY("addsd");}}
    else if(kind==2){if(precision==32){BINARY("mulss");}else {BINARY("mulsd");}}
    else if(kind==3){if(precision==32){BINARY("ucomiss");}else {BINARY("ucomisd");}}
    else if(kind==4){if(precision==32){MOVE("movss");}else {MOVE("movsd");}}
    else if(kind==5){if(precision==32){BINARY("subss");}else {BINARY("subsd");}}
    else if(kind==6){if(precision==32){BINARY("divss");}else {BINARY("divsd");}}
    else {if(precision==32){CVTT("cvttss2si");}else {CVTT("cvttsd2si");}}
    __asm__ volatile("ldmxcsr %0"::"m"(saved));*result=out;*scalar_result=scalar;
#undef CVTT
#undef MOVE
#undef BINARY
#undef CVT
#undef RUN
}
static unsigned count;
static void record(unsigned kind,unsigned width,unsigned precision,unsigned source,uint64_t integer,
                   vector a,vector b,uint32_t csr,uint64_t flags) {
    static const char *names[]={"convert","add","multiply","compare","move","subtract","divide","truncate"};
    vector value;uint32_t final_csr;uint64_t final_flags,scalar_result;
    native(kind,width,precision,source,integer,a,b,csr,flags,&value,&final_csr,&final_flags,&scalar_result);
    printf("%s{\"op\":\"%s\",\"width\":%u,\"floatWidth\":%u,\"source\":%u,\"integer\":\"%016" PRIx64
        "\",\"scalarResult\":\"%016" PRIx64 "\",\"initialCSR\":%u,\"csr\":%u,\"initialFlags\":%u,\"flags\":%u,\"a\":\"",
        count?",":"",names[kind],width,precision,source,integer,scalar_result,csr,final_csr,(unsigned)flags,(unsigned)final_flags);
    print_vector(a);printf("\",\"b\":\"");print_vector(b);printf("\",\"value\":\"");print_vector(value);printf("\"}");count++;
}
static vector random_vector(void){vector value;for(unsigned i=0;i<16;i++)value.bytes[i]=(unsigned char)random64();return value;}
static vector word_shuffle(vector input,unsigned high,unsigned immediate) {
    __m128i value=_mm_loadu_si128((const __m128i *)&input),result;
#define WORD_CASE(i) case (i): result=high?_mm_shufflehi_epi16(value,(i)):_mm_shufflelo_epi16(value,(i));break;
#define WORD_BLOCK(b) WORD_CASE(b) WORD_CASE(b+1) WORD_CASE(b+2) WORD_CASE(b+3) WORD_CASE(b+4) WORD_CASE(b+5) WORD_CASE(b+6) WORD_CASE(b+7) WORD_CASE(b+8) WORD_CASE(b+9) WORD_CASE(b+10) WORD_CASE(b+11) WORD_CASE(b+12) WORD_CASE(b+13) WORD_CASE(b+14) WORD_CASE(b+15)
    switch(immediate) {
        WORD_BLOCK(0) WORD_BLOCK(16) WORD_BLOCK(32) WORD_BLOCK(48) WORD_BLOCK(64) WORD_BLOCK(80) WORD_BLOCK(96) WORD_BLOCK(112)
        WORD_BLOCK(128) WORD_BLOCK(144) WORD_BLOCK(160) WORD_BLOCK(176) WORD_BLOCK(192) WORD_BLOCK(208) WORD_BLOCK(224) WORD_BLOCK(240)
        default:result=value;break;
    }
#undef WORD_BLOCK
#undef WORD_CASE
    vector output;_mm_storeu_si128((__m128i *)&output,result);return output;
}
int main(void) {
    const uint64_t integers[]={0,1,UINT64_MAX,2,3,127,128,255,256,32767,32768,65535,65536,
        UINT64_C(0x7fffffff),UINT64_C(0x80000000),UINT64_C(0xffffffff),UINT64_C(0x7fffffffffffffff),
        UINT64_C(0x8000000000000000),UINT64_C(0x00ffffff),UINT64_C(0x01000000),UINT64_C(0x01000001),
        UINT64_C(0x01000003),UINT64_C(0x01ffffff),UINT64_C(0x02000001),UINT64_C(0x001fffffffffffff),
        UINT64_C(0x0020000000000000),UINT64_C(0x0020000000000001),UINT64_C(0x0020000000000003),
        UINT64_C(0x003fffffffffffff),UINT64_C(0x4000000000000001),UINT64_C(0x7fffff8000000000),
        UINT64_C(0x7fffffc000000000)};
    const uint32_t singles[]={0,0x80000000,1,0x007fffff,0x00800000,0x00800001,0x3f800000,0xbf800000,
        0x40000000,0xc0000000,0x3f000000,0xbf000000,0x3f800001,0x3f7fffff,0x4b800000,0x4b800001,
        0x7f7fffff,0xff7fffff,0x7f800000,0xff800000,0x7fc12345,0x7f812345,0xffc12345,0xff812345,
        0x4f000000,0xcf000000,0x5f000000,0xdf000000,0x3fc00000,0xbfc00000};
    const uint64_t doubles[]={0,UINT64_C(0x8000000000000000),1,UINT64_C(0x000fffffffffffff),UINT64_C(0x0010000000000000),
        UINT64_C(0x0010000000000001),UINT64_C(0x3ff0000000000000),UINT64_C(0xbff0000000000000),
        UINT64_C(0x4000000000000000),UINT64_C(0xc000000000000000),UINT64_C(0x3fe0000000000000),
        UINT64_C(0xbfe0000000000000),UINT64_C(0x3ff0000000000001),UINT64_C(0x3fefffffffffffff),
        UINT64_C(0x4340000000000000),UINT64_C(0x4340000000000001),UINT64_C(0x7fefffffffffffff),
        UINT64_C(0xffefffffffffffff),UINT64_C(0x7ff0000000000000),UINT64_C(0xfff0000000000000),
        UINT64_C(0x7ff8123456789abc),UINT64_C(0x7ff0123456789abc),UINT64_C(0xfff8123456789abc),UINT64_C(0xfff0123456789abc),
        UINT64_C(0x41e0000000000000),UINT64_C(0xc1e0000000000000),UINT64_C(0xc1e0000000100000),
        UINT64_C(0x41dfffffffe00000),UINT64_C(0x43e0000000000000),UINT64_C(0xc3e0000000000000),
        UINT64_C(0x43dfffffffffffff),UINT64_C(0xc3e0000000000001),UINT64_C(0x3ff8000000000000),UINT64_C(0xbff8000000000000)};
    printf("{\"architecture\":\"x86_64\",\"reference\":\"native legacy scalar SSE instructions\",\"cases\":[");
    for(unsigned precision=32;precision<=64;precision+=32)for(unsigned width=32;width<=64;width+=32)
    for(unsigned source=0;source<2;source++)for(unsigned mode=0;mode<4;mode++)for(unsigned i=0;i<160;i++) {
        uint64_t value=i<128?integers[(i/2)%32]:random64();if(i<128 && i%2)value=0-value;
        vector a=random_vector(),b=random_vector();uint32_t csr=0x1f80|(mode<<13)|(i&63);
        if(i%5==0)csr|=0x8040; // DAZ/FTZ are irrelevant to integer conversion.
        record(0,width,precision,source,value,a,b,csr,0x202|(random64()&0x8d5));
    }
    for(unsigned kind=1;kind<=7;kind++)for(unsigned precision=32;precision<=64;precision+=32)
    for(unsigned source=0;source<(kind==4?4:2);source++)for(unsigned i=0;i<256;i++) {
        vector a=random_vector(),b=random_vector();uint64_t aa,bb;
        if(precision==32) {
            unsigned n=sizeof(singles)/sizeof(singles[0]);
            aa=i<192?singles[i%n]:(uint32_t)random64();bb=i<192?singles[(kind==7?i:i/n)%n]:(uint32_t)random64();
        } else {unsigned n=sizeof(doubles)/sizeof(doubles[0]);
            aa=i<192?doubles[i%n]:random64();bb=i<192?doubles[(kind==7?i:i/n)%n]:random64();}
        memcpy(a.bytes,&aa,precision/8);memcpy(b.bytes,&bb,precision/8);
        uint32_t csr=0x1f80|(i&63);if(kind==4 || kind==7)csr|=(i%4)<<13;
        record(kind,precision,precision,source,random64(),a,b,csr,0x202|(random64()&0x8d5));
        if(kind==7)record(kind,precision==32?64:32,precision,source,random64(),a,b,csr,0x202|(random64()&0x8d5));
    }
    printf("],\"caseCount\":%u,\"wordShuffleCases\":[",count);
    for(unsigned high=0;high<2;high++)for(unsigned immediate=0;immediate<256;immediate++) {
        vector input=random_vector(),output=word_shuffle(input,high,immediate);
        printf("%s{\"high\":%u,\"immediate\":%u,\"input\":\"",high||immediate?",":"",high,immediate);
        print_vector(input);printf("\",\"value\":\"");print_vector(output);
        printf("\",\"byteSignMask\":%u}",(unsigned)_mm_movemask_epi8(_mm_loadu_si128((const __m128i *)&input)));
    }
    printf("],\"packedPromotionCases\":[");
    for(unsigned i=0;i<512;i++) {
        vector input=random_vector(),out;uint32_t raw[2];
        for(unsigned lane=0;lane<2;lane++)raw[lane]=i<384?singles[(i/2+lane*7)%30]:(uint32_t)random64();
        memcpy(input.bytes,raw,8);
        uint32_t saved,csr=0x1f80|((i%4)<<13)|(i&63),final_csr;
        if(i&4)csr|=0x40;if(i&8)csr|=0x8000;
        uint64_t flags=0x202|(random64()&0x8d5),final_flags;
        __asm__ volatile("stmxcsr %0":"=m"(saved));
        __asm__ volatile("ldmxcsr %[csr];movdqu %[in],%%xmm4;pushq %[flags];popfq;cvtps2pd %%xmm4,%%xmm4;"
            "pushfq;popq %[ff];stmxcsr %[fc];movdqu %%xmm4,%[out]"
            :[out]"=m"(out),[ff]"=&r"(final_flags),[fc]"=m"(final_csr)
            :[csr]"m"(csr),[in]"m"(input),[flags]"r"(flags):"xmm4","cc","memory");
        __asm__ volatile("ldmxcsr %0"::"m"(saved));
        printf("%s{\"initialCSR\":%u,\"csr\":%u,\"initialFlags\":%u,\"flags\":%u,\"input\":\"",
            i?",":"",csr,final_csr,(unsigned)flags,(unsigned)final_flags);
        print_vector(input);printf("\",\"value\":\"");print_vector(out);printf("\"}");
    }
    printf("],\"packedViewportCases\":[");
    for(unsigned kind=0;kind<3;kind++)for(unsigned i=0;i<512;i++) {
        vector a=random_vector(),b=random_vector(),out;uint32_t aa[4],bb[4];
        for(unsigned lane=0;lane<4;lane++) {
            aa[lane]=i<384?singles[(i+lane*7)%30]:(uint32_t)random64();
            bb[lane]=i<384?singles[(i/30+lane*3)%30]:(uint32_t)random64();
        }
        memcpy(a.bytes,aa,16);memcpy(b.bytes,bb,16);
        uint32_t saved,csr=0x1f80|(i&63),final_csr;
        if(i%7==0)csr|=(i%4)<<13;
        if(i%17==0)csr|=0x8040;
        uint64_t flags=0x202|(random64()&0x8d5),final_flags;
        __asm__ volatile("stmxcsr %0":"=m"(saved));
#define PACKED_RUN(op) __asm__ volatile("ldmxcsr %[csr];movdqu %[a],%%xmm4;movdqu %[b],%%xmm5;pushq %[flags];popfq;" op \
            ";pushfq;popq %[ff];stmxcsr %[fc];movdqu %%xmm4,%[out]" \
            :[out]"=m"(out),[ff]"=&r"(final_flags),[fc]"=m"(final_csr) \
            :[csr]"m"(csr),[a]"m"(a),[b]"m"(b),[flags]"r"(flags):"xmm4","xmm5","cc","memory")
        if(!kind){PACKED_RUN("cvttps2dq %%xmm5,%%xmm4");}
        else if(kind==1){PACKED_RUN("addps %%xmm5,%%xmm4");}else {PACKED_RUN("subps %%xmm5,%%xmm4");}
#undef PACKED_RUN
        __asm__ volatile("ldmxcsr %0"::"m"(saved));
        printf("%s{\"op\":\"%s\",\"initialCSR\":%u,\"csr\":%u,\"initialFlags\":%u,\"flags\":%u,\"a\":\"",
            kind||i?",":"",kind==0?"truncate":kind==1?"add":"subtract",csr,final_csr,(unsigned)flags,(unsigned)final_flags);
        print_vector(a);printf("\",\"b\":\"");print_vector(b);printf("\",\"value\":\"");print_vector(out);printf("\"}");
    }
    printf("],\"partialMoveCases\":[");
    for(unsigned form=0;form<10;form++)for(unsigned i=0;i<64;i++) {
        unsigned prefix=form>=4 && form<8?0x66:0,opcode=form>=8?(form==8?0x12:0x16):0x12+(form%2)+(form%4>=2?4:0),from_register=form>=8;
        vector a=random_vector(),b=random_vector(),out=a,memory=b;unsigned alias=from_register && (i&2);
        if(alias)b=a;memory=b;
        uint32_t saved,csr=0x1f80|((i%4)<<13)|(i&63),final_csr;uint64_t flags=0x202|(random64()&0x8d5),final_flags;
        if(i&4)csr|=0x8040;
        __asm__ volatile("stmxcsr %0":"=m"(saved));
#define PARTIAL_RUN(op) __asm__ volatile("ldmxcsr %[csr];movdqu %[a],%%xmm4;movdqu %[b],%%xmm5;pushq %[flags];popfq;" op \
            ";pushfq;popq %[ff];stmxcsr %[fc];movdqu %%xmm4,%[out]" \
            :[out]"=m"(out),[ff]"=&r"(final_flags),[fc]"=m"(final_csr),[memory]"+m"(memory) \
            :[csr]"m"(csr),[a]"m"(a),[b]"m"(b),[flags]"r"(flags):"xmm4","xmm5","cc","memory")
        switch(form) {
        case 0:PARTIAL_RUN("movlps %[memory],%%xmm4");break;
        case 1:PARTIAL_RUN("movlps %%xmm4,%[memory]");break;
        case 2:PARTIAL_RUN("movhps %[memory],%%xmm4");break;
        case 3:PARTIAL_RUN("movhps %%xmm4,%[memory]");break;
        case 4:PARTIAL_RUN("movlpd %[memory],%%xmm4");break;
        case 5:PARTIAL_RUN("movlpd %%xmm4,%[memory]");break;
        case 6:PARTIAL_RUN("movhpd %[memory],%%xmm4");break;
        case 7:PARTIAL_RUN("movhpd %%xmm4,%[memory]");break;
        case 8:PARTIAL_RUN("movhlps %%xmm5,%%xmm4");break;
        case 9:PARTIAL_RUN("movlhps %%xmm5,%%xmm4");break;
        }
#undef PARTIAL_RUN
        __asm__ volatile("ldmxcsr %0"::"m"(saved));
        printf("%s{\"prefix\":%u,\"opcode\":%u,\"fromRegister\":%u,\"alias\":%u,\"initialCSR\":%u,\"csr\":%u,\"initialFlags\":%u,\"flags\":%u,\"a\":\"",
            form||i?",":"",prefix,opcode,from_register,alias,csr,final_csr,(unsigned)flags,(unsigned)final_flags);
        print_vector(a);printf("\",\"b\":\"");print_vector(b);printf("\",\"value\":\"");print_vector(out);
        printf("\",\"memory\":\"");print_vector(memory);printf("\"}");
    }
    printf("],\"packedUnpackCases\":[");
    for(unsigned form=0;form<4;form++)for(unsigned i=0;i<64;i++) {
        vector a=random_vector(),b=random_vector(),out;unsigned alias=(i%4)==0;
        if(alias)b=a;
        uint32_t saved,csr=0x1f80|((i%4)<<13)|(i&63),final_csr;uint64_t flags=0x202|(random64()&0x8d5),final_flags;
        if(i&4)csr|=0x8040;
        __asm__ volatile("stmxcsr %0":"=m"(saved));
#define UNPACK_RUN(op) __asm__ volatile("ldmxcsr %[csr];movdqu %[a],%%xmm4;movdqu %[b],%%xmm5;pushq %[flags];popfq;" op \
            ";pushfq;popq %[ff];stmxcsr %[fc];movdqu %%xmm4,%[out]" \
            :[out]"=m"(out),[ff]"=&r"(final_flags),[fc]"=m"(final_csr) \
            :[csr]"m"(csr),[a]"m"(a),[b]"m"(b),[flags]"r"(flags):"xmm4","xmm5","cc","memory")
        switch(form) {
        case 0:UNPACK_RUN("unpcklps %%xmm5,%%xmm4");break;
        case 1:UNPACK_RUN("unpckhps %%xmm5,%%xmm4");break;
        case 2:UNPACK_RUN("unpcklpd %%xmm5,%%xmm4");break;
        case 3:UNPACK_RUN("unpckhpd %%xmm5,%%xmm4");break;
        }
#undef UNPACK_RUN
        __asm__ volatile("ldmxcsr %0"::"m"(saved));
        printf("%s{\"prefix\":%u,\"opcode\":%u,\"alias\":%u,\"initialCSR\":%u,\"csr\":%u,\"initialFlags\":%u,\"flags\":%u,\"a\":\"",
            form||i?",":"",form>=2?0x66:0,form&1?0x15:0x14,alias,csr,final_csr,(unsigned)flags,(unsigned)final_flags);
        print_vector(a);printf("\",\"b\":\"");print_vector(b);printf("\",\"value\":\"");print_vector(out);printf("\"}");
    }
    printf("]}\n");return 0;
}

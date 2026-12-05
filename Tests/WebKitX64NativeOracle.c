// Native x64 arithmetic/condition reference. Authored code, no executable mmap.
#include <inttypes.h>
#include <emmintrin.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#if !defined(__x86_64__)
#error This independent reference must run on an x86_64 host.
#endif

static uint64_t rng = UINT64_C(0xc72b019ae8435f6d);
static uint64_t random64(void) {
    rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng;
}
static uint32_t conditions(uint64_t flags) {
    uint32_t result = 0; unsigned char bit;
#define CONDITION(n, op) do { \
    __asm__ volatile("pushq %1; popfq; set" op " %0" : "=q"(bit) : "r"(flags) : "cc", "memory"); \
    result |= (uint32_t)bit << (n); \
} while (0)
    CONDITION(0, "o"); CONDITION(1, "no"); CONDITION(2, "b"); CONDITION(3, "ae");
    CONDITION(4, "e"); CONDITION(5, "ne"); CONDITION(6, "be"); CONDITION(7, "a");
    CONDITION(8, "s"); CONDITION(9, "ns"); CONDITION(10, "p"); CONDITION(11, "np");
    CONDITION(12, "l"); CONDITION(13, "ge"); CONDITION(14, "le"); CONDITION(15, "g");
#undef CONDITION
    return result;
}
static void reference(const char *op, unsigned width, uint64_t a, uint64_t b,
                      uint64_t initial, uint64_t *value, uint64_t *flags) {
    uint64_t x = a, f = 0;
#define BINARY(mnemonic) do { \
    if (width == 64) \
        __asm__ volatile("pushq %[initial]; popfq; " mnemonic "q %[b],%[x]; pushfq; popq %[f]" \
            : [x] "+&r"(x), [f] "=&r"(f) : [b] "r"(b), [initial] "r"(initial) : "cc", "memory"); \
    else if (width == 32) \
        __asm__ volatile("pushq %[initial]; popfq; " mnemonic "l %k[b],%k[x]; pushfq; popq %[f]" \
            : [x] "+&r"(x), [f] "=&r"(f) : [b] "r"(b), [initial] "r"(initial) : "cc", "memory"); \
    else if (width == 16) \
        __asm__ volatile("pushq %[initial]; popfq; " mnemonic "w %w[b],%w[x]; pushfq; popq %[f]" \
            : [x] "+&r"(x), [f] "=&r"(f) : [b] "r"(b), [initial] "r"(initial) : "cc", "memory"); \
    else \
        __asm__ volatile("pushq %[initial]; popfq; " mnemonic "b %b[b],%b[x]; pushfq; popq %[f]" \
            : [x] "+&r"(x), [f] "=&r"(f) : [b] "r"(b), [initial] "r"(initial) : "cc", "memory"); \
} while (0)
#define UNARY(mnemonic) do { \
    if (width == 64) \
        __asm__ volatile("pushq %[initial]; popfq; " mnemonic "q %[x]; pushfq; popq %[f]" \
            : [x] "+&r"(x), [f] "=&r"(f) : [initial] "r"(initial) : "cc", "memory"); \
    else if (width == 32) \
        __asm__ volatile("pushq %[initial]; popfq; " mnemonic "l %k[x]; pushfq; popq %[f]" \
            : [x] "+&r"(x), [f] "=&r"(f) : [initial] "r"(initial) : "cc", "memory"); \
    else if (width == 16) \
        __asm__ volatile("pushq %[initial]; popfq; " mnemonic "w %w[x]; pushfq; popq %[f]" \
            : [x] "+&r"(x), [f] "=&r"(f) : [initial] "r"(initial) : "cc", "memory"); \
    else \
        __asm__ volatile("pushq %[initial]; popfq; " mnemonic "b %b[x]; pushfq; popq %[f]" \
            : [x] "+&r"(x), [f] "=&r"(f) : [initial] "r"(initial) : "cc", "memory"); \
} while (0)
    if (!strcmp(op, "add")) BINARY("add");
    else if (!strcmp(op, "sub")) BINARY("sub");
    else if (!strcmp(op, "cmp")) BINARY("cmp");
    else if (!strcmp(op, "xor")) BINARY("xor");
    else if (!strcmp(op, "and")) BINARY("and");
    else if (!strcmp(op, "or")) BINARY("or");
    else if (!strcmp(op, "test")) BINARY("test");
    else if (!strcmp(op, "inc")) UNARY("inc");
    else if (!strcmp(op, "dec")) UNARY("dec");
    else if (!strcmp(op, "mov")) BINARY("mov");
    else if (!strcmp(op, "imul")) {
        __asm__ volatile("pushq %[initial]; popfq; imull $7,%k[x],%k[x]; pushfq; popq %[f]"
            : [x] "+&r"(x), [f] "=&r"(f) : [initial] "r"(initial) : "cc", "memory");
    }
    *value = x; *flags = f;
#undef BINARY
#undef UNARY
}
// SSE2 native intrinsics are independent of the Wasm opcode/decoder tables.
static __m128i shuffle_reference(__m128i b, unsigned count) {
    switch (count) {
    case 0: return _mm_shuffle_epi32(b,0x1b);
    case 1: return _mm_shuffle_epi32(b,0xe4);
    case 2: return _mm_shuffle_epi32(b,0xff);
    case 3: return _mm_shuffle_epi32(b,0x00);
    default: return _mm_shuffle_epi32(b,0x39);
    }
}
static __attribute__((noinline)) __m128i vector_reference(unsigned op, __m128i a, __m128i b, unsigned count) {
    const __m128i shift = _mm_cvtsi32_si128((int)count);
    switch (op) {
    case 0: return _mm_add_epi8(a,b); // paddb
    case 1: return _mm_add_epi16(a,b); // paddw
    case 2: return _mm_add_epi32(a,b); // paddd
    case 3: return _mm_add_epi64(a,b); // paddq
    case 4: return _mm_sub_epi8(a,b); // psubb
    case 5: return _mm_sub_epi16(a,b); // psubw
    case 6: return _mm_sub_epi32(a,b); // psubd
    case 7: return _mm_sub_epi64(a,b); // psubq
    case 8: return _mm_adds_epi8(a,b); // paddsb
    case 9: return _mm_adds_epi16(a,b); // paddsw
    case 10: return _mm_adds_epu8(a,b); // paddusb
    case 11: return _mm_adds_epu16(a,b); // paddusw
    case 12: return _mm_subs_epi8(a,b); // psubsb
    case 13: return _mm_subs_epi16(a,b); // psubsw
    case 14: return _mm_subs_epu8(a,b); // psubusb
    case 15: return _mm_subs_epu16(a,b); // psubusw
    case 16: return _mm_and_si128(a,b); // pand
    case 17: return _mm_or_si128(a,b); // por
    case 18: return _mm_xor_si128(a,b); // pxor
    case 19: return _mm_andnot_si128(a,b); // pandn
    case 20: return _mm_cmpeq_epi8(a,b); // pcmpeqb
    case 21: return _mm_cmpeq_epi16(a,b); // pcmpeqw
    case 22: return _mm_cmpeq_epi32(a,b); // pcmpeqd
    case 23: return _mm_cmpgt_epi8(a,b); // pcmpgtb
    case 24: return _mm_cmpgt_epi16(a,b); // pcmpgtw
    case 25: return _mm_cmpgt_epi32(a,b); // pcmpgtd
    case 26: return _mm_min_epu8(a,b); // pminub
    case 27: return _mm_max_epu8(a,b); // pmaxub
    case 28: return _mm_min_epi16(a,b); // pminsw
    case 29: return _mm_max_epi16(a,b); // pmaxsw
    case 30: return _mm_avg_epu8(a,b); // pavgb
    case 31: return _mm_avg_epu16(a,b); // pavgw
    case 32: return _mm_mullo_epi16(a,b); // pmullw
    case 33: return _mm_packs_epi16(a,b); // packsswb
    case 34: return _mm_packus_epi16(a,b); // packuswb
    case 35: return _mm_packs_epi32(a,b); // packssdw
    case 36: return _mm_unpacklo_epi8(a,b); // punpcklbw
    case 37: return _mm_unpacklo_epi16(a,b); // punpcklwd
    case 38: return _mm_unpacklo_epi32(a,b); // punpckldq
    case 39: return _mm_unpacklo_epi64(a,b); // punpcklqdq
    case 40: return _mm_unpackhi_epi8(a,b); // punpckhbw
    case 41: return _mm_unpackhi_epi16(a,b); // punpckhwd
    case 42: return _mm_unpackhi_epi32(a,b); // punpckhdq
    case 43: return _mm_unpackhi_epi64(a,b); // punpckhqdq
    case 44: return shuffle_reference(b, count); // pshufd
    case 45: return _mm_sll_epi16(a, shift); // psllw
    case 46: return _mm_sll_epi32(a, shift); // pslld
    case 47: return _mm_sll_epi64(a, shift); // psllq
    case 48: return _mm_srl_epi16(a, shift); // psrlw
    case 49: return _mm_srl_epi32(a, shift); // psrld
    case 50: return _mm_srl_epi64(a, shift); // psrlq
    case 51: return _mm_sra_epi16(a, shift); // psraw
    case 52: return _mm_sra_epi32(a, shift); // psrad
    case 53: return _mm_mul_epu32(a,b); // pmuludq, full unsigned even-DWORD products
    default: return a;
    }
}
static void vector_hex(__m128i v) {
    unsigned char bytes[16]; _mm_storeu_si128((__m128i *)bytes, v);
    for (unsigned j=0;j<16;j++) printf("%02x",bytes[j]);
}
static void vector_cases(void) {
    const char *names[] = {"paddb","paddw","paddd","paddq","psubb","psubw","psubd","psubq","paddsb","paddsw","paddusb","paddusw","psubsb","psubsw","psubusb","psubusw","pand","por","pxor","pandn","pcmpeqb","pcmpeqw","pcmpeqd","pcmpgtb","pcmpgtw","pcmpgtd","pminub","pmaxub","pminsw","pmaxsw","pavgb","pavgw","pmullw","packsswb","packuswb","packssdw","punpcklbw","punpcklwd","punpckldq","punpcklqdq","punpckhbw","punpckhwd","punpckhdq","punpckhqdq","pshufd","psllw","pslld","psllq","psrlw","psrld","psrlq","psraw","psrad","pmuludq"};
    const unsigned shifts[] = {0,1,7,15,16,17,31,32,33,63,64,65,127,255};
    unsigned total=0;
    printf(",\"simdCases\":[");
    for (unsigned op=0;op<sizeof(names)/sizeof(*names);op++) for(unsigned i=0;i<128;i++) {
        unsigned char aa[16],bb[16];
        for(unsigned j=0;j<16;j++) {
            aa[j] = i<8 ? (unsigned char[]){0,1,127,128,255,85,170,254}[i] : (unsigned char)random64();
            bb[j] = i<8 ? (unsigned char[]){255,128,1,127,0,170,85,2}[i] : (unsigned char)random64();
        }
        __m128i a=_mm_loadu_si128((const __m128i *)aa), b=_mm_loadu_si128((const __m128i *)bb);
        unsigned count=op==44 ? i%5 : shifts[i%14];
        __m128i value=vector_reference(op,a,b,count);
        printf("%s{\"op\":\"%s\",\"count\":%u,\"a\":\"",total?",":"",names[op],count);
        vector_hex(a); printf("\",\"b\":\""); vector_hex(b); printf("\",\"value\":\""); vector_hex(value); printf("\"}");
        total++;
    }
    printf("],\"simdCaseCount\":%u",total);
}

static void byte_test_cases(void) {
    printf(",\"byteTestCases\":[");
    for (unsigned i=0;i<128;i++) {
        uint64_t a=random64(), b=random64(), initial=0x202|(random64()&0x8d5), flags;
        __asm__ volatile("pushq %[initial]; popfq; testb %b[b],%b[a]; pushfq; popq %[flags]"
            : [flags] "=&r"(flags) : [a] "q"(a), [b] "q"(b), [initial] "r"(initial) : "cc", "memory");
        printf("%s{\"a\":%u,\"b\":%u,\"initialFlags\":%u,\"flags\":%u}",
            i?",":"",(unsigned)(a&255),(unsigned)(b&255),(unsigned)initial,(unsigned)flags);
    }
    printf("],\"byteTestCaseCount\":128");
}
#include "WebKitLoaderNativeOracle.inc"
#include "WebKitStartupNativeOracle.inc"
#include "WebKitAtomicNativeOracle.inc"
static void high_sign_cases(void) {
    const unsigned widths[]={16,32,64};
    const uint64_t edges[]={0,1,UINT64_MAX,0x7fff,0x8000,0xffff,0x7fffffff,0x80000000,
        0xffffffff,UINT64_C(0x7fffffffffffffff),UINT64_C(0x8000000000000000),
        UINT64_C(0x1122334480007fff),UINT64_C(0xffff00008000),2,3,127};
    unsigned count=0;printf(",\"highSignCases\":[");
    for(unsigned w=0;w<3;w++)for(unsigned i=0;i<128;i++) {
        uint64_t a=i<64?edges[i%16]:random64(),high=random64(),initial=0x202|(random64()&0x8d5),
            low=a,result=high,flags;
#define HIGH_SIGN(mnemonic) __asm__ volatile("pushq %[i]; popfq; " mnemonic "; pushfq; popq %[f]" \
    :[a]"+&a"(low),[d]"+&d"(result),[f]"=&r"(flags):[i]"r"(initial):"cc","memory")
        if(widths[w]==16){HIGH_SIGN("cwtd");}else if(widths[w]==32){HIGH_SIGN("cltd");}else {HIGH_SIGN("cqto");}
#undef HIGH_SIGN
        printf("%s{\"width\":%u,\"a\":\"%016" PRIx64 "\",\"high\":\"%016" PRIx64
            "\",\"lowResult\":\"%016" PRIx64 "\",\"highResult\":\"%016" PRIx64
            "\",\"initialFlags\":%u,\"flags\":%u}",count?",":"",widths[w],a,high,low,result,(unsigned)initial,(unsigned)flags);
        count++;
    }
    printf("],\"highSignCaseCount\":%u",count);
}
static void byte_unary_cases(void) {
    unsigned count=0;printf(",\"byteUnaryCases\":[");
    for(unsigned op=0;op<2;op++)for(unsigned value=0;value<256;value++)for(unsigned carry=0;carry<2;carry++) {
        const char *name=op?"dec":"inc";
        uint64_t a=(random64()&~UINT64_C(255))|value,initial=0x202|(random64()&0x8d4)|carry,result,flags;
        reference(name,8,a,0,initial,&result,&flags);
        printf("%s{\"op\":\"%s\",\"a\":\"%016" PRIx64 "\",\"value\":\"%016" PRIx64
            "\",\"initialFlags\":%u,\"flags\":%u}",count?",":"",name,a,result,(unsigned)initial,(unsigned)flags);count++;
    }
    printf("],\"byteUnaryCaseCount\":%u",count);
}
int main(void) {
    const char *ops[] = {"add", "sub", "cmp", "xor", "and", "or", "test", "inc", "dec", "mov", "imul"};
    const uint64_t edges[] = {0, 1, UINT64_MAX, UINT64_C(0x7fffffff), UINT64_C(0x80000000),
        UINT64_C(0xffffffff), UINT64_C(0x7fffffffffffffff), UINT64_C(0x8000000000000000)};
    unsigned count = 0;
    printf("{\"reference\":\"native x86_64 flags and results\",\"cases\":[");
    for (unsigned op = 0; op < sizeof(ops)/sizeof(*ops); ++op)
    for (unsigned width = 32; width <= 64; width += 32) {
        if (op == 10 && width == 64) continue;
        for (unsigned i = 0; i < 128; ++i) {
            uint64_t a = i < 64 ? edges[i/8] : random64(), b = i < 64 ? edges[i%8] : random64();
            uint64_t initial = 0x202 | (random64() & 0x8d5), value, flags;
            reference(ops[op], width, a, b, initial, &value, &flags);
            unsigned mask = op == 10 ? 0x801 : op == 9 ? 0x8d5 :
                (op >= 3 && op <= 6 ? 0x8c5 : 0x8d5);
            printf("%s{\"op\":\"%s\",\"width\":%u,\"a\":\"%016" PRIx64 "\",\"b\":\"%016" PRIx64
                "\",\"initialFlags\":%u,\"value\":\"%016" PRIx64 "\",\"flags\":%u,\"flagMask\":%u,\"conditions\":%u}",
                count ? "," : "", ops[op], width, a, b, (unsigned)initial, value, (unsigned)flags,
                mask, conditions(initial));
            ++count;
        }
    }
    printf("],\"caseCount\":%u", count);
    vector_cases(); byte_test_cases(); loader_cases(); startup_cases(); atomic_pair_cases(); high_sign_cases(); byte_unary_cases(); printf("}\n");
    return 0;
}

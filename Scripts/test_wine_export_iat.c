/* Original deterministic loader-helper conformance tests; no Windows code runs. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../ThirdParty/Compat/arm64ec_x64_export_iat.c"

enum { IMAGE = 4096, EXPORT = 0x100, EAT = 0x180, MAP = 0x200,
       STUB = 0x300, NATIVE = 0x400, SLOT = 0x500 };
static unsigned checks;
static void put32(unsigned char *b, size_t rva, uint32_t v)
{
    for (unsigned i = 0; i < 4; ++i) b[rva+i] = (unsigned char)(v >> (8*i));
}
static void fixture(unsigned char *b)
{
    memset(b, 0, IMAGE);
    put32(b, EXPORT+20, 1);
    put32(b, EXPORT+28, EAT);
    put32(b, EAT, STUB);
    put32(b, MAP, STUB|2);
    put32(b, MAP+4, 0x100);
    put32(b, MAP+8, NATIVE|1);
    put32(b, MAP+12, 0x100);
    b[STUB] = 0xff; b[STUB+1] = 0x25;
    put32(b, STUB+2, SLOT-STUB-6);
}
static int classify(const unsigned char *b, size_t size, size_t slot)
{
    return arm64ec_iat_slot_is_x64_export(b,size,slot,EXPORT,0x40,MAP,2);
}
#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr,"FAIL line %d\n",__LINE__); return 1; } } while (0)
int main(void)
{
    unsigned char b[IMAGE], saved[IMAGE];
    fixture(b);
    CHECK(classify(b, IMAGE, SLOT) == 1);
    CHECK(classify(b, IMAGE, SLOT+8) == 0);
    CHECK(classify(b, IMAGE, IMAGE) == 0);
    CHECK(classify(b, IMAGE, SIZE_MAX) == 0);
    CHECK(classify(NULL, IMAGE, SLOT) == 0);
    CHECK(classify(b, SIZE_MAX, SLOT) == 0);
    put32(b, STUB+2, (uint32_t)(0x80-STUB-6));
    CHECK(classify(b, IMAGE, 0x80) == 1); /* negative displacement */
    put32(b, STUB+2, UINT32_C(0x80000000));
    CHECK(classify(b, IMAGE, SLOT) == 0);
    fixture(b); put32(b, MAP, STUB|1);
    CHECK(classify(b, IMAGE, SLOT) == 0); /* same bytes in ARM64EC */
    put32(b, MAP, STUB);
    CHECK(classify(b, IMAGE, SLOT) == 0); /* ARM64 */
    put32(b, MAP, STUB|3);
    CHECK(classify(b, IMAGE, SLOT) == 0); /* reserved ISA */
    fixture(b); put32(b, MAP+4, 5);
    CHECK(classify(b, IMAGE, SLOT) == 0); /* crosses code-map boundary */
    fixture(b); put32(b, MAP+8, (STUB+4)|1);
    CHECK(classify(b, IMAGE, SLOT) == 0); /* overlapping map */
    fixture(b); put32(b, MAP+4, UINT32_MAX);
    CHECK(classify(b, IMAGE, SLOT) == 0);
    fixture(b); put32(b, EAT, STUB+8);
    CHECK(classify(b, IMAGE, SLOT) == 0); /* FF25 exists but isn't exported */
    fixture(b); put32(b, EAT, EXPORT+40);
    memcpy(b+EXPORT+40, b+STUB, 6);
    CHECK(classify(b, IMAGE, SLOT) == 0); /* string forwarder */
    fixture(b); put32(b, EAT, 0);
    CHECK(classify(b, IMAGE, SLOT) == 0); /* export hole */
    fixture(b); put32(b, EXPORT+20, 2); put32(b,EAT,0); put32(b,EAT+4,STUB);
    CHECK(classify(b, IMAGE, SLOT) == 1); /* later ordinal-only export */
    fixture(b); put32(b, EXPORT+20, UINT32_MAX);
    CHECK(classify(b, IMAGE, SLOT) == 0);
    fixture(b); put32(b, EXPORT+28, IMAGE-2);
    CHECK(classify(b, IMAGE, SLOT) == 0);
    fixture(b);
    CHECK(arm64ec_iat_slot_is_x64_export(b,IMAGE,SLOT,EXPORT,39,MAP,2) == 0);
    CHECK(arm64ec_iat_slot_is_x64_export(b,IMAGE,SLOT,EXPORT,SIZE_MAX,MAP,2) == 0);
    CHECK(arm64ec_iat_slot_is_x64_export(b,IMAGE,SLOT,EXPORT,40,MAP,SIZE_MAX) == 0);
    CHECK(arm64ec_iat_slot_is_x64_export(b,IMAGE,SLOT,EXPORT,40,IMAGE-1,2) == 0);
    /* Every truncated prefix uses an actual short allocation for ASan. */
    fixture(b);
    for (size_t n=0; n<IMAGE; ++n)
    {
        unsigned char *p=malloc(n ? n : 1);
        assert(p); memcpy(p,b,n);
        CHECK(classify(p,n,SLOT) == (n >= SLOT+8));
        free(p);
    }
    memcpy(saved,b,IMAGE);
    /* Deterministic header/map/instruction mutations: memory-safety smoke
     * coverage, not a claim of exhaustive fuzzing or semantic acceptance. */
    for (size_t i=0; i<IMAGE; ++i)
    {
        memcpy(b,saved,IMAGE); b[i]^=0xff;
        (void)classify(b,IMAGE,SLOT);
    }
    printf("PASS: %u assertions, 4096 byte mutations\n", checks);
    return 0;
}

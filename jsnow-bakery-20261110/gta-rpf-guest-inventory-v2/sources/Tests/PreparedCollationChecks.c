/* Expected Turkish vectors from Wine kernel32/tests/locale.c, LGPL2.1-or-later.
 * No Windows oracle is executed by this fixture. Local additional assertions
 * use published ordering examples and bounded-input/allocation properties. */
#include "../jsnow/Windows/PreparedCollation.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint16_t WCHAR;typedef uint32_t DWORD;typedef int INT;
#define CSTR_LESS_THAN 1
#define CSTR_EQUAL 2
#define CSTR_GREATER_THAN 3
#define NORM_IGNORECASE 1
#define NORM_LINGUISTIC_CASING 0x08000000
#define LINGUISTIC_IGNORECASE 16
static unsigned allocations,fail_at;
void *jn_test_collation_alloc(size_t n) { allocations++;return allocations==fail_at?NULL:malloc(n); }
struct comparestringex_test {
    const char *locale;
    DWORD flags;
    const WCHAR first[2];
    const WCHAR second[2];
    INT ret;
    INT broken;
};

static const struct comparestringex_test comparestringex_tests[] = {
    /* default behavior */
    { /* 0 */
      "tr-TR", 0,
      {'i',0},   {'I',0},   CSTR_LESS_THAN,    -1
    },
    { /* 1 */
      "tr-TR", 0,
      {'i',0},   {0x130,0}, CSTR_LESS_THAN,    -1
    },
    { /* 2 */
      "tr-TR", 0,
      {'i',0},   {0x131,0}, CSTR_LESS_THAN,    -1
    },
    { /* 3 */
      "tr-TR", 0,
      {'I',0},   {0x130,0}, CSTR_LESS_THAN,    -1
    },
    { /* 4 */
      "tr-TR", 0,
      {'I',0},   {0x131,0}, CSTR_LESS_THAN,    -1
    },
    { /* 5 */
      "tr-TR", 0,
      {0x130,0}, {0x131,0}, CSTR_GREATER_THAN, -1
    },
    /* with NORM_IGNORECASE */
    { /* 6 */
      "tr-TR", NORM_IGNORECASE,
      {'i',0},   {'I',0},   CSTR_EQUAL,        -1
    },
    { /* 7 */
      "tr-TR", NORM_IGNORECASE,
      {'i',0},   {0x130,0}, CSTR_LESS_THAN,    -1
    },
    { /* 8 */
      "tr-TR", NORM_IGNORECASE,
      {'i',0},   {0x131,0}, CSTR_LESS_THAN,    -1
    },
    { /* 9 */
      "tr-TR", NORM_IGNORECASE,
      {'I',0},   {0x130,0}, CSTR_LESS_THAN,    -1
    },
    { /* 10 */
      "tr-TR", NORM_IGNORECASE,
      {'I',0},   {0x131,0}, CSTR_LESS_THAN,    -1
    },
    { /* 11 */
      "tr-TR", NORM_IGNORECASE,
      {0x130,0}, {0x131,0}, CSTR_GREATER_THAN, -1
    },
    /* with NORM_LINGUISTIC_CASING */
    { /* 12 */
      "tr-TR", NORM_LINGUISTIC_CASING,
      {'i',0},   {'I',0},   CSTR_GREATER_THAN, CSTR_LESS_THAN
    },
    { /* 13 */
      "tr-TR", NORM_LINGUISTIC_CASING,
      {'i',0},   {0x130,0}, CSTR_LESS_THAN,    -1
    },
    { /* 14 */
      "tr-TR", NORM_LINGUISTIC_CASING,
      {'i',0},   {0x131,0}, CSTR_GREATER_THAN, CSTR_LESS_THAN
    },
    { /* 15 */
      "tr-TR", NORM_LINGUISTIC_CASING,
      {'I',0},   {0x130,0}, CSTR_LESS_THAN,    -1
    },
    { /* 16 */
      "tr-TR", NORM_LINGUISTIC_CASING,
      {'I',0},   {0x131,0}, CSTR_GREATER_THAN, CSTR_LESS_THAN
    },
    { /* 17 */
      "tr-TR", NORM_LINGUISTIC_CASING,
      {0x130,0}, {0x131,0}, CSTR_GREATER_THAN, -1
    },
    /* with LINGUISTIC_IGNORECASE */
    { /* 18 */
      "tr-TR", LINGUISTIC_IGNORECASE,
      {'i',0},   {'I',0},   CSTR_EQUAL,        -1
    },
    { /* 19 */
      "tr-TR", LINGUISTIC_IGNORECASE,
      {'i',0},   {0x130,0}, CSTR_LESS_THAN,    -1
    },
    { /* 20 */
      "tr-TR", LINGUISTIC_IGNORECASE,
      {'i',0},   {0x131,0}, CSTR_LESS_THAN,    -1
    },
    { /* 21 */
      "tr-TR", LINGUISTIC_IGNORECASE,
      {'I',0},   {0x130,0}, CSTR_LESS_THAN,    -1
    },
    { /* 22 */
      "tr-TR", LINGUISTIC_IGNORECASE,
      {'I',0},   {0x131,0}, CSTR_LESS_THAN,    -1
    },
    { /* 23 */
      "tr-TR", LINGUISTIC_IGNORECASE,
      {0x130,0}, {0x131,0}, CSTR_GREATER_THAN, -1
    },
    /* with NORM_LINGUISTIC_CASING | NORM_IGNORECASE */
    { /* 24 */
      "tr-TR", NORM_LINGUISTIC_CASING | NORM_IGNORECASE,
      {'i',0},   {'I',0},   CSTR_GREATER_THAN, CSTR_EQUAL
    },
    { /* 25 */
      "tr-TR", NORM_LINGUISTIC_CASING | NORM_IGNORECASE,
      {'i',0},   {0x130,0}, CSTR_EQUAL,        CSTR_LESS_THAN
    },
    { /* 26 */
      "tr-TR", NORM_LINGUISTIC_CASING | NORM_IGNORECASE,
      {'i',0},   {0x131,0}, CSTR_GREATER_THAN, CSTR_LESS_THAN
    },
    { /* 27 */
      "tr-TR", NORM_LINGUISTIC_CASING | NORM_IGNORECASE,
      {'I',0},   {0x130,0}, CSTR_LESS_THAN,    -1
     },
    { /* 28 */
      "tr-TR", NORM_LINGUISTIC_CASING | NORM_IGNORECASE,
      {'I',0},   {0x131,0}, CSTR_EQUAL,        CSTR_LESS_THAN
    },
    { /* 29 */
      "tr-TR", NORM_LINGUISTIC_CASING | NORM_IGNORECASE,
      {0x130,0}, {0x131,0}, CSTR_GREATER_THAN, -1
    },
    /* with NORM_LINGUISTIC_CASING | LINGUISTIC_IGNORECASE */
    { /* 30 */
      "tr-TR", NORM_LINGUISTIC_CASING | LINGUISTIC_IGNORECASE,
      {'i',0},   {'I',0},   CSTR_GREATER_THAN, CSTR_EQUAL
    },
    { /* 31 */
      "tr-TR", NORM_LINGUISTIC_CASING | LINGUISTIC_IGNORECASE,
      {'i',0},   {0x130,0}, CSTR_EQUAL,        CSTR_LESS_THAN
    },
    { /* 32 */
      "tr-TR", NORM_LINGUISTIC_CASING | LINGUISTIC_IGNORECASE,
      {'i',0},   {0x131,0}, CSTR_GREATER_THAN, CSTR_LESS_THAN
    },
    { /* 33 */
      "tr-TR", NORM_LINGUISTIC_CASING | LINGUISTIC_IGNORECASE,
      {'I',0},   {0x130,0}, CSTR_LESS_THAN,    -1
    },
    { /* 34 */
      "tr-TR", NORM_LINGUISTIC_CASING | LINGUISTIC_IGNORECASE,
      {'I',0},   {0x131,0}, CSTR_EQUAL,        CSTR_LESS_THAN
    },
    { /* 35 */
      "tr-TR", NORM_LINGUISTIC_CASING | LINGUISTIC_IGNORECASE,
      {0x130,0}, {0x131,0}, CSTR_GREATER_THAN, CSTR_LESS_THAN
    }
};


static void check(const char *locale,uint32_t flags,const uint16_t *a,size_t na,const uint16_t *b,size_t nb,int expected) {
 unsigned index=9999;int output=919;assert(jn_collation_locale(locale,&index));
 unsigned error=jn_collation_compare(index,flags,a,na,b,nb,&output);
 if(error || output!=expected)fprintf(stderr,"comparison locale=%s flags=%x err=%u got=%d expected=%d first=%x second=%x\n",locale,flags,error,output,expected,a[0],b[0]);
 assert(!error && output==expected);
}
static void ascii(const char *locale,uint32_t flags,const char *a,const char *b,int expected) {
 uint16_t aa[128],bb[128];size_t na=strlen(a),nb=strlen(b);assert(na<128&&nb<128);
 for(size_t i=0;i<na;i++)aa[i]=(unsigned char)a[i];for(size_t i=0;i<nb;i++)bb[i]=(unsigned char)b[i];
 check(locale,flags,aa,na,bb,nb,expected);
}
int main(void) {
 for(size_t i=0;i<sizeof(comparestringex_tests)/sizeof(*comparestringex_tests);i++) {
  const struct comparestringex_test *e=comparestringex_tests+i;check(e->locale,e->flags,e->first,1,e->second,1,e->ret);
 }
 ascii("en-US",0,"a","A",1);ascii("en-US",1,"a","A",2);
 ascii("en-US",0,"2","10",3);ascii("en-US",8,"2","10",1);
 ascii("en-US",4,"co-op","coop",2);ascii("en-US",0,"coop","co-op",1);
 ascii("en-US",0x1000,"co-op","coop",1);
 ascii("es-ES",0,"ch","ci",1);ascii("es-ES_tradnl",0,"ch","ci",3);
 uint16_t ring[]={0xe5},z[]={'z'},umlaut[]={0xe4},ae[]={'a','e'},a[]={'a'},accent[]={0xe9},decomp[]={'e',0x301};
 check("sv-SE",0,ring,1,z,1,3);check("en-US",0,ring,1,z,1,1);
 check("de-DE_phoneb",2,umlaut,1,ae,2,2);check("de-DE",0,umlaut,1,ae,2,1);
 check("en-US",0,accent,1,decomp,2,2);
 uint16_t hira[]={0x3042},kata[]={0x30a2},wide[]={0xff22},b[]={'B'};
 check("ja-JP",0x10000,hira,1,kata,1,2);check("en-US",0x20000,wide,1,b,1,2);
 uint16_t empty=0;check("",0,&empty,0,&empty,0,2);
 unsigned index;assert(jn_collation_locale("EN_us",&index));unsigned canonical;assert(jn_collation_locale("en-US",&canonical)&&index==canonical);
 index=919;assert(!jn_collation_locale("not-a-locale",&index)&&index==919);assert(!jn_collation_locale(NULL,&index));
 int output=919;assert(jn_collation_compare(canonical,0x80000000,a,1,a,1,&output)==1004&&output==919);
 assert(jn_collation_compare(canonical,0,a,65537,a,1,&output)==50&&output==919);
 assert(jn_collation_compare(9999,0,a,1,a,1,&output)==87&&output==919);
 assert(jn_collation_compare(canonical,0,NULL,0,a,1,&output)==87&&output==919);
 uint16_t longword[400];for(size_t i=0;i<400;i++)longword[i]=0x3042;
 allocations=fail_at=0;check("ja-JP",0,longword,400,longword,400,2);unsigned total=allocations;assert(total>=8);
 for(unsigned nth=1;nth<=total;nth++) {
  allocations=0;fail_at=nth;output=919;unsigned locale;assert(jn_collation_locale("ja-JP",&locale));
  assert(jn_collation_compare(locale,0,longword,400,longword,400,&output)==8 && output==919);
 }
 fail_at=0;
 /* Fixed-seed mixed-script properties exercise weights, expansions,
  * punctuation, combining marks, Jamo and surrogate code units under all
  * public flag combinations. This is not an independent ordering oracle. */
 static const uint16_t alphabet[]={0,'a','A','z','2','-',0x27,0xe9,0x301,0x3042,0x30a2,0xff22,0x1100,0x1161,0xd800,0xdc00,0xfb03,0x200d};
 uint32_t rng=0x12345678;unsigned cases=0;
 for(unsigned iteration=0;iteration<1000;iteration++) {
  uint16_t x[16],y[16];size_t nx=iteration%16,ny=(iteration/16)%16;
  for(size_t i=0;i<nx;i++){rng=rng*1664525+1013904223;x[i]=alphabet[rng%(sizeof(alphabet)/2)];}
  for(size_t i=0;i<ny;i++){rng=rng*1664525+1013904223;y[i]=alphabet[rng%(sizeof(alphabet)/2)];}
  uint32_t flags=0;static const uint32_t bits[]={1,2,4,8,16,32,0x1000,0x10000,0x20000,0x08000000};
  for(unsigned bit=0;bit<10;bit++)if(iteration&(1U<<bit))flags|=bits[bit];
  unsigned locale;assert(jn_collation_locale(iteration%2?"tr-TR":"ja-JP",&locale));int xy=0,yx=0,self=0;
  assert(!jn_collation_compare(locale,flags,x,nx,y,ny,&xy));assert(!jn_collation_compare(locale,flags,y,ny,x,nx,&yx));
  assert(!jn_collation_compare(locale,flags,x,nx,x,nx,&self));assert(xy+yx==4 && self==2);cases++;
 }
 printf("{\"primaryTurkishVectors\":36,\"additionalOrderingAndInputChecks\":true,\"allocationFailurePoints\":%u,\"mixedScriptPropertyCases\":%u,\"windowsOracleExecuted\":false,\"gameplay\":false}\n",total,cases);
}

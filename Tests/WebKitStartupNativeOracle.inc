// Independent native witnesses for instructions reached by original Wine CRT
// startup. No translator code or opcode tables supply expected results.
static void startup_reference(const char *op,unsigned width,uint64_t a,uint64_t b,uint64_t acc,uint64_t initial,
                              uint64_t *value,uint64_t *other,uint64_t *accumulator,uint64_t *flags) {
    uint64_t x=a,y=b,z=acc,f=initial;
#define TWO(mnemonic,suffix,modifier) __asm__ volatile("pushq %[i]; popfq; " mnemonic suffix " " modifier "[y]," modifier "[x]; pushfq; popq %[f]" \
    :[x]"+&r"(x),[y]"+&r"(y),[f]"=&r"(f):[i]"r"(initial):"cc","memory")
#define BINARY(mnemonic) do {if(width==64){TWO(mnemonic,"q","%");}else if(width==32){TWO(mnemonic,"l","%k");} \
    else if(width==16){TWO(mnemonic,"w","%w");}else {TWO(mnemonic,"b","%b");}}while(0)
#define SHIFT(mnemonic,suffix,modifier) __asm__ volatile("pushq %[i]; popfq; " mnemonic suffix " %%cl," modifier "[x]; pushfq; popq %[f]" \
    :[x]"+&r"(x),[f]"=&r"(f):"c"(b),[i]"r"(initial):"cc","memory")
#define ROTATE(mnemonic) do {if(width==64){SHIFT(mnemonic,"q","%");}else if(width==32){SHIFT(mnemonic,"l","%k");} \
    else if(width==16){SHIFT(mnemonic,"w","%w");}else {SHIFT(mnemonic,"b","%b");}}while(0)
#define UNARY(mnemonic,suffix,modifier) __asm__ volatile("pushq %[i]; popfq; " mnemonic suffix " " modifier "[x]; pushfq; popq %[f]" \
    :[x]"+&r"(x),[f]"=&r"(f):[i]"r"(initial):"cc","memory")
#define CMPXCHG(suffix,modifier) __asm__ volatile("pushq %[i]; popfq; cmpxchg" suffix " " modifier "[y]," modifier "[x]; pushfq; popq %[f]" \
    :[x]"+&r"(x),[z]"+&a"(z),[f]"=&r"(f):[y]"r"(y),[i]"r"(initial):"cc","memory")
    if(!strcmp(op,"adc"))BINARY("adc");
    else if(!strcmp(op,"sbb"))BINARY("sbb");
    else if(!strcmp(op,"xchg"))BINARY("xchg");
    else if(!strcmp(op,"rol"))ROTATE("rol");
    else if(!strcmp(op,"ror"))ROTATE("ror");
    else if(!strcmp(op,"neg")) {
        if(width==64){UNARY("neg","q","%");}else if(width==32){UNARY("neg","l","%k");}
        else if(width==16){UNARY("neg","w","%w");}else {UNARY("neg","b","%b");}
    }else if(!strcmp(op,"bswap")) {if(width==64){UNARY("bswap","q","%");}else {UNARY("bswap","l","%k");}}
    else if(!strcmp(op,"cmpxchg")) {
        if(width==64){CMPXCHG("q","%");}else if(width==32){CMPXCHG("l","%k");}
        else if(width==16){CMPXCHG("w","%w");}else {CMPXCHG("b","%b");}
    }else if(!strcmp(op,"tzcnt")){if(width==64){TWO("tzcnt","q","%");}else {TWO("tzcnt","l","%k");}}
    else if(!strcmp(op,"lzcnt")){if(width==64){TWO("lzcnt","q","%");}else {TWO("lzcnt","l","%k");}}
    else if(!strcmp(op,"signextend")) {
        z=a;
        if(width==64)__asm__ volatile("cltq":"+a"(z));
        else if(width==32)__asm__ volatile("cwtl":"+a"(z));
        else __asm__ volatile("cbtw":"+a"(z));
    }
    *value=x;*other=y;*accumulator=z;*flags=f;
#undef CMPXCHG
#undef UNARY
#undef ROTATE
#undef SHIFT
#undef BINARY
#undef TWO
}
static void startup_cases(void) {
    const char *ops[]={"adc","sbb","rol","ror","neg","xchg","cmpxchg","bswap","signextend","tzcnt","lzcnt"};
    const unsigned widths[]={8,16,32,64},counts[]={0,1,7,8,15,16,17,31,32,33,63,64,65,127,128,255};
    const uint64_t edges[]={0,1,UINT64_MAX,0x7f,0x80,0x7fff,0x8000,0x7fffffff,0x80000000,0xffffffff,
        UINT64_C(0x7fffffffffffffff),UINT64_C(0x8000000000000000),0x1122334455667788,2,3,127};
    unsigned total=0;printf(",\"startupCases\":[");
    for(unsigned op=0;op<11;op++)for(unsigned wi=0;wi<4;wi++) {
        unsigned width=widths[wi];if((op==7 || op>=9)&&width<32)continue;if(op==8&&width==8)continue;
        for(unsigned i=0;i<128;i++) {
            uint64_t a=i<64?edges[i%16]:random64(),b=i<64?edges[(i/4)%16]:random64(),acc=i%2?a:random64(),
                initial=0x202|(random64()&0x8d5),value,other,accumulator,flags;
            if(op==2 || op==3)b=counts[i%16];
            startup_reference(ops[op],width,a,b,acc,initial,&value,&other,&accumulator,&flags);
            unsigned mask=0x8d5;if(op>=9)mask=0x41;
            if(op==2 || op==3){unsigned count=(unsigned)b&(width==64?63:31);if(count>1)mask&=~0x800;}
            printf("%s{\"op\":\"%s\",\"width\":%u,\"a\":\"%016" PRIx64 "\",\"b\":\"%016" PRIx64
                "\",\"acc\":\"%016" PRIx64 "\",\"initialFlags\":%u,\"value\":\"%016" PRIx64
                "\",\"other\":\"%016" PRIx64 "\",\"accumulator\":\"%016" PRIx64 "\",\"flags\":%u,\"flagMask\":%u}",
                total?",":"",ops[op],width,a,b,acc,(unsigned)initial,value,other,accumulator,(unsigned)flags,mask);total++;
        }
    }
    printf("],\"startupCaseCount\":%u",total);
    const char *names[]={"movd-from","movq-from","movd-to","movq-to","movq-xmm","shufps","shufpd","movmskps","movmskpd"};
    total=0;printf(",\"startupSIMDCases\":[");
    for(unsigned op=0;op<9;op++)for(unsigned i=0;i<64;i++) {
        unsigned char aa[16],bb[16];for(unsigned j=0;j<16;j++){aa[j]=(unsigned char)random64();bb[j]=(unsigned char)random64();}
        __m128i a=_mm_loadu_si128((const __m128i*)aa),b=_mm_loadu_si128((const __m128i*)bb),v=a;
        uint64_t scalar=random64(),result=scalar;unsigned imm=i%4;
        if(op==0)v=_mm_cvtsi32_si128((int)scalar);
        else if(op==1)v=_mm_cvtsi64_si128((long long)scalar);
        else if(op==2)result=(uint32_t)_mm_cvtsi128_si32(b);
        else if(op==3)result=(uint64_t)_mm_cvtsi128_si64(b);
        else if(op==4)v=_mm_unpacklo_epi64(b,_mm_setzero_si128());
        else if(op==5) {
            switch(imm){case 0:v=_mm_castps_si128(_mm_shuffle_ps(_mm_castsi128_ps(a),_mm_castsi128_ps(b),0x00));break;
            case 1:v=_mm_castps_si128(_mm_shuffle_ps(_mm_castsi128_ps(a),_mm_castsi128_ps(b),0x1b));break;
            case 2:v=_mm_castps_si128(_mm_shuffle_ps(_mm_castsi128_ps(a),_mm_castsi128_ps(b),0xe4));break;
            default:v=_mm_castps_si128(_mm_shuffle_ps(_mm_castsi128_ps(a),_mm_castsi128_ps(b),0xff));break;}
            imm=(unsigned[]){0,0x1b,0xe4,0xff}[imm];
        } else if(op==6) {
            switch(imm){case 0:v=_mm_castpd_si128(_mm_shuffle_pd(_mm_castsi128_pd(a),_mm_castsi128_pd(b),0));break;
            case 1:v=_mm_castpd_si128(_mm_shuffle_pd(_mm_castsi128_pd(a),_mm_castsi128_pd(b),1));break;
            case 2:v=_mm_castpd_si128(_mm_shuffle_pd(_mm_castsi128_pd(a),_mm_castsi128_pd(b),2));break;
            default:v=_mm_castpd_si128(_mm_shuffle_pd(_mm_castsi128_pd(a),_mm_castsi128_pd(b),3));break;}
        } else if(op==7)result=(uint32_t)_mm_movemask_ps(_mm_castsi128_ps(b));
        else if(op==8)result=(uint32_t)_mm_movemask_pd(_mm_castsi128_pd(b));
        printf("%s{\"op\":\"%s\",\"imm\":%u,\"scalar\":\"%016" PRIx64 "\",\"result\":\"%016" PRIx64
            "\",\"a\":\"",total?",":"",names[op],imm,scalar,result);vector_hex(a);printf("\",\"b\":\"");vector_hex(b);
        printf("\",\"value\":\"");vector_hex(v);printf("\"}");total++;
    }
    printf("],\"startupSIMDCaseCount\":%u",total);
    const char *wide[]={"mul","imul-wide","div-wide","idiv-wide"};total=0;printf(",\"wideCases\":[");
    for(unsigned op=0;op<4;op++)for(unsigned i=0;i<128;i++) {
        uint64_t a=i<16?edges[i]:random64(),b=i<16?edges[15-i]:random64(),high=random64(),initial=0x202|(random64()&0x8d5),lo=a,hi,flags;
        if(op>=2) {
            b=(b>>1)|3;
            if(op==2)high%=b;
            else {
                high=(int64_t)a<0?UINT64_MAX:0;if(i%2)b=0-b;
                if(i>=16) {
                    // Exercise genuine signed 128-bit numerators, with a
                    // representable quotient and no native divide exception.
                    int64_t q=(int64_t)(random64()>>2);if(i%3)q=-q;
                    __int128 product=(__int128)q*(int64_t)b;
                    uint64_t magnitude=(int64_t)b<0?0-b:b,rem=random64()%magnitude;
                    __int128 numerator=product+(product<0?-(__int128)rem:(__int128)rem);
                    a=(uint64_t)numerator;high=(uint64_t)((unsigned __int128)numerator>>64);lo=a;
                }
            }
        }
        hi=high;
#define WIDE(mnemonic) __asm__ volatile("pushq %[i]; popfq; " mnemonic "q %[b]; pushfq; popq %[f]" \
    :[lo]"+&a"(lo),[hi]"+&d"(hi),[f]"=&r"(flags):[b]"r"(b),[i]"r"(initial):"cc","memory")
        if(op==0){WIDE("mul");}else if(op==1){WIDE("imul");}else if(op==2){WIDE("div");}else {WIDE("idiv");}
#undef WIDE
        printf("%s{\"op\":\"%s\",\"a\":\"%016" PRIx64 "\",\"b\":\"%016" PRIx64 "\",\"high\":\"%016" PRIx64
            "\",\"lowResult\":\"%016" PRIx64 "\",\"highResult\":\"%016" PRIx64 "\",\"initialFlags\":%u,\"flags\":%u,\"flagMask\":%u}",
            total?",":"",wide[op],a,b,high,lo,hi,(unsigned)initial,(unsigned)flags,op<2?0x801:0);total++;
    }
    printf("],\"wideCaseCount\":%u",total);
}

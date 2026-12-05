// Independent x86-64 witnesses for instructions exercised by Wine's loader/heap.
static void loader_reference(const char *op,unsigned width,uint64_t a,uint64_t b,
                             uint64_t high,uint64_t initial,uint64_t *value,uint64_t *other,uint64_t *flags) {
    uint64_t x=a,y=b,f=initial;
#define TWO(mnemonic) do { \
    if(width==64)__asm__ volatile("pushq %[i]; popfq; " mnemonic "q %[y],%[x]; pushfq; popq %[f]" \
        :[x]"+&r"(x),[f]"=&r"(f):[y]"r"(y),[i]"r"(initial):"cc","memory"); \
    else if(width==32)__asm__ volatile("pushq %[i]; popfq; " mnemonic "l %k[y],%k[x]; pushfq; popq %[f]" \
        :[x]"+&r"(x),[f]"=&r"(f):[y]"r"(y),[i]"r"(initial):"cc","memory"); \
    else __asm__ volatile("pushq %[i]; popfq; " mnemonic "w %w[y],%w[x]; pushfq; popq %[f]" \
        :[x]"+&r"(x),[f]"=&r"(f):[y]"r"(y),[i]"r"(initial):"cc","memory"); \
} while(0)
#define SHIFT(mnemonic) do { \
    if(width==64)__asm__ volatile("pushq %[i]; popfq; " mnemonic "q %%cl,%[x]; pushfq; popq %[f]" \
        :[x]"+&r"(x),[f]"=&r"(f):"c"(y),[i]"r"(initial):"cc","memory"); \
    else if(width==32)__asm__ volatile("pushq %[i]; popfq; " mnemonic "l %%cl,%k[x]; pushfq; popq %[f]" \
        :[x]"+&r"(x),[f]"=&r"(f):"c"(y),[i]"r"(initial):"cc","memory"); \
    else if(width==16)__asm__ volatile("pushq %[i]; popfq; " mnemonic "w %%cl,%w[x]; pushfq; popq %[f]" \
        :[x]"+&r"(x),[f]"=&r"(f):"c"(y),[i]"r"(initial):"cc","memory"); \
    else __asm__ volatile("pushq %[i]; popfq; " mnemonic "b %%cl,%b[x]; pushfq; popq %[f]" \
        :[x]"+&r"(x),[f]"=&r"(f):"c"(y),[i]"r"(initial):"cc","memory"); \
} while(0)
#define XADD(suffix,modifier) __asm__ volatile("pushq %[i]; popfq; xadd" suffix " " modifier "[y]," modifier "[x]; pushfq; popq %[f]" \
    :[x]"+&r"(x),[y]"+&r"(y),[f]"=&r"(f):[i]"r"(initial):"cc","memory")
    if(!strcmp(op,"not")) {
#define NOT(suffix,modifier) __asm__ volatile("pushq %[i]; popfq; not" suffix " " modifier "[x]; pushfq; popq %[f]" \
    :[x]"+&r"(x),[f]"=&r"(f):[i]"r"(initial):"cc","memory")
        if(width==64){NOT("q","%");}else if(width==32){NOT("l","%k");}
        else if(width==16){NOT("w","%w");}else {NOT("b","%b");}
#undef NOT
    } else if(!strcmp(op,"shl"))SHIFT("shl");
    else if(!strcmp(op,"shr"))SHIFT("shr");
    else if(!strcmp(op,"sar"))SHIFT("sar");
    else if(!strcmp(op,"multiply"))TWO("imul");
    else if(!strcmp(op,"bsf"))TWO("bsf");
    else if(!strcmp(op,"bsr"))TWO("bsr");
    else if(!strcmp(op,"bt"))TWO("bt");
    else if(!strcmp(op,"bts"))TWO("bts");
    else if(!strcmp(op,"btr"))TWO("btr");
    else if(!strcmp(op,"btc"))TWO("btc");
    else if(!strcmp(op,"xadd")) {
        if(width==64){XADD("q","%");}else if(width==32){XADD("l","%k");}
        else if(width==16){XADD("w","%w");}else {XADD("b","%b");}
    } else if(!strcmp(op,"div") || !strcmp(op,"idiv")) {
        uint64_t hi=high;
#define DIVIDE(mnemonic,suffix,modifier) __asm__ volatile("pushq %[i]; popfq; " mnemonic suffix " " modifier "[b]; pushfq; popq %[f]" \
        :[x]"+&a"(x),[hi]"+&d"(hi),[f]"=&r"(f):[b]"r"(b),[i]"r"(initial):"cc","memory")
        if(width==32) {if(!strcmp(op,"div")){DIVIDE("div","l","%k");}else {DIVIDE("idiv","l","%k");}}
        else {if(!strcmp(op,"div")){DIVIDE("div","w","%w");}else {DIVIDE("idiv","w","%w");}}
        y=hi;
#undef DIVIDE
    } else if(!strncmp(op,"zx",2) || !strncmp(op,"sx",2)) {
#define EXTEND(mnemonic,source) do {if(width==64)__asm__ volatile(mnemonic "q " source "[y],%[x]" :[x]"=r"(x):[y]"r"(b)); \
        else __asm__ volatile(mnemonic "l " source "[y],%k[x]" :[x]"=r"(x):[y]"r"(b));}while(0)
        if(!strcmp(op,"zx8"))EXTEND("movzb","%b");
        else if(!strcmp(op,"zx16"))EXTEND("movzw","%w");
        else if(!strcmp(op,"sx8"))EXTEND("movsb","%b");
        else if(!strcmp(op,"sx16"))EXTEND("movsw","%w");
        else __asm__ volatile("movslq %k[y],%[x]" :[x]"=r"(x):[y]"r"(b));
#undef EXTEND
    } else if(!strncmp(op,"cmov",4)) {
        switch((unsigned)b&15) {
#define CMOV(n,condition) case n:TWO("cmov" condition);break
        CMOV(0,"o");CMOV(1,"no");CMOV(2,"b");CMOV(3,"ae");CMOV(4,"e");CMOV(5,"ne");CMOV(6,"be");CMOV(7,"a");
        CMOV(8,"s");CMOV(9,"ns");CMOV(10,"p");CMOV(11,"np");CMOV(12,"l");CMOV(13,"ge");CMOV(14,"le");CMOV(15,"g");
#undef CMOV
        }
    } else reference(op,width,a,b,initial,&x,&f);
    *value=x;*other=y;*flags=f;
#undef XADD
#undef SHIFT
#undef TWO
}
static void loader_cases(void) {
    const char *ops[]={"add","sub","cmp","xor","and","or","test","mov","inc","dec",
        "shl","shr","sar","multiply","xadd","bsf","bsr","bt","cmov",
        "zx8","zx16","sx8","sx16","sx32","div","idiv","not","bts","btr","btc"};
    const unsigned widths[]={8,16,32,64}, counts[]={0,1,7,8,15,16,17,31,32,33,63,64,65,127,128,255};
    const uint64_t edges[]={0,1,UINT64_MAX,0x7f,0x80,0x7fff,0x8000,0x7fffffff,0x80000000,
        UINT64_C(0x7fffffffffffffff),UINT64_C(0x8000000000000000),2,3,127,255,65535};
    unsigned total=0;printf(",\"loaderCases\":[");
    for(unsigned op=0;op<sizeof(ops)/sizeof(*ops);op++)for(unsigned wi=0;wi<4;wi++) {
        unsigned width=widths[wi];
        if(op<8 && width>16)continue;
        if(op>=8 && op<=9 && width!=16)continue;
        if(op>=13 && op!=14 && op!=26 && width==8)continue;
        if(op>=19 && op<=23 && (width<32 || (op==23 && width!=64)))continue;
        if((op==24 || op==25) && width!=16 && width!=32)continue;
        for(unsigned i=0;i<32;i++) {
            uint64_t a=i<16?edges[i]:random64(),b=i<16?edges[15-i]:random64(),initial=0x202|(random64()&0x8d5),value,other,flags,high=0;
            if(op>=10 && op<=12)b=counts[i%16];
            if(op==18)b=i%16;
            if(op>=27 && !(i&1))b=a;
            if(op==24 || op==25) {
                uint64_t mask=(UINT64_C(1)<<width)-1;
                b=((random64()&mask)>>1)|3;
                high=UINT64_C(0xaabbccdd00000000)|(op==25 && (a&(UINT64_C(1)<<(width-1)))?mask:0);
            }
            loader_reference(ops[op],width,a,b,high,initial,&value,&other,&flags);
            unsigned mask=op>=13?op==13?0x801:op==15||op==16?0x40:op==17?1:0x8d5:
                op==7?0x8d5:op>=3&&op<=6?0x8c5:0x8d5;
            if(op>=10 && op<=12) {unsigned count=(unsigned)b&(width==64?63:31);
                mask=count?0xc4|(count<width||op==12?1:0)|(count==1?0x800:0):0x8d5;}
            if(op==24 || op==25)mask=0;
            if(op>=27)mask=0x41; // CF is defined; ZF remains unchanged.
            printf("%s{\"op\":\"%s\",\"width\":%u,\"a\":\"%016" PRIx64 "\",\"b\":\"%016" PRIx64
                "\",\"high\":\"%016" PRIx64 "\",\"initialFlags\":%u,\"value\":\"%016" PRIx64 "\",\"other\":\"%016" PRIx64 "\",\"flags\":%u,\"flagMask\":%u}",
                total?",":"",ops[op],width,a,b,high,(unsigned)initial,value,other,(unsigned)flags,mask);total++;
        }
    }
    printf("],\"loaderCaseCount\":%u",total);
}

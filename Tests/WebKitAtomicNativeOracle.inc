/* Independent x64 CMPXCHG8B/16B reference, executed as compiler-owned code. */
static void atomic_pair_cases(void) {
    unsigned total=0;
    const uint64_t edges[]={0,1,UINT64_MAX,UINT64_C(0x8000000000000000),
        UINT64_C(0x7fffffffffffffff),UINT64_C(0xffffffff),UINT64_C(0x100000000),UINT64_C(0xaaaaaaaa55555555)};
    printf(",\"atomicPairCases\":[");
    for(unsigned width=64;width<=128;width+=64)for(unsigned locked=0;locked<2;locked++)for(unsigned i=0;i<512;i++) {
        _Alignas(16) uint64_t memory[2];
        const uint64_t low=i<64?edges[i/8]:random64(),high=i<64?edges[i%8]:random64();
        uint64_t a=random64(),d=random64(),b=random64(),c=random64(),flags;
        if(width==128){memory[0]=low;memory[1]=high;}
        else {memory[0]=(low&UINT32_MAX)|((high&UINT32_MAX)<<32);memory[1]=UINT64_C(0x123456789abcdef0);}
        if(i%4!=3) {a=width==128?low:(a&~UINT64_C(0xffffffff))|(low&UINT32_MAX);
            d=width==128?high:(d&~UINT64_C(0xffffffff))|(high&UINT32_MAX);}
        if(i%4==1)a^=1;
        if(i%4==2)d^=1;
        const uint64_t beforeA=a,beforeD=d,initial=0x202|(random64()&0x8d5);
#define PAIR(mnemonic) __asm__ volatile("pushq %[initial]; popfq; " mnemonic " %[memory]; pushfq; popq %[flags]" \
    :[a]"+&a"(a),[d]"+&d"(d),[memory]"+m"(memory),[flags]"=&r"(flags) \
    :[b]"b"(b),[c]"c"(c),[initial]"r"(initial):"cc","memory")
        if(width==128) {if(locked){PAIR("lock cmpxchg16b");}else {PAIR("cmpxchg16b");}}
        else {if(locked){PAIR("lock cmpxchg8b");}else {PAIR("cmpxchg8b");}}
#undef PAIR
        printf("%s{\"width\":%u,\"locked\":%u,\"low\":\"%016" PRIx64 "\",\"high\":\"%016" PRIx64
            "\",\"a\":\"%016" PRIx64 "\",\"d\":\"%016" PRIx64 "\",\"b\":\"%016" PRIx64 "\",\"c\":\"%016" PRIx64
            "\",\"resultA\":\"%016" PRIx64 "\",\"resultD\":\"%016" PRIx64 "\",\"memoryLow\":\"%016" PRIx64
            "\",\"memoryHigh\":\"%016" PRIx64 "\",\"initialFlags\":%u,\"flags\":%u}",
            total?",":"",width,locked,low,high,beforeA,beforeD,b,c,a,d,memory[0],memory[1],(unsigned)initial,(unsigned)flags);
        total++;
    }
    printf("],\"atomicPairCaseCount\":%u",total);
}

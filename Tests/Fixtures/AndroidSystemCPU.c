// Freestanding AArch64/Linux checks run inside the real guest kernel.
// Expected arithmetic values are generated independently with Python integers.
typedef unsigned long U;
typedef unsigned int W;
static long sys(U n,U a,U b,U c,U d,U e,U f) {
    register U x0 __asm__("x0")=a,x1 __asm__("x1")=b,x2 __asm__("x2")=c;
    register U x3 __asm__("x3")=d,x4 __asm__("x4")=e,x5 __asm__("x5")=f;
    register U x8 __asm__("x8")=n;
    __asm__ volatile("svc #0":"+r"(x0):"r"(x1),"r"(x2),"r"(x3),"r"(x4),"r"(x5),"r"(x8):"memory","cc");
    return (long)x0;
}
void *memcpy(void *d,const void *s,U n) { for(U i=0;i<n;i++)((char*)d)[i]=((const char*)s)[i];return d; }
void *memset(void *d,int c,U n) { for(U i=0;i<n;i++)((char*)d)[i]=(char)c;return d; }
static void text(const char *s) { U n=0;while(s[n])n++;sys(64,1,(U)s,n,0,0,0); }
static void decimal(U n) { char b[24];U i=24;do { b[--i]='0'+n%10;n/=10; } while(n);sys(64,1,(U)(b+i),24-i,0,0,0); }
static U checks,failures;
static void check(int ok,const char *group,U index) {
    checks++;
    if(ok)return;
    if(failures++<24) {text("HALLOW_CPU_FAILURE ");text(group);text(" ");decimal(index);text("\n");}
}
struct Vector { U a,b,sum,carry,product,high,condition,lsl,lsr,asr,ror; };
#include "AndroidSystemCPUVectors.inc"
extern U hallow_cpu_frame(U *);

// ART computes its saved-register frame sizes with signed SIMD comparisons.
// Equal lanes distinguish strict comparisons from inclusive comparisons.
static void vector_conditions(void) {
    for(U i=0;i<sizeof(vectors)/sizeof(vectors[0]);i++) {
        W a=(W)vectors[i].a,b=(W)vectors[i].b;
        W left[4]={a,b,0,0xffffffffU},right[4]={b,a,0,0xffffffffU};
        W got[8][4];
        __asm__ volatile(
            "ldr q0,[%0]\nldr q1,[%1]\n"
            "cmgt v2.4s,v0.4s,v1.4s\nstr q2,[%2,#0]\n"
            "cmge v2.4s,v0.4s,v1.4s\nstr q2,[%2,#16]\n"
            "cmlt v2.4s,v0.4s,v1.4s\nstr q2,[%2,#32]\n"
            "cmle v2.4s,v0.4s,v1.4s\nstr q2,[%2,#48]\n"
            "cmhi v2.4s,v0.4s,v1.4s\nstr q2,[%2,#64]\n"
            "cmhs v2.4s,v0.4s,v1.4s\nstr q2,[%2,#80]\n"
            "cmlo v2.4s,v0.4s,v1.4s\nstr q2,[%2,#96]\n"
            "cmls v2.4s,v0.4s,v1.4s\nstr q2,[%2,#112]\n"
            ::"r"(left),"r"(right),"r"(got):"v0","v1","v2","memory");
        for(U lane=0;lane<4;lane++) {
            W x=left[lane],y=right[lane];
            W expected[8]={(int)x>(int)y,(int)x>=(int)y,(int)x<(int)y,(int)x<=(int)y,
                           x>y,x>=y,x<y,x<=y};
            for(U op=0;op<8;op++)check(got[op][lane]==(expected[op]?0xffffffffU:0),"simd-comparison",i*32+lane*8+op);
        }
        U pop;
        __asm__ volatile(
            "fmov d0,%1\ncnt v0.8b,v0.8b\nuaddlp v0.4h,v0.8b\n"
            "uaddlp v1.2s,v0.4h\ndup v1.2s,v1.s[1]\nuadalp v1.2s,v0.4h\nfmov %w0,s1"
            :"=r"(pop):"r"(vectors[i].a):"v0","v1");
        U expected=0;for(U bits=vectors[i].a;bits;bits>>=1)expected+=bits&1;
        check(pop==expected,"simd-popcount-frame",i);
    }
    U counts[2];
    __asm__ volatile(
        "movi v0.2s,#0\ncmlt v0.2s,v0.2s,#0\nstr d0,[%0]\n"
        "movi v0.2s,#0\ncmle v0.2s,v0.2s,#0\nstr d0,[%0,#8]"
        ::"r"(counts):"v0","memory");
    check(counts[0]==0,"simd-strict-zero",0);
    check(counts[1]==~(U)0,"simd-inclusive-zero",0);
}

static void arithmetic(void) {
    for(U i=0;i<sizeof(vectors)/sizeof(vectors[0]);i++) {
        const struct Vector *v=&vectors[i];U sum,carry,product,high,condition,l,r,a,rotate;
        __asm__ volatile("adds %0,%4,%5\nadc %1,xzr,xzr\nmul %2,%4,%5\numulh %3,%4,%5"
            :"=&r"(sum),"=&r"(carry),"=&r"(product),"=&r"(high):"r"(v->a),"r"(v->b):"cc");
        check(sum==v->sum,"sum",i);check(carry==v->carry,"carry",i);
        check(product==v->product,"multiply-low",i);check(high==v->high,"multiply-high",i);
        U lo,eq,lt;
        __asm__ volatile("cmp %3,%4\ncset %0,lo\ncset %1,eq\ncset %2,lt"
            :"=&r"(lo),"=&r"(eq),"=&r"(lt):"r"(v->a),"r"(v->b):"cc");
        condition=lo|(eq<<1)|(lt<<2);check(condition==v->condition,"condition",i);
        __asm__ volatile("lsl %0,%4,%5\nlsr %1,%4,%5\nasr %2,%4,%5\nror %3,%4,%5"
            :"=&r"(l),"=&r"(r),"=&r"(a),"=&r"(rotate):"r"(v->a),"r"(v->b):"cc");
        check(l==v->lsl,"shift-left",i);check(r==v->lsr,"shift-right",i);
        check(a==v->asr,"signed-shift",i);check(rotate==v->ror,"rotate",i);
    }
}
static void memory(void) {
    long allocation=sys(222,0,8192,3,0x22,(U)-1,0);
    check(allocation>0,"mmap",0);if(allocation<=0)return;
    U *base=(U*)allocation;
    check(sys(167,55,1,0,0,0,0)==0,"tagged-address-control",0);
    const U tags[]={0,0x80,0xb4,0xff};const U offsets[]={0,8,4088,4096,8176};
    for(U t=0;t<4;t++)for(U j=0;j<5;j++) {
        U *p=(U*)((U)base+offsets[j]);U *tagged=(U*)((U)p|(tags[t]<<56));
        U first=0x1122334455667788UL^(t<<24)^j,second=0xaabbccddeeff0011UL^(j<<24)^t;
        p[0]=first;p[1]=second;U x,y;
        __asm__ volatile("ldp %0,%1,[%2]":"=&r"(x),"=&r"(y):"r"(tagged):"memory");
        check(x==first,"tagged-pair-load-low",t*5+j);check(y==second,"tagged-pair-load-high",t*5+j);
        __asm__ volatile("stp %0,%1,[%2]"::"r"(second),"r"(first),"r"(tagged):"memory");
        check(p[0]==second,"tagged-pair-store-low",t*5+j);check(p[1]==first,"tagged-pair-store-high",t*5+j);
        p[0]=41;U old,new,status;
        __asm__ volatile("1: ldaxr %0,[%3]\nadd %1,%0,#1\nstlxr %w2,%1,[%3]\ncbnz %w2,1b"
            :"=&r"(old),"=&r"(new),"=&r"(status):"r"(tagged):"memory","cc");
        check(old==41&&p[0]==42,"tagged-exclusive",t*5+j);
        check(hallow_cpu_frame(tagged)==0,"saved-call-frame",t*5+j);
    }
    base[0]=123;long child=sys(220,17,0,0,0,0,0);
    if(child==0) {base[0]=999;sys(93,7,0,0,0,0,0);for(;;){} }
    check(child>0,"fork",0);
    if(child>0) { W status=0;long waited=sys(260,(U)child,(U)&status,0,0,0,0);check(waited==child&&status==0x700,"fork-return-frame",0);check(base[0]==123,"fork-copy-on-write",0); }
    check(sys(215,(U)base,8192,0,0,0,0)==0,"munmap",0);
}
__attribute__((noreturn)) void cpu_main(void) {
    text("HALLOW_ARM64_SYSTEM_CPU_BEGIN\n");arithmetic();memory();vector_conditions();
    text("HALLOW_ARM64_SYSTEM_CPU_CHECKS=");decimal(checks);text(" FAILURES=");decimal(failures);text("\n");
    text(failures?"HALLOW_ARM64_SYSTEM_CPU_FAIL\n":"HALLOW_ARM64_SYSTEM_CPU_PASS\n");
    sys(93,failures?1:0,0,0,0,0,0);for(;;){}
}
__asm__(".global _start\n_start:\nmov x29,xzr\nbl cpu_main\nb .\n");

// A 224-byte frame exercises paired integer/SIMD saves and tagged pointers.
// Registers x19-x30 and v8-v15 are restored before returning to C.
__asm__(
".global hallow_cpu_frame\nhallow_cpu_frame:\n"
"stp x29,x30,[sp,#-224]!\nmov x29,sp\n"
"stp x19,x20,[sp,#16]\nstp x21,x22,[sp,#32]\nstp x23,x24,[sp,#48]\n"
"stp x25,x26,[sp,#64]\nstp x27,x28,[sp,#80]\n"
"stp q8,q9,[sp,#96]\nstp q10,q11,[sp,#128]\nstp q12,q13,[sp,#160]\nstp q14,q15,[sp,#192]\n"
"mov x19,x0\nmov x20,#20\nmov x21,#21\nmov x22,#22\nmov x23,#23\nmov x24,#24\n"
"mov x25,#25\nmov x26,#26\nmov x27,#27\nmov x28,#28\n"
"bl hallow_cpu_frame_inner\n"
"mov x0,#0\nldr x1,[x19]\ncmp x1,#42\nb.ne 1f\n"
"cmp x20,#20\nb.ne 1f\ncmp x21,#21\nb.ne 1f\ncmp x22,#22\nb.ne 1f\n"
"cmp x23,#23\nb.ne 1f\ncmp x24,#24\nb.ne 1f\ncmp x25,#25\nb.ne 1f\n"
"cmp x26,#26\nb.ne 1f\ncmp x27,#27\nb.ne 1f\ncmp x28,#28\nb.eq 2f\n"
"1: mov x0,#1\n2:\n"
"ldp q8,q9,[sp,#96]\nldp q10,q11,[sp,#128]\nldp q12,q13,[sp,#160]\nldp q14,q15,[sp,#192]\n"
"ldp x19,x20,[sp,#16]\nldp x21,x22,[sp,#32]\nldp x23,x24,[sp,#48]\n"
"ldp x25,x26,[sp,#64]\nldp x27,x28,[sp,#80]\nldp x29,x30,[sp],#224\nret\n"
"hallow_cpu_frame_inner:\n"
"stp x29,x30,[sp,#-32]!\nmov x29,sp\nstp x19,x20,[sp,#16]\n"
"mov x19,#0xabcd\nmov x20,#0x9876\nmov x0,#1\nmov x1,#2\nmov x2,#3\nmov x3,#4\n"
"movi v0.16b,#0x55\nmovi v1.16b,#0xaa\nadd v2.16b,v0.16b,v1.16b\n"
"ldp x19,x20,[sp,#16]\nldp x29,x30,[sp],#32\nret\n");

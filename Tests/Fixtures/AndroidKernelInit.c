// Authored PID 1 for a genuine AOSP kernel boot. Not the Android framework.
// No libc or host syscall shim: these calls execute in the emulated kernel.
typedef unsigned long U;
void *memcpy(void *dst, const void *src, U n) {
    unsigned char *d=dst; const unsigned char *s=src;
    for(U i=0;i<n;i++)d[i]=s[i];
    return dst;
}
void *memset(void *dst, int value, U n) {
    unsigned char *d=dst; for(U i=0;i<n;i++)d[i]=(unsigned char)value;
    return dst;
}
static long call6(long n, U a, U b, U c, U d, U e, U f) {
    register U x0 __asm__("x0")=a, x1 __asm__("x1")=b, x2 __asm__("x2")=c;
    register U x3 __asm__("x3")=d, x4 __asm__("x4")=e, x5 __asm__("x5")=f;
    register U x8 __asm__("x8")=(U)n;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1),"r"(x2),"r"(x3),"r"(x4),"r"(x5),"r"(x8) : "memory","cc");
    return (long)x0;
}
static U length(const char *s) { U n=0; while(s[n]) n++; return n; }
static void print(const char *s) { call6(64,1,(U)s,length(s),0,0,0); }
static long openfile(const char *s) { return call6(56,(U)-100,(U)s,2,0,0,0); }
static void fail(const char *s) { print("HALLOW_ANDROID_KERNEL_FAIL: "); print(s); print("\n"); }

__attribute__((noreturn)) void init_main(void) {
    int ok=1;
    print("HALLOW_AOSP_KERNEL_INIT_ENTERED\n");
    char names[6][65] = {{0}};
    if (call6(160,(U)names,0,0,0,0,0) == 0) {
        print("KERNEL_RELEASE="); print(names[2]); print("\n");
    } else { fail("uname"); ok=0; }
    if (call6(172,0,0,0,0,0,0)!=1) { fail("not PID1"); ok=0; }
    if (call6(40,(U)"proc",(U)"/proc",(U)"proc",0,0,0)) { fail("proc mount"); ok=0; }
    if (call6(40,(U)"sysfs",(U)"/sys",(U)"sysfs",0,0,0)) { fail("sysfs mount"); ok=0; }
    if (call6(40,(U)"binder",(U)"/dev/binderfs",(U)"binder",0,0,0)) { fail("binderfs mount"); ok=0; }
    else {
        long control=openfile("/dev/binderfs/binder-control");
        struct { char name[256]; unsigned major,minor; } device={"hallow-binder",0,0};
        if(control<0 || call6(29,(U)control,0xc1086201,(U)&device,0,0,0)) {
            fail("BINDER_CTL_ADD");ok=0;
        } else {
            long binder=openfile("/dev/binderfs/hallow-binder"); int version=0;
            if(binder<0 || call6(29,(U)binder,0xc0046209,(U)&version,0,0,0) || version!=8) {
                fail("BINDER_VERSION");ok=0;
            } else print("BINDER_PROTOCOL_VERSION=8\n");
            if(binder>=0)call6(57,(U)binder,0,0,0,0,0);
        }
        if(control>=0)call6(57,(U)control,0,0,0,0,0);
    }
    print(ok ? "HALLOW_AOSP_KERNEL_PASS\n" : "HALLOW_AOSP_KERNEL_FAILED\n");
    call6(142,0xfee1dead,0x28121969,0x4321fedc,0,0,0);
    for(;;) { U pause[2]={1,0}; call6(101,(U)pause,0,0,0,0,0); }
}
__asm__(".global _start\n_start:\nmov x29, xzr\nmov x30, xzr\nbl init_main\nb .\n");

// Authored RAM + virtio disk continuity workload for QEMU save/restore.
// All syscalls execute in the real guest kernel. No simulated success.
typedef unsigned long U;
static long call(U n,U a,U b,U c,U d,U e,U f) {
    register U x0 __asm__("x0")=a,x1 __asm__("x1")=b,x2 __asm__("x2")=c;
    register U x3 __asm__("x3")=d,x4 __asm__("x4")=e,x5 __asm__("x5")=f;
    register U x8 __asm__("x8")=n;
    __asm__ volatile("svc #0":"+r"(x0):"r"(x1),"r"(x2),"r"(x3),"r"(x4),"r"(x5),"r"(x8):"memory","cc");return (long)x0;
}
void *memset(void *p,int v,U n) { for(U i=0;i<n;i++)((char*)p)[i]=(char)v;return p; }
void *memcpy(void *p,const void *s,U n) { for(U i=0;i<n;i++)((char*)p)[i]=((const char*)s)[i];return p; }
static void text(const char *s) { U n=0;while(s[n])n++;call(64,1,(U)s,n,0,0,0); }
static void number(U n) { char b[24];U i=sizeof(b);do {b[--i]=(char)('0'+n%10);n/=10;}while(n);call(64,1,(U)&b[i],sizeof(b)-i,0,0,0); }
static volatile U memory[16384];
static void fail(void) { text("HALLOW_CHECKPOINT_FAIL\n");call(142,0xfee1dead,0x28121969,0x4321fedc,0,0,0);for(;;){} }
__attribute__((noreturn)) void checkpoint_main(void) {
    text("HALLOW_CHECKPOINT_BOOT\n");
    long disk=call(56,(U)-100,(U)"/dev/vda",2,0,0,0);
    if(disk<0)fail();
    U expected=0;
    for(U i=0;i<16384;i++) {memory[i]=(i*0x9e3779b97f4a7c15UL)^0x48414c4c4f57UL;expected^=memory[i];}
    U counter=0;
    for(;;) {
        U checksum=0;for(U i=0;i<16384;i++)checksum^=memory[i];
        if(checksum!=expected)fail();
        counter++;
        U record[4]={0x48414c4c4f57564dUL,counter,checksum,~counter};
        if(call(68,(U)disk,(U)record,sizeof(record),0,0,0)!=sizeof(record) || call(82,(U)disk,0,0,0,0,0))fail();
        text("HALLOW_CHECKPOINT_TICK counter=");number(counter);text(" checksum=");number(checksum);text("\n");
        U pause[2]={0,500000000};call(101,(U)pause,0,0,0,0,0);
    }
}
__asm__(".global _start\n_start:\nmov x29,xzr\nmov x30,xzr\nbl checkpoint_main\nb .\n");

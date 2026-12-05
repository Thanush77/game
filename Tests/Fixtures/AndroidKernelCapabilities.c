// Real guest-kernel preflight for the facilities Android has actually needed.
// Freestanding AArch64 ELF; no syscall emulation and no fabricated success.
typedef unsigned long U;
static long syscall6(U n,U a,U b,U c,U d,U e,U f) {
    register U x0 __asm__("x0")=a,x1 __asm__("x1")=b,x2 __asm__("x2")=c;
    register U x3 __asm__("x3")=d,x4 __asm__("x4")=e,x5 __asm__("x5")=f;
    register U x8 __asm__("x8")=n;
    __asm__ volatile("svc #0":"+r"(x0):"r"(x1),"r"(x2),"r"(x3),"r"(x4),"r"(x5),"r"(x8):"memory","cc");
    return (long)x0;
}
void *memset(void *d,int c,U n) { for(U i=0;i<n;i++)((char*)d)[i]=(char)c;return d; }
void *memcpy(void *d,const void *s,U n) { for(U i=0;i<n;i++)((char*)d)[i]=((const char*)s)[i];return d; }
static U length(const char *s) { U n=0;while(s[n])n++;return n; }
static void text(const char *s) { syscall6(64,1,(U)s,length(s),0,0,0); }
static int failed;
static void check(int ok,const char *name) {
    if(!ok) { failed=1;text("HALLOW_KERNEL_CAPABILITY_FAILED ");text(name);text("\n"); }
}
static long openrw(const char *p,U flags) { return syscall6(56,(U)-100,(U)p,flags,0600,0,0); }
static void closefd(long fd) { if(fd>=0)syscall6(57,(U)fd,0,0,0,0,0); }

// Exercise the real emulator's cross-vCPU exclusive/atomic and shared-memory
// paths before starting Android. Pin parent/child to different guest CPUs.
static void shared_atomic_cpus(void) {
    U original=0;
    long affinity=syscall6(123,0,sizeof(original),(U)&original,0,0,0);
    check(affinity>0,"cpu-affinity-read");
    if(affinity<=0 || (original&3)!=3) {
        text("HALLOW_KERNEL_SMP_SKIPPED single-cpu\n");return;
    }
    long page=syscall6(222,0,4096,3,0x21,(U)-1,0);
    check(page>0,"smp-shared-map");if(page<=0)return;
    unsigned *counter=(unsigned*)(U)page;*counter=0;
    long child=syscall6(220,17,0,0,0,0,0); // clone(SIGCHLD): fork semantics
    check(child>=0,"smp-fork");
    if(child==0) {
        U mask=2;
        int bad=syscall6(122,0,sizeof(mask),(U)&mask,0,0,0)!=0;
        if(!bad)for(unsigned i=0;i<5000;i++)__atomic_fetch_add(counter,1,__ATOMIC_SEQ_CST);
        syscall6(94,(U)bad,0,0,0,0,0);for(;;) {}
    }
    if(child>0) {
        U mask=1;check(syscall6(122,0,sizeof(mask),(U)&mask,0,0,0)==0,"smp-parent-affinity");
        for(unsigned i=0;i<5000;i++)__atomic_fetch_add(counter,1,__ATOMIC_SEQ_CST);
        int status=-1;
        check(syscall6(260,(U)child,(U)&status,0,0,0,0)==child && status==0,"smp-child-completion");
        check(__atomic_load_n(counter,__ATOMIC_SEQ_CST)==10000,"smp-shared-atomic-count");
    }
    check(syscall6(122,0,sizeof(original),(U)&original,0,0,0)==0,"cpu-affinity-restore");
    syscall6(215,(U)page,4096,0,0,0,0);
    if(!failed)text("HALLOW_KERNEL_SMP_ATOMICS_PASS cpus=2 count=10000\n");
}

static void network_tables(U family,U level) {
    long fd=syscall6(198,family,3,255,0,0,0);
    check(fd>=0,"netfilter-raw-socket");
    if(fd<0)return;
    const char *tables[]={"filter","raw","mangle","nat"};
    for(U i=0;i<4;i++) {
        struct { char name[32];unsigned hooks,entry[5],underflow[5],count,size; } info={0};
        memcpy(info.name,tables[i],length(tables[i])+1);
        unsigned size=sizeof(info);
        long result=syscall6(209,(U)fd,level,64,(U)&info,(U)&size,0);
        if(result!=0 || size!=sizeof(info) || info.count==0) {
            failed=1;text("HALLOW_KERNEL_CAPABILITY_FAILED ");
            text(family==2 ? "ipv4-" : "ipv6-");text(tables[i]);text("\n");
        }
    }
    closefd(fd);
}

__attribute__((noreturn)) void capability_main(void) {
    text("HALLOW_KERNEL_CAPABILITIES_BEGIN\n");
    shared_atomic_cpus();
#ifdef HALLOW_KERNEL_REQUIRE_PF_KEY
    // TrafficController uses this real socket to wait for the kernel's RCU
    // grace period before swapping active network-stat maps. No interface
    // or external connection is created by this capability check.
    long key_socket=syscall6(198,15,3,2,0,0,0);
    check(key_socket>=0,"pf-key-v2-socket");closefd(key_socket);
    if(key_socket>=0)text("HALLOW_KERNEL_PF_KEY_V2_PASS\n");
#endif
    struct { long seconds,nanoseconds; } now={0};
    check(syscall6(113,0,(U)&now,0,0,0,0)==0 && now.seconds>=1577836800L &&
          now.nanoseconds>=0 && now.nanoseconds<1000000000L,"hardware-realtime-clock");
    for(U protocol=6;protocol<=12;protocol+=6) {
        long netlink=syscall6(198,16,2,protocol,0,0,0);
        check(netlink>=0,protocol==6 ? "xfrm-netlink" : "netfilter-netlink");
        closefd(netlink);
    }
    network_tables(2,0);network_tables(10,41);
    const char *path="/dev/hallow-xattr-probe",*key="security.selinux";
    const char *label="u:object_r:app_data_file:s0";
    long fd=openrw(path,0102);check(fd>=0,"tmpfs-create");
    char value[64]={0};U n=length(label)+1;
    long result=syscall6(5,(U)path,(U)key,(U)label,n,0,0);
    check(result==0,"tmpfs-security-xattr-set");
    result=syscall6(8,(U)path,(U)key,(U)value,sizeof(value),0,0);
    int equal=result==(long)n;for(U i=0;i<n;i++)if(value[i]!=label[i])equal=0;
    check(equal,"tmpfs-security-xattr-roundtrip");
    if(result>=0)check(syscall6(14,(U)path,(U)key,0,0,0,0)==0,"tmpfs-security-xattr-remove");
    closefd(fd);syscall6(35,(U)-100,(U)path,0,0,0,0);

    fd=syscall6(279,(U)"hallow-page-probe",1,0,0,0,0);check(fd>=0,"memfd-create");
    if(fd>=0) {
        check(syscall6(46,(U)fd,16384,0,0,0,0)==0,"memfd-size");
        long page=syscall6(222,0,4096,3,1,(U)fd,4096);
        check(page>0,"four-kib-page-offset");
        if(page>0) { *(volatile U*)(U)page=0x123456789abcdefUL;
            check(*(volatile U*)(U)page==0x123456789abcdefUL,"shared-page-write");
            syscall6(215,(U)page,4096,0,0,0,0); }
        closefd(fd);
    }

    const char *directory="/dev/hallow-binder-probe";
    check(syscall6(34,(U)-100,(U)directory,0755,0,0,0)==0,"binder-directory");
    result=syscall6(40,(U)"binder",(U)directory,(U)"binder",0,0,0);
    check(result==0,"binderfs-mount");
    if(result==0) {
        long control=openrw("/dev/hallow-binder-probe/binder-control",2);
        struct { char name[256];unsigned major,minor; } device={"hallow-capability",0,0};
        check(control>=0,"binder-control");
        if(control>=0) {
            check(syscall6(29,(U)control,0xc1086201,(U)&device,0,0,0)==0,"binder-device-create");
            long binder=openrw("/dev/hallow-binder-probe/hallow-capability",2);int version=0;
            check(binder>=0 && syscall6(29,(U)binder,0xc0046209,(U)&version,0,0,0)==0 && version==8,"binder-protocol-eight");
            closefd(binder);closefd(control);
        }
        check(syscall6(39,(U)directory,0,0,0,0,0)==0,"binderfs-unmount");
    }
    syscall6(35,(U)-100,(U)directory,0x200,0,0,0);
    text(failed ? "HALLOW_KERNEL_CAPABILITIES_FAIL\n" : "HALLOW_KERNEL_CAPABILITIES_PASS\n");
    syscall6(94,(U)failed,0,0,0,0,0);for(;;) {}
}
__asm__(".global _start\n_start:\nmov x29,xzr\nmov x30,xzr\nbl capability_main\nb .\n");

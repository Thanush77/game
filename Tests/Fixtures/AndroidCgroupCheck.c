// Real Linux cgroup namespace/order regression. Freestanding ARM64 guest.
// No host API emulation, fabricated controller files, or kernel patch.
typedef unsigned long U;
static long call(U n,U a,U b,U c,U d,U e,U f) {
    register U x0 __asm__("x0")=a,x1 __asm__("x1")=b,x2 __asm__("x2")=c;
    register U x3 __asm__("x3")=d,x4 __asm__("x4")=e,x5 __asm__("x5")=f;
    register U x8 __asm__("x8")=n;
    __asm__ volatile("svc #0":"+r"(x0):"r"(x1),"r"(x2),"r"(x3),"r"(x4),"r"(x5),"r"(x8):"memory","cc");
    return (long)x0;
}
static U len(const char *s) {U n=0;while(s[n])n++;return n;}
static void text(const char *s) {call(64,1,(U)s,len(s),0,0,0);}
static void number(long value) {
    char b[24];U n=0,u=(U)(value<0?-value:value);if(value<0)text("-");
    do{b[n++]=(char)('0'+u%10);u/=10;}while(u);
    for(U i=0;i<n/2;i++){char x=b[i];b[i]=b[n-1-i];b[n-1-i]=x;}
    call(64,1,(U)b,n,0,0,0);
}
static int failures;
static void check(int yes,const char *what) {
    if(!yes){text("HALLOW_CGROUP_CHECK_FAIL ");text(what);text("\n");failures++;}
}
static long openfile(const char *p,U flags) {return call(56,(U)-100,(U)p,flags,0,0,0);}
static void closefile(long fd) {if(fd>=0)call(57,(U)fd,0,0,0,0,0);}
static void writefile(const char *p,const char *value) {
    long fd=openfile(p,1);check(fd>=0,p);
    if(fd>=0)check(call(64,(U)fd,(U)value,len(value),0,0,0)==(long)len(value),p);
    closefile(fd);
}
static void dump(const char *p) {
    char b[2048];long fd=openfile(p,0);check(fd>=0,p);
    if(fd>=0){long n=call(63,(U)fd,(U)b,sizeof(b),0,0,0);if(n>0)call(64,1,(U)b,(U)n,0,0,0);}
    closefile(fd);
}
static int contains(const char *s,U n,const char *needle) {
    U k=len(needle);for(U i=0;i+k<=n;i++){U j=0;while(j<k&&s[i+j]==needle[j])j++;if(j==k)return 1;}return 0;
}
__attribute__((noreturn)) void cgroup_main(U *stack) {
    char **argv=(char **)(stack+1);
    int inherited=stack[0]==2 && argv[1][0]=='i';
    text(inherited ? "HALLOW_CGROUP_INHERITED_BEGIN\n" : "HALLOW_CGROUP_BASELINE_BEGIN\n");
    // Match Redroid's first-stage init and Android CgroupSetup ordering.
    check(call(97,0x02000000,0,0,0,0,0)==0,"unshare-cgroup-namespace");
    call(34,(U)-100,(U)"/sys/fs/cgroup",0755,0,0,0);
    long v2=call(40,(U)"none",(U)"/sys/fs/cgroup",(U)"cgroup2",14,0,0);
    text("HALLOW_CGROUP_V2_MOUNT_RESULT ");number(v2);text("\n");
    check(v2==0,"cgroup2-mount");
    const char *paths[]={"/dev/blkio","/dev/cpuctl","/dev/cpuset","/dev/memcg"};
    const char *types[]={"cgroup","cgroup","cpuset","cgroup"};
    const char *controllers[]={"blkio","cpu",0,"memory"};
    const char *files[]={"/dev/blkio/cgroup.procs","/dev/cpuctl/cpu.shares","/dev/cpuset/cpus","/dev/memcg/memory.usage_in_bytes"};
    for(U i=0;i<4;i++) {
        call(34,(U)-100,(U)paths[i],0755,0,0,0);
        long r=call(40,(U)"none",(U)paths[i],(U)types[i],14,(U)controllers[i],0);
        text("HALLOW_CGROUP_V1_MOUNT_RESULT ");text(paths[i]);text(" ");number(r);text("\n");
        check(r==(inherited ? 0 : -1),paths[i]);
        if(inherited){long fd=openfile(files[i],0);check(fd>=0,files[i]);closefile(fd);}
    }
    if(inherited) {
        check(call(34,(U)-100,(U)"/dev/cpuctl/hallow-order-check",0755,0,0,0)==0,"cpu-child");
        check(call(34,(U)-100,(U)"/dev/cpuset/hallow-order-check",0755,0,0,0)==0,"cpuset-child");
        writefile("/dev/cpuctl/hallow-order-check/cpu.shares","1024\n");
        writefile("/dev/cpuset/hallow-order-check/cpus","0\n");
        writefile("/dev/cpuset/hallow-order-check/mems","0\n");
        char digits[24];U pid=(U)call(172,0,0,0,0,0,0),n=0;
        do{digits[n++]=(char)('0'+pid%10);pid/=10;}while(pid);
        for(U i=0;i<n/2;i++){char x=digits[i];digits[i]=digits[n-1-i];digits[n-1-i]=x;}
        digits[n++]='\n';digits[n]=0;
        writefile("/dev/cpuctl/hallow-order-check/tasks",digits);
        writefile("/dev/cpuset/hallow-order-check/tasks",digits);
        char membership[2048];long fd=openfile("/proc/self/cgroup",0);
        long bytes=fd<0 ? -1 : call(63,(U)fd,(U)membership,sizeof(membership),0,0,0);closefile(fd);
        check(bytes>0 && contains(membership,(U)(bytes>0?bytes:0),":cpu:/hallow-order-check"),"cpu-membership");
        check(bytes>0 && contains(membership,(U)(bytes>0?bytes:0),":cpuset:/hallow-order-check"),"cpuset-membership");
        dump("/proc/self/cgroup");
    }
    if(!inherited)check(call(39,(U)"/sys/fs/cgroup",0,0,0,0,0)==0,"baseline-v2-unmount");
    text(failures ? "HALLOW_CGROUP_CHECK_FAILED\n" : inherited ? "HALLOW_CGROUP_INHERITED_PASS\n" : "HALLOW_CGROUP_BASELINE_EPERM_CONFIRMED\n");
    call(94,(U)(failures!=0),0,0,0,0,0);for(;;){}
}
__asm__(".global _start\n_start:\nmov x0,sp\nbl cgroup_main\nb .\n");

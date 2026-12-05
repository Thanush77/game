// SPDX-License-Identifier: MIT
#include <sys/types.h>
#include <sys/sysctl.h>
#include <unistd.h>
int jn_cpu_debugger_state(void) {
    int mib[]={CTL_KERN,KERN_PROC,KERN_PROC_PID,getpid()};
    struct kinfo_proc p={0};size_t bytes=sizeof(p);
    if(sysctl(mib,4,&p,&bytes,NULL,0)) return -1;
    return !!(p.kp_proc.p_flag & P_TRACED);
}

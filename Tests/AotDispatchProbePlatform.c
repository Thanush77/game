// Public, read-only debugger status for the isolated signed CPU test.
#include <sys/types.h>
#include <sys/sysctl.h>
#include <unistd.h>
#include <string.h>
int pc_aot_dispatch_debugger_attached(void) {
    int mib[4]={CTL_KERN,KERN_PROC,KERN_PROC_PID,getpid()};
    struct kinfo_proc info;memset(&info,0,sizeof(info));size_t bytes=sizeof(info);
    if(sysctl(mib,4,&info,&bytes,NULL,0))return -1;
    return (info.kp_proc.p_flag&P_TRACED)!=0;
}

// SPDX-License-Identifier: GPL-3.0-or-later
#include "PlayerBridge.h"
#include "libretro.h"
#include <CommonCrypto/CommonDigest.h>
#include <mach/mach.h>
#include <sys/resource.h>
extern unsigned long long jn_qc_native_statement_count;
extern unsigned jn_qc_verified_program_loads;
JNPhase0Info jn_phase0_info(void) {
    struct retro_system_av_info av={0}; retro_get_system_av_info(&av);
    JNPhase0Info result={av.timing.sample_rate,av.timing.fps,av.geometry.aspect_ratio,
        jn_qc_native_statement_count,jn_qc_verified_program_loads,0};
    task_vm_info_data_t vm={0}; mach_msg_type_number_t count=TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(),TASK_VM_INFO,(task_info_t)&vm,&count)==KERN_SUCCESS)
        result.resident_bytes=vm.phys_footprint;
    return result;
}
double jn_phase0_cpu_seconds(void) {
    struct rusage usage;
    if (getrusage(RUSAGE_SELF,&usage)) return -1;
    return usage.ru_utime.tv_sec+usage.ru_stime.tv_sec+
        (usage.ru_utime.tv_usec+usage.ru_stime.tv_usec)/1000000.0;
}
void jn_phase0_pixel_digest(const uint16_t *pixels,size_t count,uint8_t digest[32]) {
    if (!pixels || !digest || count>1920*1200) return;
    CC_SHA256(pixels,(CC_LONG)(count*sizeof(*pixels)),digest);
}

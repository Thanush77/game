// SPDX-License-Identifier: GPL-2.0-or-later
// Public clock implementation for isolated interpreter probes. Main gameplay
// continues to use its linked Wine clocks. No fixed/frozen test timestamps.
#include <stdint.h>
#include <time.h>
#include <mach/mach_time.h>
int32_t NtQueryPerformanceCounter(int64_t *value,int64_t *frequency) {
    mach_timebase_info_data_t timebase;
    if(!value || mach_timebase_info(&timebase) || !timebase.denom)return (int32_t)0xc000000d;
    *value=(int64_t)(((__uint128_t)mach_absolute_time()*timebase.numer)/timebase.denom);
    if(frequency)*frequency=1000000000;return 0;
}
int32_t NtQuerySystemTime(int64_t *value) {
    struct timespec now;
    if(!value || clock_gettime(CLOCK_REALTIME,&now))return (int32_t)0xc000000d;
    *value=((int64_t)now.tv_sec+11644473600LL)*10000000LL+now.tv_nsec/100;return 0;
}

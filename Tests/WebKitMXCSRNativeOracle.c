#include <stdint.h>
#include <stdio.h>
#ifndef __x86_64__
#error Real Intel x64 reference required
#endif
int main(void) {
    uint32_t saved; __asm__ volatile("stmxcsr %0":"=m"(saved));
    puts("{\"architecture\":\"x86_64\",\"reference\":\"native LDMXCSR STMXCSR\",\"values\":[");
    for(uint32_t requested=0;requested<65536;requested++) {
        uint32_t observed;
        // Restore before printf or any compiler-generated floating operation.
        __asm__ volatile("ldmxcsr %1;stmxcsr %0;ldmxcsr %2"
            :"=m"(observed):"m"(requested),"m"(saved):"memory");
        printf("%s%u",requested?",":"",observed);
    }
    puts("],\"caseCount\":65536}"); return 0;
}

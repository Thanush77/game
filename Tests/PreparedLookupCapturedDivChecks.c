/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "PreparedPE.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "CapturedLookupInputs.h"
#include "DivECXForms.inc"
static unsigned stops;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;(void)status;(void)target;stops++;return 0;
}
int main(void) {
    const uint32_t controls[]={0x1f80,0x3fa1,0x5fc0,0x7f80};
    for(unsigned i=0;i<4;i++) {
        JNPreparedCPU before;
        memset(&before,0,sizeof(before));
        memcpy(before.reg,captured_reg,sizeof(captured_reg));
        memcpy(before.xmm,captured_xmm,sizeof(captured_xmm));
        before.ip=UINT64_C(0x141303b04);before.flags=captured_flags;
        before.mxcsr=controls[i];before.x87_control=0x37f;
        JNPreparedCPU actual=before,expected=before;
        uint64_t ax=before.reg[0],dx=before.reg[2],cx=before.reg[1];
#if defined(__x86_64__)
        __asm__ volatile("divl %%ecx" : "+a"(ax), "+d"(dx) : "c"(cx) : "cc");
#else
#error This oracle requires real Intel hardware.
#endif
        expected.reg[0]=ax;expected.reg[2]=dx;
        if(ax!=UINT64_C(196113525)||dx!=1||jn_div_ecx_emitted(&actual)!=1||
           stops||memcmp(&actual,&expected,sizeof(actual)))return 1;
    }
    puts("{\"capturedIntelCases\":4,\"quotient\":196113525,\"remainder\":1,\"fixtureMXCSRVaried\":true,\"actualMXCSRUnknown\":true,\"gameplay\":false}");
    return 0;
}

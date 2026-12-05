/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "PreparedPE.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "DivECXForms.inc"
#ifndef JN_DIVISOR_REGISTER
#define JN_DIVISOR_REGISTER 1
#endif

static unsigned stops;
static uint64_t stopped_at;
static unsigned stop_status;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;stops++;stop_status=status;stopped_at=target;return 0;
}
static void require(int ok,const char *name) {
    if(!ok) { fprintf(stderr,"failed: %s\n",name);exit(1); }
}
static uint64_t seed=UINT64_C(0x185b2b9f2837a67d);
static uint64_t random_word(void) {
    seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;return seed;
}
static unsigned successes,rejections;
static void one(uint32_t divisor,uint32_t high,uint32_t low,int reject) {
    JNPreparedCPU before;
    memset(&before,0,sizeof(before));
    for(unsigned i=0;i<16;i++) {
        before.reg[i]=random_word();
        for(unsigned j=0;j<16;j++)before.xmm[i][j]=(uint8_t)random_word();
    }
    before.ip=UINT64_C(0x141303b04);before.flags=0x8d7;before.mxcsr=0x1fa1;before.x87_control=0x37f;
    before.reg[0]=(random_word()&UINT64_C(0xffffffff00000000))|low;
    before.reg[JN_DIVISOR_REGISTER]=(random_word()&UINT64_C(0xffffffff00000000))|divisor;
    before.reg[2]=(random_word()&UINT64_C(0xffffffff00000000))|high;
    JNPreparedCPU actual=before,expected=before;
    stops=0;stop_status=0;stopped_at=0;
    int result=jn_div_ecx_emitted(&actual);
    if(reject) {
        require(result==0 && stops==1 && stop_status==JN_PREPARED_UNSUPPORTED && stopped_at==before.ip,"explicit fault boundary");
        require(memcmp(&actual,&before,sizeof(actual))==0,"fault does not publish outputs");
        rejections++;return;
    }
#if defined(__x86_64__)
    uint64_t ax=before.reg[0],dx=before.reg[2],cx=before.reg[JN_DIVISOR_REGISTER];
    __asm__ volatile("divl %%ecx" : "+a"(ax), "+d"(dx) : "c"(cx) : "cc");
    expected.reg[0]=ax;expected.reg[2]=dx;
#else
#error This execution oracle requires real Intel hardware.
#endif
    require(result==1 && stops==0,"successful instruction");
    require(memcmp(&actual,&expected,sizeof(actual))==0,"Intel quotient/remainder, zero extension and unchanged remaining state");
    successes++;
}
int main(void) {
    const uint32_t divisors[]={1,2,3,7,31,32,127,255,256,65535,65536,0x7fffffff,0x80000000,0xfffffffe,0xffffffff};
    for(size_t i=0;i<sizeof(divisors)/sizeof(divisors[0]);i++) {
        uint32_t d=divisors[i];
        one(d,0,0,0);one(d,0,UINT32_MAX,0);one(d,d-1,UINT32_MAX,0);
        one(d,d,0,1);one(d,UINT32_MAX,UINT32_MAX,1);
    }
    one(0,0,0,1);one(0,UINT32_MAX,UINT32_MAX,1);
    for(unsigned i=0;i<8192;i++) {
        uint32_t d=(uint32_t)random_word();if(!d)d=1;
        one(d,(uint32_t)random_word()%d,(uint32_t)random_word(),0);
    }
    printf("{\"intelCases\":%u,\"faultRejections\":%u,\"gameExecuted\":false}\n",successes,rejections);
    return 0;
}

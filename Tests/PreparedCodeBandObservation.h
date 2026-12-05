/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Post-stop diagnostics only: no execution, protection change or backend call. */
#ifndef JSNOW_CODE_BAND_OBSERVATION_H
#define JSNOW_CODE_BAND_OBSERVATION_H
#include "PreparedTerminalImageObservation.h"
#define JN_CODE_BAND_PAGES 32U
#define JN_CODE_BAND_BACK_PAGES 8U
/* Original references in the reached GTA helper: callback at RVA4198 and
 * direct callee at RVA14ea10. These reads do not admit execution targets. */
static const uint64_t jn_code_band_dependency_pages[2]={UINT64_C(0x4000),UINT64_C(0x14e000)};

static unsigned jn_code_band_plan(uint64_t base,uint64_t size,uint64_t stop,
                                 uint64_t addresses[JN_CODE_BAND_PAGES],size_t sizes[JN_CODE_BAND_PAGES]) {
    if(!addresses||!sizes||!size||(base&4095U)||size>UINT64_MAX-base||stop<base||stop-base>=size)return 0;
    uint64_t offset=(stop-base)&~UINT64_C(4095),back=JN_CODE_BAND_BACK_PAGES*UINT64_C(4096);
    offset=offset>back?offset-back:0;
    unsigned count=0;
    while(count<JN_CODE_BAND_PAGES&&offset<size){
        addresses[count]=base+offset;sizes[count]=(size_t)(size-offset<4096?size-offset:4096);count++;
        if(size-offset<=4096)break;
        offset+=4096;
    }
    return count;
}

static int jn_code_band_print(JNPreparedCPU *cpu,uint64_t stop){
    uint64_t addresses[JN_CODE_BAND_PAGES];size_t sizes[JN_CODE_BAND_PAGES],bytes=0;
    unsigned count=jn_code_band_plan(jn_prepared_base,jn_prepared_image_size,stop,addresses,sizes);
    for(unsigned i=0;i<count;i++)bytes+=2*sizes[i];
    bytes+=2U*2U*4096U;
    printf(",\"postStopCodeBand\":{\"maximumPages\":32,\"backPages\":8,\"copies\":2,\"requestedBytes\":%zu,\"pages\":[",bytes);
    for(unsigned i=0;i<count;i++){
        JNTerminalImageObservation first,second;
        int a=jn_terminal_image_capture(cpu,addresses[i],sizes[i],&first);
        int b=jn_terminal_image_capture(cpu,addresses[i],sizes[i],&second);
        if(a!=b||memcmp(&first,&second,sizeof(first)))return 0;
        printf("%s{\"requestAdmitted\":%s,\"first\":",i?",":"",a?"true":"false");
        jn_terminal_image_print(&first);printf(",\"second\":");jn_terminal_image_print(&second);putchar('}');
    }
    printf("],\"explicitDependencies\":[");
    for(unsigned i=0;i<2;i++){
        JNTerminalImageObservation first,second;
        uint64_t address=jn_prepared_base+jn_code_band_dependency_pages[i];
        int a=jn_terminal_image_capture(cpu,address,4096,&first),b=jn_terminal_image_capture(cpu,address,4096,&second);
        if(a!=b||memcmp(&first,&second,sizeof(first)))return 0;
        printf("%s{\"rva\":%llu,\"requestAdmitted\":%s,\"first\":",i?",":"",(unsigned long long)jn_code_band_dependency_pages[i],a?"true":"false");
        jn_terminal_image_print(&first);printf(",\"second\":");jn_terminal_image_print(&second);putchar('}');
    }
    printf("]}");return 1;
}
#endif

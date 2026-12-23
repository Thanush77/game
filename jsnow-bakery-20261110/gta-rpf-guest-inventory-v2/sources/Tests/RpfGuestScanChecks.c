/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "RpfGuestScan.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { uint8_t data[128];unsigned deny;unsigned calls; } Source;
static const uint8_t *read_only(void *opaque,uint64_t address,size_t bytes) {
    Source *s=opaque;s->calls++;
    if(address<0x1000 || address-0x1000>sizeof(s->data) || bytes>sizeof(s->data)-(size_t)(address-0x1000))return NULL;
    if(s->deny && address<0x1020 && (address>=0x1010 || bytes>0x1010-address))return NULL;
    return s->data+(size_t)(address-0x1000);
}
int main(int argc,char **argv) {
    if(argc!=5)return 2;
    Source source={0};for(unsigned i=0;i<32;i++)source.data[8+i]=(uint8_t)i;
    uint8_t before[128];memcpy(before,source.data,sizeof(before));
    unsigned denied=(unsigned)strtoul(argv[4],NULL,10);source.deny=denied;
    if(denied && (read_only(&source,0x1010,1) || read_only(&source,0x1018,1)))return 6;
    int status=jn_rpf_guest_scan(&source,read_only,0x1000,sizeof(source.data),argv[1],argv[2],1);
    if(memcmp(before,source.data,sizeof(before)))return 3;
    int invalid=jn_rpf_guest_scan(&source,read_only,UINT64_MAX-7,128,argv[1],argv[3],1);
    if(invalid)return 4;
    printf("{\"status\":%d,\"sourceUnchanged\":true,\"sourceCalls\":%u,\"invalidRangeRejected\":true}\n",status,source.calls);
    return status ? 0:5;
}

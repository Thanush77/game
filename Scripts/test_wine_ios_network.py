#!/usr/bin/env python3
"""Exercise the actual NSI provider with native interfaces and guarded buffers."""
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / 'ThirdParty/Compat/WineIOSNetwork.c'
tests = r'''
#include <assert.h>
#include <stdio.h>
#include <stddef.h>
static NPI_MODULEID module(unsigned id) {
    NPI_MODULEID result = {sizeof(NPI_MODULEID),MIT_GUID,
        {{id,0x9b1a,0x11d4,{0x91,0x23,0x00,0x50,0x04,0x77,0x59,0xbc}}}};
    return result;
}
int main(void) {
    NPI_MODULEID ndis = module(0xeb004a11);
    struct nsi_enumerate_all_ex p = {.module=&ndis,.table=NSI_NDIS_IFINFO_TABLE};
    assert(pc_nsi_enumerate(&p)==STATUS_SUCCESS && p.count && p.count<256);
    unsigned interfaces = p.count;
    struct { NET_LUID keys[256]; uint64_t sentinel; } guarded = {0};
    guarded.sentinel=0xabcdef0123456789;
    p.key_size=sizeof(NET_LUID);p.key_data=guarded.keys;
    assert(pc_nsi_enumerate(&p)==STATUS_SUCCESS && p.count==interfaces);
    assert(guarded.sentinel==0xabcdef0123456789);
    struct nsi_ndis_ifinfo_static info={0};
    struct nsi_get_all_parameters_ex all={.module=&ndis,.table=NSI_NDIS_IFINFO_TABLE,
        .key=&guarded.keys[0],.key_size=sizeof(NET_LUID),.static_data=&info,.static_size=sizeof(info)};
    assert(pc_nsi_get_all(&all)==STATUS_SUCCESS);
    assert(info.if_index==guarded.keys[0].Info.NetLuidIndex && info.if_guid.Data1==info.if_index);
    UINT index=0;
    struct nsi_get_parameter_ex parameter={.module=&ndis,.table=NSI_NDIS_IFINFO_TABLE,
        .key=&guarded.keys[0],.key_size=sizeof(NET_LUID),.param_type=NSI_PARAM_TYPE_STATIC,
        .data=&index,.data_size=sizeof(index),.data_offset=offsetof(struct nsi_ndis_ifinfo_static,if_index)};
    assert(pc_nsi_get_parameter(&parameter)==STATUS_SUCCESS && index==info.if_index);
    parameter.data_offset=~0u;assert(pc_nsi_get_parameter(&parameter)==STATUS_INVALID_PARAMETER);
    parameter.data_offset=0;parameter.param_type=3;
    assert(pc_nsi_get_parameter(&parameter)==STATUS_INVALID_PARAMETER);
    all.static_size--;assert(pc_nsi_get_all(&all)==STATUS_INVALID_PARAMETER);
    all.static_size++;NET_LUID absent={0};absent.Info.NetLuidIndex=0xffffff;all.key=&absent;
    assert(pc_nsi_get_all(&all)==STATUS_OBJECT_NAME_NOT_FOUND);
    p.count=1;memset(guarded.keys,0,sizeof(guarded.keys));
    NTSTATUS short_status=pc_nsi_enumerate(&p);
    assert(short_status==(interfaces>1?STATUS_BUFFER_OVERFLOW:STATUS_SUCCESS));
    assert(!guarded.keys[1].Value && guarded.sentinel==0xabcdef0123456789);
    p.key_size--;assert(pc_nsi_enumerate(&p)==STATUS_INVALID_PARAMETER);
    ndis.Guid.Data2++;assert(pc_nsi_enumerate(&p)==STATUS_NOT_SUPPORTED);

    NPI_MODULEID ipv4=module(0xeb004a00),ipv6=module(0xeb004a01);
    struct nsi_enumerate_all_ex unicast={.module=&ipv4,.table=NSI_IP_UNICAST_TABLE};
    assert(pc_nsi_enumerate(&unicast)==STATUS_SUCCESS);unsigned v4=unicast.count;
    unicast.module=&ipv6;assert(pc_nsi_enumerate(&unicast)==STATUS_SUCCESS);unsigned v6=unicast.count;
    struct ifaddrs *addresses;assert(!getifaddrs(&addresses));
    unsigned os4=0,os6=0;
    for(struct ifaddrs *q=addresses;q;q=q->ifa_next)if(q->ifa_addr){
        os4+=q->ifa_addr->sa_family==AF_INET;os6+=q->ifa_addr->sa_family==AF_INET6;
    }
    freeifaddrs(addresses);assert(v4==os4 && v6==os6);
    struct pc_path path=pc_copy_path();
    printf("NSI host regression passed: %u native interfaces, %u IPv4/%u IPv6 addresses; "
           "count/fill, overflow guards, index lookup, invalid sizes/offsets/keys; pathReady=%d gateways=%u\n",
           interfaces,v4,v6,path.ready,path.gateway_count);
}
'''
report = json.loads((ROOT / 'Reports/wine-ios-support-build.json').read_text())
command = report['sources'][1]['command'][:]
command = [str(ROOT / x) if x.startswith('ThirdParty/') else x for x in command]
command[command.index('-target')+1] = 'x86_64-apple-macos13.0'
command[command.index('-isysroot')+1] = subprocess.check_output(
    ['xcrun','--sdk','macosx','--show-sdk-path'],text=True).strip()
for option in ['-MMD','-MF','-c','-o']:
    if option not in command: continue
    index=command.index(option)
    del command[index:index+(2 if option in ['-MF','-o'] else 1)]
command.remove(str(ROOT / 'ThirdParty/downloads/madeira/build/ntdll-unix/nsi_unixlib_ios.c'))
with tempfile.TemporaryDirectory(prefix='wine-nsi-host-') as temporary:
    cfile=Path(temporary)/'test.c';binary=Path(temporary)/'test'
    cfile.write_text('#include "'+str(source)+'"\n'+tests)
    subprocess.run([*command,'-fblocks','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
        '-fsanitize=address,undefined',str(cfile),'-framework','Network','-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,timeout=10)

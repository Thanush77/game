// SPDX-License-Identifier: GPL-2.0-or-later
// ProcessVmCounters describes this guest address space, never the combined
// host app's RSS or an invented device capacity. The guest has no page-out
// subsystem: committed interpreted backing is its resident working set.
// Peak fields are high-water marks of these observed snapshots, as opposed to
// unmeasured lifetime host OS peaks. Page faults and kernel pool quotas are 0:
// this VM neither demand-pages guest memory nor charges guest kernel pools.
static uint32_t wine_process_vm_counters(uc_engine *uc,Process *p,const uint64_t a[11]) {
    uint32_t size=(uint32_t)a[3],copy=size<96 ? size : 96;
    if(a[4] && !guest_access(p,a[4],4,UC_PROT_WRITE))return NT_ACCESS_VIOLATION;
    if(size<88)return a[4] && kernel_put(uc,p,a[4],96,4) ? NT_ACCESS_VIOLATION : 0xc0000004U;
    if(!guest_access(p,a[2],copy,UC_PROT_WRITE))return NT_ACCESS_VIOLATION;
    if(a[4] && a[4]<a[2]+copy && a[2]<a[4]+4)return NT_INVALID_PARAMETER;
    Process *target=p;uc_engine *target_uc=uc;
    if(a[0]!=UINT64_MAX) {
        JFObject *object=kernel_object(p,a[0]);
        if(!object)return NT_INVALID_HANDLE;
        if(object->type!=JF_OBJECT_PROCESS)return 0xc0000024U;
        // PROCESS_QUERY_INFORMATION includes limited-query rights in Windows.
        if(!(object->maximum&0x1400U))return 0xc0000022U;
        target=kernel_process_target(p,a[0]);if(!target)return NT_INVALID_HANDLE;
        if(target!=p) {
            PCJitFreeProcess *owner=kernel_remote_owner(p,object);
            if(!owner || !owner->uc)return NT_INVALID_HANDLE;
            target_uc=owner->uc;
        }
    }
    uc_mem_region *regions=NULL;uint32_t count=0,status=0;
    if(!check(target_uc,p,uc_mem_regions(target_uc,&regions,&count)))return NT_ACCESS_VIOLATION;
    uint64_t total=0,committed=0,private_bytes=0;unsigned parts=0;
    for(uint32_t i=0;i<count && !status;i++) {
        uint64_t cursor=regions[i].begin,end=regions[i].end;
        if(end<cursor || end>=UINT64_C(0x00007fffffff0000)) { status=NT_NOT_IMPLEMENTED;break; }
        while(cursor<=end) {
            if(++parts>262144) { status=NT_NO_MEMORY;break; }
            PCJitFreeMemoryRegion region={0};
            status=wine_owned_memory_region(target_uc,p,target,cursor,&region);if(status)break;
            if(region.base!=cursor || !region.region_size || (region.state!=0x1000 && region.state!=0x2000)) {
                status=NT_NOT_IMPLEMENTED;break;
            }
            uint64_t bytes=region.region_size;if(bytes>end-cursor+1)bytes=end-cursor+1;
            if(UINT64_MAX-total<bytes) { status=NT_NO_MEMORY;break; }
            total+=bytes;
            if(region.state==0x1000) {
                committed+=bytes;
                if(region.type==0x20000)private_bytes+=bytes;
            }
            cursor+=bytes;
        }
    }
    uc_free(regions);if(status)return status;
    if(total>target->vm_observed_peak_virtual)target->vm_observed_peak_virtual=total;
    if(committed>target->vm_observed_peak_commit)target->vm_observed_peak_commit=committed;
    if(private_bytes>target->vm_observed_peak_private)target->vm_observed_peak_private=private_bytes;
    // Pinned AMD64 VM_COUNTERS/EX: ULONG PageFaultCount at16, padding at20.
    uint64_t info[12]={target->vm_observed_peak_virtual,total,0,target->vm_observed_peak_commit,
        committed,0,0,0,0,private_bytes,target->vm_observed_peak_private,private_bytes};
    if(!check(uc,p,uc_mem_write(uc,a[2],info,copy)))return NT_ACCESS_VIOLATION;
    if(a[4] && kernel_put(uc,p,a[4],size==88 ? 88 : 96,4))return NT_ACCESS_VIOLATION;
#ifdef PC_JF_NT_TRACE
    fprintf(stderr,"[process-vm-counters] caller=%u target=%u virtual=%llu committed=%llu private=%llu size=%u\n",
        kernel_pid(p),kernel_pid(target),(unsigned long long)total,(unsigned long long)committed,
        (unsigned long long)private_bytes,size);
#endif
    return size==88 || size==96 ? 0 : 0xc0000004U;
}

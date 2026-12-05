/* Test-only translation unit replaces the standalone PreparedWin32.c at link.
 * Including its exact source permits read-only inspection of private metadata
 * without adding an introspection API to the shipping engine. */
#include "GtaHeapObservation.h"
#include "PreparedWin32.c"
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

static int observation_overlap(uintptr_t a,size_t n,uintptr_t b,size_t m) {
    return a>=b ? a-b<m:b-a<n;
}
int jn_gta_heap_snapshot(JNPreparedWin32 *owner,const uint64_t *addresses,size_t count,JNHeapObservation *output) {
    if(!owner || !output || count>JN_HEAP_OBSERVATION_RANGES || (count && !addresses))return 0;
    if(owner->heap_end>HEAP_BYTES)return 0;
    if(observation_overlap((uintptr_t)output,sizeof(*output),(uintptr_t)owner,sizeof(*owner)) ||
       observation_overlap((uintptr_t)output,sizeof(*output),(uintptr_t)owner->heap,HEAP_BYTES))return 0;
    size_t bytes=sizeof(*owner)+HEAP_BYTES;
    uint8_t *before=malloc(bytes);if(!before)return 0;
    memcpy(before,owner,sizeof(*owner));memcpy(before+sizeof(*owner),owner->heap,HEAP_BYTES);
    JNHeapObservation stage={0};stage.heap_end=owner->heap_end;stage.ranges=(uint32_t)count;
    for(unsigned i=0;i<256;i++) {
        const Allocation *a=owner->allocations+i;if(!a->capacity)continue;
        stage.allocation[stage.allocations++]=(JNHeapObservedAllocation){a->address,a->capacity,a->requested,(uint32_t)a->active,(uint32_t)a->kind};
    }
    for(size_t i=0;i<count;i++) {
        JNHeapObservedRange *r=stage.range+i;r->address=addresses[i];
        r->guest_read1=memory(owner,r->address,1,0)!=NULL;
        r->guest_read8=memory(owner,r->address,8,0)!=NULL;
        r->guest_read32=memory(owner,r->address,32,0)!=NULL;
        if(r->address>=HEAP_BASE && r->address-HEAP_BASE<HEAP_BYTES) {
            size_t offset=(size_t)(r->address-HEAP_BASE),length=HEAP_BYTES-offset;
            if(length>sizeof(r->raw))length=sizeof(r->raw);
            r->raw_bytes=(uint32_t)length;memcpy(r->raw,owner->heap+offset,length);
        }
    }
    stage.owner_unchanged=!memcmp(before,owner,sizeof(*owner)) && !memcmp(before+sizeof(*owner),owner->heap,HEAP_BYTES);
    free(before);if(!stage.owner_unchanged)return 0;
    *output=stage;return 1;
}

int jn_gta_heap_write(JNPreparedWin32 *owner,const uint64_t *addresses,size_t count,const char *path) {
    if(!path)return 0;
    JNHeapObservation snapshot;
    if(!jn_gta_heap_snapshot(owner,addresses,count,&snapshot))return 0;
    int fd=open(path,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);if(fd<0)return 0;
    FILE *out=fdopen(fd,"w");if(!out){close(fd);return 0;}
    fprintf(out,"{\"schema\":\"jsnow.gta-heap-observation/1\",\"ownerAndHeapUnchanged\":true,"
                "\"guestPermissionsChanged\":false,\"nativePaddingIsNotGuestAccess\":true,\"heapEnd\":%llu,\"allocations\":[",
                (unsigned long long)snapshot.heap_end);
    for(unsigned i=0;i<snapshot.allocations;i++) {
        const JNHeapObservedAllocation *a=snapshot.allocation+i;
        fprintf(out,"%s{\"address\":\"0x%llx\",\"capacity\":%llu,\"requested\":%llu,\"active\":%u,\"kind\":%u}",
            i?",":"",(unsigned long long)a->address,(unsigned long long)a->capacity,(unsigned long long)a->requested,a->active,a->kind);
    }
    fprintf(out,"],\"ranges\":[");
    for(unsigned i=0;i<snapshot.ranges;i++) {
        const JNHeapObservedRange *r=snapshot.range+i;
        fprintf(out,"%s{\"address\":\"0x%llx\",\"rawBytes\":%u,\"guestRead1Allowed\":%s,\"guestRead8Allowed\":%s,\"guestRead32Allowed\":%s,\"hex\":\"",
            i?",":"",(unsigned long long)r->address,r->raw_bytes,r->guest_read1?"true":"false",r->guest_read8?"true":"false",r->guest_read32?"true":"false");
        for(unsigned j=0;j<r->raw_bytes;j++)fprintf(out,"%02x",r->raw[j]);
        fprintf(out,"\"}");
    }
    fprintf(out,"]}\n");int okay=!ferror(out);if(fclose(out))okay=0;return okay;
}

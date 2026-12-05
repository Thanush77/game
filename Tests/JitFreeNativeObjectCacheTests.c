// SPDX-License-Identifier: GPL-2.0-or-later
#include "../RuntimeDeviceProbe/JitFreeNativeObjectCache.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { unsigned references[32],retain_calls,release_calls; } Owner;
static unsigned checks;
#define T(x) do { checks++;if(!(x)) { fprintf(stderr,"native cache line %d: %s\n",__LINE__,#x);abort(); } }while(0)
static void retain(void *context,uint64_t object) {
    Owner *o=context;T(object<32 && o->references[object]);o->references[object]++;o->retain_calls++;
}
static void release(void *context,uint64_t object) {
    Owner *o=context;T(object<32 && o->references[object]);o->references[object]--;o->release_calls++;
}
int main(void) {
    Owner o={0};for(unsigned i=1;i<32;i++)o.references[i]=1;
    PCJitFreeNativeObjectOwnership owner={&o,retain,release};
    T(!pc_jf_native_cache_create(0,owner));T(!pc_jf_native_cache_create(257,owner));
    PCJitFreeNativeObjectCache *c=pc_jf_native_cache_create(2,owner);T(c);
    uint64_t deps[]={1,2,3};char key_a[]="descriptor A",key_b[]="descriptor B",key_c[]="descriptor C";
    T(!pc_jf_native_cache_get(c,key_a,sizeof(key_a)));
    T(pc_jf_native_cache_put(c,key_a,sizeof(key_a),4,deps,3));
    T(o.references[4]==2 && o.references[1]==2 && o.references[2]==2 && o.references[3]==2);
    release(&o,4); // Guest releases the factory result; cache still owns it.
    T(pc_jf_native_cache_get(c,key_a,sizeof(key_a))==4 && o.references[4]==2);
    release(&o,4); // A hit is a real new factory lease.
    unsigned retains=o.retain_calls;
    T(pc_jf_native_cache_put(c,key_a,sizeof(key_a),5,deps,3));
    T(o.retain_calls==retains && o.references[5]==1); // No extra lease for duplicate insert.
    T(pc_jf_native_cache_put(c,key_b,sizeof(key_b),6,deps,1));
    T(pc_jf_native_cache_get(c,key_a,sizeof(key_a))==4);release(&o,4); // A most recent.
    T(pc_jf_native_cache_put(c,key_c,sizeof(key_c),7,deps,2));
    T(!pc_jf_native_cache_get(c,key_b,sizeof(key_b)) && o.references[6]==1); // B evicted.
    T(pc_jf_native_cache_get(c,key_c,sizeof(key_c))==7);release(&o,7);
    char changed[sizeof(key_a)];memcpy(changed,key_a,sizeof(changed));changed[0]='X';
    T(!pc_jf_native_cache_get(c,changed,sizeof(changed))); // Full key equality, not a hash alone.
    T(!pc_jf_native_cache_put(c,key_a,sizeof(key_a),0,NULL,0));
    T(!pc_jf_native_cache_put(c,key_a,sizeof(key_a),8,deps,4));
    T(!pc_jf_native_cache_put(c,key_a,sizeof(key_a),8,NULL,1));
    uint64_t invalid[]={0};T(!pc_jf_native_cache_put(c,key_a,sizeof(key_a),8,invalid,1));
    char oversized[257]={0};T(!pc_jf_native_cache_put(c,oversized,sizeof(oversized),8,NULL,0));
    PCJitFreeNativeObjectCacheStats stats;pc_jf_native_cache_stats(c,&stats);
    T(stats.hits==3 && stats.misses==3 && stats.insertions==3 && stats.evictions==1);
    T(stats.live_entries==2 && stats.retained_objects==7);
    pc_jf_native_cache_destroy(c);
    T(o.references[4]==0); // The final cached-only result is destroyed.
    for(unsigned i=1;i<32;i++)if(i!=4)T(o.references[i]==1);
    T(o.retain_calls+1==o.release_calls); // Includes the original guest lease.
    puts("{\"passed\":true,\"scope\":\"immutable native leases, dependency identity, LRU bounds and full descriptor equality\"}");
    printf("checks=%u\n",checks);return 0;
}

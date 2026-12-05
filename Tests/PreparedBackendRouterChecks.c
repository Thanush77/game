#include "PreparedBackendRouter.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>

const uint64_t jn_prepared_base=UINT64_C(0x140000000);
const size_t jn_prepared_image_size=4096;
typedef struct { unsigned reads,writes,calls;int handles,success;uint8_t byte; } Probe;
static uint8_t *memory(void *opaque,uint64_t address,size_t bytes,int write) {
    (void)address;(void)bytes;Probe *probe=opaque;
    if(write) { probe->writes++;return NULL; }
    probe->reads++;return &probe->byte;
}
static int accepts(void *opaque,uint64_t target) { return ((Probe *)opaque)->handles && target==123; }
static int invoke(void *opaque,JNPreparedCPU *cpu,uint64_t target) {
    (void)cpu;(void)target;Probe *probe=opaque;probe->calls++;return probe->success;
}
int main(void) {
    Probe windows={.handles=1},graphics={.handles=1,.success=1};
    JNPreparedBackendRoute routes[2]={0};
    routes[0].backend=(JNPreparedBackend){&windows,memory,accepts,invoke};
    routes[0].range_count=1;
    routes[0].ranges[0]=(JNPreparedBackendRange){JN_PREPARED_HEAP_BASE,JN_PREPARED_HEAP_BYTES};
    routes[1].backend=(JNPreparedBackend){&graphics,memory,accepts,invoke};
    routes[1].range_count=2;
    routes[1].ranges[0]=(JNPreparedBackendRange){JN_PREPARED_GRAPHICS_OBJECT_BASE,JN_PREPARED_GRAPHICS_OBJECT_BYTES};
    routes[1].ranges[1]=(JNPreparedBackendRange){JN_PREPARED_GRAPHICS_MAP_BASE,JN_PREPARED_GRAPHICS_MAP_BYTES};
    JNPreparedBackendRouter *router=jn_prepared_backend_router_create(routes,2);assert(router);
    JNPreparedBackend backend=jn_prepared_backend_router_backend(router);
    assert(backend.memory(backend.context,JN_PREPARED_HEAP_BASE,1,0)==&windows.byte);
    assert(windows.reads==1 && !graphics.reads);
    assert(backend.memory(backend.context,JN_PREPARED_GRAPHICS_OBJECT_BASE,1,0)==&graphics.byte);
    assert(backend.memory(backend.context,JN_PREPARED_GRAPHICS_MAP_BASE+128*JN_PREPARED_GRAPHICS_MAP_STRIDE,1920000,0)==&graphics.byte);
    assert(graphics.reads==2);
    assert(!backend.memory(backend.context,JN_PREPARED_HEAP_BASE,1,1));
    assert(windows.writes==1 && !graphics.writes);
    assert(!backend.memory(backend.context,JN_PREPARED_HEAP_BASE+JN_PREPARED_HEAP_BYTES-1,2,0));
    assert(!backend.memory(backend.context,UINT64_MAX,2,0));
    assert(backend.accepts(backend.context,123) && !backend.accepts(backend.context,124));
    assert(!backend.invoke(backend.context,NULL,123));
    assert(windows.calls==1 && !graphics.calls);
    windows.handles=0;
    assert(backend.invoke(backend.context,NULL,123) && graphics.calls==1);
    jn_prepared_backend_router_destroy(router);
    const JNPreparedBackendRange invalid[]={
        {JN_PREPARED_HEAP_BASE,16},{JN_PREPARED_HEAP_BASE+JN_PREPARED_HEAP_BYTES-8,16},
        {JN_PREPARED_STACK_BASE,1},{JN_PREPARED_THREAD_BASE,1},{UINT64_C(0x140000000),1},
        {JN_PREPARED_WORKER_STACK_BASE,1},{JN_PREPARED_WORKER_STACK_BASE+JN_PREPARED_WORKER_STACK_BYTES-1,1},
        {UINT64_C(0x7fffffffffff),2},{UINT64_MAX,1},{1,0}
    };
    for(size_t index=0;index<sizeof(invalid)/sizeof(invalid[0]);index++) {
        JNPreparedBackendRoute changed[2]={routes[0],routes[1]};
        changed[1].ranges[0]=invalid[index];
        assert(!jn_prepared_backend_router_create(changed,2));
    }
    assert(!jn_prepared_backend_router_create(NULL,1));
    assert(!jn_prepared_backend_router_create(routes,0));
    assert(!jn_prepared_backend_router_create(routes,5));
    puts("{\"passed\":true,\"ownedMemoryIsolation\":true,\"noServiceFailureFallthrough\":true,\"invalidRangesRejected\":8}");
    return 0;
}

#include "PreparedBackendRouter.h"
#include "PreparedAddressSpace.h"
#include <stdlib.h>
#include <string.h>

struct JNPreparedBackendRouter { JNPreparedBackendRoute routes[4];size_t count; };
static int overlaps(uint64_t first,uint64_t bytes,uint64_t second,uint64_t other_bytes) {
    return first<second+other_bytes && second<first+bytes;
}
static uint8_t *router_memory(void *opaque,uint64_t address,size_t bytes,int write) {
    JNPreparedBackendRouter *router=opaque;
    for(size_t route_index=0;route_index<router->count;route_index++) {
        const JNPreparedBackendRoute *route=router->routes+route_index;
        for(size_t range_index=0;range_index<route->range_count;range_index++) {
            const JNPreparedBackendRange *range=route->ranges+range_index;
            if(bytes<=range->bytes && address>=range->base && address-range->base<=range->bytes-bytes)
                return route->backend.memory ? route->backend.memory(route->backend.context,address,bytes,write) : NULL;
        }
    }
    return NULL;
}
static int router_accepts(void *opaque,uint64_t target) {
    JNPreparedBackendRouter *router=opaque;
    for(size_t index=0;index<router->count;index++) {
        const JNPreparedBackend *backend=&router->routes[index].backend;
        if(backend->accepts && backend->invoke && backend->accepts(backend->context,target))return 1;
    }
    return 0;
}
static int router_invoke(void *opaque,JNPreparedCPU *cpu,uint64_t target) {
    JNPreparedBackendRouter *router=opaque;
    for(size_t index=0;index<router->count;index++) {
        const JNPreparedBackend *backend=&router->routes[index].backend;
        if(backend->accepts && backend->invoke && backend->accepts(backend->context,target))
            return backend->invoke(backend->context,cpu,target);
    }
    return 0;
}
JNPreparedBackendRouter *jn_prepared_backend_router_create(const JNPreparedBackendRoute *routes,size_t count) {
    if(!routes || !count || count>4)return NULL;
    for(size_t route_index=0;route_index<count;route_index++) {
        const JNPreparedBackendRoute *route=routes+route_index;
        if(route->range_count>4 || !route->backend.accepts || !route->backend.invoke)return NULL;
        for(size_t range_index=0;range_index<route->range_count;range_index++) {
            const JNPreparedBackendRange *range=route->ranges+range_index;
            if(!range->bytes || range->base>=UINT64_C(0x800000000000) || range->bytes>UINT64_C(0x800000000000)-range->base ||
               overlaps(range->base,range->bytes,JN_PREPARED_STACK_BASE,JN_PREPARED_STACK_BYTES) ||
               overlaps(range->base,range->bytes,JN_PREPARED_WORKER_STACK_BASE,JN_PREPARED_WORKER_STACK_BYTES) ||
               overlaps(range->base,range->bytes,JN_PREPARED_THREAD_BASE,JN_PREPARED_THREAD_BYTES) ||
               overlaps(range->base,range->bytes,jn_prepared_base,jn_prepared_image_size))return NULL;
            for(size_t previous_route=0;previous_route<=route_index;previous_route++)
                for(size_t previous_range=0;previous_range<(previous_route==route_index ? range_index : routes[previous_route].range_count);previous_range++) {
                    const JNPreparedBackendRange *previous=routes[previous_route].ranges+previous_range;
                    if(overlaps(range->base,range->bytes,previous->base,previous->bytes))return NULL;
                }
        }
    }
    JNPreparedBackendRouter *router=calloc(1,sizeof(*router));if(!router)return NULL;
    memcpy(router->routes,routes,count*sizeof(*routes));router->count=count;return router;
}
JNPreparedBackend jn_prepared_backend_router_backend(JNPreparedBackendRouter *router) {
    JNPreparedBackend backend={router,router_memory,router_accepts,router_invoke};return backend;
}
void jn_prepared_backend_router_destroy(JNPreparedBackendRouter *router) { free(router); }

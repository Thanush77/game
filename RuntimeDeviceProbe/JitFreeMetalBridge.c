// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeMetalBridge.h"
#include <math.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#if defined(PC_JF_METAL_DIAGNOSTIC_TRACE) || defined(PC_JSNOW_NATIVE_MAIN)
#include <stdio.h>
#endif

#define SUCCESS UINT32_C(0)
#define UNSUCCESSFUL UINT32_C(0xc0000001)
#define NOT_IMPLEMENTED UINT32_C(0xc0000002)
#define INVALID_HANDLE UINT32_C(0xc0000008)
#define INVALID_PARAMETER UINT32_C(0xc000000d)
#define ACCESS_VIOLATION UINT32_C(0xc0000005)
#define INSUFFICIENT_RESOURCES UINT32_C(0xc000009a)
#define HANDLE_TAG UINT64_C(0x4d00000000000000)
#define HANDLE_ID_LIMIT UINT64_C(0x00ffffffffffffff)
enum { ARRAY = 1, DEVICE = 2, QUEUE = 3, COMMAND_BUFFER = 4, TEXTURE = 5, RENDER_ENCODER = 6,
       DISPATCH_DATA = 7, LIBRARY = 8, FUNCTION = 9, NATIVE_ERROR = 10, COMPUTE_PIPELINE = 11,
       DEPTH_STENCIL = 12, RENDER_PIPELINE = 13, SAMPLER = 14,
       BUFFER = 15, SHARED_EVENT = 16, WINDOW_VIEW = 17, WINDOW_LAYER = 18, BLIT_ENCODER = 19,
       AUTORELEASE_POOL = 20, DRAWABLE = 21, LOG_CONTAINER = 22, NATIVE_STRING = 23 };
_Static_assert(sizeof(PCJitFreeMetalLayerProps)==40,"AMD64 WMTLayerProps size");
_Static_assert(offsetof(PCJitFreeMetalLayerProps,pixel_format)==36,"AMD64 WMTLayerProps pixel format");

// These match the reviewed pack(8) structs in winemetal_thunks.h. uint64_t
// fields keep both LLP64 guest and LP64 native layouts identical.
typedef struct { uint64_t result; } CopyArguments;
typedef struct { uint64_t object, result; } CountArguments;
typedef struct { uint64_t object, index, result; } ItemArguments;
typedef struct { uint64_t major, minor, patch; } OSVersionArguments;
// WMTStringEncoding has an explicit uint64_t underlying type upstream.
typedef struct { uint64_t string, buffer, length, encoding; uint32_t result, padding; } StringArguments;
_Static_assert(sizeof(StringArguments)==40 && offsetof(StringArguments,result)==32,"NSString ABI");
_Static_assert(sizeof(CopyArguments)==8, "copy ABI");
_Static_assert(sizeof(CountArguments)==16, "count ABI");
_Static_assert(sizeof(ItemArguments)==24, "item ABI");
_Static_assert(sizeof(OSVersionArguments)==24 && offsetof(OSVersionArguments,minor)==8 &&
    offsetof(OSVersionArguments,patch)==16,"AMD64 WMT OS-version output ABI");
_Static_assert(sizeof(PCJitFreeMetalTextureInfo)==48, "texture ABI");
_Static_assert(sizeof(PCJitFreeMetalTextureViewInfo)==48 &&
    offsetof(PCJitFreeMetalTextureViewInfo,result)==32,"AMD64 texture view ABI");
_Static_assert(offsetof(PCJitFreeMetalTextureInfo,options)==24, "texture options ABI");
_Static_assert(offsetof(PCJitFreeMetalTextureInfo,mach_port)==36, "texture port ABI");
_Static_assert(offsetof(PCJitFreeMetalTextureInfo,gpu_resource_id)==40, "texture GPU ABI");
_Static_assert(sizeof(PCJitFreeMetalColorAttachmentInfo)==72, "color attachment ABI");
_Static_assert(sizeof(PCJitFreeMetalDepthAttachmentInfo)==32, "depth attachment ABI");
_Static_assert(sizeof(PCJitFreeMetalStencilAttachmentInfo)==32, "stencil attachment ABI");
_Static_assert(sizeof(PCJitFreeMetalRenderPassInfo)==664, "render pass ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPassInfo,depth)==576, "render depth ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPassInfo,default_raster_sample_count)==640, "render sample ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPassInfo,visibility_buffer)==656, "render visibility ABI");
_Static_assert(sizeof(PCJitFreeMetalComputePipelineInfo)==32, "compute pipeline ABI");
_Static_assert(offsetof(PCJitFreeMetalComputePipelineInfo,binary_archives_for_lookup)==8, "compute archives ABI");
_Static_assert(offsetof(PCJitFreeMetalComputePipelineInfo,binary_archive_for_serialization)==16, "compute serialization ABI");
_Static_assert(offsetof(PCJitFreeMetalComputePipelineInfo,num_binary_archives_for_lookup)==24, "compute archive count ABI");
_Static_assert(offsetof(PCJitFreeMetalComputePipelineInfo,fail_on_binary_archive_miss)==25, "compute archive flag ABI");
_Static_assert(offsetof(PCJitFreeMetalComputePipelineInfo,tgsize_is_multiple_of_sgwidth)==27, "compute threadgroup ABI");
_Static_assert(offsetof(PCJitFreeMetalComputePipelineInfo,immutable_buffers)==28, "compute immutable buffers ABI");
_Static_assert(sizeof(PCJitFreeMetalColorBlendInfo)==12, "pipeline color blend ABI");
_Static_assert(offsetof(PCJitFreeMetalColorBlendInfo,rgb_blend_operation)==4, "pipeline RGB operation ABI");
_Static_assert(offsetof(PCJitFreeMetalColorBlendInfo,alpha_blend_operation)==5, "pipeline alpha operation ABI");
_Static_assert(offsetof(PCJitFreeMetalColorBlendInfo,src_rgb_blend_factor)==6, "pipeline RGB source ABI");
_Static_assert(offsetof(PCJitFreeMetalColorBlendInfo,dst_rgb_blend_factor)==7, "pipeline RGB destination ABI");
_Static_assert(offsetof(PCJitFreeMetalColorBlendInfo,src_alpha_blend_factor)==8, "pipeline alpha source ABI");
_Static_assert(offsetof(PCJitFreeMetalColorBlendInfo,dst_alpha_blend_factor)==9, "pipeline alpha destination ABI");
_Static_assert(offsetof(PCJitFreeMetalColorBlendInfo,write_mask)==10, "pipeline color mask ABI");
_Static_assert(offsetof(PCJitFreeMetalColorBlendInfo,blending_enabled)==11, "pipeline blending flag ABI");
_Static_assert(sizeof(PCJitFreeMetalRenderPipelineInfo)==168, "render pipeline ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,alpha_to_coverage_enabled)==96, "pipeline coverage ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,logic_operation_enabled)==97, "pipeline logic flag ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,logic_operation)==98, "pipeline logic operation ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,rasterization_enabled)==99, "pipeline rasterization ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,raster_sample_count)==100, "pipeline sample count ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,padding_before_formats)==101, "pipeline format padding ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,depth_pixel_format)==104, "pipeline depth format ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,stencil_pixel_format)==108, "pipeline stencil format ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,vertex_function)==112, "pipeline vertex ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,fragment_function)==120, "pipeline fragment ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,immutable_vertex_buffers)==128, "pipeline vertex mask ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,immutable_fragment_buffers)==132, "pipeline fragment mask ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,input_primitive_topology)==136, "pipeline topology ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,tessellation_partition_mode)==140, "pipeline tessellation partition ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,max_tessellation_factor)==141, "pipeline tessellation factor ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,tessellation_output_winding_order)==142, "pipeline tessellation winding ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,tessellation_factor_step)==143, "pipeline tessellation step ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,binary_archive_for_serialization)==144, "pipeline serialization ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,binary_archives_for_lookup)==152, "pipeline archives ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,num_binary_archives_for_lookup)==160, "pipeline archive count ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,fail_on_binary_archive_miss)==161, "pipeline archive flag ABI");
_Static_assert(offsetof(PCJitFreeMetalRenderPipelineInfo,padding)==162, "pipeline tail padding ABI");
_Static_assert(sizeof(PCJitFreeMetalStencilInfo)==7, "stencil face ABI");
_Static_assert(sizeof(PCJitFreeMetalDepthStencilInfo)==16, "depth stencil ABI");
_Static_assert(offsetof(PCJitFreeMetalDepthStencilInfo,front_stencil)==2, "front stencil ABI");
_Static_assert(offsetof(PCJitFreeMetalDepthStencilInfo,back_stencil)==9, "back stencil ABI");
_Static_assert(sizeof(PCJitFreeMetalSamplerInfo)==32, "sampler ABI");
_Static_assert(offsetof(PCJitFreeMetalSamplerInfo,gpu_resource_id)==24, "sampler GPU output ABI");
_Static_assert(sizeof(PCJitFreeMetalBufferInfo)==32, "buffer ABI");
_Static_assert(offsetof(PCJitFreeMetalBufferInfo,memory)==16, "buffer guest memory ABI");
_Static_assert(offsetof(PCJitFreeMetalBufferInfo,gpu_address)==24, "buffer GPU output ABI");

typedef struct {uint64_t buffer,offset,length;uint8_t *baseline;} BufferWriteback;
enum { MAX_WRITEBACK_BUFFERS=15 };
typedef struct {
    uint64_t handle, native, count, owners[(PC_JF_METAL_MAX_HANDLES+63)/64];
    uint32_t kind, references, lease, pending;
    uint32_t created, commit_state, polls;
    uint32_t internal_references, width, height, render_state, readback_done;
    uint64_t parent_handle, clear_texture_handle, device_identity;
    uint64_t buffer_guest, buffer_length,texture_bytes;
    uint32_t clear_texture;
    PCJitFreeMetalTextureInfo texture_info;
#ifdef PC_JF_METAL_GAME_RENDER
    uint64_t render_bindings[2][31];
    uint32_t has_pipeline;
#endif
    void *buffer_contents; // borrowed from this owned native MTLBuffer only
    uint64_t buffer_mapping;
    uint32_t signal_count;
    uint64_t pool_handle, pool_thread, pool_parent, drawable_texture;
    uint32_t presented, detached;
    BufferWriteback writebacks[MAX_WRITEBACK_BUFFERS];
    uint32_t writeback_count,writeback_published;
} Object;
struct PCJitFreeMetalBridge {
    PCJitFreeMetalProvider provider;
    PCJitFreeMetalSurfaceProvider surfaces;
    PCJitFreeMetalPresentationProvider presentation;
    uint64_t guest_thread;
    PCJitFreeMetalSharedMemory shared_memory;
    uint32_t copied_buffers;
    size_t buffer_limit, buffer_total_limit;
    uint64_t texture_bytes;
#if defined(PC_JF_METAL_DIAGNOSTIC_TRACE) || defined(PC_JSNOW_NATIVE_MAIN)
    uint32_t buffer_failure_stages_logged;
    uint32_t render_pass_failure_stages_logged;
#endif
#ifdef PC_JSNOW_NATIVE_MAIN
    uint32_t texture_view_failures_logged;
    uint32_t os_version_logged;
#endif
    size_t writeback_bytes;
    void *window_context;
    PCJitFreeMetalWindowQuery window_query;
    uint64_t token;
    uint32_t limit, command_submission, clear_rendering, device_properties, dxmt_queues, library_loading, compute_pipelines, depth_stencil_states, render_pipelines,sampler_states,producer_buffers,shared_events,autorelease_pools;
    PCJitFreeMetalStats stats;
    PCJitFreeMetalClearSnapshot snapshot;
    uint8_t *snapshot_rgba;
    uint32_t snapshot_status;
    Object *objects;
};
static _Atomic uint64_t next_identifier = 1;

size_t pc_jf_metal_argument_bytes(uint32_t code) {
    switch (code) {
    case 0: case 1: case 4: case 10: case 12: case 33: case 73: return 8;
    case 40: case 41: case 47: case 66: case 67: case 86: return 16;
    case 48: return 24;
    case 70: case 71: return 16;
    case 72: return 32;
    case 3: case 5: case 6: case 7: case 11: case 14: case 15: case 16: case 50: case 52: case 87: case 125: return 16;
    case 8:return 40;
    case 2: case 9: case 17: case 18: case 19: case 20: case 21: case 24: case 26: case 27: case 32: case 49: case 51: case 60: case 61: case 111: case 114: return 24;
    case 98: return 48;
    case 101: return 40;
    case 25: case 29: case 34: case 107: return 32;
#ifdef PC_JF_METAL_GAME_RENDER
    case 90:return 16;
    case 91:return 40;
    case 13:return 8;
    case 102:return 24;
    case 30:case 36:case 38:return 16;
#endif
#ifdef PC_JF_METAL_GAME_TEXTURES
    case 22:return 40;
    case 23:return 48;
#endif
    default: return 0;
    }
}
PCJitFreeMetalBridge *pc_jf_metal_create(const PCJitFreeMetalProvider *provider,
                                        uint64_t token, uint32_t limit) {
    if (!provider || !provider->call || !token || !limit || limit>PC_JF_METAL_MAX_HANDLES) return NULL;
    PCJitFreeMetalBridge *bridge=calloc(1,sizeof(*bridge));
    if(bridge && !(bridge->objects=calloc(limit,sizeof(Object)))) { free(bridge);return NULL; }
    if (bridge) { bridge->provider=*provider; bridge->token=token; bridge->limit=limit;
        bridge->stats.handle_capacity=limit;
        bridge->stats.reference_limit=PC_JF_METAL_MAX_REFERENCES;
        bridge->stats.registry_storage_bytes=sizeof(*bridge)+(uint64_t)limit*sizeof(Object);
        bridge->buffer_limit=PC_JF_METAL_MAX_BUFFER_BYTES;
        bridge->buffer_total_limit=PC_JF_METAL_MAX_BUFFER_DATA_BYTES; }
    return bridge;
}
PCJitFreeMetalBridge *pc_jf_metal_create_peer(const PCJitFreeMetalBridge *source) {
    if(!source)return NULL;
    PCJitFreeMetalBridge *peer=pc_jf_metal_create(&source->provider,source->token,source->limit);
    if(!peer)return NULL;
    peer->command_submission=source->command_submission;
    peer->clear_rendering=source->clear_rendering;
    peer->device_properties=source->device_properties;
    peer->dxmt_queues=source->dxmt_queues;
    peer->library_loading=source->library_loading;
    peer->compute_pipelines=source->compute_pipelines;
    peer->depth_stencil_states=source->depth_stencil_states;
    peer->sampler_states=source->sampler_states;
    peer->producer_buffers=source->producer_buffers;
    peer->shared_events=source->shared_events;
    peer->render_pipelines=source->render_pipelines;
    peer->surfaces=source->surfaces;
    peer->presentation=source->presentation;
    peer->autorelease_pools=source->autorelease_pools;
    peer->buffer_limit=source->buffer_limit;peer->buffer_total_limit=source->buffer_total_limit;
    return peer;
}
int pc_jf_metal_bind_shared_memory(PCJitFreeMetalBridge *b,const PCJitFreeMetalSharedMemory *m) {
    if(!b || b->stats.total_calls || b->shared_memory.map || !m || !m->map || !m->unmap)return 0;
    b->shared_memory=*m;return 1;
}
int pc_jf_metal_enable_copied_buffers(PCJitFreeMetalBridge *b) {
    if(!b || b->stats.total_calls || b->copied_buffers || !b->shared_memory.map)return 0;
    b->copied_buffers=1;return 1;
}
uint32_t pc_jf_metal_buffer_states(const PCJitFreeMetalBridge *b,
    PCJitFreeMetalBufferState *out,size_t capacity,size_t *count) {
    if(!b || !count || (!out && capacity))return INVALID_PARAMETER;
    size_t n=0;
    for(uint32_t i=0;i<b->limit;i++)if(b->objects[i].kind==BUFFER && b->objects[i].handle)n++;
    *count=n;if(capacity<n)return INSUFFICIENT_RESOURCES;
    n=0;
    for(uint32_t i=0;i<b->limit;i++) {
        const Object *o=&b->objects[i];if(o->kind!=BUFFER || !o->handle)continue;
        out[n++]=(PCJitFreeMetalBufferState){o->handle,o->buffer_guest,o->buffer_mapping,
            o->buffer_length,o->references,o->internal_references};
    }
    return SUCCESS;
}
uint32_t pc_jf_metal_writeback_states(const PCJitFreeMetalBridge *b,
    PCJitFreeMetalWritebackState *out,size_t capacity,size_t *count) {
    if(!b || !count || (!out&&capacity))return INVALID_PARAMETER;
    size_t n=0;
    for(unsigned i=0;i<b->limit;i++) {
        const Object *c=&b->objects[i];if(c->kind!=COMMAND_BUFFER || !c->handle || c->writeback_published)continue;
        for(unsigned j=0;j<c->writeback_count;j++) {
            const BufferWriteback *w=&c->writebacks[j];const Object *buffer=NULL;
            for(unsigned k=0;k<b->limit;k++)if(b->objects[k].handle==w->buffer)buffer=&b->objects[k];
            if(!buffer || buffer->kind!=BUFFER || !buffer->internal_references)return UNSUCCESSFUL;
            if(n<capacity)out[n]=(PCJitFreeMetalWritebackState){c->handle,w->buffer,buffer->buffer_guest,buffer->buffer_mapping,w->offset,w->length,c->commit_state==1};
            n++;
        }
    }
    *count=n;return n>capacity?INSUFFICIENT_RESOURCES:SUCCESS;
}
int pc_jf_metal_set_buffer_budget(PCJitFreeMetalBridge *b,size_t each,size_t total) {
    if(!b || b->stats.total_calls || !each || each>64ULL*1024*1024 ||
       total<each || total>256ULL*1024*1024 || (each&4095) || (total&4095))return 0;
    b->buffer_limit=each;b->buffer_total_limit=total;return 1;
}
static uint32_t unmap_buffer(PCJitFreeMetalBridge *b,Object *o) {
    if(!o->buffer_mapping)return SUCCESS;
    uint32_t status=b->shared_memory.unmap(b->shared_memory.context,o->buffer_mapping,(size_t)o->buffer_length);
    if(!status)o->buffer_mapping=0;
    return status;
}
uint32_t pc_jf_metal_detach_shared_memory(PCJitFreeMetalBridge *b) {
    if(!b)return SUCCESS;
    for(uint32_t i=0;i<b->limit;i++) {
        uint32_t status=unmap_buffer(b,&b->objects[i]);if(status)return status;
    }
    memset(&b->shared_memory,0,sizeof(b->shared_memory));return SUCCESS;
}
int pc_jf_metal_enable_window_surfaces(PCJitFreeMetalBridge *bridge,const PCJitFreeMetalSurfaceProvider *provider) {
    if(!bridge || bridge->stats.total_calls || bridge->surfaces.create || !provider ||
       !provider->create || !provider->detach || !provider->properties)return 0;
    bridge->surfaces=*provider;return 1;
}
int pc_jf_metal_bind_windows(PCJitFreeMetalBridge *bridge,void *context,PCJitFreeMetalWindowQuery query) {
    if(!bridge || !query)return 0;
    if(bridge->window_query && (bridge->window_query!=query || bridge->window_context!=context))return 0;
    bridge->window_query=query;bridge->window_context=context;return 1;
}
int pc_jf_metal_enable_presentation(PCJitFreeMetalBridge *b,const PCJitFreeMetalPresentationProvider *p) {
    if(!b || b->stats.total_calls || b->presentation.next || !p || !p->next || !p->present || !b->surfaces.create)return 0;
    b->presentation=*p;return 1;
}
void pc_jf_metal_set_thread(PCJitFreeMetalBridge *b,uint64_t thread) { if(b)b->guest_thread=thread; }
int pc_jf_metal_enable_autorelease_pools(PCJitFreeMetalBridge *b) {
    if(!b || b->stats.total_calls || b->autorelease_pools)return 0;
    b->autorelease_pools=1;return 1;
}
int pc_jf_metal_enable_command_submission(PCJitFreeMetalBridge *bridge) {
    if (!bridge || bridge->stats.total_calls || bridge->command_submission) return 0;
    bridge->command_submission=1;
    return 1;
}
int pc_jf_metal_enable_dxmt_queues(PCJitFreeMetalBridge *bridge) {
    if (!bridge || bridge->stats.total_calls || bridge->dxmt_queues) return 0;
    bridge->dxmt_queues=1;bridge->command_submission=1;
    return 1;
}
int pc_jf_metal_enable_clear_rendering(PCJitFreeMetalBridge *bridge) {
    if (!bridge || bridge->stats.total_calls || bridge->clear_rendering) return 0;
    bridge->command_submission=1;bridge->clear_rendering=1;
    return 1;
}
int pc_jf_metal_enable_device_properties(PCJitFreeMetalBridge *bridge) {
    if (!bridge || bridge->stats.total_calls || bridge->device_properties) return 0;
    bridge->device_properties=1;
    return 1;
}
int pc_jf_metal_enable_library_loading(PCJitFreeMetalBridge *bridge) {
    if(!bridge || bridge->stats.total_calls || bridge->library_loading)return 0;
    bridge->library_loading=1;return 1;
}
int pc_jf_metal_enable_compute_pipelines(PCJitFreeMetalBridge *bridge) {
    if(!bridge || bridge->stats.total_calls || bridge->compute_pipelines)return 0;
    bridge->compute_pipelines=1;return 1;
}
int pc_jf_metal_enable_render_pipelines(PCJitFreeMetalBridge *bridge) {
    if(!bridge || bridge->stats.total_calls || bridge->render_pipelines)return 0;
    bridge->render_pipelines=1;return 1;
}
int pc_jf_metal_enable_depth_stencil_states(PCJitFreeMetalBridge *bridge) {
    if(!bridge || bridge->stats.total_calls || bridge->depth_stencil_states)return 0;
    bridge->depth_stencil_states=1;return 1;
}
int pc_jf_metal_enable_sampler_states(PCJitFreeMetalBridge *bridge) {
    if(!bridge || bridge->stats.total_calls || bridge->sampler_states)return 0;
    bridge->sampler_states=1;return 1;
}
int pc_jf_metal_enable_producer_buffers(PCJitFreeMetalBridge *bridge) {
    if(!bridge || bridge->stats.total_calls || bridge->producer_buffers)return 0;
    bridge->producer_buffers=1;return 1;
}
int pc_jf_metal_enable_shared_events(PCJitFreeMetalBridge *bridge) {
    if(!bridge || bridge->stats.total_calls || bridge->shared_events)return 0;
    bridge->shared_events=1;return 1;
}
static int is_device_property(uint32_t code) {
    return
        code==24 ||
        code==5 || code==6 || code==49 || code==50 || code==51 || code==52 || code==87 || code==111 || code==125;
}
static uint32_t native_call(PCJitFreeMetalBridge *bridge, uint32_t code,
                            void *arguments, size_t bytes) {
    bridge->stats.native_calls++;
    uint32_t status=(uint32_t)bridge->provider.call(bridge->provider.context,code,arguments,bytes);
    if (status) bridge->stats.provider_failures++;
    return status;
}
// Operation111 is output-only, not a device/handle request. The original
// signed native table obtains NSProcessInfo.operatingSystemVersion. Never
// reuse guest stack contents, substitute a host-Mac version or forward a guest
// output pointer to that table. Complete write preflight precedes dispatch;
// exactly one guest publication follows a successful native result.
static int32_t os_version_call(PCJitFreeMetalBridge *bridge,uint64_t address,
    const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    if(!address || address>UINT64_MAX-sizeof(OSVersionArguments) ||
       !memory->access(memory->context,address,sizeof(OSVersionArguments),PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    OSVersionArguments native={0};
    *status=native_call(bridge,111,&native,sizeof(native));
    if(*status)return 0;
    int32_t error=memory->write(memory->context,address,&native,sizeof(native));
#ifdef PC_JSNOW_NATIVE_MAIN
    if(!error && !bridge->os_version_logged) {
        bridge->os_version_logged=1;
        fprintf(stderr,"[native-os-version] major=%llu minor=%llu patch=%llu\n",
            (unsigned long long)native.major,(unsigned long long)native.minor,(unsigned long long)native.patch);
    }
#endif
    return error;
}
static uint32_t native_reference(PCJitFreeMetalBridge *bridge, uint32_t code,
                                 uint64_t native, int cleanup) {
    if (cleanup) bridge->stats.cleanup_count++;
    uint32_t status=native_call(bridge,code,&native,8);
    if (!status) {
        if (!code) bridge->stats.native_references++;
        else bridge->stats.native_references--;
    } else if (cleanup) bridge->stats.cleanup_failures++;
    return status;
}
static Object *by_handle(PCJitFreeMetalBridge *bridge, uint64_t handle) {
    if (!handle) return NULL;
    for (uint32_t i=0;i<bridge->limit;i++)
        if (bridge->objects[i].handle==handle) return &bridge->objects[i];
    return NULL;
}
static Object *by_native(PCJitFreeMetalBridge *bridge, uint64_t native) {
    for (uint32_t i=0;i<bridge->limit;i++)
        if (bridge->objects[i].handle && bridge->objects[i].native==native) return &bridge->objects[i];
    return NULL;
}
static void record_capacity_failure(PCJitFreeMetalBridge *bridge) {
    if(bridge->stats.handle_capacity_failures<UINT32_MAX)bridge->stats.handle_capacity_failures++;
#ifdef PC_JSNOW_NATIVE_MAIN
    if(bridge->stats.handle_capacity_failures==1) {
        uint32_t kinds[24]={0};
        for(uint32_t i=0;i<bridge->limit;i++)if(bridge->objects[i].kind<24)kinds[bridge->objects[i].kind]++;
        fprintf(stderr,"[native-metal-capacity] limit=%u live=%u peak=%u buffers=%u textures=%u functions=%u pipelines=%u commands=%u encoders=%u registryBytes=%llu\n",
            bridge->limit,bridge->stats.live_handles,bridge->stats.peak_handles,
            kinds[BUFFER],kinds[TEXTURE],kinds[FUNCTION],kinds[COMPUTE_PIPELINE]+kinds[RENDER_PIPELINE],
            kinds[COMMAND_BUFFER],kinds[RENDER_ENCODER]+kinds[BLIT_ENCODER],
            (unsigned long long)bridge->stats.registry_storage_bytes);
    }
#endif
}
static Object *free_object(PCJitFreeMetalBridge *bridge) {
    for (uint32_t i=0;i<bridge->limit;i++) if (!bridge->objects[i].kind) return &bridge->objects[i];
    record_capacity_failure(bridge);
    return NULL;
}
static int initialize_object(PCJitFreeMetalBridge *bridge, Object *object,
                              uint64_t native, uint32_t kind) {
    uint64_t identifier=atomic_load_explicit(&next_identifier,memory_order_relaxed);
    do {
        // Saturate rather than wrap: retired handles can never become valid.
        if (!identifier || identifier>HANDLE_ID_LIMIT) return 0;
    } while (!atomic_compare_exchange_weak_explicit(&next_identifier,&identifier,
                identifier+1,memory_order_relaxed,memory_order_relaxed));
    memset(object,0,sizeof(*object));
    object->handle=HANDLE_TAG|identifier; object->native=native; object->kind=kind;
    bridge->stats.live_handles++;
    if (bridge->stats.live_handles>bridge->stats.peak_handles)
        bridge->stats.peak_handles=bridge->stats.live_handles;
    return 1;
}
static void retire_object(PCJitFreeMetalBridge *bridge, Object *object) {
    if (object->handle) bridge->stats.live_handles--;
    if(object->kind==DISPATCH_DATA)bridge->stats.library_data_bytes-=object->count;
    if(object->kind==BUFFER)bridge->stats.buffer_data_bytes-=object->buffer_length;
    if(object->kind==TEXTURE)bridge->texture_bytes-=object->texture_bytes;
    memset(object,0,sizeof(*object));
}
static void hide_object(PCJitFreeMetalBridge *bridge, Object *object) {
    if (object->handle) { object->handle=0; bridge->stats.live_handles--; }
}
static int has_owners(const Object *object) {
    for(size_t i=0;i<sizeof(object->owners)/sizeof(object->owners[0]);i++)if(object->owners[i])return 1;
    return 0;
}
static uint32_t release_pending(PCJitFreeMetalBridge *bridge, Object *object) {
    while (object->pending) {
        uint32_t status=native_reference(bridge,1,object->native,1);
        if (status) return status;
        object->pending--;
    }
    return SUCCESS;
}
// Remove the internal borrowed-device lease only after both guest ownership
// and all array anchors disappear. Failed releases leave the entry for destroy.
static uint32_t remove_device_name_owner(PCJitFreeMetalBridge *,Object *);
static uint32_t retire_device_if_unused(PCJitFreeMetalBridge *bridge, Object *object) {
    if (object->references || object->internal_references || has_owners(object)) return SUCCESS;
    uint32_t pending_status=release_pending(bridge,object);
    if (pending_status) { hide_object(bridge,object); return pending_status; }
    if (object->lease) {
        uint32_t status=native_reference(bridge,1,object->native,1);
        if (status) { hide_object(bridge,object); return status; }
        object->lease=0;
    }
    uint32_t status=object->kind==DEVICE ? remove_device_name_owner(bridge,object) : SUCCESS;
    retire_object(bridge,object); return status;
}
// Device.name is +0 upstream. Its private native lease is anchored to every
// guest device that returned it; explicit guest retains survive those owners.
static uint32_t remove_device_name_owner(PCJitFreeMetalBridge *bridge,Object *device) {
    uint32_t index=(uint32_t)(device-bridge->objects),first=SUCCESS;
    for(uint32_t i=0;i<bridge->limit;i++) {
        Object *o=&bridge->objects[i];if(!o->handle || o->kind!=NATIVE_STRING)continue;
        o->owners[index/64]&=~(UINT64_C(1)<<(index%64));
        uint32_t s=retire_device_if_unused(bridge,o);if(s && !first)first=s;
    }
    return first;
}
static uint32_t remove_array_owner(PCJitFreeMetalBridge *bridge, Object *array) {
    uint32_t index=(uint32_t)(array-bridge->objects), first_error=SUCCESS;
    for (uint32_t i=0;i<bridge->limit;i++) {
        Object *object=&bridge->objects[i];
        if (!object->handle || object->kind!=DEVICE) continue;
        object->owners[index/64]&=~(UINT64_C(1)<<(index%64));
        uint32_t status=retire_device_if_unused(bridge,object);
        if (status && !first_error) first_error=status;
    }
    return first_error;
}
static uint32_t retire_plain_if_unused(PCJitFreeMetalBridge *,Object *);
static uint32_t drop_writebacks(PCJitFreeMetalBridge *,Object *);
static uint32_t remove_command_log_owner(PCJitFreeMetalBridge *bridge,Object *command) {
    uint32_t index=(uint32_t)(command-bridge->objects),first=SUCCESS;
    for(uint32_t i=0;i<bridge->limit;i++) {
        Object *o=&bridge->objects[i];if(o->kind!=LOG_CONTAINER)continue;
        o->owners[index/64]&=~(UINT64_C(1)<<(index%64));
        uint32_t status=retire_device_if_unused(bridge,o);
        if(status && !first)first=status;
    }
    return first;
}
static void record_reference_failure(PCJitFreeMetalBridge *bridge,const Object *object) {
    if(bridge->stats.reference_limit_failures<UINT32_MAX)bridge->stats.reference_limit_failures++;
#ifdef PC_JSNOW_NATIVE_MAIN
    if(bridge->stats.reference_limit_failures==1)
        fprintf(stderr,"[native-metal-reference-limit] kind=%u references=%u internal=%u limit=%u\n",
            object->kind,object->references,object->internal_references,(unsigned)PC_JF_METAL_MAX_REFERENCES);
#else
    (void)object;
#endif
}
static uint32_t retain_dependency(PCJitFreeMetalBridge *bridge,Object *object) {
    if(object->internal_references>=PC_JF_METAL_MAX_REFERENCES) { record_reference_failure(bridge,object);return INSUFFICIENT_RESOURCES; }
    uint32_t status=native_reference(bridge,0,object->native,0);
    if(!status)object->internal_references++;
    return status;
}
static uint32_t release_dependency(PCJitFreeMetalBridge *bridge,uint64_t *handle) {
    if(!*handle)return SUCCESS;
    Object *object=by_handle(bridge,*handle);
    if(!object || !object->internal_references)return UNSUCCESSFUL;
    uint32_t status=native_reference(bridge,1,object->native,1);
    if(status)return status;
    object->internal_references--;*handle=0;
    return object->kind==DEVICE ? retire_device_if_unused(bridge,object) : retire_plain_if_unused(bridge,object);
}
static uint32_t retire_plain_if_unused(PCJitFreeMetalBridge *bridge,Object *object) {
    if(object->references || object->internal_references)return SUCCESS;
    if(object->kind==COMMAND_BUFFER) {
        uint32_t s=drop_writebacks(bridge,object);if(s)return s;
        s=remove_command_log_owner(bridge,object);if(s)return s;
    }
    uint32_t status=unmap_buffer(bridge,object);
    if(!status && object->kind==BUFFER && object->lease) {
        status=native_reference(bridge,1,object->native,1);
        if(!status)object->lease=0;
    }
    if(!status)status=release_pending(bridge,object);
    if(!status)status=release_dependency(bridge,&object->parent_handle);
    if(!status)status=release_dependency(bridge,&object->clear_texture_handle);
    if(status)hide_object(bridge,object);
    else retire_object(bridge,object);
    return status;
}
static uint32_t release_owned(PCJitFreeMetalBridge *bridge, Object *object, int cleanup) {
    if(object->kind==WINDOW_VIEW && object->references==1 && object->render_state) {
        bridge->stats.native_calls++;
        uint32_t detached=(uint32_t)bridge->surfaces.detach(bridge->surfaces.context,object->native);
        if(detached) { bridge->stats.provider_failures++;return detached; }
        object->render_state=0;bridge->stats.window_surface_detach_calls++;
        Object *layer=by_handle(bridge,object->parent_handle);if(layer)layer->detached=1;
    }
    uint32_t status=native_reference(bridge,1,object->native,cleanup);
    if (status) return status;
    object->references--;
    if (object->references) return SUCCESS;
    if (object->kind==DEVICE || object->kind==NATIVE_STRING || object->kind==LOG_CONTAINER) return retire_device_if_unused(bridge,object);
    if (object->kind==BUFFER || object->kind==COMMAND_BUFFER || object->kind==TEXTURE || object->kind==RENDER_ENCODER ||
        object->kind==WINDOW_VIEW || object->kind==WINDOW_LAYER || object->kind==BLIT_ENCODER || object->kind==SHARED_EVENT || object->kind==DRAWABLE || object->kind==LOG_CONTAINER)
        return retire_plain_if_unused(bridge,object);
    if (object->kind==ARRAY) status=remove_array_owner(bridge,object);
    uint32_t pending_status=release_pending(bridge,object);
    if (object->pending) {
        // A failed internal rollback is still owned, but the guest's final
        // array reference is gone. Hide its handle so it cannot be revived.
        hide_object(bridge,object);
    } else retire_object(bridge,object);
    if (!status) status=pending_status;
    return status;
}
// A factory result is already +1, including the provider's internal buffer
// lease acquired before its autorelease pool drains. Any native identity
// collision is rejected rather than reviving an old queue/committed buffer.
static uint32_t register_factory_result(PCJitFreeMetalBridge *bridge, Object *slot,
                                         uint64_t native, uint32_t kind, Object **result) {
    bridge->stats.native_references++;
    Object *existing=by_native(bridge,native);
    if (existing) {
        if (native_reference(bridge,1,native,1)) existing->pending++;
        return UNSUCCESSFUL;
    }
    if (!initialize_object(bridge,slot,native,kind)) {
        if (native_reference(bridge,1,native,1)) {
            slot->native=native; slot->kind=kind; slot->pending=1;
        }
        return INSUFFICIENT_RESOURCES;
    }
    slot->references=1;
    *result=slot;
    return SUCCESS;
}
// Immutable factory objects may legitimately have the same native identity
// (in particular repeated function lookup). Each native factory reference is
// nevertheless owned independently. Errors from public Metal calls are real
// retained NSError objects, never native pointers exposed in the guest ABI.
static uint32_t register_immutable_result(PCJitFreeMetalBridge *bridge,uint64_t native,
                                           uint32_t kind,Object **result) {
    *result=NULL;
    if(!native)return SUCCESS;
    Object *existing=by_native(bridge,native);
    if(!existing) {
        Object *slot=free_object(bridge);
        if(slot)return register_factory_result(bridge,slot,native,kind,result);
        // Capacity was checked before the provider, but a two-output factory
        // still needs deterministic ownership rollback if registration fails.
        bridge->stats.native_references++;
        if(native_reference(bridge,1,native,1)) {
            // Two free slots are always reserved for the two-output factory.
            // This path cannot be reached under the serialized call contract.
            bridge->stats.cleanup_failures++;
        }
        return INSUFFICIENT_RESOURCES;
    }
    bridge->stats.native_references++;
    if(existing->kind!=kind || existing->references>=PC_JF_METAL_MAX_REFERENCES) {
        if(existing->kind==kind)record_reference_failure(bridge,existing);
        if(native_reference(bridge,1,native,1))existing->pending++;
        return INVALID_HANDLE;
    }
    existing->references++;*result=existing;return SUCCESS;
}
static void rollback_immutable_result(PCJitFreeMetalBridge *bridge,Object *object) {
    if(!object)return;
    uint32_t references=object->references;
    uint32_t status=release_owned(bridge,object,1);
    if(status && object->references==references) {
        // A failed native rollback retains ownership for terminal cleanup,
        // but that unpublished +1 must not become a guest ownership lease.
        object->references--;object->pending++;
        if(!object->references && !has_owners(object))hide_object(bridge,object);
    }
}
// Bytes of one Metal function-constant value by WMTDataType, as the pinned
// winemetal remote client sizes them. 0 = None/Struct/Array/unknown: refused
// rather than guessed, since a wrong width truncates or over-reads the value.
static uint32_t function_constant_bytes(uint32_t type) {
    switch(type) {
    case 3:return 4;case 4:return 8;case 5:case 6:case 7:return 16;case 8:case 9:return 32;
    case 10:return 24;case 11:case 12:return 48;case 13:return 32;case 14:case 15:return 64;
    case 16:return 2;case 17:return 4;case 18:case 19:case 20:return 8;case 21:case 22:return 16;
    case 23:return 12;case 24:case 25:return 24;case 26:return 16;case 27:case 28:return 32;
    case 29:case 33:return 4;case 30:case 34:return 8;case 31:case 32:case 35:case 36:return 16;
    case 37:case 41:return 2;case 38:case 42:return 4;case 39:case 40:case 43:case 44:return 8;
    case 45:case 49:case 53:return 1;case 46:case 50:case 54:return 2;
    case 47:case 48:case 51:case 52:case 55:case 56:return 4;
    default:return 0;
    }
}
// AMD64 WMTFunctionConstant (winemetal.h): {const void *data; enum WMTDataType
// type (declared ": uint16_t"); uint16_t index; uint32_t reserved}.
typedef struct { uint64_t data;uint16_t type,index;uint32_t reserved; } FunctionConstant;
_Static_assert(sizeof(FunctionConstant)==16,"AMD64 WMTFunctionConstant layout");
enum { MAX_FUNCTION_CONSTANTS=64 };
static int32_t library_call(PCJitFreeMetalBridge *bridge,uint32_t code,uint64_t arguments,
                             const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    // op98 (newFunctionWithConstants): {library,name,constants,count,ret,ret_error}.
    size_t bytes=pc_jf_metal_argument_bytes(code),output=code==98 ? 32 : 16;
    size_t output_bytes=code==25 || code==98 ? 16 : 8;
    if(!arguments || arguments>UINT64_MAX-bytes ||
       !memory->access(memory->context,arguments,bytes,PC_JF_METAL_READ) ||
       !memory->access(memory->context,arguments+output,output_bytes,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    uint64_t packed[6]={0};
    if(bytes>sizeof(packed)) { *status=INVALID_PARAMETER;return 0; }
    int32_t error=memory->read(memory->context,arguments,packed,bytes);
    if(error)return error;
    unsigned free_slots=0;
    for(uint32_t i=0;i<bridge->limit;i++)if(!bridge->objects[i].kind)free_slots++;
    if(free_slots<(code==25 || code==98 ? 2U : 1U)) { record_capacity_failure(bridge);*status=INSUFFICIENT_RESOURCES;return 0; }
    Object *owner=NULL,*data=NULL;
    if(code!=114) {
        owner=by_handle(bridge,packed[0]);
        if(!owner || (!owner->references && !has_owners(owner)) ||
           owner->kind!=(code==25 ? DEVICE : LIBRARY)) {
            bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
        }
    }
    void *snapshot=NULL;
    char name[PC_JF_METAL_MAX_FUNCTION_NAME_BYTES];
    uint64_t native[6]={0};
    FunctionConstant constants[MAX_FUNCTION_CONSTANTS];
    _Alignas(16) uint8_t constant_values[MAX_FUNCTION_CONSTANTS][64];
    if(code==114) {
        if(!packed[0] || !packed[1] || packed[1]>PC_JF_METAL_MAX_LIBRARY_BYTES ||
           packed[1]>PC_JF_METAL_MAX_LIBRARY_DATA_BYTES-bridge->stats.library_data_bytes) {
            *status=INVALID_PARAMETER;return 0;
        }
        if(packed[0]>UINT64_MAX-packed[1] ||
           !memory->access(memory->context,packed[0],(size_t)packed[1],PC_JF_METAL_READ)) {
            bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
        }
        snapshot=malloc((size_t)packed[1]);
        if(!snapshot) { *status=INSUFFICIENT_RESOURCES;return 0; }
        error=memory->read(memory->context,packed[0],snapshot,(size_t)packed[1]);
        if(error) { free(snapshot);return error; }
        native[0]=(uint64_t)(uintptr_t)snapshot;native[1]=packed[1];
    } else if(code==25) {
        data=by_handle(bridge,packed[1]);
        if(!data || data->kind!=DISPATCH_DATA || !data->references) {
            bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
        }
        native[0]=owner->native;native[1]=data->native;
    } else {
        if(!packed[1]) { *status=INVALID_PARAMETER;return 0; }
        size_t count=0;
        for(;count<sizeof(name);count++) {
            if(packed[1]>UINT64_MAX-count ||
               !memory->access(memory->context,packed[1]+count,1,PC_JF_METAL_READ)) {
                bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
            }
            error=memory->read(memory->context,packed[1]+count,name+count,1);
            if(error)return error;
            if(!name[count])break;
        }
        if(!count || count==sizeof(name)) { *status=INVALID_PARAMETER;return 0; }
        // Metal kernel entry names are UTF-8. Public native conversion validates
        // encoding; only this bounded NUL-terminated snapshot crosses.
        native[0]=owner->native;native[1]=(uint64_t)(uintptr_t)name;
        if(code==98) {
            // Snapshot every constant and its value; only host copies cross.
            uint64_t constant_count=packed[3];
            if(constant_count>MAX_FUNCTION_CONSTANTS || (constant_count && !packed[2])) { *status=INVALID_PARAMETER;return 0; }
            if(constant_count && (packed[2]>UINT64_MAX-constant_count*sizeof(FunctionConstant) ||
               !memory->access(memory->context,packed[2],(size_t)constant_count*sizeof(FunctionConstant),PC_JF_METAL_READ))) {
                bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
            }
            if(constant_count && (error=memory->read(memory->context,packed[2],constants,(size_t)constant_count*sizeof(FunctionConstant))))return error;
            for(uint64_t i=0;i<constant_count;i++) {
                uint32_t value_bytes=function_constant_bytes(constants[i].type);
                if(!value_bytes || !constants[i].data) { *status=INVALID_PARAMETER;return 0; }
                if(constants[i].data>UINT64_MAX-value_bytes ||
                   !memory->access(memory->context,constants[i].data,value_bytes,PC_JF_METAL_READ)) {
                    bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
                }
                if((error=memory->read(memory->context,constants[i].data,constant_values[i],value_bytes)))return error;
                constants[i].data=(uint64_t)(uintptr_t)constant_values[i];
                constants[i].reserved=0;
            }
            native[2]=constant_count ? (uint64_t)(uintptr_t)constants : 0;native[3]=constant_count;
        }
    }
    *status=native_call(bridge,code,native,bytes);
    free(snapshot);
    if(*status)return 0; // Provider failure transfers no factory ownership.
    Object *first=NULL,*second=NULL;
    uint64_t published[2]={0};
    if(code==25) {
        if(native[2])bridge->stats.native_library_errors++;
        *status=register_immutable_result(bridge,native[2],NATIVE_ERROR,&first);
        uint32_t second_status=register_immutable_result(bridge,native[3],LIBRARY,&second);
        if(!*status)*status=second_status;
        if(*status) {
            rollback_immutable_result(bridge,first);
            rollback_immutable_result(bridge,second);
            return 0;
        }
        if(second) { second->device_identity=owner->native;bridge->stats.library_create_calls++; }
        published[0]=first ? first->handle : 0;published[1]=second ? second->handle : 0;
    } else if(code==98) {
        if(native[5])bridge->stats.native_library_errors++;
        *status=register_immutable_result(bridge,native[4],FUNCTION,&first);
        uint32_t second_status=register_immutable_result(bridge,native[5],NATIVE_ERROR,&second);
        if(!*status)*status=second_status;
        if(*status) {
            rollback_immutable_result(bridge,first);
            rollback_immutable_result(bridge,second);
            return 0;
        }
        if(first) { first->device_identity=owner->device_identity;bridge->stats.function_create_calls++; }
        published[0]=first ? first->handle : 0;published[1]=second ? second->handle : 0;
    } else {
        *status=register_immutable_result(bridge,native[2],code==114 ? DISPATCH_DATA : FUNCTION,&first);
        if(*status)return 0;
        if(first) {
            if(code==114) {
                if(first->count && first->count!=packed[1]) {
                    *status=INVALID_PARAMETER;rollback_immutable_result(bridge,first);return 0;
                }
                if(!first->count) { first->count=packed[1];bridge->stats.library_data_bytes+=packed[1]; }
                bridge->stats.dispatch_data_calls++;
            } else { first->device_identity=owner->device_identity;bridge->stats.function_create_calls++; }
        }
        published[0]=first ? first->handle : 0;
    }
    // Publish both library outputs in ONE guest-memory operation. A failed
    // publication rolls back exactly the new ownership references, including
    // aliases of an already-live immutable factory result.
    error=memory->write(memory->context,arguments+output,published,output_bytes);
    if(error) {
        rollback_immutable_result(bridge,first);
        rollback_immutable_result(bridge,second);
    }
    return error;
}
static int spans_overlap(uint64_t first,size_t first_bytes,uint64_t second,size_t second_bytes) {
    return first<second+second_bytes && second<first+first_bytes;
}
static int32_t compute_pipeline_call(PCJitFreeMetalBridge *bridge,uint64_t arguments,
                                      const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    const size_t bytes=32,descriptor_bytes=sizeof(PCJitFreeMetalComputePipelineInfo);
    if(!arguments || arguments>UINT64_MAX-bytes ||
       !memory->access(memory->context,arguments,bytes,PC_JF_METAL_READ) ||
       !memory->access(memory->context,arguments+16,16,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    uint64_t packed[4]={0};
    int32_t error=memory->read(memory->context,arguments,packed,bytes);
    if(error)return error;
    if(!packed[1] || packed[1]>UINT64_MAX-descriptor_bytes ||
       !memory->access(memory->context,packed[1],descriptor_bytes,PC_JF_METAL_READ)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    PCJitFreeMetalComputePipelineInfo info;
    error=memory->read(memory->context,packed[1],&info,sizeof(info));
    if(error)return error;
    // Inputs are now complete snapshots. The descriptor may alias the output
    // cells; publication may overwrite them only after native creation ends.
    if(info.fail_on_binary_archive_miss>1 || info.tgsize_is_multiple_of_sgwidth>1 ||
       (info.immutable_buffers&UINT32_C(0x80000000))) {
        *status=INVALID_PARAMETER;return 0;
    }
    if(info.binary_archives_for_lookup || info.binary_archive_for_serialization ||
       info.num_binary_archives_for_lookup || info.fail_on_binary_archive_miss) {
        *status=NOT_IMPLEMENTED;return 0;
    }
    Object *device=by_handle(bridge,packed[0]),*function=by_handle(bridge,info.compute_function);
    if(!device || device->kind!=DEVICE || (!device->references && !has_owners(device)) ||
       !function || function->kind!=FUNCTION || !function->references ||
       function->device_identity!=device->native) {
        bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    unsigned free_slots=0;
    for(uint32_t i=0;i<bridge->limit;i++)if(!bridge->objects[i].kind)free_slots++;
    // Native compilation may return an owned pipeline and retained error.
    // Reserve capacity for both, including deterministic rollback failures.
    if(free_slots<2) { record_capacity_failure(bridge);*status=INSUFFICIENT_RESOURCES;return 0; }
    PCJitFreeMetalComputePipelineInfo native_info={0};
    native_info.compute_function=function->native;
    native_info.tgsize_is_multiple_of_sgwidth=info.tgsize_is_multiple_of_sgwidth;
    native_info.immutable_buffers=info.immutable_buffers;
    uint64_t native[4]={device->native,(uint64_t)(uintptr_t)&native_info,0,0};
    *status=native_call(bridge,29,native,sizeof(native));
    if(*status)return 0; // Provider failure transfers no ownership.
    Object *native_error=NULL,*pipeline=NULL;
    if(native[2])bridge->stats.native_compute_pipeline_errors++;
    *status=register_immutable_result(bridge,native[2],NATIVE_ERROR,&native_error);
    uint32_t pipeline_status=register_immutable_result(bridge,native[3],COMPUTE_PIPELINE,&pipeline);
    if(!*status)*status=pipeline_status;
    if(pipeline && pipeline->device_identity && pipeline->device_identity!=device->native)
        *status=INVALID_HANDLE;
    if(*status) {
        rollback_immutable_result(bridge,native_error);
        rollback_immutable_result(bridge,pipeline);return 0;
    }
    if(pipeline) {
        pipeline->device_identity=device->native;
        bridge->stats.compute_pipeline_create_calls++;
    }
    uint64_t published[2]={native_error?native_error->handle:0,pipeline?pipeline->handle:0};
    error=memory->write(memory->context,arguments+16,published,sizeof(published));
    if(error) {
        rollback_immutable_result(bridge,native_error);
        rollback_immutable_result(bridge,pipeline);
    }
    return error;
}
static uint32_t validate_render_pipeline(const PCJitFreeMetalRenderPipelineInfo *info) {
    if(info->alpha_to_coverage_enabled>1 || info->logic_operation_enabled>1 ||
       info->logic_operation>15 || info->rasterization_enabled>1 ||
       info->fail_on_binary_archive_miss>1 || info->input_primitive_topology>3 ||
       info->tessellation_partition_mode>3 || info->tessellation_output_winding_order>1 ||
       info->tessellation_factor_step>3 || !info->max_tessellation_factor ||
       info->max_tessellation_factor>64 || !info->raster_sample_count ||
       ((info->immutable_vertex_buffers|info->immutable_fragment_buffers)&UINT32_C(0x80000000)))
        return INVALID_PARAMETER;
    for(unsigned i=0;i<8;i++) {
        const PCJitFreeMetalColorBlendInfo *color=&info->colors[i];
        // Original Metal sets every attachment field, including when disabled.
        if(color->blending_enabled>1 || color->rgb_blend_operation>4 ||
           color->alpha_blend_operation>4 || color->src_rgb_blend_factor>18 ||
           color->dst_rgb_blend_factor>18 || color->src_alpha_blend_factor>18 ||
           color->dst_alpha_blend_factor>18 || (color->write_mask&UINT8_C(0xf0)))
            return INVALID_PARAMETER;
    }
    if(info->binary_archive_for_serialization || info->binary_archives_for_lookup ||
       info->num_binary_archives_for_lookup || info->fail_on_binary_archive_miss ||
       info->logic_operation_enabled)
        return NOT_IMPLEMENTED;
    if(info->raster_sample_count!=1 && info->raster_sample_count!=2 &&
       info->raster_sample_count!=4 && info->raster_sample_count!=8)
        return NOT_IMPLEMENTED;
    for(unsigned i=0;i<8;i++) {
        uint32_t format=info->colors[i].pixel_format;
#ifdef PC_JF_METAL_GAME_RENDER
        PCJitFreeMetalTextureInfo texture={.pixel_format=format,.width=1,.height=1,.depth=1,.array_length=1,
            .layout=0x04010102,.options=0x20};
        if(format && (!pc_jf_metal_texture_payload_bytes(&texture) || (format&0x3ff)>=250))
            return NOT_IMPLEMENTED;
#else
        if(format && format!=70 && format!=71 && format!=80 && format!=81)
            return NOT_IMPLEMENTED;
#endif
    }
    if(info->depth_pixel_format && info->depth_pixel_format!=252 && info->depth_pixel_format!=260)
        return NOT_IMPLEMENTED;
    if(info->stencil_pixel_format && info->stencil_pixel_format!=253 && info->stencil_pixel_format!=260)
        return NOT_IMPLEMENTED;
    return SUCCESS;
}
static int32_t render_pipeline_call(PCJitFreeMetalBridge *bridge,uint64_t arguments,
                                     const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    const size_t bytes=32,descriptor_bytes=sizeof(PCJitFreeMetalRenderPipelineInfo);
    if(!arguments || arguments>UINT64_MAX-bytes ||
       !memory->access(memory->context,arguments,bytes,PC_JF_METAL_READ) ||
       !memory->access(memory->context,arguments+16,16,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    uint64_t packed[4]={0};
    int32_t error=memory->read(memory->context,arguments,packed,sizeof(packed));
    if(error)return error;
    if(!packed[1] || packed[1]>UINT64_MAX-descriptor_bytes ||
       !memory->access(memory->context,packed[1],descriptor_bytes,PC_JF_METAL_READ)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    PCJitFreeMetalRenderPipelineInfo info;
    error=memory->read(memory->context,packed[1],&info,sizeof(info));
    if(error)return error;
    // Both complete input snapshots precede native creation or publication;
    // readable descriptor overlap with the outer/output block is supported.
    *status=validate_render_pipeline(&info);
    if(*status)return 0;
    Object *device=by_handle(bridge,packed[0]);
    Object *vertex=by_handle(bridge,info.vertex_function);
    Object *fragment=info.fragment_function ? by_handle(bridge,info.fragment_function) : NULL;
    if(!device || device->kind!=DEVICE || (!device->references && !has_owners(device)) ||
       !vertex || vertex->kind!=FUNCTION || !vertex->references ||
       vertex->device_identity!=device->native ||
       (info.fragment_function && (!fragment || fragment->kind!=FUNCTION ||
        !fragment->references || fragment->device_identity!=device->native))) {
        bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    unsigned free_slots=0;
    for(uint32_t i=0;i<bridge->limit;i++)if(!bridge->objects[i].kind)free_slots++;
    // Independently owned pipeline and retained NSError require two slots,
    // including if immutable identities deduplicate or rollback needs hiding.
    if(free_slots<2) { record_capacity_failure(bridge);*status=INSUFFICIENT_RESOURCES;return 0; }
    PCJitFreeMetalRenderPipelineInfo native_info=info;
    memset(native_info.padding_before_formats,0,sizeof(native_info.padding_before_formats));
    memset(native_info.padding,0,sizeof(native_info.padding));
    // This public-API subset has no logic-operation selector. A disabled
    // valid operation is ignored, as in the original DXMT_NO_PRIVATE_API path.
    native_info.logic_operation=0;
    native_info.vertex_function=vertex->native;
    native_info.fragment_function=fragment ? fragment->native : 0;
    uint64_t native[4]={device->native,(uint64_t)(uintptr_t)&native_info,0,0};
    *status=native_call(bridge,34,native,sizeof(native));
    if(*status)return 0; // Provider failure transfers no native reference.
    Object *native_error=NULL,*pipeline=NULL;
    if(native[2])bridge->stats.native_render_pipeline_errors++;
    *status=register_immutable_result(bridge,native[2],NATIVE_ERROR,&native_error);
    uint32_t pipeline_status=register_immutable_result(bridge,native[3],RENDER_PIPELINE,&pipeline);
    if(!*status)*status=pipeline_status;
    if(pipeline && pipeline->device_identity && pipeline->device_identity!=device->native)
        *status=INVALID_HANDLE;
    if(*status) {
        rollback_immutable_result(bridge,native_error);
        rollback_immutable_result(bridge,pipeline);return 0;
    }
    if(pipeline) {
        pipeline->device_identity=device->native;
        bridge->stats.render_pipeline_create_calls++;
    }
    uint64_t published[2]={native_error ? native_error->handle : 0,pipeline ? pipeline->handle : 0};
    error=memory->write(memory->context,arguments+16,published,sizeof(published));
    if(error) {
        rollback_immutable_result(bridge,native_error);
        rollback_immutable_result(bridge,pipeline);
    }
    return error;
}
static int normalize_stencil(PCJitFreeMetalStencilInfo *face) {
    if(face->enabled>1)return 0;
    if(!face->enabled) { memset(face,0,sizeof(*face));return 1; }
    return face->depth_stencil_pass_op<=7 && face->stencil_fail_op<=7 &&
        face->depth_fail_op<=7 && face->stencil_compare_function<=7;
}
static int32_t depth_stencil_call(PCJitFreeMetalBridge *bridge,uint64_t arguments,
                                  const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    const size_t bytes=24,descriptor_bytes=sizeof(PCJitFreeMetalDepthStencilInfo);
    if(!arguments || arguments>UINT64_MAX-bytes ||
       !memory->access(memory->context,arguments,bytes,PC_JF_METAL_READ) ||
       !memory->access(memory->context,arguments+16,8,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    uint64_t packed[3]={0};
    int32_t error=memory->read(memory->context,arguments,packed,sizeof(packed));
    if(error)return error;
    if(!packed[1] || packed[1]>UINT64_MAX-descriptor_bytes ||
       !memory->access(memory->context,packed[1],descriptor_bytes,PC_JF_METAL_READ)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    PCJitFreeMetalDepthStencilInfo info;
    error=memory->read(memory->context,packed[1],&info,sizeof(info));
    if(error)return error;
    if(info.depth_compare_function>7 || info.depth_write_enabled>1 ||
       !normalize_stencil(&info.front_stencil) || !normalize_stencil(&info.back_stencil)) {
        *status=INVALID_PARAMETER;return 0;
    }
    Object *device=by_handle(bridge,packed[0]);
    if(!device || device->kind!=DEVICE || (!device->references && !has_owners(device))) {
        bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    // Reserve capacity even if a native immutable state may reuse identity:
    // a new factory +1 must always have a slot for rollback quarantine.
    if(!free_object(bridge)) { *status=INSUFFICIENT_RESOURCES;return 0; }
    uint64_t native[3]={device->native,(uint64_t)(uintptr_t)&info,0};
    *status=native_call(bridge,20,native,sizeof(native));
    if(*status)return 0;
    Object *state=NULL;
    *status=register_immutable_result(bridge,native[2],DEPTH_STENCIL,&state);
    if(*status)return 0;
    if(state && state->device_identity && state->device_identity!=device->native) {
        *status=INVALID_HANDLE;rollback_immutable_result(bridge,state);return 0;
    }
    if(state) {
        state->device_identity=device->native;
        bridge->stats.depth_stencil_create_calls++;
    }
    uint64_t published=state ? state->handle : 0;
    error=memory->write(memory->context,arguments+16,&published,sizeof(published));
    if(error)rollback_immutable_result(bridge,state);
    return error;
}
static int32_t sampler_call(PCJitFreeMetalBridge *bridge,uint64_t arguments,
                            const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    if(!arguments || arguments>UINT64_MAX-24 ||
       !memory->access(memory->context,arguments,24,PC_JF_METAL_READ) ||
       !memory->access(memory->context,arguments+16,8,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    uint64_t packed[3];int32_t error=memory->read(memory->context,arguments,packed,sizeof(packed));
    if(error)return error;
    if(!packed[1] || packed[1]>UINT64_MAX-32 ||
       !memory->access(memory->context,packed[1],32,PC_JF_METAL_READ) ||
       !memory->access(memory->context,packed[1]+24,8,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    // Two distinct output regions are necessary for rollback/publication.
    if(arguments<packed[1]+32 && packed[1]<arguments+24) { *status=INVALID_PARAMETER;return 0; }
    PCJitFreeMetalSamplerInfo info;
    error=memory->read(memory->context,packed[1],&info,sizeof(info));if(error)return error;
    if(info.min_filter>1 || info.mag_filter>1 || info.mip_filter>2 ||
       info.r_address_mode>5 || info.s_address_mode>5 || info.t_address_mode>5 ||
       info.border_color>2 || info.compare_function>7 ||
       !isfinite(info.lod_min_clamp) || !isfinite(info.lod_max_clamp) ||
       info.lod_max_clamp<info.lod_min_clamp ||
       !info.max_anisotropy || info.max_anisotropy>16 || info.normalized_coordinates>1 ||
       info.lod_average>1 || info.support_argument_buffers>1) { *status=INVALID_PARAMETER;return 0; }
    Object *device=by_handle(bridge,packed[0]);
    if(!device || device->kind!=DEVICE || (!device->references && !has_owners(device))) {
        bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    if(!free_object(bridge)) { *status=INSUFFICIENT_RESOURCES;return 0; }
    uint64_t prior_gpu=info.gpu_resource_id;info.gpu_resource_id=0;info.padding=0;
    uint64_t native[3]={device->native,(uint64_t)(uintptr_t)&info,0};
    *status=native_call(bridge,19,native,sizeof(native));if(*status)return 0;
    Object *sampler=NULL;*status=register_immutable_result(bridge,native[2],SAMPLER,&sampler);
    if(*status)return 0;
    if(sampler && sampler->device_identity && sampler->device_identity!=device->native) {
        *status=INVALID_HANDLE;rollback_immutable_result(bridge,sampler);return 0;
    }
    if(sampler)sampler->device_identity=device->native;
    // No native object pointer crosses the guest boundary. If the second
    // output fails, restore the first output and release the factory lease.
    uint64_t published=sampler ? sampler->handle : 0;
    error=memory->write(memory->context,packed[1]+24,&info.gpu_resource_id,8);
    if(!error) {
        error=memory->write(memory->context,arguments+16,&published,8);
        if(error) {
            int32_t restored=memory->write(memory->context,packed[1]+24,&prior_gpu,8);
            if(restored)error=restored;
        }
    }
    if(error)rollback_immutable_result(bridge,sampler);
    else if(sampler)bridge->stats.sampler_create_calls++;
    return error;
}
/* Bounded original-title evidence, not a change to allocation admission. The
 * bridge is scheduler-owned; one record per failure stage per process bridge.
 * Record scalar resource facts only, never native pointers or account data. */
#if defined(PC_JF_METAL_DIAGNOSTIC_TRACE) || defined(PC_JSNOW_NATIVE_MAIN)
static void trace_buffer_inventory(const PCJitFreeMetalBridge *b) {
    uint32_t count=0,guest=0,internal=0,neither=0,mapped=0,leases=0,small=0;
    uint32_t commands[4]={0};
    uint64_t bytes=0,guest_bytes=0,internal_bytes=0,neither_bytes=0,small_bytes=0;
    uint64_t guest_refs=0,internal_refs=0,pending_refs=0;
    for(uint32_t i=0;i<b->limit;i++) {
        const Object *o=&b->objects[i];
        // Include hidden/quarantined allocated slots: their storage remains
        // charged until actual retirement, despite lacking a guest handle.
        if(o->kind==BUFFER) {
            count++;bytes+=o->buffer_length;
            if(o->references) { guest++;guest_bytes+=o->buffer_length; }
            else if(o->internal_references) { internal++;internal_bytes+=o->buffer_length; }
            else { neither++;neither_bytes+=o->buffer_length; }
            mapped+=o->buffer_mapping!=0;leases+=o->lease!=0;
            if(o->buffer_length<=16384) { small++;small_bytes+=o->buffer_length; }
            guest_refs+=o->references;internal_refs+=o->internal_references;pending_refs+=o->pending;
        } else if(o->kind==COMMAND_BUFFER) {
            // Raw bridge states, not inferred GPU completion. State2 means
            // commit opportunity consumed, including a failed native commit.
            commands[o->commit_state<3 ? o->commit_state : 3]++;
        }
    }
    fprintf(stderr,"[native-buffer-inventory] buffers=%u bytes=%llu guest=%u guestBytes=%llu internalOnly=%u internalOnlyBytes=%llu neither=%u neitherBytes=%llu mapped=%u sharedLeases=%u small=%u smallBytes=%llu guestRefs=%llu internalRefs=%llu pendingRefs=%llu bufferNativeRefs=%llu nativeRefs=%llu command0=%u command1=%u command2=%u commandOther=%u\n",
        count,(unsigned long long)bytes,guest,(unsigned long long)guest_bytes,
        internal,(unsigned long long)internal_bytes,neither,(unsigned long long)neither_bytes,mapped,leases,
        small,(unsigned long long)small_bytes,(unsigned long long)guest_refs,(unsigned long long)internal_refs,
        (unsigned long long)pending_refs,(unsigned long long)(guest_refs+internal_refs+pending_refs+leases),
        (unsigned long long)b->stats.native_references,commands[0],commands[1],commands[2],commands[3]);
}
#endif
static void trace_buffer_failure(PCJitFreeMetalBridge *b,unsigned stage,const char *label,
                                 uint64_t requested,uint64_t rounded,uint64_t options,uint32_t status) {
#if defined(PC_JF_METAL_DIAGNOSTIC_TRACE) || defined(PC_JSNOW_NATIVE_MAIN)
    uint32_t bit=UINT32_C(1)<<stage;
    if(b->buffer_failure_stages_logged&bit)return;
    b->buffer_failure_stages_logged|=bit;
    fprintf(stderr,"[native-buffer-failure] stage=%u label=%s status=%08x requested=%llu rounded=%llu options=%llx live=%llu each=%zu total=%zu creates=%u uploads=%u\n",
        stage,label,status,(unsigned long long)requested,(unsigned long long)rounded,
        (unsigned long long)options,(unsigned long long)b->stats.buffer_data_bytes,
        b->buffer_limit,b->buffer_total_limit,b->stats.buffer_create_calls,b->stats.buffer_upload_calls);
    if(stage==2)trace_buffer_inventory(b);
#else
    (void)b;(void)stage;(void)label;(void)requested;(void)rounded;(void)options;(void)status;
#endif
}
static int32_t producer_buffer_call(PCJitFreeMetalBridge *bridge,uint64_t arguments,
                                    const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    const size_t bytes=24,descriptor_bytes=sizeof(PCJitFreeMetalBufferInfo);
    if(!arguments || arguments>UINT64_MAX-bytes ||
       !memory->access(memory->context,arguments,bytes,PC_JF_METAL_READ) ||
       !memory->access(memory->context,arguments+16,8,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    uint64_t packed[3]={0};
    int32_t error=memory->read(memory->context,arguments,packed,sizeof(packed));
    if(error)return error;
    if(!packed[1] || packed[1]>UINT64_MAX-descriptor_bytes ||
       !memory->access(memory->context,packed[1],descriptor_bytes,PC_JF_METAL_READ) ||
       !memory->access(memory->context,packed[1]+24,8,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    if(spans_overlap(arguments,bytes,packed[1],descriptor_bytes)) { *status=INVALID_PARAMETER;return 0; }
    PCJitFreeMetalBufferInfo info;
    error=memory->read(memory->context,packed[1],&info,sizeof(info));
    if(error)return error;
    const uint64_t requested_length=info.length,requested_options=info.options;
    if(!info.length || info.length>bridge->buffer_limit) {
        trace_buffer_failure(bridge,1,"length",requested_length,0,requested_options,INSUFFICIENT_RESOURCES);
        *status=INSUFFICIENT_RESOURCES;return 0;
    }
    // iOS Shared/Private; cache mode Default/WriteCombined and the documented
    // default/untracked/tracked hazard modes. Managed/Memoryless unsupported.
    if((info.options&~UINT64_C(0x321)) || (info.options&0x300)==0x300 ||
       ((info.options&0x30)!=0 && (info.options&0x30)!=0x20)) {
        *status=NOT_IMPLEMENTED;return 0;
    }
    int shared=(info.options&0x30)==0;
    int mapped=shared && !info.memory;
    if((mapped && !bridge->shared_memory.map) || (!shared && info.memory)) { *status=NOT_IMPLEMENTED;return 0; }
    // iPhone native page size is 16 KiB; the provider creates a dedicated
    // page-aligned VM allocation rather than a sub-page Metal allocation.
    uint64_t allocation_length=mapped ? (info.length+16383)&~UINT64_C(16383) : info.length;
    if(allocation_length>bridge->buffer_total_limit-bridge->stats.buffer_data_bytes) {
        trace_buffer_failure(bridge,2,"total-budget",requested_length,allocation_length,requested_options,INSUFFICIENT_RESOURCES);
        *status=INSUFFICIENT_RESOURCES;return 0;
    }
    if(mapped && !memory->access(memory->context,packed[1]+16,16,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    if(shared && !mapped) {
        if(info.memory>UINT64_MAX-info.length ||
           !memory->access(memory->context,info.memory,(size_t)info.length,PC_JF_METAL_READ)) {
            bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
        }
        if(spans_overlap(info.memory,(size_t)info.length,arguments,bytes) ||
           spans_overlap(info.memory,(size_t)info.length,packed[1],descriptor_bytes)) {
            *status=INVALID_PARAMETER;return 0;
        }
    }
    Object *device=by_handle(bridge,packed[0]),*slot=free_object(bridge);
    if(!device || device->kind!=DEVICE || (!device->references && !has_owners(device))) {
        bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    if(!slot) {
        trace_buffer_failure(bridge,3,"slot",requested_length,allocation_length,requested_options,INSUFFICIENT_RESOURCES);
        *status=INSUFFICIENT_RESOURCES;return 0;
    }
    uint64_t prior_gpu=info.gpu_address,guest_source=info.memory;
    // Metal owns its allocation and its in-flight lifetime. Neither a guest
    // virtual address nor a transient CPU shadow is passed to BytesNoCopy.
    info.memory=0;info.gpu_address=0;info.length=allocation_length;
    uint64_t native[3]={device->native,(uint64_t)(uintptr_t)&info,0};
    *status=native_call(bridge,18,native,sizeof(native));
    if(*status) {
        trace_buffer_failure(bridge,4,"native",requested_length,allocation_length,requested_options,*status);
        return 0;
    }
    Object *buffer=NULL;
    if(native[2]) {
        *status=register_factory_result(bridge,slot,native[2],BUFFER,&buffer);
        if(*status) {
            trace_buffer_failure(bridge,5,"registration",requested_length,allocation_length,requested_options,*status);
            return 0;
        }
        buffer->device_identity=device->native;
        buffer->buffer_length=allocation_length;
        bridge->stats.buffer_data_bytes+=allocation_length;
        buffer->buffer_guest=guest_source;
        buffer->buffer_contents=shared ? (void *)(uintptr_t)info.memory : NULL;
        if(shared && !buffer->buffer_contents) {
            trace_buffer_failure(bridge,6,"contents",requested_length,allocation_length,requested_options,UNSUCCESSFUL);
            *status=UNSUCCESSFUL;rollback_immutable_result(bridge,buffer);return 0;
        }
        if(mapped) {
            // The mapping owns a separate native reference: final guest
            // Release cannot invalidate storage while unmap is still pending.
            *status=native_reference(bridge,0,buffer->native,0);
            if(*status) {
                trace_buffer_failure(bridge,7,"retain",requested_length,allocation_length,requested_options,*status);
                rollback_immutable_result(bridge,buffer);return 0;
            }
            buffer->lease=1;
            if((uintptr_t)buffer->buffer_contents&4095) {
                trace_buffer_failure(bridge,8,"alignment",requested_length,allocation_length,requested_options,INVALID_PARAMETER);
                *status=INVALID_PARAMETER;rollback_immutable_result(bridge,buffer);return 0;
            }
            memset(buffer->buffer_contents,0,(size_t)allocation_length);
            *status=bridge->shared_memory.map(bridge->shared_memory.context,buffer->buffer_contents,
                                               (size_t)allocation_length,&buffer->buffer_mapping);
            if(*status) {
                trace_buffer_failure(bridge,9,"mapping",requested_length,allocation_length,requested_options,*status);
                rollback_immutable_result(bridge,buffer);return 0;
            }
            if(!buffer->buffer_mapping || (buffer->buffer_mapping&4095) ||
               buffer->buffer_mapping==(uint64_t)(uintptr_t)buffer->buffer_contents) {
                trace_buffer_failure(bridge,10,"mapping-result",requested_length,allocation_length,requested_options,UNSUCCESSFUL);
                *status=UNSUCCESSFUL;rollback_immutable_result(bridge,buffer);return 0;
            }
        } else if(shared) {
            error=memory->read(memory->context,guest_source,buffer->buffer_contents,(size_t)allocation_length);
            if(error) {
                trace_buffer_failure(bridge,11,"source-read",requested_length,allocation_length,requested_options,(uint32_t)error);
                rollback_immutable_result(bridge,buffer);return error;
            }
            bridge->stats.buffer_upload_calls++;
            bridge->stats.buffer_uploaded_bytes+=allocation_length;
        }
    }
    uint64_t published=buffer ? buffer->handle : 0,gpu=buffer ? info.gpu_address : 0;
    uint64_t mapped_outputs[2]={buffer ? buffer->buffer_mapping : 0,gpu};
    uint64_t prior_outputs[2]={guest_source,prior_gpu};
    size_t output_bytes=mapped ? 16 : 8;
    uint64_t descriptor_output=packed[1]+(mapped ? 16 : 24);
    error=memory->write(memory->context,descriptor_output,mapped ? (void *)mapped_outputs : (void *)&gpu,output_bytes);
    if(!error) {
        error=memory->write(memory->context,arguments+16,&published,8);
        if(error) {
            int32_t restored=memory->write(memory->context,descriptor_output,
                mapped ? (void *)prior_outputs : (void *)&prior_gpu,output_bytes);
            if(restored)error=restored;
        }
    }
    if(error) {
        trace_buffer_failure(bridge,12,"publication",requested_length,allocation_length,requested_options,(uint32_t)error);
        rollback_immutable_result(bridge,buffer);
    }
    else if(buffer)bridge->stats.buffer_create_calls++;
    return error;
}
static int32_t buffer_update_call(PCJitFreeMetalBridge *b,uint64_t address,
                                  const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    if(!address || address>UINT64_MAX-32 || !m->access(m->context,address,32,1)) {
        b->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    uint64_t a[4];int32_t error=m->read(m->context,address,a,32);if(error)return error;
    Object *o=by_handle(b,a[0]);
    if(!o || o->kind!=BUFFER || !o->references) { b->stats.rejected_handles++;*status=INVALID_HANDLE;return 0; }
    if(a[1]>o->buffer_length || a[3]>o->buffer_length-a[1]) { *status=INVALID_PARAMETER;return 0; }
    if(!o->buffer_contents) { *status=NOT_IMPLEMENTED;return 0; }
    if(!a[3]) { *status=SUCCESS;return 0; }
    // Explicit CPU updates cannot race an outstanding copied GPU writer.
    for(unsigned i=0;i<b->limit;i++) {
        Object *c=&b->objects[i];if(c->kind!=COMMAND_BUFFER || c->commit_state!=1 || c->writeback_published)continue;
        for(unsigned j=0;j<c->writeback_count;j++) {
            BufferWriteback *w=&c->writebacks[j];
            if(w->buffer==o->handle && spans_overlap(w->offset,(size_t)w->length,a[1],(size_t)a[3])) {*status=INVALID_PARAMETER;return 0;}
        }
    }
    uint64_t shadow=o->buffer_guest ? o->buffer_guest : b->copied_buffers ? o->buffer_mapping : 0;
    if(!a[2] || a[2]>UINT64_MAX-a[3] || !m->access(m->context,a[2],(size_t)a[3],1) ||
       (shadow && !m->access(m->context,shadow+a[1],(size_t)a[3],2))) {
        b->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    void *copy=malloc((size_t)a[3]);if(!copy) { *status=INSUFFICIENT_RESOURCES;return 0; }
    error=m->read(m->context,a[2],copy,(size_t)a[3]);
    // Keep the producer's guest copy coherent, otherwise pre-commit upload
    // would overwrite this explicit update. Mapped storage already aliases.
    if(!error && shadow)error=m->write(m->context,shadow+a[1],copy,(size_t)a[3]);
    if(!error) {
        memcpy((uint8_t *)o->buffer_contents+a[1],copy,(size_t)a[3]);
        b->stats.buffer_upload_calls++;b->stats.buffer_uploaded_bytes+=a[3];*status=SUCCESS;
    }
    free(copy);return error;
}
#include "JitFreeMetalWritebacks.inc"
static int32_t upload_producer_buffers(PCJitFreeMetalBridge *bridge,uint64_t device,
                                       const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    *status=SUCCESS;
    // Preflight the complete copy closure before mutating any native buffer.
    int32_t pending=check_pending_writebacks(bridge,memory,status);if(pending || *status)return pending;
    // Direct mappings keep their zero-copy semantics unless explicitly opted in.
    for(uint32_t i=0;i<bridge->limit;i++) {
        Object *buffer=&bridge->objects[i];
        uint64_t source=buffer->buffer_guest ? buffer->buffer_guest :
            bridge->copied_buffers ? buffer->buffer_mapping : 0;
        if(buffer->kind!=BUFFER || buffer->device_identity!=device ||
           (!buffer->references && !buffer->internal_references) || !source)continue;
        if(!memory->access(memory->context,source,(size_t)buffer->buffer_length,PC_JF_METAL_READ)) {
            bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
        }
    }
    for(uint32_t i=0;i<bridge->limit;i++) {
        Object *buffer=&bridge->objects[i];
        uint64_t source=buffer->buffer_guest ? buffer->buffer_guest :
            bridge->copied_buffers ? buffer->buffer_mapping : 0;
        if(buffer->kind!=BUFFER || buffer->device_identity!=device ||
           (!buffer->references && !buffer->internal_references) || !source)continue;
        uint64_t at=0;
        while(at<buffer->buffer_length) {
            uint64_t next=buffer->buffer_length,skip=at;
            for(unsigned ci=0;ci<bridge->limit;ci++) {
                Object *c=&bridge->objects[ci];if(c->kind!=COMMAND_BUFFER || c->commit_state!=1 || c->writeback_published)continue;
                for(unsigned wi=0;wi<c->writeback_count;wi++) {
                    BufferWriteback *w=&c->writebacks[wi];if(w->buffer!=buffer->handle)continue;
                    uint64_t end=w->offset+w->length;
                    if(w->offset<=at && end>skip)skip=end;
                    else if(w->offset>at && w->offset<next)next=w->offset;
                }
            }
            if(skip>at){at=skip;continue;}
            int32_t error=memory->read(memory->context,source+at,(uint8_t *)buffer->buffer_contents+at,(size_t)(next-at));if(error)return error;
            at=next;
        }
        bridge->stats.buffer_upload_calls++;
        bridge->stats.buffer_uploaded_bytes+=buffer->buffer_length;
    }
    return 0;
}
uint32_t pc_jf_metal_pin_shared_event(PCJitFreeMetalBridge *b,uint64_t handle) {
    if(!b || !b->shared_events)return NOT_IMPLEMENTED;
    Object *o=by_handle(b,handle);
    if(!o || o->kind!=SHARED_EVENT || !o->references)return INVALID_HANDLE;
    return retain_dependency(b,o);
}
uint32_t pc_jf_metal_shared_event_value(PCJitFreeMetalBridge *b,uint64_t handle,uint64_t *value) {
    if(!b || !b->shared_events)return NOT_IMPLEMENTED;
    if(!value)return INVALID_PARAMETER;
    Object *o=by_handle(b,handle);
    if(!o || o->kind!=SHARED_EVENT || (!o->references && !o->internal_references))return INVALID_HANDLE;
    uint64_t a[2]={o->native,0};uint32_t status=native_call(b,16,a,sizeof(a));
    if(!status) { *value=a[1];b->stats.shared_event_value_calls++; }
    return status;
}
uint32_t pc_jf_metal_unpin_shared_event(PCJitFreeMetalBridge *b,uint64_t *handle) {
    if(!b || !handle)return INVALID_PARAMETER;
    if(!*handle)return SUCCESS;
    Object *o=by_handle(b,*handle);
    if(!o || o->kind!=SHARED_EVENT || !o->internal_references)return INVALID_HANDLE;
    return release_dependency(b,handle);
}
static int32_t shared_event_call(PCJitFreeMetalBridge *bridge,uint32_t code,uint64_t arguments,
                                 const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    size_t bytes=pc_jf_metal_argument_bytes(code);
    if(!arguments || arguments>UINT64_MAX-bytes ||
       !memory->access(memory->context,arguments,bytes,PC_JF_METAL_READ) ||
       ((code==15 || code==16) && !memory->access(memory->context,arguments+8,8,PC_JF_METAL_WRITE))) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    uint64_t packed[3]={0};
    int32_t error=memory->read(memory->context,arguments,packed,bytes);
    if(error)return error;
    Object *owner=by_handle(bridge,packed[0]);
    // A +0 command buffer held only by its guest autorelease pool is live, as
    // in DXMT's resource initializer, which never retains its upload buffer.
    if(!owner || (!owner->references && !has_owners(owner) && !(owner->kind==COMMAND_BUFFER && owner->pool_handle)) ||
       owner->kind!=(code==15 ? DEVICE : code==16 ? SHARED_EVENT : COMMAND_BUFFER)) {
        bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    if(code==16) {
        uint64_t native[2]={owner->native,0};
        *status=native_call(bridge,16,native,sizeof(native));
        if(*status)return 0;
        bridge->stats.shared_event_value_calls++;
        return memory->write(memory->context,arguments+8,native+1,8);
    }
    if(code==17 || code==102) {
        Object *event=by_handle(bridge,packed[1]);
        if(!event || event->kind!=SHARED_EVENT || !event->references ||
           event->device_identity!=owner->device_identity) {
            bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
        }
        if(owner->commit_state || owner->render_state==1 || owner->render_state==3 || owner->signal_count>=16) {
            *status=INVALID_PARAMETER;return 0;
        }
        // A provider exception after encoding must not cause an unbounded
        // native retry. Metal's retained command buffer owns encoded resources.
        owner->signal_count++;
        uint64_t native[3]={owner->native,event->native,packed[2]};
        *status=native_call(bridge,code,native,sizeof(native));
        if(!*status) { if(code==17)bridge->stats.signal_event_calls++;else bridge->stats.wait_event_calls++; }
        return 0;
    }
    Object *slot=free_object(bridge);
    if(!slot) { *status=INSUFFICIENT_RESOURCES;return 0; }
    uint64_t native[2]={owner->native,0};
    *status=native_call(bridge,15,native,sizeof(native));
    if(*status)return 0;
    Object *event=NULL;
    if(native[1]) {
        *status=register_factory_result(bridge,slot,native[1],SHARED_EVENT,&event);
        if(*status)return 0;
        event->device_identity=owner->native;
    }
    uint64_t published=event ? event->handle : 0;
    error=memory->write(memory->context,arguments+8,&published,8);
    if(error)rollback_immutable_result(bridge,event);
    else if(event)bridge->stats.shared_event_create_calls++;
    return error;
}
// Bytes per texel (or per 4x4 block when *block becomes 4) of a public WMT
// pixel format; 0 for formats the bridge does not accept.
static unsigned texture_format_unit(unsigned fmt,unsigned *block) {
    *block=1;
    switch(fmt) {
    case 1:case 10:case 11:case 12:case 13:case 14:case 253:return 1;
    case 20:case 22:case 23:case 24:case 25:case 30:case 31:case 32:case 33:case 34:
    case 40:case 41:case 42:case 43:case 250:return 2;
    case 53:case 54:case 55:case 60:case 62:case 63:case 64:case 65:
    case 70:case 71:case 72:case 73:case 74:case 80:case 81:case 90:case 91:case 92:case 93:case 94:
    case 252:case 255:case 262:return 4;
    case 103:case 104:case 105:case 110:case 112:case 113:case 114:case 115:case 260:case 261:return 8;
    case 123:case 124:case 125:return 16;
    case 130:case 131:case 140:case 141:*block=4;return 8;
    case 132:case 133:case 134:case 135:case 142:case 143:case 150:case 151:case 152:case 153:*block=4;return 16;
    default:return 0;
    }
}
uint64_t pc_jf_metal_texture_payload_bytes(const PCJitFreeMetalTextureInfo *t) {
    if(!t || !t->width || !t->height || !t->depth || !t->array_length ||
       t->width>8192 || t->height>8192 || t->depth>2048 || t->array_length>2048 ||
       t->reserved || t->mach_port || (t->options&~UINT64_C(0x321)) ||
       (t->options&0x300)==0x300 || ((t->options&0x30)!=0 && (t->options&0x30)!=0x20))return 0;
    uint32_t type=t->layout&255,mips=(t->layout>>8)&255,samples=(t->layout>>16)&255,usage=t->layout>>24;
    if(!mips || !samples || (samples!=1 && samples!=2 && samples!=4 && samples!=8) || (usage&~0x17U))return 0;
    if(type>7 || (type!=4 && samples!=1) || (type==4 && (samples==1 || mips!=1)))return 0;
    if(type<=1 && (t->height!=1 || t->depth!=1))return 0;
    if(type>=2 && type<=6 && t->depth!=1)return 0;
    if(type!=1 && type!=3 && type!=6 && t->array_length!=1)return 0;
    if((type==5 || type==6) && t->width!=t->height)return 0;
    uint32_t largest=t->width;if(t->height>largest)largest=t->height;if(t->depth>largest)largest=t->depth;
    unsigned max_mips=0;do { max_mips++;largest>>=1; }while(largest);
    if(mips>max_mips)return 0;
    // Same public pixel-format identities as the pinned WMT header. Swizzle
    // tags are format metadata, never native pointers or arbitrary enums.
    if(t->pixel_format&~UINT32_C(0x00e003ff))return 0;
    unsigned block=1,unit=texture_format_unit(t->pixel_format&0x3ff,&block);
    if(!unit)return 0;
    if(block==4 && (samples!=1 || (type!=2 && type!=3 && type!=5 && type!=6) || (usage&6)))return 0;
    uint64_t total=0,w=t->width,h=t->height,d=t->depth;
    for(unsigned level=0;level<mips;level++) {
        total+=((w+block-1)/block)*((h+block-1)/block)*d*unit;
        w=w>1 ? w/2 : 1;h=h>1 ? h/2 : 1;d=d>1 ? d/2 : 1;
    }
    total*=t->array_length;total*=samples;if(type==5 || type==6)total*=6;
    return total<=256ULL*1024*1024 ? total : 0;
}
static int clear_texture_valid(const PCJitFreeMetalTextureInfo *info) {
    return info->pixel_format==70 && info->width && info->height &&
        info->width<=PC_JF_METAL_MAX_CLEAR_DIMENSION && info->height<=PC_JF_METAL_MAX_CLEAR_DIMENSION &&
        info->depth==1 && info->array_length==1 && info->layout==UINT32_C(0x04010102) &&
        !info->options && !info->reserved && !info->mach_port && !info->gpu_resource_id;
}
static int clear_pass_valid(const PCJitFreeMetalRenderPassInfo *info,const Object *texture) {
    if(!texture->clear_texture)return 0;
    if(info->colors[0].load_action!=2 || info->colors[0].store_action!=1 ||
       info->depth.texture || info->stencil.texture || info->visibility_buffer ||
       info->default_raster_sample_count>1 || info->render_target_array_length>1 ||
       (info->render_target_width && info->render_target_width!=texture->width) ||
       (info->render_target_height && info->render_target_height!=texture->height))return 0;
    for(unsigned i=0;i<8;i++) {
        const PCJitFreeMetalColorAttachmentInfo *color=&info->colors[i];
        if((i && color->texture) || color->resolve_texture || color->level || color->slice || color->depth_plane ||
           color->resolve_level || color->resolve_slice || color->resolve_depth_plane ||
           color->load_action>2 || color->store_action>1)return 0;
        for(unsigned j=0;j<4;j++)if(!isfinite(color->clear_color[j]) || color->clear_color[j]<0 || color->clear_color[j]>1)return 0;
    }
    return 1;
}
#ifdef PC_JF_METAL_GAME_TEXTURES
// MTLBuffer_newTexture (unixcall_mtlbuffer_newtexture: buffer, info, offset,
// bytes_per_row, ret). DXMT makes CPU-written (dynamic) 2D textures and typed
// buffer views this way; the texture aliases the producer buffer's storage.
// The texture holds a dependency on its buffer, so neither the storage nor
// its guest mapping can go away while the texture is alive.
static int32_t buffer_texture_call(PCJitFreeMetalBridge *bridge,uint64_t arguments,
                                   const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    const size_t bytes=40,descriptor_bytes=sizeof(PCJitFreeMetalTextureInfo);
    if(!arguments || arguments>UINT64_MAX-bytes ||
       !memory->access(memory->context,arguments,bytes,PC_JF_METAL_READ) ||
       !memory->access(memory->context,arguments+32,8,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    uint64_t packed[4];
    int32_t error=memory->read(memory->context,arguments,packed,sizeof(packed));
    if(error)return error;
    if(!packed[1] || packed[1]>UINT64_MAX-descriptor_bytes ||
       !memory->access(memory->context,packed[1],descriptor_bytes,PC_JF_METAL_READ) ||
       !memory->access(memory->context,packed[1]+36,12,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    if(spans_overlap(packed[1],descriptor_bytes,arguments,bytes)) { *status=INVALID_PARAMETER;return 0; }
    PCJitFreeMetalTextureInfo info;
    error=memory->read(memory->context,packed[1],&info,sizeof(info));
    if(error)return error;
    // Output/padding fields, as for MTLDevice_newTexture.
    info.reserved=0;info.mach_port=0;info.gpu_resource_id=0;
    Object *buffer=by_handle(bridge,packed[0]);
    if(!buffer || buffer->kind!=BUFFER || !buffer->references) {
        bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    // Linear textures: uncompressed, one level, one sample, one slice, and
    // the same storage mode as the buffer. Type 2 is 2D, type 9 a texture
    // buffer (whose width may exceed the 2D limit). Atomics only on the
    // formats Metal allows them for (R32Uint, R32Sint, RG32Uint).
    uint32_t type=info.layout&255,usage=info.layout>>24,format=info.pixel_format&0x3ff;
    unsigned block=1,unit=(info.pixel_format&~UINT32_C(0x00e003ff)) ? 0 : texture_format_unit(format,&block);
    int shared=(info.options&0x30)==0;
    if(!unit || block!=1 || (type!=2 && type!=9) || ((info.layout>>8)&0xffff)!=0x0101 ||
       info.depth!=1 || info.array_length!=1 || !info.width || !info.height ||
       (type==2 && (info.width>8192 || info.height>8192)) || (type==9 && info.height!=1) ||
       (info.options&~UINT64_C(0x321)) || (info.options&0x300)==0x300 || (!shared && (info.options&0x30)!=0x20) ||
       shared!=(buffer->buffer_contents!=NULL) || (usage&~0x37U) ||
       ((usage&0x20) && format!=53 && format!=54 && format!=103)) { *status=INVALID_PARAMETER;return 0; }
    // offset + row*(height-1) + width*unit must lie inside the buffer.
    uint64_t offset=packed[2],row=packed[3],row_bytes=(uint64_t)info.width*unit;
    uint64_t available=offset<=buffer->buffer_length ? buffer->buffer_length-offset : 0;
    if(row<row_bytes || offset>buffer->buffer_length || row_bytes>available ||
       (available-row_bytes)/row<info.height-1) { *status=INVALID_PARAMETER;return 0; }
    // Metal's own placement rules: offset and row pitch are multiples of
    // the device's linear alignment for 2D; texture buffers start aligned.
    if(type==2) {
        ItemArguments query={buffer->device_identity,format,0};
        *status=native_call(bridge,24,&query,sizeof(query));
        if(*status)return 0;
        if(!query.result || (query.result&(query.result-1)) || (offset&(query.result-1)) || (row&(query.result-1))) {
            *status=INVALID_PARAMETER;return 0;
        }
    } else if(offset&255) { *status=INVALID_PARAMETER;return 0; }
    Object *slot=free_object(bridge);
    if(!slot) { *status=INSUFFICIENT_RESOURCES;return 0; }
    *status=retain_dependency(bridge,buffer);
    if(*status)return 0;
    uint64_t parent=buffer->handle;
    uint64_t native[5]={buffer->native,(uint64_t)(uintptr_t)&info,offset,row,0};
    *status=native_call(bridge,22,native,sizeof(native));
    if(!*status && !native[4])*status=UNSUCCESSFUL;
    Object *created=NULL;
    if(!*status)*status=register_factory_result(bridge,slot,native[4],TEXTURE,&created);
    if(*status) { (void)release_dependency(bridge,&parent);return 0; }
    bridge->stats.texture_create_calls++;
    created->width=info.width;created->height=info.height;created->device_identity=buffer->device_identity;
    created->texture_info=info;created->parent_handle=parent;
    error=memory->write(memory->context,packed[1]+36,&info.mach_port,4);
    if(!error)error=memory->write(memory->context,packed[1]+40,&info.gpu_resource_id,8);
    if(!error)error=memory->write(memory->context,arguments+32,&created->handle,8);
    if(error) { (void)release_owned(bridge,created,1);hide_object(bridge,created); }
    return error;
}
#endif
#ifdef PC_JF_METAL_GAME_TEXTURES
static void texture_view_rejection(PCJitFreeMetalBridge *bridge,
    const PCJitFreeMetalTextureInfo *source,const PCJitFreeMetalTextureViewInfo *view,unsigned reason) {
#ifdef PC_JSNOW_NATIVE_MAIN
    if(bridge->texture_view_failures_logged>=4)return;
    bridge->texture_view_failures_logged++;
    fprintf(stderr,"[native-texture-view-rejection] reason=%u sourceFormat=%x viewFormat=%x sourceLayout=%x viewType=%u sourceSize=%u,%u,%u,%u levels=%u,%u slices=%u,%u swizzle=%u,%u,%u,%u\n",
        reason,source->pixel_format,view->pixel_format,source->layout,view->texture_type,
        source->width,source->height,source->depth,source->array_length,
        view->level_start,view->level_count,view->slice_start,view->slice_count,
        view->swizzle[0],view->swizzle[1],view->swizzle[2],view->swizzle[3]);
#else
    (void)bridge;(void)source;(void)view;(void)reason;
#endif
}
static unsigned texture_view_format_class(unsigned format) {
    if(format>=10 && format<=14)return 10;
    if(format>=20 && format<=25)return 20;
    if(format>=30 && format<=34)return 30;
    if(format>=53 && format<=55)return 53;
    if(format>=60 && format<=65)return 60;
    if(format>=70 && format<=74)return 70;
    if(format>=80 && format<=81)return 80;
    if(format>=103 && format<=105)return 103;
    if(format>=110 && format<=115)return 110;
    if(format>=123 && format<=125)return 123;
    if(format>=130 && format<=135)return format&~1U;
    if(format>=140 && format<=143)return format&~1U;
    if(format>=150 && format<=153)return format&~1U;
    return format;
}
static int32_t texture_view_call(PCJitFreeMetalBridge *bridge,uint64_t arguments,
    const PCJitFreeMetalGuestMemory *memory,uint32_t *status) {
    const size_t bytes=sizeof(PCJitFreeMetalTextureViewInfo);
    if(!arguments || arguments>UINT64_MAX-bytes ||
       !memory->access(memory->context,arguments,bytes,PC_JF_METAL_READ) ||
       !memory->access(memory->context,arguments+32,16,PC_JF_METAL_WRITE)) {
        bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    PCJitFreeMetalTextureViewInfo view;
    int32_t error=memory->read(memory->context,arguments,&view,bytes);if(error)return error;
    Object *texture=by_handle(bridge,view.texture);
    if(!texture || texture->kind!=TEXTURE || !texture->references) {
        bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    const PCJitFreeMetalTextureInfo *source=&texture->texture_info;
    unsigned source_type=source->layout&255,mips=(source->layout>>8)&255;
    unsigned slices=source->array_length*((source_type==5 || source_type==6) ? 6U : 1U);
    unsigned source_format=source->pixel_format&0x3ff,format=view.pixel_format&0x3ff,block;
    // Metal exposes the stencil plane of a combined depth/stencil texture
    // through X32_Stencil8 / X24_Stencil8. These are shared-storage views,
    // not interchangeable color formats with a matching byte count.
    int stencil_plane=(source_format==260 && format==261) || (source_format==255 && format==262);
    if((view.pixel_format&~UINT32_C(0x00e003ff)) || !texture_format_unit(format,&block) ||
       (!stencil_plane && texture_view_format_class(source_format)!=texture_view_format_class(format)) ||
       (format!=source_format && !(source->layout>>24&0x10)) ||
       !view.level_count || view.level_start>=mips || view.level_count>mips-view.level_start ||
       !view.slice_count || view.slice_start>=slices || view.slice_count>slices-view.slice_start ||
       view.texture_type>7) {
        texture_view_rejection(bridge,source,&view,1);*status=INVALID_PARAMETER;return 0;
    }
    for(unsigned i=0;i<4;i++)if(view.swizzle[i]>5) {
        texture_view_rejection(bridge,source,&view,2);*status=INVALID_PARAMETER;return 0;
    }
    unsigned type=view.texture_type;
    // 1D, multisample and 3D views keep dimensionality. 2D arrays/cubes
    // may be viewed as bounded 2D slices; a cube always contains six faces.
    if((source_type<=1 && type>1) || (source_type>=2 && source_type<=6 && (type<2 || type>6)) ||
       ((source_type==4 || type==4 || source_type==7 || type==7) && source_type!=type) ||
       ((type==0 || type==2 || type==4 || type==7) && view.slice_count!=1) ||
       ((type==5 || type==6) && source->width!=source->height) ||
       (type==5 && (view.slice_count!=6 || view.slice_start%6)) ||
       (type==6 && (view.slice_count%6 || view.slice_start%6))) {
        texture_view_rejection(bridge,source,&view,3);*status=INVALID_PARAMETER;return 0;
    }
    Object *slot=free_object(bridge);if(!slot) { *status=INSUFFICIENT_RESOURCES;return 0; }
    *status=retain_dependency(bridge,texture);if(*status)return 0;
    uint64_t parent=texture->handle;
    view.texture=texture->native;view.result=0;view.gpu_resource_id=0;memset(view.padding,0,4);
    *status=native_call(bridge,23,&view,sizeof(view));
    if(!*status && !view.result)*status=UNSUCCESSFUL;
    Object *created=NULL;
    if(!*status)*status=register_factory_result(bridge,slot,view.result,TEXTURE,&created);
    if(*status) { (void)release_dependency(bridge,&parent);return 0; }
    if(created!=texture) {
        created->device_identity=texture->device_identity;
        if(created->parent_handle)(void)release_dependency(bridge,&parent);
        else created->parent_handle=parent;
        created->texture_info=*source;created->texture_info.pixel_format=view.pixel_format;
        uint32_t width=source->width>>view.level_start,height=source->height>>view.level_start;
        created->width=created->texture_info.width=width ? width : 1;
        created->height=created->texture_info.height=height ? height : 1;
        uint32_t depth=source->depth>>view.level_start;created->texture_info.depth=depth ? depth : 1;
        created->texture_info.array_length=type==1 || type==3 ? view.slice_count : type==6 ? view.slice_count/6 : 1;
        created->texture_info.layout=(source->layout&UINT32_C(0xffff0000))|(view.level_count<<8)|type;
        // Shares backing storage. Its retained parent owns the memory budget.
        created->texture_info.gpu_resource_id=view.gpu_resource_id;
    } else (void)release_dependency(bridge,&parent);
    uint64_t output[2]={created->handle,view.gpu_resource_id};
    error=memory->write(memory->context,arguments+32,output,sizeof(output));
    if(error)rollback_immutable_result(bridge,created);
    else bridge->stats.texture_create_calls++;
    return error;
}
#endif
static uint32_t end_render_encoder(PCJitFreeMetalBridge *bridge,Object *encoder,int cleanup) {
    if(encoder->render_state!=1)return INVALID_PARAMETER;
    // Consume the opportunity even when an exception follows native encoding.
    encoder->render_state=3;
    uint64_t native=encoder->native;
    if(cleanup)bridge->stats.cleanup_count++;
    uint32_t status=native_call(bridge,33,&native,8);
    if(status) { if(cleanup)bridge->stats.cleanup_failures++;return status; }
    encoder->render_state=2;bridge->stats.end_encoding_calls++;
    Object *parent=by_handle(bridge,encoder->parent_handle);
    if(parent)parent->render_state=2;
    return SUCCESS;
}
static void capture_completed_clear(PCJitFreeMetalBridge *bridge,Object *command) {
    if(!command->clear_texture_handle || command->readback_done)return;
    command->readback_done=1;
    Object *texture=by_handle(bridge,command->clear_texture_handle);
    free(bridge->snapshot_rgba);bridge->snapshot_rgba=NULL;
    bridge->snapshot=(PCJitFreeMetalClearSnapshot){.texture_handle=command->clear_texture_handle};
    bridge->snapshot_status=INVALID_HANDLE;
    if(texture && texture->kind==TEXTURE && texture->internal_references) {
        size_t bytes=(size_t)texture->width*texture->height*4;
        bridge->snapshot.width=texture->width;bridge->snapshot.height=texture->height;
        bridge->snapshot.rgba_bytes=(uint32_t)bytes;
        bridge->snapshot_status=NOT_IMPLEMENTED;
        if(bridge->provider.read_texture) {
            bridge->snapshot_rgba=malloc(bytes);
            bridge->snapshot_status=INSUFFICIENT_RESOURCES;
            if(bridge->snapshot_rgba) {
                bridge->stats.clear_readback_calls++;
                bridge->snapshot_status=(uint32_t)bridge->provider.read_texture(bridge->provider.context,
                    texture->native,texture->width,texture->height,bridge->snapshot_rgba,bytes);
            }
        }
    }
    if(bridge->snapshot_status) {
        bridge->stats.clear_readback_failures++;
        free(bridge->snapshot_rgba);bridge->snapshot_rgba=NULL;
    }
    (void)release_dependency(bridge,&command->clear_texture_handle);
}
uint32_t pc_jf_metal_clear_snapshot(const PCJitFreeMetalBridge *bridge,uint64_t texture_handle,
                                   void *rgba,size_t bytes,PCJitFreeMetalClearSnapshot *snapshot) {
    if(!bridge || !snapshot || !texture_handle)return INVALID_PARAMETER;
    memset(snapshot,0,sizeof(*snapshot));
    if(!bridge->clear_rendering || texture_handle!=bridge->snapshot.texture_handle)return INVALID_HANDLE;
    *snapshot=bridge->snapshot;
    if(bridge->snapshot_status)return bridge->snapshot_status;
    if(!rgba && !bytes)return SUCCESS;
    if(!rgba || bytes!=bridge->snapshot.rgba_bytes)return INVALID_PARAMETER;
    memcpy(rgba,bridge->snapshot_rgba,bytes);return SUCCESS;
}
#include "JitFreeMetalSurfaces.inc"
#include "JitFreeMetalPresentation.inc"
#ifdef PC_JF_METAL_GAME_RENDER
#include "JitFreeMetalRender.inc"
#include "JitFreeMetalBlit.inc"
static int32_t command_log_call(PCJitFreeMetalBridge *b,uint32_t code,uint64_t address,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    const size_t bytes=code==91?40:16;uint64_t a[5]={0};
    if(!address || address>UINT64_MAX-bytes || !m->access(m->context,address,bytes,PC_JF_METAL_READ) ||
       !m->access(m->context,address+(code==91?32:8),8,PC_JF_METAL_WRITE)) { *status=ACCESS_VIOLATION;return 0; }
    int32_t e=m->read(m->context,address,a,bytes);if(e)return e;
    Object *owner=by_handle(b,a[0]);
    if(!owner || (!owner->references && !owner->internal_references && !has_owners(owner)) ||
       owner->kind!=(code==91?LOG_CONTAINER:COMMAND_BUFFER)) { *status=INVALID_HANDLE;return 0; }
    if(code==90) {
        Object *slot=free_object(b);if(!slot) { *status=INSUFFICIENT_RESOURCES;return 0; }
        uint64_t n[2]={owner->native,0};*status=native_call(b,90,n,sizeof(n));if(*status)return 0;
        Object *result=NULL;uint32_t index=(uint32_t)(owner-b->objects);int new_anchor=0;
        // CommandBuffer.logs is borrowed (+0), including on DXMT's finish
        // thread which has no autorelease pool. Keep ONE native lease anchored
        // to each command that exposed the identity, never one guest +1 per
        // lookup. Multiple commands may share a singleton empty log object.
        if(n[1]) {
            b->stats.native_references++;result=by_native(b,n[1]);
            if(result) {
                *status=native_reference(b,1,n[1],1);
                if(*status){result->pending++;return 0;}
                if(result->kind!=LOG_CONTAINER){*status=INVALID_HANDLE;return 0;}
            } else {
                if(!initialize_object(b,slot,n[1],LOG_CONTAINER)) {
                    if(native_reference(b,1,n[1],1)){slot->native=n[1];slot->kind=LOG_CONTAINER;slot->pending=1;}
                    *status=INSUFFICIENT_RESOURCES;return 0;
                }
                result=slot;result->lease=1;
            }
            uint64_t bit=UINT64_C(1)<<(index%64);
            new_anchor=!(result->owners[index/64]&bit);result->owners[index/64]|=bit;
        }
        uint64_t handle=result?result->handle:0;e=m->write(m->context,address+8,&handle,8);
        if(e && result && new_anchor) {
            result->owners[index/64]&=~(UINT64_C(1)<<(index%64));
            (void)retire_device_if_unused(b,result);
        }
        return e;
    }
    // Empty native log enumeration is implemented. Nonempty logs remain an
    // explicit failure until their entry/string transfer is implemented.
    if(a[2]>32 || a[1]>UINT64_MAX-a[2] || (a[2] && (!a[3] || a[3]>UINT64_MAX-a[2]*8 ||
       spans_overlap(address,40,a[3],(size_t)a[2]*8) || !m->access(m->context,a[3],(size_t)a[2]*8,PC_JF_METAL_WRITE)))) {
        *status=INVALID_PARAMETER;return 0;
    }
    uint64_t n[5]={owner->native,a[1],a[2],0,0};*status=native_call(b,91,n,sizeof(n));if(*status)return 0;
    if(n[4]) { *status=NOT_IMPLEMENTED;return 0; }
    return m->write(m->context,address+32,n+4,8);
}
#endif
static int32_t factory_string_call(PCJitFreeMetalBridge *b,uint32_t code,uint64_t address,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    uint64_t a[3];
    if(!address||address>UINT64_MAX-sizeof(a)||!m->access(m->context,address,sizeof(a),PC_JF_METAL_READ)||
       !m->access(m->context,address+16,8,PC_JF_METAL_WRITE)) {
        b->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    int32_t error=m->read(m->context,address,a,sizeof(a));if(error)return error;
    if(code==27) {
        Object *o=by_handle(b,a[0]);
        if(!o||o->kind!=NATIVE_STRING||(!o->references&&!o->internal_references&&!has_owners(o))) {
            b->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
        }
        uint64_t n[3]={o->native,a[1],0};*status=native_call(b,code,n,sizeof(n));
        return *status?0:m->write(m->context,address+16,n+2,8);
    }
    if(!a[0]||(a[1]!=1&&a[1]!=4)){*status=INVALID_PARAMETER;return 0;}
    char copy[PC_JF_METAL_MAX_STRING_BYTES];size_t length=0;
    for(;length<sizeof(copy);length++) {
        if(a[0]>UINT64_MAX-length||!m->access(m->context,a[0]+length,1,PC_JF_METAL_READ)) {
            b->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
        }
        error=m->read(m->context,a[0]+length,copy+length,1);if(error)return error;
        if(!copy[length])break;
    }
    if(length==sizeof(copy)||spans_overlap(address,sizeof(a),a[0],length+1)) {*status=INVALID_PARAMETER;return 0;}
    if(!free_object(b)){*status=INSUFFICIENT_RESOURCES;return 0;}
    uint64_t n[3]={(uint64_t)(uintptr_t)copy,a[1],0};*status=native_call(b,code,n,sizeof(n));if(*status)return 0;
    Object *o=n[2]?by_native(b,n[2]):NULL;
    // An immutable +0 result already anchored to a live ancestor pool needs
    // no duplicate lease. Balance the provider's temporary +1 immediately.
    if(code==60&&o&&o->kind==NATIVE_STRING&&o->pool_handle) {
        b->stats.native_references++;*status=native_reference(b,1,n[2],1);
        if(*status){o->pending++;return 0;}
        Object *pool=by_handle(b,o->pool_handle);
        // One object can carry one pool lease in this bounded registry. Do
        // not lend a different thread a lease its owner can drain meanwhile.
        if(!pool||pool->pool_thread!=b->guest_thread){*status=NOT_IMPLEMENTED;return 0;}
        return m->write(m->context,address+16,&o->handle,8);
    }
    *status=register_immutable_result(b,n[2],NATIVE_STRING,&o);if(*status)return 0;
    uint64_t handle=o?o->handle:0;error=m->write(m->context,address+16,&handle,8);
    if(error){rollback_immutable_result(b,o);return error;}
    if(code==60&&o) {
        Object *pool=presentation_top_pool(b,b->guest_thread);
        if(pool){o->references--;o->internal_references++;o->pool_handle=pool->handle;}
    }
    return 0;
}
static int32_t device_string_call(PCJitFreeMetalBridge *b,uint32_t code,uint64_t address,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    size_t bytes=code==7?16:40,offset=code==7?8:32,out_bytes=code==7?8:4;
    StringArguments a={0};
    if(!address || address>UINT64_MAX-bytes ||
       !m->access(m->context,address,bytes,PC_JF_METAL_READ) ||
       !m->access(m->context,address+offset,out_bytes,PC_JF_METAL_WRITE)) {
        b->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    int32_t error=m->read(m->context,address,&a,bytes);if(error)return error;
    Object *owner=by_handle(b,a.string);
    if(!owner || (!owner->references && !owner->internal_references && !has_owners(owner)) ||
       owner->kind!=(code==7?DEVICE:NATIVE_STRING)) {
        b->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    if(code==7) {
        // Reserve rollback storage before the provider transfers a +1. Even
        // a failed native release must remain owned until terminal cleanup.
        Object *slot=free_object(b);
        if(!slot){*status=INSUFFICIENT_RESOURCES;return 0;}
        CountArguments n={owner->native,0};*status=native_call(b,7,&n,sizeof(n));if(*status)return 0;
        Object *o=NULL;uint32_t index=(uint32_t)(owner-b->objects);int new_anchor=0;
        if(n.result) {
            b->stats.native_references++;o=by_native(b,n.result);
            if(o) {
                *status=native_reference(b,1,n.result,1);
                if(*status){o->pending++;return 0;}
                if(o->kind!=NATIVE_STRING){*status=INVALID_HANDLE;return 0;}
            } else {
                o=slot;
                if(!initialize_object(b,o,n.result,NATIVE_STRING)) {
                    *status=native_reference(b,1,n.result,1);
                    if(*status && o){o->native=n.result;o->kind=NATIVE_STRING;o->pending=1;}
                    if(!*status)*status=INSUFFICIENT_RESOURCES;return 0;
                }
                o->lease=1;
            }
            uint64_t bit=UINT64_C(1)<<(index%64);
            new_anchor=!(o->owners[index/64]&bit);o->owners[index/64]|=bit;
        }
        uint64_t handle=o?o->handle:0;
        error=m->write(m->context,address+8,&handle,8);
        if(error && o && new_anchor) {
            o->owners[index/64]&=~(UINT64_C(1)<<(index%64));
            (void)retire_device_if_unused(b,o);
        }
        return error;
    }
    if(a.length>PC_JF_METAL_MAX_STRING_BYTES || (a.length && (!a.buffer ||
       a.buffer>UINT64_MAX-a.length || spans_overlap(address,40,a.buffer,(size_t)a.length)))) {
        *status=INVALID_PARAMETER;return 0;
    }
    if(a.length && !m->access(m->context,a.buffer,(size_t)a.length,PC_JF_METAL_READ|PC_JF_METAL_WRITE)) {
        b->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    uint8_t *copy=malloc(a.length?(size_t)a.length:1);
    if(!copy){*status=INSUFFICIENT_RESOURCES;return 0;}
    if(a.length)error=m->read(m->context,a.buffer,copy,(size_t)a.length);
    if(error){free(copy);return error;}
    StringArguments n={owner->native,(uint64_t)(uintptr_t)copy,a.length,a.encoding,0,0};
    *status=native_call(b,8,&n,sizeof(n));
    if(!*status && n.result>1)*status=UNSUCCESSFUL;
    if(!*status) {
        if(a.length)error=m->write(m->context,a.buffer,copy,(size_t)a.length);
        if(!error)error=m->write(m->context,address+32,&n.result,4);
    }
    free(copy);return error;
}
int32_t pc_jf_metal_call(PCJitFreeMetalBridge *bridge, uint64_t token, uint32_t code,
                        uint64_t arguments, size_t bytes,
                        const PCJitFreeMetalGuestMemory *memory, uint32_t *status) {
    if (!status) return -1;
    *status=INVALID_PARAMETER;
    if (!bridge || !memory || !memory->access || !memory->read || !memory->write) return -1;
    // The lifetime budget bounds the minimal diagnostic only. A DXMT renderer
    // issues a fixed number of calls every frame, so counting all past frames
    // would stop rendering permanently (frame ~96 of a 60 Hz loop); its live
    // state stays bounded by handles, references and byte budgets instead.
    if (!bridge->dxmt_queues && bridge->stats.total_calls>=PC_JF_METAL_MAX_GUEST_CALLS) {
        *status=INSUFFICIENT_RESOURCES; return 0;
    }
    if (bridge->stats.total_calls<UINT32_MAX) bridge->stats.total_calls++;
    if (token!=bridge->token) { bridge->stats.rejected_handles++; *status=INVALID_HANDLE; return 0; }
    size_t required=pc_jf_metal_argument_bytes(code);
    int device_property=is_device_property(code);
    int string_operation=code==7 || code==8 || code==27 || code==60 || code==61;
    int library_operation=code==114 || code==25 || code==26 || code==98;
    int compute_operation=code==29;
    int depth_stencil_operation=code==20;
    int render_pipeline_operation=code==34;
    int sampler_operation=code==19;
    int buffer_operation=code==18 || code==107;
    int event_operation=code>=15 && code<=17;
#ifdef PC_JF_METAL_GAME_RENDER
    event_operation=event_operation || code==102;
#endif
    int surface_operation=(code>=70 && code<=73) || code==101;
    int pool_operation=code==10;
    int presentation_operation=code==47 || code==48 || code==66 || code==67;
    if (!required || ((device_property || string_operation) && !bridge->device_properties) ||
        (library_operation && !bridge->library_loading) ||
        (compute_operation && !bridge->compute_pipelines) ||
        (depth_stencil_operation && !bridge->depth_stencil_states) ||
        (render_pipeline_operation && !bridge->render_pipelines) ||
        (sampler_operation && !bridge->sampler_states) ||
        (buffer_operation && !bridge->producer_buffers) ||
        (event_operation && !bridge->shared_events) ||
        (surface_operation && !bridge->surfaces.create) ||
        (pool_operation && !bridge->autorelease_pools && !bridge->presentation.next) ||
        (presentation_operation && !bridge->presentation.next) ||
        (code>4 && !device_property && !string_operation && !library_operation && !compute_operation && !depth_stencil_operation && !render_pipeline_operation && !sampler_operation && !buffer_operation && !event_operation && !surface_operation && !pool_operation && !bridge->command_submission) ||
        ((code==21 || code==22 || code==32 || code==33) && !bridge->clear_rendering)) {
#ifdef PC_JF_METAL_DIAGNOSTIC_TRACE
        fprintf(stderr,"[interpreted-metal-unsupported] %u\n",code);
#endif
        bridge->stats.rejected_codes++; *status=NOT_IMPLEMENTED; return 0;
    }
    if (bytes!=required) return 0;
    if(code==111)return os_version_call(bridge,arguments,memory,status);
    if(code==27||code==60||code==61)return factory_string_call(bridge,code,arguments,memory,status);
    if(string_operation)return device_string_call(bridge,code,arguments,memory,status);
    if(pool_operation || presentation_operation || (code==1 && presentation_is_pool(bridge,arguments,memory)))
        return presentation_call(bridge,code,arguments,memory,status);
#ifdef PC_JF_METAL_GAME_RENDER
    if(code==30)return game_blit_encoder(bridge,arguments,memory,status);
    if(code==90 || code==91)return command_log_call(bridge,code,arguments,memory,status);
    if(code==36)return game_blit_commands(bridge,arguments,memory,status);
    if(code==32) {
        // Preserve the independent one-pass clear/readback witness in copied
        // hosts. General passes use the full attachment/command validator.
        int diagnostic_clear=0;
        uint64_t a[3];PCJitFreeMetalRenderPassInfo pass;
        if(bridge->copied_buffers && arguments && arguments<=UINT64_MAX-sizeof(a) &&
           memory->access(memory->context,arguments,sizeof(a),PC_JF_METAL_READ) &&
           !memory->read(memory->context,arguments,a,sizeof(a)) && a[1] &&
           a[1]<=UINT64_MAX-sizeof(pass) && memory->access(memory->context,a[1],sizeof(pass),PC_JF_METAL_READ) &&
           !memory->read(memory->context,a[1],&pass,sizeof(pass))) {
            Object *t=by_handle(bridge,pass.colors[0].texture),*c=by_handle(bridge,a[0]);
            diagnostic_clear=t && c && c->kind==COMMAND_BUFFER && !c->render_state &&
                !t->created && clear_pass_valid(&pass,t);
        }
        if(!diagnostic_clear)return game_render_pass(bridge,arguments,memory,status);
    }
    if(code==38)return game_render_commands(bridge,arguments,memory,status);
#endif
#ifdef PC_JF_METAL_GAME_TEXTURES
    if(code==22)return buffer_texture_call(bridge,arguments,memory,status);
    if(code==23)return texture_view_call(bridge,arguments,memory,status);
#endif
    if(surface_operation)return surface_call(bridge,code,arguments,memory,status);
    if(library_operation)return library_call(bridge,code,arguments,memory,status);
    if(compute_operation)return compute_pipeline_call(bridge,arguments,memory,status);
    if(depth_stencil_operation)return depth_stencil_call(bridge,arguments,memory,status);
    if(render_pipeline_operation)return render_pipeline_call(bridge,arguments,memory,status);
    if(sampler_operation)return sampler_call(bridge,arguments,memory,status);
    if(code==107)return buffer_update_call(bridge,arguments,memory,status);
    if(buffer_operation)return producer_buffer_call(bridge,arguments,memory,status);
    if(event_operation)return shared_event_call(bridge,code,arguments,memory,status);
    int texture_dimension=code==40 || code==41;
    int has_output=(device_property && code!=87) || texture_dimension || code==2 || code==3 || code==4 || code==9 || code==11 || code==14 || code==21 || code==32;
    size_t output=code==4 ? 0 : required==16 ? 8 : 16;
    if (!arguments || arguments>UINT64_MAX-required ||
        !memory->access(memory->context,arguments,required,PC_JF_METAL_READ) ||
        (has_output && !memory->access(memory->context,arguments+output,8,PC_JF_METAL_WRITE))) {
        bridge->stats.rejected_pointers++; *status=ACCESS_VIOLATION; return 0;
    }
    ItemArguments packed={0};
    int32_t error=memory->read(memory->context,arguments,&packed,required);
    if (error) return error;
    Object *object=NULL;
    if (code!=4) {
        object=by_handle(bridge,packed.object);
        if (!object || (!object->references && !object->internal_references && !has_owners(object)) ||
            object->kind==WINDOW_VIEW ||
            object->kind==AUTORELEASE_POOL ||
            ((code==2 || code==3) && object->kind!=ARRAY) ||
            (device_property && object->kind!=DEVICE) ||
            (texture_dimension && object->kind!=TEXTURE) ||
            (code==9 && object->kind!=DEVICE) || (code==11 && object->kind!=QUEUE) ||
            (code==21 && object->kind!=DEVICE) || ((code==33 || code==86) && object->kind!=RENDER_ENCODER && object->kind!=BLIT_ENCODER) ||
            ((code==12 || code==13 || code==14 || code==32) && object->kind!=COMMAND_BUFFER)) {
            bridge->stats.rejected_handles++; *status=INVALID_HANDLE; return 0;
        }
    }
    if(code==86) {
        // Original generic_obj_obj_noret: both words are capabilities, not
        // guest pointers. Metal copies the optional NSString label itself.
        if(object->render_state!=1) { *status=INVALID_PARAMETER;return 0; }
        Object *label=packed.index?by_handle(bridge,packed.index):NULL;
        if(packed.index && (!label || label->kind!=NATIVE_STRING ||
            (!label->references && !label->internal_references && !has_owners(label)))) {
            bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
        }
        CountArguments native={object->native,label?label->native:0};
        *status=native_call(bridge,86,&native,sizeof(native));return 0;
    }
    if(texture_dimension) {
        // Original winemetal calls 40/41 use generic_obj_uint64_ret. Dimensions
        // are immutable and saved from each successful texture factory (or the
        // actual CAMetalDrawable texture). A pool-borrowed texture is also live.
        // Returning these values avoids an unnecessary native call per frame.
        uint64_t result=code==40 ? object->width : object->height;
        *status=SUCCESS;
        return memory->write(memory->context,arguments+8,&result,sizeof(result));
    }
    if(device_property) {
        if(code==87) {
            // Genuine generic_obj_uint64_noret: this is a device compilation
            // hint, not a query. The full uint64 boolean is checked and the
            // readable guest input is never treated as an output slot.
            if(packed.index>1)return 0;
            CountArguments native={object->native,packed.index};
            *status=native_call(bridge,87,&native,sizeof(native));
            if(!*status)bridge->stats.compiler_hint_calls++;
            return 0;
        }
        // The genuine wrapper widens a uint32 GPU family / uint8 sample count
        // to uint64. Reject out-of-domain words instead of truncating a forged
        // pointer into a selector argument. Unsupported legitimate values are
        // answered by Metal itself, including false sample-count support.
        if(code==24) {
            PCJitFreeMetalTextureInfo t={.pixel_format=(uint32_t)packed.index,.width=1,.height=1,.depth=1,.array_length=1,.layout=0x01010102};
            if(packed.index>UINT32_MAX || !pc_jf_metal_texture_payload_bytes(&t))return 0;
        }
        if((code==49 && packed.index>UINT32_MAX) || (code==51 && packed.index>UINT8_MAX)) return 0;
        uint64_t result=0;
        if(required==24) {
            ItemArguments native={object->native,packed.index,0};
            *status=native_call(bridge,code,&native,sizeof(native));result=native.result;
        } else {
            CountArguments native={object->native,0};
            *status=native_call(bridge,code,&native,sizeof(native));result=native.result;
        }
        if(*status)return 0;
        if((code>=49 && code<=52) && result>1) { *status=UNSUCCESSFUL;return 0; }
        return memory->write(memory->context,arguments+output,&result,8);
    }
    if (code==0) {
        if (object->references>=PC_JF_METAL_MAX_REFERENCES) { record_reference_failure(bridge,object);*status=INSUFFICIENT_RESOURCES; return 0; }
        *status=native_reference(bridge,0,object->native,0);
        if (!*status) { object->references++; bridge->stats.retain_calls++; }
        return 0;
    }
    if (code==1) {
        if (!object->references) { bridge->stats.rejected_handles++; *status=INVALID_HANDLE; return 0; }
        if((object->kind==RENDER_ENCODER || object->kind==BLIT_ENCODER) && object->render_state!=2) { *status=INVALID_PARAMETER;return 0; }
        *status=release_owned(bridge,object,0);
        if (!*status) bridge->stats.release_calls++;
        return 0;
    }
    if(code==21 || code==32) {
        size_t descriptor_bytes=code==21 ? sizeof(PCJitFreeMetalTextureInfo) : sizeof(PCJitFreeMetalRenderPassInfo);
        if(!packed.index || packed.index>UINT64_MAX-descriptor_bytes ||
           !memory->access(memory->context,packed.index,descriptor_bytes,PC_JF_METAL_READ) ||
           (code==21 && !memory->access(memory->context,packed.index+36,12,PC_JF_METAL_WRITE))) {
            bridge->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
        }
        if(spans_overlap(packed.index,descriptor_bytes,arguments,required)) { *status=INVALID_PARAMETER;return 0; }
        Object *slot=free_object(bridge);
        if(!slot) { *status=INSUFFICIENT_RESOURCES;return 0; }
        if(code==21) {
            PCJitFreeMetalTextureInfo info;
            error=memory->read(memory->context,packed.index,&info,sizeof(info));
            if(error)return error;
            uint64_t payload=0;int clear=clear_texture_valid(&info);
#ifdef PC_JF_METAL_GAME_TEXTURES
            // These are padding/output fields, not descriptor inputs. The
            // pinned WMT caller leaves reserved and gpu_resource_id undefined.
            // No guest Mach port is ever forwarded to native newTexture.
            info.reserved=0;info.mach_port=0;info.gpu_resource_id=0;
            payload=pc_jf_metal_texture_payload_bytes(&info);
            if(!payload) { *status=INVALID_PARAMETER;return 0; }
            if(payload>512ULL*1024*1024-bridge->texture_bytes) { *status=INSUFFICIENT_RESOURCES;return 0; }
#else
            if(!clear) { *status=INVALID_PARAMETER;return 0; }
#endif
            info.gpu_resource_id=0;
            ItemArguments native={object->native,(uint64_t)(uintptr_t)&info,0};
            *status=native_call(bridge,21,&native,sizeof(native));
            if(*status)return 0;
            if(!native.result) { *status=UNSUCCESSFUL;return 0; }
            bridge->stats.texture_create_calls++;
            Object *created=NULL;
            *status=register_factory_result(bridge,slot,native.result,TEXTURE,&created);
            if(*status)return 0;
            created->width=info.width;created->height=info.height;created->device_identity=object->native;
            created->clear_texture=clear;created->texture_bytes=payload;bridge->texture_bytes+=payload;
            created->texture_info=info;
            // Only original documented scalar output fields cross back.
            // The retained texture is published last so a failed copy rolls
            // back native ownership without exposing a usable guest identity.
            error=memory->write(memory->context,packed.index+36,&info.mach_port,4);
            if(!error)error=memory->write(memory->context,packed.index+40,&info.gpu_resource_id,8);
            if(!error)error=memory->write(memory->context,arguments+16,&created->handle,8);
            if(error) { (void)release_owned(bridge,created,1);hide_object(bridge,created); }
            return error;
        }
        PCJitFreeMetalRenderPassInfo info;
        error=memory->read(memory->context,packed.index,&info,sizeof(info));
        if(error)return error;
        Object *texture=by_handle(bridge,info.colors[0].texture);
        if(!texture || texture->kind!=TEXTURE || !texture->references ||
           texture->device_identity!=object->device_identity) {
            bridge->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
        }
        if(object->commit_state || object->render_state || texture->created || !clear_pass_valid(&info,texture)) {
            *status=INVALID_PARAMETER;return 0;
        }
        if(!initialize_object(bridge,slot,0,RENDER_ENCODER)) { *status=INSUFFICIENT_RESOURCES;return 0; }
        uint64_t parent_lease=0,texture_lease=0;
        *status=retain_dependency(bridge,object);
        if(!*status) { parent_lease=object->handle;*status=retain_dependency(bridge,texture); }
        if(!*status)texture_lease=texture->handle;
        if(*status) {
            (void)release_dependency(bridge,&parent_lease);retire_object(bridge,slot);return 0;
        }
        info.colors[0].texture=texture->native;
        ItemArguments native={object->native,(uint64_t)(uintptr_t)&info,0};
        // A failing provider may have begun native encoding before reporting
        // an exception. Consume this single-use command and texture before
        // dispatch; only a fully published encoder enables end/commit.
        object->render_state=3;texture->created=1;
        *status=native_call(bridge,32,&native,sizeof(native));
        if(*status || !native.result) {
            if(!*status)*status=UNSUCCESSFUL;
            (void)release_dependency(bridge,&texture_lease);
            (void)release_dependency(bridge,&parent_lease);retire_object(bridge,slot);return 0;
        }
        Object *existing=by_native(bridge,native.result);
        bridge->stats.native_references++;
        if(existing) {
            // A native factory identity collision is terminal for this pass.
            // End the new lease before releasing it; never revive old handles.
            uint64_t encoder_native=native.result;
            bridge->stats.cleanup_count++;
            if(native_call(bridge,33,&encoder_native,8))bridge->stats.cleanup_failures++;
            if(native_reference(bridge,1,native.result,1)) {
                slot->native=native.result;slot->pending=1;slot->render_state=2;hide_object(bridge,slot);
            } else retire_object(bridge,slot);
            (void)release_dependency(bridge,&texture_lease);
            (void)release_dependency(bridge,&parent_lease);*status=UNSUCCESSFUL;return 0;
        }
        slot->native=native.result;slot->references=1;slot->render_state=1;slot->parent_handle=parent_lease;
        slot->device_identity=object->device_identity;slot->width=texture->width;slot->height=texture->height;slot->count=1;
        object->clear_texture_handle=texture_lease;object->render_state=1;texture->created=1;
        bridge->stats.render_encoder_calls++;
        error=memory->write(memory->context,arguments+16,&slot->handle,8);
        if(error) {
            (void)end_render_encoder(bridge,slot,1);
            object->render_state=3;
            (void)release_dependency(bridge,&object->clear_texture_handle);
            (void)release_owned(bridge,slot,1);hide_object(bridge,slot);
        } else if(bridge->autorelease_pools) presentation_pool_lease(bridge,slot);
        return error;
    }
    if(code==33) { *status=end_render_encoder(bridge,object,0);return 0; }
    if (code==3) {
        CountArguments native={object->native,0};
        *status=native_call(bridge,3,&native,sizeof(native));
        if (*status) return 0;
        object->count=native.result; bridge->stats.array_count_calls++;
        return memory->write(memory->context,arguments+8,&native.result,8);
    }
    if (code==4) {
        // Reserve capacity before touching native ownership. Deduplication can
        // reuse a live handle, but a full table is conservatively rejected.
        Object *slot=free_object(bridge);
        if (!slot) { *status=INSUFFICIENT_RESOURCES; return 0; }
        CopyArguments native={0};
        *status=native_call(bridge,4,&native,sizeof(native));
        if (*status) return 0;
        bridge->stats.copy_calls++;
        if (!native.result) { *status=UNSUCCESSFUL; return 0; }
        bridge->stats.native_references++;
        object=by_native(bridge,native.result);
        if (object && (object->kind!=ARRAY || object->references>=PC_JF_METAL_MAX_REFERENCES)) {
            if(object->kind==ARRAY)record_reference_failure(bridge,object);
            if (native_reference(bridge,1,native.result,1)) object->pending++;
            *status=INSUFFICIENT_RESOURCES; return 0;
        }
        if (!object) {
            if (!initialize_object(bridge,slot,native.result,ARRAY)) {
                if (native_reference(bridge,1,native.result,1)) {
                    // Even an exhausted opaque-ID namespace must preserve
                    // ownership for deterministic terminal cleanup.
                    slot->native=native.result; slot->kind=ARRAY; slot->pending=1;
                }
                *status=INSUFFICIENT_RESOURCES; return 0;
            }
            object=slot; object->references=1;
            CountArguments count={native.result,0};
            *status=native_call(bridge,3,&count,sizeof(count));
            if (*status) {
                // Keep the owned reference discoverable by destroy if the
                // provider itself fails its rollback release.
                (void)release_owned(bridge,object,1); return 0;
            }
            object->count=count.result;
        } else object->references++;
        error=memory->write(memory->context,arguments,&object->handle,8);
        if (error) (void)release_owned(bridge,object,1);
        return error;
    }
    if (code==9 || code==11) {
        uint32_t maximum=bridge->dxmt_queues ? PC_JF_METAL_DXMT_COMMAND_BUFFERS : PC_JF_METAL_MAX_COMMAND_BUFFERS;
        if ((code==9 && (!packed.index || packed.index>maximum)) ||
            (code==11 && !bridge->dxmt_queues && object->created>=object->count)) {
            bridge->stats.queue_budget_failures++; *status=INSUFFICIENT_RESOURCES; return 0;
        }
        Object *slot=free_object(bridge);
        if (!slot) { *status=INSUFFICIENT_RESOURCES; return 0; }
        uint64_t returned=0;
        if (code==9) {
            ItemArguments native={object->native,packed.index,0};
            *status=native_call(bridge,9,&native,sizeof(native));
            returned=native.result;
        } else {
            CountArguments native={object->native,0};
            *status=native_call(bridge,11,&native,sizeof(native));
            returned=native.result;
        }
        if (*status) return 0;
        if (!returned) { *status=UNSUCCESSFUL; return 0; }
        if (code==9) bridge->stats.queue_create_calls++;
        else {
            // The minimal diagnostic keeps a lifetime allocation budget. A
            // DXMT queue is long-lived: its native commandBuffer factory owns
            // the in-flight bound and reuses capacity after GPU completion.
            // Counting all past frames against that bound stops rendering
            // permanently after 32 buffers. Do not emulate GPU completion here.
            object->created++; bridge->stats.command_buffer_calls++;
        }
        Object *created=NULL;
        *status=register_factory_result(bridge,slot,returned,code==9 ? QUEUE : COMMAND_BUFFER,&created);
        if (*status) return 0;
        if (code==9) { created->count=packed.index;created->device_identity=object->native; }
        else created->device_identity=object->device_identity;
        error=memory->write(memory->context,arguments+output,&created->handle,8);
        if (error) {
            (void)release_owned(bridge,created,1);
            // A failed rollback must remain terminally owned, but no guessed
            // unpublished guest identity may access it after the output fault.
            hide_object(bridge,created);
        } else if (code==11 && (bridge->dxmt_queues || bridge->autorelease_pools)) presentation_pool_lease(bridge,created);
        return error;
    }
    if (code==12) {
        if (object->commit_state || object->render_state==1 || object->render_state==3) { *status=INVALID_PARAMETER; return 0; }
        error=prepare_writebacks(bridge,object,memory,status);if(error || *status)return error;
        error=upload_producer_buffers(bridge,object->device_identity,memory,status);
        if(error || *status)return error;
        // Consume the commit opportunity even if the provider fails after
        // beginning submission. A retry must never enter native commit twice.
        object->commit_state=2;
        uint64_t native=object->native;
        *status=native_call(bridge,12,&native,8);
        if (!*status) { object->commit_state=1; bridge->stats.commit_calls++; }
        return 0;
    }
    if (code==13) {
        if(object->commit_state!=1) { *status=INVALID_PARAMETER;return 0; }
        uint64_t native=object->native;*status=native_call(bridge,13,&native,8);
        if(*status || !object->writeback_count)return 0;
        CountArguments query={native,0};*status=native_call(bridge,14,&query,sizeof(query));if(*status)return 0;
        if(query.result!=4){*status=UNSUCCESSFUL;return 0;}
        return publish_writebacks(bridge,object,memory,status);
    }
    if (code==14) {
        if (object->commit_state!=1) { *status=INVALID_PARAMETER; return 0; }
        if (object->polls>=PC_JF_METAL_MAX_STATUS_POLLS) {
            bridge->stats.queue_budget_failures++; *status=INSUFFICIENT_RESOURCES; return 0;
        }
        object->polls++;
        CountArguments native={object->native,0};
        *status=native_call(bridge,14,&native,sizeof(native));
        if (*status) return 0;
        if (native.result>5) { *status=UNSUCCESSFUL; return 0; }
        bridge->stats.status_calls++;
        bridge->stats.last_command_buffer_status=(uint32_t)native.result;
        if(native.result==4){error=publish_writebacks(bridge,object,memory,status);if(error || *status)return error;}
        if(native.result==4)capture_completed_clear(bridge,object);
        else if(native.result==5 && object->clear_texture_handle) {
            object->readback_done=1;(void)release_dependency(bridge,&object->clear_texture_handle);
        }
        return memory->write(memory->context,arguments+8,&native.result,8);
    }
    // The only remaining opcode is array_object. Check the immutable array
    // bound before provider Objective-C indexing; never let an arbitrary guest
    // index become an uncaught native objectAtIndex exception.
    if (packed.index>=object->count) { *status=INVALID_PARAMETER; return 0; }
    Object *slot=free_object(bridge);
    if (!slot) { *status=INSUFFICIENT_RESOURCES; return 0; }
    ItemArguments native={object->native,packed.index,0};
    *status=native_call(bridge,2,&native,sizeof(native));
    if (*status) return 0;
    bridge->stats.array_item_calls++;
    if (!native.result) { *status=UNSUCCESSFUL; return 0; }
    Object *device=by_native(bridge,native.result);
    if (device && device->kind!=DEVICE) { *status=UNSUCCESSFUL; return 0; }
    if (!device) {
        *status=native_reference(bridge,0,native.result,0);
        if (*status) return 0;
        if (!initialize_object(bridge,slot,native.result,DEVICE)) {
            if (native_reference(bridge,1,native.result,1)) {
                slot->native=native.result; slot->kind=DEVICE; slot->pending=1;
            }
            *status=INSUFFICIENT_RESOURCES; return 0;
        }
        device=slot; device->lease=1;
    }
    uint32_t owner=(uint32_t)(object-bridge->objects);
    uint64_t bit=UINT64_C(1)<<(owner%64);
    int prior=(device->owners[owner/64]&bit)!=0;
    device->owners[owner/64]|=bit;
    error=memory->write(memory->context,arguments+16,&device->handle,8);
    if (error && !prior) {
        device->owners[owner/64]&=~bit;
        (void)retire_device_if_unused(bridge,device);
    }
    return error;
}
void pc_jf_metal_stats(const PCJitFreeMetalBridge *bridge, PCJitFreeMetalStats *stats) {
    if (!stats) return;
    if (bridge) *stats=bridge->stats;
    else memset(stats,0,sizeof(*stats));
}
void pc_jf_metal_destroy(PCJitFreeMetalBridge *bridge, PCJitFreeMetalStats *stats) {
    if (!bridge) { if (stats) memset(stats,0,sizeof(*stats)); return; }
    // A failed detach must preserve the provider and native storage. The
    // process owner can retry detach before destroying its address space.
    if(pc_jf_metal_detach_shared_memory(bridge)) {
        bridge->stats.cleanup_failures++;
        if(stats)*stats=bridge->stats;
        return;
    }
    for(unsigned i=0;i<bridge->limit;i++)if(bridge->objects[i].kind==AUTORELEASE_POOL)
        (void)pc_jf_metal_drain_thread(bridge,bridge->objects[i].pool_thread);
    // Device leases make this order safe irrespective of parent array indices.
    // Each failure receives a bounded attempt; outstanding references remain
    // counted even though a terminal provider failure prevents their release.
    static const uint32_t order[]={RENDER_ENCODER,BLIT_ENCODER,COMMAND_BUFFER,QUEUE,TEXTURE,DRAWABLE,SAMPLER,BUFFER,SHARED_EVENT,DEPTH_STENCIL,RENDER_PIPELINE,COMPUTE_PIPELINE,FUNCTION,LIBRARY,NATIVE_ERROR,LOG_CONTAINER,NATIVE_STRING,DISPATCH_DATA,WINDOW_VIEW,WINDOW_LAYER,DEVICE,ARRAY};
    for (size_t step=0;step<sizeof(order)/sizeof(order[0]);step++) for (uint32_t i=0;i<bridge->limit;i++) {
        Object *object=&bridge->objects[i];
        if (object->kind!=order[step]) continue;
        if(object->kind==WINDOW_VIEW && object->render_state) {
            bridge->stats.native_calls++;
            uint32_t detached=(uint32_t)bridge->surfaces.detach(bridge->surfaces.context,object->native);
            if(detached) { bridge->stats.cleanup_failures++;bridge->stats.provider_failures++; }
            else bridge->stats.window_surface_detach_calls++;
        }
        if((object->kind==RENDER_ENCODER || object->kind==BLIT_ENCODER) && object->render_state==1)
            (void)end_render_encoder(bridge,object,1);
        for (uint32_t j=0;j<object->references;j++)
            (void)native_reference(bridge,1,object->native,1);
        for (uint32_t j=0;j<object->pending;j++)
            (void)native_reference(bridge,1,object->native,1);
        for (uint32_t j=0;j<object->internal_references;j++)
            (void)native_reference(bridge,1,object->native,1);
        if (object->lease) (void)native_reference(bridge,1,object->native,1);
        for(unsigned wi=0;wi<object->writeback_count;wi++)free(object->writebacks[wi].baseline);
        retire_object(bridge,object);
    }
    if(!bridge->stats.native_references)bridge->stats.library_data_bytes=0;
    if (stats) *stats=bridge->stats;
    free(bridge->snapshot_rgba);
    free(bridge->objects);
    free(bridge);
}

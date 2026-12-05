// SPDX-License-Identifier: GPL-2.0-or-later
// Mac-only qualification provider using real public Foundation/Metal APIs.
// iOS uses the existing signed DXMT Unix table, not this test adapter.
#include "JitFreeMetalBridge.h"
#include <string.h>
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <dispatch/dispatch.h>

typedef struct { uint64_t object, result; } Count;
typedef struct { uint64_t object, index, result; } Item;
typedef struct { uint64_t device, data, error, library; } Library;
typedef struct { uint64_t function, archives, serialization_archive;
    uint8_t archive_count, fail_miss, padding, tg_multiple; uint32_t immutable_buffers; } ComputeInfo;
typedef struct { uint8_t enabled, pass, fail, depth_fail, compare, write_mask, read_mask; } StencilFace;
typedef struct { uint8_t compare, write; StencilFace front, back; } DepthInfo;
typedef struct {
    uint32_t pixel_format;
    uint8_t rgb_blend_operation,alpha_blend_operation,src_rgb_blend_factor,dst_rgb_blend_factor;
    uint8_t src_alpha_blend_factor,dst_alpha_blend_factor,write_mask,blending_enabled;
} ColorBlend;
typedef struct {
    ColorBlend colors[8];
    uint8_t alpha_to_coverage_enabled,logic_operation_enabled,logic_operation,rasterization_enabled;
    uint8_t raster_sample_count,padding0[3];
    uint32_t depth_pixel_format,stencil_pixel_format;
    uint64_t vertex_function,fragment_function;
    uint32_t immutable_vertex_buffers,immutable_fragment_buffers,input_primitive_topology;
    uint8_t tessellation_partition_mode,max_tessellation_factor,tessellation_output_winding_order,tessellation_factor_step;
    uint64_t binary_archive_for_serialization,binary_archives_for_lookup;
    uint8_t num_binary_archives_for_lookup,fail_on_binary_archive_miss,padding1[6];
} RenderInfo;
_Static_assert(sizeof(Item)==24, "data/function ABI");
_Static_assert(sizeof(Library)==32, "library ABI");
_Static_assert(sizeof(ComputeInfo)==32 && offsetof(ComputeInfo,immutable_buffers)==28, "compute descriptor ABI");
_Static_assert(offsetof(Library,error)==16, "library error ABI");
_Static_assert(offsetof(Library,library)==24, "library output ABI");
_Static_assert(sizeof(DepthInfo)==16 && offsetof(DepthInfo,back)==9, "independent depth stencil ABI");
_Static_assert(sizeof(ColorBlend)==12 && sizeof(RenderInfo)==168 &&
    offsetof(RenderInfo,vertex_function)==112 && offsetof(RenderInfo,binary_archive_for_serialization)==144,
    "independent render pipeline ABI");
static int32_t call(void *context,uint32_t code,void *arguments,size_t bytes) {
    (void)context;
    if (!arguments || bytes!=pc_jf_metal_argument_bytes(code)) return (int32_t)0xc000000d;
    @autoreleasepool {
        @try {
            switch(code) {
            case 0: [(id)(uintptr_t)*(uint64_t *)arguments retain]; break;
            case 1: [(id)(uintptr_t)*(uint64_t *)arguments release]; break;
            case 2: {
                Item *p=arguments;
                p->result=(uint64_t)(uintptr_t)[(NSArray *)(uintptr_t)p->object objectAtIndex:p->index];
                break;
            }
            case 3: {
                Count *p=arguments;
                p->result=[(NSArray *)(uintptr_t)p->object count];
                break;
            }
            case 4: *(uint64_t *)arguments=(uint64_t)(uintptr_t)MTLCopyAllDevices(); break;
            case 5: case 6: case 50: case 52: case 125: {
                Count *p=arguments;
                id<MTLDevice> device=(id<MTLDevice>)(uintptr_t)p->object;
                switch(code) {
                case 5:p->result=device.recommendedMaxWorkingSetSize;break;
                case 6:p->result=device.currentAllocatedSize;break;
                case 50:p->result=device.supportsBCTextureCompression ? 1 : 0;break;
                case 52:p->result=device.hasUnifiedMemory ? 1 : 0;break;
                default:p->result=device.registryID;break;
                }
                break;
            }
            case 49: case 51: {
                Item *p=arguments;
                id<MTLDevice> device=(id<MTLDevice>)(uintptr_t)p->object;
                p->result=(code==49 ? [device supportsFamily:(MTLGPUFamily)p->index] :
                    [device supportsTextureSampleCount:(NSUInteger)p->index]) ? 1 : 0;
                break;
            }
            case 9: {
                Item *p=arguments;
                p->result=(uint64_t)(uintptr_t)[(id<MTLDevice>)(uintptr_t)p->object newCommandQueueWithMaxCommandBufferCount:p->index];
                break;
            }
            case 11: {
                Count *p=arguments;
                // Transfer a real +1 reference before this call's pool drains.
                p->result=(uint64_t)(uintptr_t)[[(id<MTLCommandQueue>)(uintptr_t)p->object commandBuffer] retain];
                break;
            }
            case 12: [(id<MTLCommandBuffer>)(uintptr_t)*(uint64_t *)arguments commit]; break;
            case 14: {
                Count *p=arguments;
                p->result=[(id<MTLCommandBuffer>)(uintptr_t)p->object status];
                break;
            }
            case 20: {
                Item *p=arguments;p->result=0;
                if(!p->object || !p->index)return (int32_t)0xc000000d;
                const DepthInfo *info=(const void *)(uintptr_t)p->index;
                MTLDepthStencilDescriptor *descriptor=[[MTLDepthStencilDescriptor alloc] init];
                @try {
                    descriptor.depthCompareFunction=(MTLCompareFunction)info->compare;
                    descriptor.depthWriteEnabled=info->write!=0;
                    const StencilFace *faces[2]={&info->front,&info->back};
                    MTLStencilDescriptor *native_faces[2]={descriptor.frontFaceStencil,descriptor.backFaceStencil};
                    for(unsigned i=0;i<2;i++)if(faces[i]->enabled) {
                        native_faces[i].depthStencilPassOperation=(MTLStencilOperation)faces[i]->pass;
                        native_faces[i].stencilFailureOperation=(MTLStencilOperation)faces[i]->fail;
                        native_faces[i].depthFailureOperation=(MTLStencilOperation)faces[i]->depth_fail;
                        native_faces[i].stencilCompareFunction=(MTLCompareFunction)faces[i]->compare;
                        native_faces[i].writeMask=faces[i]->write_mask;
                        native_faces[i].readMask=faces[i]->read_mask;
                    }
                    p->result=(uint64_t)(uintptr_t)[(id<MTLDevice>)(uintptr_t)p->object
                        newDepthStencilStateWithDescriptor:descriptor];
                } @finally {
                    [descriptor release];
                }
                break;
            }
            case 21: {
                Item *p=arguments;
                PCJitFreeMetalTextureInfo *info=(void *)(uintptr_t)p->index;
                MTLTextureDescriptor *descriptor=[[MTLTextureDescriptor alloc] init];
                descriptor.pixelFormat=(MTLPixelFormat)info->pixel_format;
                descriptor.width=info->width;descriptor.height=info->height;descriptor.depth=info->depth;
                descriptor.arrayLength=info->array_length;
                descriptor.textureType=(MTLTextureType)(info->layout&0xff);
                descriptor.mipmapLevelCount=(info->layout>>8)&0xff;
                descriptor.sampleCount=(info->layout>>16)&0xff;
                descriptor.usage=(MTLTextureUsage)(info->layout>>24);
                descriptor.resourceOptions=(MTLResourceOptions)info->options;
                id<MTLTexture> texture=[(id<MTLDevice>)(uintptr_t)p->object newTextureWithDescriptor:descriptor];
                p->result=(uint64_t)(uintptr_t)texture;
                info->mach_port=0;info->gpu_resource_id=0;
                if(@available(macOS 13.0,*))info->gpu_resource_id=texture.gpuResourceID._impl;
                [descriptor release];break;
            }
            case 25: {
                Library *p=arguments;
                p->error=0;p->library=0;
                if(!p->device || !p->data)return (int32_t)0xc000000d;
                NSError *error=nil;
                id<MTLLibrary> library=[(id<MTLDevice>)(uintptr_t)p->device
                    newLibraryWithData:(dispatch_data_t)(uintptr_t)p->data error:&error];
                // newLibrary transfers its original +1. NSError is borrowed;
                // capture a separate +1 before this native pool drains.
                p->library=(uint64_t)(uintptr_t)library;
                p->error=(uint64_t)(uintptr_t)[error retain];
                break;
            }
            case 26: {
                Item *p=arguments;
                p->result=0;
                if(!p->object || !p->index)return (int32_t)0xc000000d;
                const char *bytes=(const char *)(uintptr_t)p->index;
                size_t length=strnlen(bytes,1024);
                if(!length || length>=1024)return (int32_t)0xc000000d;
                NSString *name=[[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding];
                if(!name)return (int32_t)0xc000000d;
                id<MTLFunction> function=nil;
                @try {
                    // Repeated requests may return the same native identity;
                    // every newFunction result still transfers its own +1.
                    function=[(id<MTLLibrary>)(uintptr_t)p->object newFunctionWithName:name];
                } @finally {
                    [name release];
                }
                p->result=(uint64_t)(uintptr_t)function;
                break;
            }
            case 29: {
                Library *p=arguments; // Four words: device, descriptor, error, PSO.
                p->error=0;p->library=0;
                if(!p->device || !p->data)return (int32_t)0xc000000d;
                const ComputeInfo *info=(const void *)(uintptr_t)p->data;
                if(!info->function || info->archives || info->serialization_archive || info->archive_count ||
                   info->fail_miss || info->padding || info->tg_multiple>1 || (info->immutable_buffers&0x80000000U))
                    return (int32_t)0xc000000d;
                MTLComputePipelineDescriptor *descriptor=[[MTLComputePipelineDescriptor alloc] init];
                @try {
                    descriptor.computeFunction=(id<MTLFunction>)(uintptr_t)info->function;
                    descriptor.threadGroupSizeIsMultipleOfThreadExecutionWidth=info->tg_multiple!=0;
                    for(unsigned i=0;i<31;i++)if(info->immutable_buffers&(1U<<i))
                        descriptor.buffers[i].mutability=MTLMutabilityImmutable;
                    NSError *error=nil;
                    id<MTLComputePipelineState> pipeline=[(id<MTLDevice>)(uintptr_t)p->device
                        newComputePipelineStateWithDescriptor:descriptor options:MTLPipelineOptionNone
                        reflection:nil error:&error];
                    p->library=(uint64_t)(uintptr_t)pipeline; // Factory's owned +1.
                    p->error=(uint64_t)(uintptr_t)[error retain];
                } @finally {
                    [descriptor release];
                }
                break;
            }
            case 34: {
                Library *p=arguments;p->error=0;p->library=0;
                if(!p->device || !p->data)return (int32_t)0xc000000d;
                const RenderInfo *info=(const void *)(uintptr_t)p->data;
                if(info->logic_operation_enabled || info->binary_archive_for_serialization ||
                   info->binary_archives_for_lookup || info->num_binary_archives_for_lookup ||
                   info->fail_on_binary_archive_miss)return (int32_t)0xc000000d;
                MTLRenderPipelineDescriptor *descriptor=[[MTLRenderPipelineDescriptor alloc] init];
                @try {
                    for(unsigned i=0;i<8;i++) {
                        const ColorBlend *color=&info->colors[i];
                        MTLRenderPipelineColorAttachmentDescriptor *attachment=descriptor.colorAttachments[i];
                        attachment.pixelFormat=(MTLPixelFormat)color->pixel_format;
                        attachment.blendingEnabled=color->blending_enabled!=0;
                        attachment.writeMask=(MTLColorWriteMask)color->write_mask;
                        attachment.rgbBlendOperation=(MTLBlendOperation)color->rgb_blend_operation;
                        attachment.alphaBlendOperation=(MTLBlendOperation)color->alpha_blend_operation;
                        attachment.sourceRGBBlendFactor=(MTLBlendFactor)color->src_rgb_blend_factor;
                        attachment.destinationRGBBlendFactor=(MTLBlendFactor)color->dst_rgb_blend_factor;
                        attachment.sourceAlphaBlendFactor=(MTLBlendFactor)color->src_alpha_blend_factor;
                        attachment.destinationAlphaBlendFactor=(MTLBlendFactor)color->dst_alpha_blend_factor;
                    }
                    for(unsigned i=0;i<31;i++) {
                        if(info->immutable_vertex_buffers&(1U<<i))descriptor.vertexBuffers[i].mutability=MTLMutabilityImmutable;
                        if(info->immutable_fragment_buffers&(1U<<i))descriptor.fragmentBuffers[i].mutability=MTLMutabilityImmutable;
                    }
                    descriptor.vertexFunction=(id<MTLFunction>)(uintptr_t)info->vertex_function;
                    descriptor.fragmentFunction=(id<MTLFunction>)(uintptr_t)info->fragment_function;
                    descriptor.depthAttachmentPixelFormat=(MTLPixelFormat)info->depth_pixel_format;
                    descriptor.stencilAttachmentPixelFormat=(MTLPixelFormat)info->stencil_pixel_format;
                    descriptor.alphaToCoverageEnabled=info->alpha_to_coverage_enabled!=0;
                    descriptor.rasterizationEnabled=info->rasterization_enabled!=0;
                    descriptor.rasterSampleCount=info->raster_sample_count;
                    descriptor.inputPrimitiveTopology=(MTLPrimitiveTopologyClass)info->input_primitive_topology;
                    descriptor.tessellationPartitionMode=(MTLTessellationPartitionMode)info->tessellation_partition_mode;
                    descriptor.maxTessellationFactor=info->max_tessellation_factor;
                    descriptor.tessellationOutputWindingOrder=(MTLWinding)info->tessellation_output_winding_order;
                    descriptor.tessellationFactorStepFunction=(MTLTessellationFactorStepFunction)info->tessellation_factor_step;
                    NSError *error=nil;
                    id<MTLRenderPipelineState> pipeline=[(id<MTLDevice>)(uintptr_t)p->device
                        newRenderPipelineStateWithDescriptor:descriptor options:MTLPipelineOptionNone reflection:nil error:&error];
                    p->library=(uint64_t)(uintptr_t)pipeline;
                    p->error=(uint64_t)(uintptr_t)[error retain];
                } @finally { [descriptor release]; }
                break;
            }
            case 32: {
                Item *p=arguments;
                const PCJitFreeMetalRenderPassInfo *info=(const void *)(uintptr_t)p->index;
                MTLRenderPassDescriptor *descriptor=[[MTLRenderPassDescriptor alloc] init];
                for(unsigned i=0;i<8;i++) {
                    const PCJitFreeMetalColorAttachmentInfo *color=&info->colors[i];
                    MTLRenderPassColorAttachmentDescriptor *attachment=descriptor.colorAttachments[i];
                    attachment.texture=(id<MTLTexture>)(uintptr_t)color->texture;
                    attachment.loadAction=(MTLLoadAction)color->load_action;
                    attachment.storeAction=(MTLStoreAction)color->store_action;
                    attachment.level=color->level;attachment.slice=color->slice;attachment.depthPlane=color->depth_plane;
                    attachment.clearColor=MTLClearColorMake(color->clear_color[0],color->clear_color[1],
                        color->clear_color[2],color->clear_color[3]);
                }
                descriptor.defaultRasterSampleCount=info->default_raster_sample_count;
                descriptor.renderTargetArrayLength=info->render_target_array_length;
                descriptor.renderTargetHeight=info->render_target_height;
                descriptor.renderTargetWidth=info->render_target_width;
                p->result=(uint64_t)(uintptr_t)[[(id<MTLCommandBuffer>)(uintptr_t)p->object
                    renderCommandEncoderWithDescriptor:descriptor] retain];
                [descriptor release];break;
            }
            case 33: [(id<MTLCommandEncoder>)(uintptr_t)*(uint64_t *)arguments endEncoding];break;
            case 114: {
                Item *p=arguments;
                p->result=0;
                if(!p->object || !p->index || p->index>UINT64_C(16)*1024*1024)
                    return (int32_t)0xc000000d;
                // The bridge passes a checked native snapshot. DEFAULT copies
                // it, so the returned +1 never depends on guest/snapshot life.
                dispatch_data_t data=dispatch_data_create((const void *)(uintptr_t)p->object,
                    (size_t)p->index,NULL,DISPATCH_DATA_DESTRUCTOR_DEFAULT);
                if(!data)return (int32_t)0xc000009a;
                p->result=(uint64_t)(uintptr_t)data;
                break;
            }
            default: return (int32_t)0xc0000002;
            }
            return 0;
        } @catch(NSException *exception) {
            (void)exception;
            return (int32_t)0xc0000001;
        }
    }
}
static int32_t read_texture(void *context,uint64_t native_texture,uint32_t width,
                             uint32_t height,void *rgba,size_t bytes) {
    (void)context;
    if(!native_texture || !rgba || !width || !height ||
       width>PC_JF_METAL_MAX_CLEAR_DIMENSION || height>PC_JF_METAL_MAX_CLEAR_DIMENSION ||
       bytes!=(size_t)width*height*4)return (int32_t)0xc000000d;
    @autoreleasepool {
        @try {
            id<MTLTexture> texture=(id<MTLTexture>)(uintptr_t)native_texture;
            if(texture.pixelFormat!=MTLPixelFormatRGBA8Unorm || texture.textureType!=MTLTextureType2D ||
               texture.storageMode!=MTLStorageModeShared || texture.width!=width || texture.height!=height ||
               texture.depth!=1 || texture.arrayLength!=1 || texture.mipmapLevelCount!=1 || texture.sampleCount!=1)
                return (int32_t)0xc000000d;
            [texture getBytes:rgba bytesPerRow:(NSUInteger)width*4 bytesPerImage:bytes
                    fromRegion:MTLRegionMake2D(0,0,width,height) mipmapLevel:0 slice:0];
            return 0;
        } @catch(NSException *exception) {
            (void)exception;return (int32_t)0xc0000001;
        }
    }
}
PCJitFreeMetalProvider pc_jf_metal_host_provider(void) {
    return (PCJitFreeMetalProvider){NULL,call,read_texture};
}

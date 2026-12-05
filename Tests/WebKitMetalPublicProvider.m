// SPDX-License-Identifier: GPL-2.0-or-later
// Minimal public Metal provider shared by the isolated Mac/iPhone probes.
// It is not a product renderer and accepts only the snapshot host's operations.
#include "../RuntimeDeviceProbe/JitFreeMetalBridge.h"
#include <TargetConditionals.h>
#include <string.h>
#include <mach/mach.h>
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <dispatch/dispatch.h>
#define DXMT_NATIVE 1
#include "../ThirdParty/downloads/madeira/research/dxmt/src/winemetal/winemetal.h"
#undef DXMT_NATIVE
#include "WebKitMetalCommands.inc"
static int32_t call(void *context,uint32_t code,void *arguments,size_t bytes) {
    (void)context;
    if(!arguments || bytes!=pc_jf_metal_argument_bytes(code))return (int32_t)0xc000000d;
    uint64_t *a=arguments;
    @autoreleasepool { @try {
        switch(code) {
        case 0:[(id)(uintptr_t)a[0] retain];break;
        case 1:[(id)(uintptr_t)a[0] release];break;
        case 2:a[2]=(uint64_t)(uintptr_t)[(NSArray *)(uintptr_t)a[0] objectAtIndex:a[1]];break;
        case 3:a[1]=[(NSArray *)(uintptr_t)a[0] count];break;
        case 4:
#if TARGET_OS_IOS
        {id<MTLDevice> device=MTLCreateSystemDefaultDevice();
         NSArray *devices=device?[[NSArray alloc] initWithObjects:device,nil]:[[NSArray alloc] init];
         [device release];a[0]=(uint64_t)(uintptr_t)devices;break;}
#else
        a[0]=(uint64_t)(uintptr_t)MTLCopyAllDevices();break;
#endif
        case 9:a[2]=(uint64_t)(uintptr_t)[(id<MTLDevice>)(uintptr_t)a[0] newCommandQueueWithMaxCommandBufferCount:a[1]];break;
        case 11:a[1]=(uint64_t)(uintptr_t)[[(id<MTLCommandQueue>)(uintptr_t)a[0] commandBuffer] retain];break;
        case 12:[(id<MTLCommandBuffer>)(uintptr_t)a[0] commit];break;
        case 13:[(id<MTLCommandBuffer>)(uintptr_t)a[0] waitUntilCompleted];break;
        case 14:a[1]=[(id<MTLCommandBuffer>)(uintptr_t)a[0] status];break;
        case 90:a[1]=(uint64_t)(uintptr_t)[[(id<MTLCommandBuffer>)(uintptr_t)a[0] logs] retain];break;
        case 91: {
            uint64_t count=0,read=0;
            for(id entry in (id<NSFastEnumeration>)(uintptr_t)a[0]) {
                (void)entry;
                if(count>=4096)return (int32_t)0xc000009a;
                if(count>=a[1] && read<a[2])read++;
                if(count==UINT64_MAX)return (int32_t)0xc000000d;
                count++;
            }
            // No log object pointer is exposed. Nonempty entry transport has
            // not been implemented and cannot be reported as an empty result.
            a[4]=read;break;
        }
        case 30:a[1]=(uint64_t)(uintptr_t)[[(id<MTLCommandBuffer>)(uintptr_t)a[0] blitCommandEncoder] retain];break;
        case 36:return blit_commands(a[0],(void *)(uintptr_t)a[1]);
        case 38:return render_commands(a[0],(void *)(uintptr_t)a[1]);
        case 15:a[1]=(uint64_t)(uintptr_t)[(id<MTLDevice>)(uintptr_t)a[0] newSharedEvent];break;
        case 16:a[1]=[(id<MTLSharedEvent>)(uintptr_t)a[0] signaledValue];break;
        case 17:[(id<MTLCommandBuffer>)(uintptr_t)a[0] encodeSignalEvent:(id<MTLSharedEvent>)(uintptr_t)a[1] value:a[2]];break;
        case 102:[(id<MTLCommandBuffer>)(uintptr_t)a[0] encodeWaitForEvent:(id<MTLSharedEvent>)(uintptr_t)a[1] value:a[2]];break;
        case 5:a[1]=[(id<MTLDevice>)(uintptr_t)a[0] recommendedMaxWorkingSetSize];break;
        case 6:a[1]=[(id<MTLDevice>)(uintptr_t)a[0] currentAllocatedSize];break;
        // Borrowed upstream; the bridge owns this temporary +1 before this
        // native autorelease pool drains and anchors it to the guest device.
        case 7:a[1]=(uint64_t)(uintptr_t)[[(id<MTLDevice>)(uintptr_t)a[0] name] retain];break;
        case 8: {
            if(a[2]>PC_JF_METAL_MAX_STRING_BYTES || !a[1])return (int32_t)0xc000000d;
            uint32_t converted=[(NSString *)(uintptr_t)a[0] getCString:(char *)(uintptr_t)a[1]
                maxLength:(NSUInteger)a[2] encoding:(NSStringEncoding)a[3]];
            memcpy((uint8_t *)arguments+32,&converted,4);break;
        }
        case 27:a[2]=[(NSString *)(uintptr_t)a[0] lengthOfBytesUsingEncoding:(NSStringEncoding)a[1]];break;
        // Temporary +1s cross this provider's autorelease pool. The bridge
        // assigns code60 to the guest pool and code61 to explicit ownership.
        case 60:a[2]=(uint64_t)(uintptr_t)[[NSString stringWithCString:(const char *)(uintptr_t)a[0]
            encoding:(NSStringEncoding)a[1]] retain];break;
        case 61:a[2]=(uint64_t)(uintptr_t)[[NSString alloc] initWithCString:(const char *)(uintptr_t)a[0]
            encoding:(NSStringEncoding)a[1]];break;
        case 49:a[2]=[(id<MTLDevice>)(uintptr_t)a[0] supportsFamily:(MTLGPUFamily)a[1]];break;
        case 50:a[1]=[(id<MTLDevice>)(uintptr_t)a[0] supportsBCTextureCompression];break;
        case 51:a[2]=[(id<MTLDevice>)(uintptr_t)a[0] supportsTextureSampleCount:(NSUInteger)a[1]];break;
        case 52:a[1]=[(id<MTLDevice>)(uintptr_t)a[0] hasUnifiedMemory];break;
        case 24:a[2]=[(id<MTLDevice>)(uintptr_t)a[0] minimumLinearTextureAlignmentForPixelFormat:(MTLPixelFormat)(a[1]&0x3ff)];break;
        case 86:
            if(!a[0] || (a[1]&&![(id)(uintptr_t)a[1] isKindOfClass:[NSString class]]))return (int32_t)0xc000000d;
            [(id<MTLCommandEncoder>)(uintptr_t)a[0] setLabel:(NSString *)(uintptr_t)a[1]];
            break;
        case 87:
            if(!a[0] || a[1]>1)return (int32_t)0xc000000d;
#if !TARGET_OS_IOS
            if(@available(macOS 13.3,*))[(id<MTLDevice>)(uintptr_t)a[0] setShouldMaximizeConcurrentCompilation:a[1]!=0];
            else return (int32_t)0xc0000002;
#endif
            // Original winemetal_unix.c explicitly skips this macOS-only
            // selector on iOS. It is a hint with no return value or output.
            break;
        case 125:a[1]=[(id<MTLDevice>)(uintptr_t)a[0] registryID];break;
        case 18: {
            if(!a[0] || !a[1])return (int32_t)0xc000000d;
            PCJitFreeMetalBufferInfo *info=(void *)(uintptr_t)a[1];
            // The generic bridge passes a copied native descriptor with its
            // memory field cleared. No guest VA is an allocation pointer.
            if(!info->length || info->memory)return (int32_t)0xc000000d;
            id<MTLBuffer> buffer=nil;
            @try {
                if((info->options&0x30)==0 && !(info->length&16383)) {
                    // Dedicated ordinary data pages; Metal owns their lifetime.
                    // This uses no executable allocation or debugger permission.
                    vm_address_t pages=0;vm_size_t length=(vm_size_t)info->length;
                    if(vm_allocate(mach_task_self(),&pages,length,VM_FLAGS_ANYWHERE)!=KERN_SUCCESS)
                        return (int32_t)0xc000009a;
                    @try {
                        buffer=[(id<MTLDevice>)(uintptr_t)a[0] newBufferWithBytesNoCopy:(void *)pages
                            length:length options:(MTLResourceOptions)info->options
                            deallocator:^(void *pointer,NSUInteger bytes) {
                                vm_deallocate(mach_task_self(),(vm_address_t)pointer,(vm_size_t)bytes);
                            }];
                    } @catch(NSException *e) {vm_deallocate(mach_task_self(),pages,length);@throw e;}
                    if(!buffer)vm_deallocate(mach_task_self(),pages,length);
                } else buffer=[(id<MTLDevice>)(uintptr_t)a[0] newBufferWithLength:info->length
                    options:(MTLResourceOptions)info->options];
                info->memory=(info->options&0x30)==0 ? (uint64_t)(uintptr_t)buffer.contents : 0;
                info->gpu_address=0;
                if(@available(iOS 16.0,macOS 13.0,*))if(buffer)info->gpu_address=buffer.gpuAddress;
                a[2]=(uint64_t)(uintptr_t)buffer;buffer=nil;
            } @finally {[buffer release];}
            break;
        }
        case 19: {
            if(!a[0] || !a[1])return (int32_t)0xc000000d;
            PCJitFreeMetalSamplerInfo *info=(void *)(uintptr_t)a[1];
            MTLSamplerDescriptor *descriptor=[[MTLSamplerDescriptor alloc] init];
            id<MTLSamplerState> sampler=nil;
            @try {
                descriptor.minFilter=(MTLSamplerMinMagFilter)info->min_filter;
                descriptor.magFilter=(MTLSamplerMinMagFilter)info->mag_filter;
                descriptor.mipFilter=(MTLSamplerMipFilter)info->mip_filter;
                descriptor.rAddressMode=(MTLSamplerAddressMode)info->r_address_mode;
                descriptor.sAddressMode=(MTLSamplerAddressMode)info->s_address_mode;
                descriptor.tAddressMode=(MTLSamplerAddressMode)info->t_address_mode;
                descriptor.borderColor=(MTLSamplerBorderColor)info->border_color;
                descriptor.compareFunction=(MTLCompareFunction)info->compare_function;
                descriptor.lodMinClamp=info->lod_min_clamp;descriptor.lodMaxClamp=info->lod_max_clamp;
                descriptor.maxAnisotropy=info->max_anisotropy;
                descriptor.normalizedCoordinates=info->normalized_coordinates!=0;
                descriptor.lodAverage=info->lod_average!=0;
                descriptor.supportArgumentBuffers=info->support_argument_buffers!=0;
                sampler=[(id<MTLDevice>)(uintptr_t)a[0] newSamplerStateWithDescriptor:descriptor];
                info->gpu_resource_id=0;
                if(@available(iOS 16.0,macOS 13.0,*))
                    if(sampler && info->support_argument_buffers)info->gpu_resource_id=sampler.gpuResourceID._impl;
                a[2]=(uint64_t)(uintptr_t)sampler;sampler=nil;
            } @finally { [sampler release];[descriptor release]; }
            break;
        }
        case 20: {
            if(!a[0] || !a[1])return (int32_t)0xc000000d;
            const PCJitFreeMetalDepthStencilInfo *info=(const void *)(uintptr_t)a[1];
            MTLDepthStencilDescriptor *descriptor=[[MTLDepthStencilDescriptor alloc] init];
            @try {
                descriptor.depthCompareFunction=(MTLCompareFunction)info->depth_compare_function;
                descriptor.depthWriteEnabled=info->depth_write_enabled!=0;
                const PCJitFreeMetalStencilInfo *faces[2]={&info->front_stencil,&info->back_stencil};
                MTLStencilDescriptor *native_faces[2]={descriptor.frontFaceStencil,descriptor.backFaceStencil};
                for(unsigned i=0;i<2;i++)if(faces[i]->enabled) {
                    native_faces[i].depthStencilPassOperation=(MTLStencilOperation)faces[i]->depth_stencil_pass_op;
                    native_faces[i].stencilFailureOperation=(MTLStencilOperation)faces[i]->stencil_fail_op;
                    native_faces[i].depthFailureOperation=(MTLStencilOperation)faces[i]->depth_fail_op;
                    native_faces[i].stencilCompareFunction=(MTLCompareFunction)faces[i]->stencil_compare_function;
                    native_faces[i].writeMask=faces[i]->write_mask;native_faces[i].readMask=faces[i]->read_mask;
                }
                a[2]=(uint64_t)(uintptr_t)[(id<MTLDevice>)(uintptr_t)a[0] newDepthStencilStateWithDescriptor:descriptor];
            } @finally { [descriptor release]; }
            break;
        }
        case 21: case 22: {
            PCJitFreeMetalTextureInfo *info=(void *)(uintptr_t)a[1];
            MTLTextureDescriptor *descriptor=[[MTLTextureDescriptor alloc] init];
            @try {
                descriptor.pixelFormat=(MTLPixelFormat)(info->pixel_format&0x3ff);
                descriptor.width=info->width;descriptor.height=info->height;descriptor.depth=info->depth;
                descriptor.arrayLength=info->array_length;descriptor.textureType=(MTLTextureType)(info->layout&255);
                descriptor.mipmapLevelCount=(info->layout>>8)&255;descriptor.sampleCount=(info->layout>>16)&255;
                descriptor.usage=(MTLTextureUsage)(info->layout>>24);descriptor.resourceOptions=(MTLResourceOptions)info->options;
                id<MTLTexture> texture=code==21 ? [(id<MTLDevice>)(uintptr_t)a[0] newTextureWithDescriptor:descriptor] :
                    [(id<MTLBuffer>)(uintptr_t)a[0] newTextureWithDescriptor:descriptor offset:(NSUInteger)a[2] bytesPerRow:(NSUInteger)a[3]];
                a[code==21?2:4]=(uint64_t)(uintptr_t)texture;info->mach_port=0;info->gpu_resource_id=0;
                if(@available(iOS 16.0,macOS 13.0,*))info->gpu_resource_id=texture.gpuResourceID._impl;
            } @finally {[descriptor release];}break;
        }
        case 32: {
            const PCJitFreeMetalRenderPassInfo *info=(const void *)(uintptr_t)a[1];
            MTLRenderPassDescriptor *descriptor=[[MTLRenderPassDescriptor alloc] init];
            @try {
                for(unsigned i=0;i<8;i++) {
                    const PCJitFreeMetalColorAttachmentInfo *color=&info->colors[i];
                    MTLRenderPassColorAttachmentDescriptor *c=descriptor.colorAttachments[i];
                    c.texture=(id<MTLTexture>)(uintptr_t)color->texture;c.level=color->level;c.slice=color->slice;c.depthPlane=color->depth_plane;
                    c.resolveTexture=(id<MTLTexture>)(uintptr_t)color->resolve_texture;c.resolveLevel=color->resolve_level;
                    c.resolveSlice=color->resolve_slice;c.resolveDepthPlane=color->resolve_depth_plane;
                    c.loadAction=(MTLLoadAction)color->load_action;c.storeAction=(MTLStoreAction)color->store_action;
                    const double *v=color->clear_color;c.clearColor=MTLClearColorMake(v[0],v[1],v[2],v[3]);
                }
                descriptor.depthAttachment.texture=(id<MTLTexture>)(uintptr_t)info->depth.texture;
                descriptor.depthAttachment.level=info->depth.level;descriptor.depthAttachment.slice=info->depth.slice;
                descriptor.depthAttachment.depthPlane=info->depth.depth_plane;
                descriptor.depthAttachment.loadAction=(MTLLoadAction)info->depth.load_action;
                descriptor.depthAttachment.storeAction=(MTLStoreAction)info->depth.store_action;
                descriptor.depthAttachment.clearDepth=info->depth.clear_depth;
                descriptor.stencilAttachment.texture=(id<MTLTexture>)(uintptr_t)info->stencil.texture;
                descriptor.stencilAttachment.level=info->stencil.level;descriptor.stencilAttachment.slice=info->stencil.slice;
                descriptor.stencilAttachment.depthPlane=info->stencil.depth_plane;
                descriptor.stencilAttachment.loadAction=(MTLLoadAction)info->stencil.load_action;
                descriptor.stencilAttachment.storeAction=(MTLStoreAction)info->stencil.store_action;
                descriptor.stencilAttachment.clearStencil=info->stencil.clear_stencil;
                descriptor.renderTargetWidth=info->render_target_width;descriptor.renderTargetHeight=info->render_target_height;
                descriptor.renderTargetArrayLength=info->render_target_array_length;
                descriptor.defaultRasterSampleCount=info->default_raster_sample_count;
                a[2]=(uint64_t)(uintptr_t)[[(id<MTLCommandBuffer>)(uintptr_t)a[0] renderCommandEncoderWithDescriptor:descriptor] retain];
            } @finally {[descriptor release];}break;
        }
        case 33:[(id<MTLRenderCommandEncoder>)(uintptr_t)a[0] endEncoding];break;
        case 114: {
            if(!a[0] || !a[1] || a[1]>PC_JF_METAL_MAX_LIBRARY_BYTES)return (int32_t)0xc000000d;
            // The generic bridge owns this snapshot only until call returns.
            // Copy it into independently owned dispatch storage first.
            void *copy=malloc((size_t)a[1]);if(!copy)return (int32_t)0xc000009a;
            memcpy(copy,(const void *)(uintptr_t)a[0],(size_t)a[1]);
            dispatch_data_t data=dispatch_data_create(copy,(size_t)a[1],dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),DISPATCH_DATA_DESTRUCTOR_FREE);
            if(!data){free(copy);return (int32_t)0xc000009a;}
            a[2]=(uint64_t)(uintptr_t)data;break;
        }
        case 25: {
            NSError *error=nil;
            id<MTLLibrary> library=[(id<MTLDevice>)(uintptr_t)a[0] newLibraryWithData:(dispatch_data_t)(uintptr_t)a[1] error:&error];
            a[2]=(uint64_t)(uintptr_t)[error retain];a[3]=(uint64_t)(uintptr_t)library;break;
        }
        case 26: {
            const char *bytes=(const char *)(uintptr_t)a[1];size_t length=strnlen(bytes,1024);
            if(!length || length==1024)return (int32_t)0xc000000d;
            NSString *name=[[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding];
            if(!name)return (int32_t)0xc000000d;
            @try {a[2]=(uint64_t)(uintptr_t)[(id<MTLLibrary>)(uintptr_t)a[0] newFunctionWithName:name];}
            @finally {[name release];}break;
        }
        case 29: {
            const PCJitFreeMetalComputePipelineInfo *info=(const void *)(uintptr_t)a[1];
            MTLComputePipelineDescriptor *descriptor=[[MTLComputePipelineDescriptor alloc] init];
            @try {
                descriptor.computeFunction=(id<MTLFunction>)(uintptr_t)info->compute_function;
                descriptor.threadGroupSizeIsMultipleOfThreadExecutionWidth=info->tgsize_is_multiple_of_sgwidth!=0;
                for(unsigned i=0;i<31;i++)if(info->immutable_buffers&(1U<<i))descriptor.buffers[i].mutability=MTLMutabilityImmutable;
                NSError *error=nil;
                id<MTLComputePipelineState> pipeline=[(id<MTLDevice>)(uintptr_t)a[0] newComputePipelineStateWithDescriptor:descriptor
                    options:MTLPipelineOptionNone reflection:nil error:&error];
                a[2]=(uint64_t)(uintptr_t)[error retain];a[3]=(uint64_t)(uintptr_t)pipeline;
            } @finally {[descriptor release];}break;
        }
            case 34: {
                struct {uint64_t device,data,error,library;} *p=arguments;p->error=0;p->library=0;
                if(!p->device || !p->data)return (int32_t)0xc000000d;
                const PCJitFreeMetalRenderPipelineInfo *info=(const void *)(uintptr_t)p->data;
                if(info->logic_operation_enabled || info->binary_archive_for_serialization ||
                   info->binary_archives_for_lookup || info->num_binary_archives_for_lookup ||
                   info->fail_on_binary_archive_miss)return (int32_t)0xc000000d;
                MTLRenderPipelineDescriptor *descriptor=[[MTLRenderPipelineDescriptor alloc] init];
                @try {
                    for(unsigned i=0;i<8;i++) {
                        const PCJitFreeMetalColorBlendInfo *color=&info->colors[i];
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
        default:return (int32_t)0xc0000002;
        }
        return 0;
    } @catch(NSException *exception){(void)exception;return (int32_t)0xc0000001;} }
}
static int32_t read_texture(void *context,uint64_t object,uint32_t width,uint32_t height,void *rgba,size_t bytes) {
    (void)context;
    if(!object || !rgba || !width || !height || width>256 || height>256 || bytes!=(size_t)width*height*4)return (int32_t)0xc000000d;
    @autoreleasepool { @try {
        id<MTLTexture> t=(id<MTLTexture>)(uintptr_t)object;
        if(t.pixelFormat!=MTLPixelFormatRGBA8Unorm || t.textureType!=MTLTextureType2D || t.storageMode!=MTLStorageModeShared ||
            t.width!=width || t.height!=height || t.depth!=1 || t.arrayLength!=1 || t.mipmapLevelCount!=1 || t.sampleCount!=1)
            return (int32_t)0xc000000d;
        [t getBytes:rgba bytesPerRow:(NSUInteger)width*4 bytesPerImage:bytes fromRegion:MTLRegionMake2D(0,0,width,height) mipmapLevel:0 slice:0];
        return 0;
    } @catch(NSException *e){(void)e;return (int32_t)0xc0000001;} }
}
PCJitFreeMetalProvider pc_webkit_metal_public_provider(void) {
    return (PCJitFreeMetalProvider){NULL,call,read_texture};
}
char *pc_webkit_metal_device_evidence(void) {
    @autoreleasepool {
#if TARGET_OS_IOS
        id<MTLDevice> device=MTLCreateSystemDefaultDevice();
#else
        NSArray *devices=MTLCopyAllDevices();id<MTLDevice> device=devices.count?[devices[0] retain]:nil;[devices release];
#endif
        if(!device)return NULL;
        @try {
            NSMutableDictionary *families=[NSMutableDictionary dictionary],*samples=[NSMutableDictionary dictionary];
            for(NSNumber *f in @[@1001,@1008,@2001,@2002])families[f.stringValue]=@([device supportsFamily:(MTLGPUFamily)f.unsignedIntegerValue]);
            for(NSNumber *n in @[@0,@1,@2,@4,@8,@255])samples[n.stringValue]=@([device supportsTextureSampleCount:n.unsignedIntegerValue]);
            NSOperatingSystemVersion version=NSProcessInfo.processInfo.operatingSystemVersion;
            NSDictionary *e=@{@"name":device.name,@"registryID":[NSString stringWithFormat:@"%llu",(unsigned long long)device.registryID],
                @"workingSet":[NSString stringWithFormat:@"%llu",(unsigned long long)device.recommendedMaxWorkingSetSize],
                @"unified":@(device.hasUnifiedMemory),@"bc":@(device.supportsBCTextureCompression),@"families":families,@"samples":samples,
                @"osVersion":@[@(version.majorVersion),@(version.minorVersion),@(version.patchVersion)]};
            NSData *data=[NSJSONSerialization dataWithJSONObject:e options:0 error:NULL];if(!data)return NULL;
            char *copy=malloc(data.length+1);if(copy){memcpy(copy,data.bytes,data.length);copy[data.length]=0;}return copy;
        } @finally {[device release];}
    }
}

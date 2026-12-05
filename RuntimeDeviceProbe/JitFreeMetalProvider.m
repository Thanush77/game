// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeMetalBridge.h"
#ifdef PC_JF_SHADERS
#include "JitFreeShaderBridge.h"
#endif
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <TargetConditionals.h>
#include <mach/mach.h>
#include <stdio.h>
#ifdef PC_JF_NATIVE_OBJECT_CACHE
#include "JitFreeNativeObjectCache.h"
#include "JitFreeFastClock.h"
#include <pthread.h>
#include <stdatomic.h>
#include <string.h>
static PCJitFreeNativeObjectCache *function_cache,*pipeline_cache;
static pthread_once_t cache_once=PTHREAD_ONCE_INIT;
static _Atomic uint64_t function_factory_us,pipeline_factory_us;
static void cache_retain(void *context,uint64_t object) {
    (void)context;CFRetain((CFTypeRef)(void *)(uintptr_t)object);
}
static void cache_release(void *context,uint64_t object) {
    (void)context;CFRelease((CFTypeRef)(void *)(uintptr_t)object);
}
static void initialize_caches(void) {
    PCJitFreeNativeObjectOwnership owner={NULL,cache_retain,cache_release};
    function_cache=pc_jf_native_cache_create(128,owner);
    pipeline_cache=pc_jf_native_cache_create(64,owner);
}
void pc_jf_metal_ios_cache_stats(PCJitFreeNativeObjectCacheStats *functions,
    PCJitFreeNativeObjectCacheStats *pipelines,uint64_t *function_us,uint64_t *pipeline_us) {
    pthread_once(&cache_once,initialize_caches);
    pc_jf_native_cache_stats(function_cache,functions);pc_jf_native_cache_stats(pipeline_cache,pipelines);
    if(function_us)*function_us=atomic_load_explicit(&function_factory_us,memory_order_relaxed);
    if(pipeline_us)*pipeline_us=atomic_load_explicit(&pipeline_factory_us,memory_order_relaxed);
}
#endif

#if !TARGET_OS_IOS && !defined(PC_JF_PROVIDER_LIFETIME_TEST)
#error This adapter uses the iOS signed DXMT table; inject a reviewed host provider instead.
#endif

// Original table defined in DXMT winemetal_unix.c; statically linked and signed
// with the app. The guest never sees this table or any native Objective-C pointer.
extern const void *dxmt_winemetal_unix_call_funcs[];
@interface PCJitFreeMetalStorage : NSObject
@property(nonatomic) vm_address_t address;
@property(nonatomic) vm_size_t length;
@end
@implementation PCJitFreeMetalStorage
- (void)dealloc {
    if(_address)(void)vm_deallocate(mach_task_self(),_address,_length);
}
@end
static int32_t invoke_dxmt(void *context, uint32_t code, void *arguments, size_t bytes) {
    (void)context;
    size_t required=pc_jf_metal_argument_bytes(code);
    if (!required) return (int32_t)UINT32_C(0xc0000002);
    if (!arguments || bytes!=required) return (int32_t)UINT32_C(0xc000000d);
    @autoreleasepool {
        @try {
#ifdef PC_JF_NATIVE_OBJECT_CACHE
            PCJitFreeNativeObjectCache *cache=NULL;
            uint8_t cache_key[256];size_t cache_bytes=0;uint64_t dependencies[3];unsigned dependency_count=0;
            uint64_t *packed_cache=arguments;
            if(code==26 || code==34) {
                pthread_once(&cache_once,initialize_caches);
                if(code==26 && packed_cache[1]) {
                    const char *name=(const char *)(uintptr_t)packed_cache[1];
                    size_t length=strnlen(name,240);
                    if(length && length<240) {
                        memcpy(cache_key,&packed_cache[0],8);memcpy(cache_key+8,name,length+1);
                        cache_bytes=8+length+1;cache=function_cache;
                        dependencies[0]=packed_cache[0];dependency_count=1;
                    }
                } else if(code==34 && packed_cache[1]) {
                    const PCJitFreeMetalRenderPipelineInfo *info=(const void *)(uintptr_t)packed_cache[1];
                    _Static_assert(sizeof(*info)+8<=256,"native pipeline key fits bounded cache");
                    memcpy(cache_key,&packed_cache[0],8);memcpy(cache_key+8,info,sizeof(*info));
                    cache_bytes=8+sizeof(*info);cache=pipeline_cache;
                    dependencies[0]=packed_cache[0];dependencies[1]=info->vertex_function;dependency_count=2;
                    if(info->fragment_function)dependencies[dependency_count++]=info->fragment_function;
                }
                uint64_t cached=pc_jf_native_cache_get(cache,cache_key,cache_bytes);
                if(cached) {
                    if(code==26)packed_cache[2]=cached;
                    else { packed_cache[2]=0;packed_cache[3]=cached; }
                    return 0; // Cache returned the factory's ordinary +1 lease.
                }
            }
#endif
            if(code==21) {
                uint64_t *a=arguments;PCJitFreeMetalTextureInfo *t=(void *)(uintptr_t)a[1];
                uint32_t fmt=t->pixel_format&0x3ff;
                id<MTLDevice> device=(__bridge id<MTLDevice>)(void *)(uintptr_t)a[0];
                // Never invoke the pinned source's unsupported-BC placeholder
                // remap: compressed bytes must retain their actual format.
                if(fmt>=130 && fmt<=153 && !device.supportsBCTextureCompression)
                    return (int32_t)UINT32_C(0xc00000bb);
                if(![device supportsTextureSampleCount:(t->layout>>16)&255])
                    return (int32_t)UINT32_C(0xc00000bb);
            }
            // Dedicated shared allocations guarantee CPU-page alignment even
            // for tiny buffers. Metal's ordinary allocator may suballocate.
            // Data-only vm_allocate: no executable protection or JIT involved.
            if(code==18) {
                uint64_t *a=arguments;
                PCJitFreeMetalBufferInfo *info=(void *)(uintptr_t)a[1];
                if(info && !info->memory && (info->options&0x30)==0 &&
                   info->length && !(info->length&16383)) {
                    if(info->length>64ULL*1024*1024 || (info->length%vm_page_size))
                        return (int32_t)UINT32_C(0xc000000d);
                    vm_address_t address=0;
                    if(vm_allocate(mach_task_self(),&address,(vm_size_t)info->length,VM_FLAGS_ANYWHERE)!=KERN_SUCCESS)
                        return (int32_t)UINT32_C(0xc000009a);
                    PCJitFreeMetalStorage *storage=[PCJitFreeMetalStorage new];
                    if(!storage) {
                        (void)vm_deallocate(mach_task_self(),address,(vm_size_t)info->length);
                        return (int32_t)UINT32_C(0xc000009a);
                    }
                    storage.address=address;storage.length=(vm_size_t)info->length;
                    id<MTLDevice> device=(__bridge id<MTLDevice>)(void *)(uintptr_t)a[0];
                    id<MTLBuffer> buffer=[device newBufferWithBytesNoCopy:(void *)address length:(NSUInteger)info->length
                        options:(MTLResourceOptions)info->options deallocator:^(void *bytes,NSUInteger length) {
                            (void)bytes;(void)length;(void)storage.length;
                        }];
                    info->memory=(uint64_t)(uintptr_t)buffer.contents;
                    info->gpu_address=buffer.gpuAddress;
                    a[2]=(uint64_t)(uintptr_t)CFBridgingRetain(buffer);
                    return 0;
                }
            }
            int32_t (*entry)(void *)=(int32_t (*)(void *))dxmt_winemetal_unix_call_funcs[code];
            if (!entry) return (int32_t)UINT32_C(0xc0000002);
#ifdef PC_JF_NATIVE_OBJECT_CACHE
            uint64_t factory_started=(code==26 || code==34) ? pc_jf_monotonic_us() : 0;
#endif
            int32_t status=entry(arguments);
#ifdef PC_JF_NATIVE_OBJECT_CACHE
            if(factory_started) {
                uint64_t elapsed=pc_jf_monotonic_us()-factory_started;
                atomic_fetch_add_explicit(code==26 ? &function_factory_us : &pipeline_factory_us,elapsed,memory_order_relaxed);
                uint64_t result=code==26 ? packed_cache[2] : (!packed_cache[2] ? packed_cache[3] : 0);
                if(!status && result && cache)
                    (void)pc_jf_native_cache_put(cache,cache_key,cache_bytes,result,dependencies,dependency_count);
            }
#endif
            if (!status && (code==7 || code==60 || code==11 || code==30 || code==32 || code==25 || code==29 || code==34 || code==90)) {
                // The genuine upstream wrapper returns an autoreleased native
                // result. Device.name and stringWithUTF8String also return
                // borrowed strings that can die when this pool drains. Capture
                // their +1 here; the checked bridge owns that returned lease.
                uint64_t *packed=arguments;
                // Library/compute factories own their result (+3) but return
                // a borrowed NSError at +2. Only the error needs this lease.
                size_t output=(code==7 || code==11 || code==30 || code==90) ? 1 : 2;
                uint64_t command=packed[output];
                if (command) {
                    // This adapter is compiled with ARC. Reuse original
                    // signed opcode 0 rather than Objective-C manual retain.
                    int32_t (*retain_entry)(void *)=(int32_t (*)(void *))dxmt_winemetal_unix_call_funcs[0];
                    status=retain_entry ? retain_entry(&command) : (int32_t)UINT32_C(0xc0000002);
                    if (status) {
                        packed[output]=0; // failed retain transfers no lease
                        if((code==25 || code==29 || code==34) && packed[3]) {
                            int32_t (*release_entry)(void *)=(int32_t (*)(void *))dxmt_winemetal_unix_call_funcs[1];
                            if(release_entry)(void)release_entry(&packed[3]);
                            packed[3]=0;
                        }
                    }
                }
            }
            if (!status && code==98) {
                // newFunctionWithConstants returns an owned function but a
                // borrowed NSError (+0) that this autorelease pool would end.
                // Lease the error as for library/compute factories above.
                uint64_t *packed=arguments;
                if (packed[5]) {
                    int32_t (*retain_entry)(void *)=(int32_t (*)(void *))dxmt_winemetal_unix_call_funcs[0];
                    uint64_t error_object=packed[5];
                    status=retain_entry ? retain_entry(&error_object) : (int32_t)UINT32_C(0xc0000002);
                    if (status) {
                        packed[5]=0; // failed retain transfers no error lease
                        if (packed[4]) {
                            int32_t (*release_entry)(void *)=(int32_t (*)(void *))dxmt_winemetal_unix_call_funcs[1];
                            if(release_entry)(void)release_entry(&packed[4]);
                            packed[4]=0;
                        }
                    }
                }
            }
            return status;
        } @catch (NSException *exception) {
            (void)exception;
            return (int32_t)UINT32_C(0xc0000001);
        }
    }
}
static int32_t read_texture(void *context,uint64_t native_texture,uint32_t width,
                             uint32_t height,void *rgba,size_t bytes) {
    (void)context;
    if(!native_texture || !rgba || !width || !height ||
       width>PC_JF_METAL_MAX_CLEAR_DIMENSION || height>PC_JF_METAL_MAX_CLEAR_DIMENSION ||
       bytes!=(size_t)width*height*4)return (int32_t)UINT32_C(0xc000000d);
    @autoreleasepool {
        @try {
            id<MTLTexture> texture=(__bridge id<MTLTexture>)(void *)(uintptr_t)native_texture;
            if(texture.pixelFormat!=MTLPixelFormatRGBA8Unorm || texture.textureType!=MTLTextureType2D ||
               texture.storageMode!=MTLStorageModeShared || texture.width!=width || texture.height!=height ||
               texture.depth!=1 || texture.arrayLength!=1 || texture.mipmapLevelCount!=1 || texture.sampleCount!=1)
                return (int32_t)UINT32_C(0xc000000d);
            [texture getBytes:rgba bytesPerRow:(NSUInteger)width*4 bytesPerImage:bytes
                    fromRegion:MTLRegionMake2D(0,0,width,height) mipmapLevel:0 slice:0];
            return 0;
        } @catch(NSException *exception) {
            (void)exception;return (int32_t)UINT32_C(0xc0000001);
        }
    }
}
PCJitFreeMetalProvider pc_jf_metal_ios_provider(void) {
    return (PCJitFreeMetalProvider){NULL,invoke_dxmt,read_texture};
}
#ifdef PC_JF_SHADERS
static int32_t invoke_shader(void *context,uint32_t code,void *arguments,size_t bytes) {
    (void)context;
    if(!arguments || !pc_jf_shader_argument_bytes(code) || bytes!=pc_jf_shader_argument_bytes(code))
        return (int32_t)UINT32_C(0xc000000d);
    // Only SM50 entries have passed this separate ABI's bounded marshalling.
    // No Objective-C ownership calls: these are original C++ compiler objects.
    int32_t (*entry)(void *)=(int32_t (*)(void *))dxmt_winemetal_unix_call_funcs[code];
    int32_t status=entry ? entry(arguments) : (int32_t)UINT32_C(0xc0000002);
    if(code==74 || code==76 || code==81 || code==82 || code==84 || code==85) {
        uint64_t *a=arguments;unsigned result_index=(code==74 || code==76) ? 5 : 6;
        fprintf(stderr,"[interpreted-shader-native] code=%u status=%x compiler_result=%d\n",
                code,(uint32_t)status,(int32_t)a[result_index]);
    }
    return status;
}
PCJitFreeMetalProvider pc_jf_shader_ios_provider(void) {
    return (PCJitFreeMetalProvider){NULL,invoke_shader,NULL};
}
#endif

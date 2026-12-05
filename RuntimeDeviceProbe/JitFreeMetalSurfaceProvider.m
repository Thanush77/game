// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeMetalSurfaceProvider.h"
#import <UIKit/UIKit.h>
#import <QuartzCore/CAMetalLayer.h>
#import <Metal/Metal.h>
#include <stdio.h>
#include <math.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <pthread.h>
#include <string.h>

@interface PCJFSurfaceView : UIView
@end
@implementation PCJFSurfaceView
+ (Class)layerClass { return [CAMetalLayer class]; }
@end
@interface PCJFSurfaceHost : UIView
@end
static __weak PCJFSurfaceHost *surface_host;
static atomic_bool surface_active;
static atomic_uint_fast64_t surface_generation,presented_count;
static pthread_mutex_t timing_lock=PTHREAD_MUTEX_INITIALIZER;
static PCJitFreeSurfaceTiming surface_timing;
int pc_jf_metal_surface_timing(PCJitFreeSurfaceTiming *out) {
    if(!out)return 0;
    pthread_mutex_lock(&timing_lock);*out=surface_timing;pthread_mutex_unlock(&timing_lock);
    return 1;
}
static void record_presented(uint64_t generation,double seconds) {
    if(!isfinite(seconds) || seconds<=0)return;
    pthread_mutex_lock(&timing_lock);
    // Recheck ownership under the same lock as host reset. A completion from
    // an old game must never increment a newly created host's counters.
    if(generation==surface_timing.generation) {
        if(surface_timing.frames && seconds<=surface_timing.last_presented_seconds)
            surface_timing.out_of_order++;
        else {
            if(!surface_timing.frames)surface_timing.first_presented_seconds=seconds;
            else {
                double delta=seconds-surface_timing.last_presented_seconds;
                unsigned bin=delta>=0.255 ? 255U : (unsigned)ceil(delta*1000.0);
                surface_timing.interval_bins[bin]++;surface_timing.intervals++;
                surface_timing.interval_sum_seconds+=delta;
                if(delta>surface_timing.maximum_interval_seconds)surface_timing.maximum_interval_seconds=delta;
            }
            surface_timing.last_presented_seconds=seconds;
        }
        // Preserve the preexisting callback counter, including duplicate or
        // reordered timestamps. Those never create negative timing samples.
        surface_timing.frames++;
        atomic_fetch_add_explicit(&presented_count,1,memory_order_release);
    }
    pthread_mutex_unlock(&timing_lock);
}
uint64_t pc_jf_metal_surface_presented_count(void) {
    return atomic_load_explicit(&presented_count,memory_order_acquire);
}
@implementation PCJFSurfaceHost
- (instancetype)initWithFrame:(CGRect)frame {
    if((self=[super initWithFrame:frame])) {
        NSNotificationCenter *center=NSNotificationCenter.defaultCenter;
        [center addObserver:self selector:@selector(activityChanged:) name:UIApplicationDidBecomeActiveNotification object:nil];
        [center addObserver:self selector:@selector(activityChanged:) name:UIApplicationWillResignActiveNotification object:nil];
    }
    return self;
}
- (void)activityChanged:(NSNotification *)notification {
    if(surface_host!=self)return;
    // WillResignActive can precede the application's state change.
    BOOL active=![notification.name isEqualToString:UIApplicationWillResignActiveNotification] &&
        self.window && UIApplication.sharedApplication.applicationState==UIApplicationStateActive;
    atomic_store_explicit(&surface_active,active,memory_order_release);
}
- (void)didMoveToWindow {
    [super didMoveToWindow];[self activityChanged:nil];
}
- (void)dealloc {
    [NSNotificationCenter.defaultCenter removeObserver:self];
}
- (void)layoutSubviews {
    [super layoutSubviews];
    for(UIView *view in self.subviews) {
        if(![view isKindOfClass:[PCJFSurfaceView class]])continue;
        CAMetalLayer *layer=(CAMetalLayer *)view.layer;
        CGSize pixels=layer.drawableSize;
        if(pixels.width<=0 || pixels.height<=0)continue;
        CGFloat scale=MIN(self.bounds.size.width/pixels.width,self.bounds.size.height/pixels.height);
        CGSize fit=CGSizeMake(pixels.width*scale,pixels.height*scale);
        view.frame=CGRectMake((self.bounds.size.width-fit.width)/2,
                             (self.bounds.size.height-fit.height)/2,fit.width,fit.height);
    }
}
@end
void *pc_jf_metal_surface_host_create(void) {
    if(![NSThread isMainThread])return NULL;
    PCJFSurfaceHost *host=[[PCJFSurfaceHost alloc] initWithFrame:CGRectZero];
    host.backgroundColor=[UIColor blackColor];host.clipsToBounds=YES;
    surface_host=host;
    pthread_mutex_lock(&timing_lock);
    uint64_t generation=atomic_fetch_add_explicit(&surface_generation,1,memory_order_acq_rel)+1;
    memset(&surface_timing,0,sizeof(surface_timing));surface_timing.generation=generation;
    atomic_store_explicit(&presented_count,0,memory_order_release);
    pthread_mutex_unlock(&timing_lock);
    atomic_store_explicit(&surface_active,false,memory_order_release);
    return (__bridge_retained void *)host;
}
static int32_t on_main(int32_t (^operation)(void)) {
    __block int32_t result=(int32_t)0xc0000001U;
    void (^work)(void)=^{ @autoreleasepool { @try { result=operation(); }
        @catch(NSException *exception) { (void)exception;result=(int32_t)0xc0000001U; } } };
    if([NSThread isMainThread])work();else dispatch_sync(dispatch_get_main_queue(),work);
    return result;
}
static int32_t create_surface(void *context,uint64_t device,uint32_t width,uint32_t height,
                               uint64_t *view_out,uint64_t *layer_out) {
    if(!device || !view_out || !layer_out || !width || !height || width>4096 || height>4096)
        return (int32_t)0xc000000dU;
    *view_out=0;*layer_out=0;
    return on_main(^int32_t {
        if((uint64_t)(uintptr_t)context!=atomic_load_explicit(&surface_generation,memory_order_acquire))
            return (int32_t)0xc00000a3U;
        PCJFSurfaceHost *host=surface_host;
        if(!host.window || UIApplication.sharedApplication.applicationState!=UIApplicationStateActive)
            return (int32_t)0xc00000a3U;
        PCJFSurfaceView *view=[[PCJFSurfaceView alloc] initWithFrame:host.bounds];
        CAMetalLayer *layer=(CAMetalLayer *)view.layer;
        layer.device=(__bridge id<MTLDevice>)(void *)(uintptr_t)device;
        layer.pixelFormat=MTLPixelFormatBGRA8Unorm;layer.framebufferOnly=NO;
        layer.opaque=YES;layer.contentsScale=host.window.screen.scale;
        layer.drawableSize=CGSizeMake(width,height);layer.maximumDrawableCount=3;
        layer.allowsNextDrawableTimeout=YES;
        layer.presentsWithTransaction=NO;
        [host addSubview:view];[host setNeedsLayout];[host layoutIfNeeded];
        *view_out=(uint64_t)(uintptr_t)(__bridge_retained void *)view;
        *layer_out=(uint64_t)(uintptr_t)(__bridge_retained void *)layer;
        return 0;
    });
}
static int32_t detach_surface(void *context,uint64_t view) {
    (void)context;
    return on_main(^int32_t {
        UIView *native=(__bridge UIView *)(void *)(uintptr_t)view;
        if(![native isKindOfClass:[PCJFSurfaceView class]])return (int32_t)0xc000000dU;
        [native removeFromSuperview];return 0;
    });
}
static int32_t surface_properties(void *context,uint64_t native_layer,int write,PCJitFreeMetalLayerProps *p) {
    (void)context;
    if(!p || !native_layer)return (int32_t)0xc000000dU;
    return on_main(^int32_t {
        CAMetalLayer *layer=(__bridge CAMetalLayer *)(void *)(uintptr_t)native_layer;
        if(![layer isKindOfClass:[CAMetalLayer class]])return (int32_t)0xc000000dU;
        if(write) {
            // iOS always schedules display synchronization; this property is
            // not a writable CAMetalLayer option here. getProps reports true.
            layer.device=(__bridge id<MTLDevice>)(void *)(uintptr_t)p->device;
            layer.opaque=p->opaque;layer.framebufferOnly=p->framebuffer_only;
            layer.contentsScale=p->contents_scale;
            layer.pixelFormat=(MTLPixelFormat)p->pixel_format;
            layer.drawableSize=CGSizeMake(p->drawable_width,p->drawable_height);
            [surface_host setNeedsLayout];
        } else {
            *p=(PCJitFreeMetalLayerProps){(uint64_t)(uintptr_t)(__bridge void *)layer.device,
                layer.contentsScale,layer.drawableSize.width,layer.drawableSize.height,
                layer.opaque,1,layer.framebufferOnly,0,(uint32_t)layer.pixelFormat};
        }
        return 0;
    });
}
PCJitFreeMetalSurfaceProvider pc_jf_metal_ios_surface_provider(void) {
    return (PCJitFreeMetalSurfaceProvider){(void *)(uintptr_t)atomic_load_explicit(&surface_generation,memory_order_acquire),
        create_surface,detach_surface,surface_properties};
}
static int32_t next_drawable(void *context,uint64_t native_layer,uint64_t *drawable_out,
    uint64_t *texture_out,PCJitFreeMetalTextureInfo *info) {
    if(!native_layer || !drawable_out || !texture_out || !info)return (int32_t)0xc000000dU;
    *drawable_out=0;*texture_out=0;
    // Do not synchronize with UIKit on every frame. Main-thread lifecycle
    // notifications publish availability; no UIKit object is read here.
    if(!atomic_load_explicit(&surface_active,memory_order_acquire)||
       (uint64_t)(uintptr_t)context!=atomic_load_explicit(&surface_generation,memory_order_acquire))return 0;
    @autoreleasepool { @try {
        CAMetalLayer *layer=(__bridge CAMetalLayer *)(void *)(uintptr_t)native_layer;
        if(![layer isKindOfClass:[CAMetalLayer class]])return (int32_t)0xc000000dU;
        // Runs on the serialized interpreter worker, never synchronously on
        // UIKit's queue. Core Animation's documented timeout bounds starvation.
        id<CAMetalDrawable> drawable=[layer nextDrawable];if(!drawable)return 0;
        id<MTLTexture> texture=drawable.texture;
        if(!texture || texture.width>4096 || texture.height>4096 || texture.sampleCount!=1 ||
           texture.textureType!=MTLTextureType2D || texture.mipmapLevelCount!=1)return (int32_t)0xc0000001U;
        *info=(PCJitFreeMetalTextureInfo){.pixel_format=(uint32_t)texture.pixelFormat,
            .width=(uint32_t)texture.width,.height=(uint32_t)texture.height,.depth=1,.array_length=1,
            .layout=2|(1<<8)|(1<<16)|((uint32_t)texture.usage<<24),
            .options=(uint64_t)texture.storageMode<<4};
        *drawable_out=(uint64_t)(uintptr_t)(__bridge_retained void *)drawable;
        *texture_out=(uint64_t)(uintptr_t)(__bridge_retained void *)texture;
        return 0;
    } @catch(NSException *exception) { (void)exception;return (int32_t)0xc0000001U; } }
}
#ifdef PC_JF_FRAME_CAPTURE
// Diagnostic: copies selected presented frames, exactly as handed to the
// compositor, to Documents (raw BGRA plus a stats line), so on-screen content
// can be inspected off the device. Never alters what is presented.
static atomic_uint capture_presents;
static void capture_frame(id<MTLCommandBuffer> command,id<MTLTexture> texture) {
    unsigned n=atomic_fetch_add_explicit(&capture_presents,1,memory_order_relaxed)+1;
    static const unsigned picks[]={1,10,30,60,120,240,480,900,1800,2700,3600,4800,6000,9000};
    bool wanted=false;
    for(unsigned i=0;i<sizeof(picks)/sizeof(picks[0]);i++)if(picks[i]==n)wanted=true;
    if(!wanted)return;
    NSString *documents=NSSearchPathForDirectoriesInDomains(NSDocumentDirectory,NSUserDomainMask,YES).firstObject;
    NSUInteger width=texture.width,height=texture.height,row=width*4;
    if(texture.framebufferOnly || texture.pixelFormat!=MTLPixelFormatBGRA8Unorm || !width || !height) {
        NSString *note=[NSString stringWithFormat:@"present=%u skipped framebufferOnly=%d pixelFormat=%lu\n",
            n,texture.framebufferOnly,(unsigned long)texture.pixelFormat];
        [note writeToFile:[documents stringByAppendingPathComponent:[NSString stringWithFormat:@"gta-frame-%04u.txt",n]]
               atomically:YES encoding:NSUTF8StringEncoding error:nil];
        return;
    }
    id<MTLBuffer> buffer=[command.device newBufferWithLength:row*height options:MTLResourceStorageModeShared];
    id<MTLBlitCommandEncoder> blit=buffer ? [command blitCommandEncoder] : nil;
    if(!blit)return;
    [blit copyFromTexture:texture sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0)
               sourceSize:MTLSizeMake(width,height,1) toBuffer:buffer destinationOffset:0
   destinationBytesPerRow:row destinationBytesPerImage:row*height];
    [blit endEncoding];
    [command addCompletedHandler:^(id<MTLCommandBuffer> done) {
        const uint8_t *pixels=buffer.contents;uint64_t sum[3]={0},lit=0;
        for(NSUInteger i=0;i<width*height;i++) {
            const uint8_t *px=pixels+4*i;sum[0]+=px[2];sum[1]+=px[1];sum[2]+=px[0];
            if(px[0]>16 || px[1]>16 || px[2]>16)lit++;
        }
        double count=(double)(width*height);
        NSString *base=[documents stringByAppendingPathComponent:[NSString stringWithFormat:@"gta-frame-%04u",n]];
        [[NSData dataWithBytes:pixels length:row*height] writeToFile:[base stringByAppendingFormat:@"-%lux%lu.bgra",
            (unsigned long)width,(unsigned long)height] atomically:YES];
        NSString *note=[NSString stringWithFormat:@"present=%u status=%ld size=%lux%lu meanRGB=%.1f,%.1f,%.1f nonBlackFraction=%.4f\n",
            n,(long)done.status,(unsigned long)width,(unsigned long)height,sum[0]/count,sum[1]/count,sum[2]/count,lit/count];
        [note writeToFile:[base stringByAppendingString:@".txt"] atomically:YES encoding:NSUTF8StringEncoding error:nil];
    }];
}
#endif
static int32_t present_drawable(void *context,uint64_t native_command,uint64_t native_drawable,double duration) {
    if(!native_command || !native_drawable || !isfinite(duration) || duration<0 || duration>1)
        return (int32_t)0xc000000dU;
    if((uint64_t)(uintptr_t)context!=atomic_load_explicit(&surface_generation,memory_order_acquire))return (int32_t)0xc00000a3U;
    @autoreleasepool { @try {
        id<MTLCommandBuffer> command=(__bridge id<MTLCommandBuffer>)(void *)(uintptr_t)native_command;
        id<CAMetalDrawable> drawable=(__bridge id<CAMetalDrawable>)(void *)(uintptr_t)native_drawable;
        if(command.status>=MTLCommandBufferStatusCommitted || command.commandQueue.device!=drawable.texture.device)
            return (int32_t)0xc000000dU;
        // Evidence is produced by the compositor callback, not at encode/commit.
        // Capture no guest memory or bridge pointer: the callback may outlive it.
        uint64_t generation=atomic_load_explicit(&surface_generation,memory_order_acquire);
        [drawable addPresentedHandler:^(id<MTLDrawable> completed) {
            record_presented(generation,completed.presentedTime);
#ifdef PC_JF_FRAME_EVENT_TRACE
            fprintf(stderr,"[native-drawable-presented] id=%llu time=%.9f displayed=%u\n",
                (unsigned long long)completed.drawableID,completed.presentedTime,completed.presentedTime>0);
#endif
        }];
#ifdef PC_JF_FRAME_CAPTURE
        capture_frame(command,drawable.texture);
#endif
        if(duration>0)[command presentDrawable:drawable afterMinimumDuration:duration];
        else [command presentDrawable:drawable];
        return 0;
    } @catch(NSException *exception) { (void)exception;return (int32_t)0xc0000001U; } }
}
PCJitFreeMetalPresentationProvider pc_jf_metal_ios_presentation_provider(void) {
    return (PCJitFreeMetalPresentationProvider){(void *)(uintptr_t)atomic_load_explicit(&surface_generation,memory_order_acquire),
        next_drawable,present_drawable};
}

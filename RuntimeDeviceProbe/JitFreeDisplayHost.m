// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeDisplayHost.h"
#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <QuartzCore/CAMetalLayer.h>
#import <Metal/Metal.h>
#include <TargetConditionals.h>
#include <stdlib.h>
#include <time.h>

#if !TARGET_OS_IOS
#error This owned display host uses the signed iOS UIKit/Metal backend.
#endif
#if !__has_feature(objc_arc)
#error Compile this independent display host with ARC.
#endif

extern void madeira_display_set_layer(CAMetalLayer *layer);

#define SUCCESS UINT32_C(0)
#define INVALID_PARAMETER UINT32_C(0xc000000d)
#define INVALID_HANDLE UINT32_C(0xc0000008)
#define DEVICE_NOT_READY UINT32_C(0xc00000a3)
#define DEVICE_BUSY UINT32_C(0x80000011)
#define INSUFFICIENT_RESOURCES UINT32_C(0xc000009a)
#define UNSUCCESSFUL UINT32_C(0xc0000001)

@interface PCJFDisplayContainer : UIView
@property(nonatomic, strong) CAMetalLayer *surface;
@end
@implementation PCJFDisplayContainer
- (void)layoutSubviews {
    [super layoutSubviews];
    CGSize pixels=self.surface.drawableSize;
    if(pixels.width<=0 || pixels.height<=0)return;
    CGFloat scale=MIN(self.bounds.size.width/pixels.width,self.bounds.size.height/pixels.height);
    CGSize fit=CGSizeMake(pixels.width*scale,pixels.height*scale);
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    self.surface.frame=CGRectMake((self.bounds.size.width-fit.width)/2,
        (self.bounds.size.height-fit.height)/2,fit.width,fit.height);
    [CATransaction commit];
}
@end

@interface PCJFDisplayObservation : NSObject
@property(nonatomic) BOOL displayFinished;
@property(nonatomic) BOOL gpuFinished;
@property(nonatomic) BOOL cancelled;
@property(nonatomic, strong) NSNumber *key;
@end
@implementation PCJFDisplayObservation
@end

@interface PCJFDisplayState : NSObject
@property(nonatomic, strong) PCJFDisplayContainer *container;
@property(nonatomic, strong) CAMetalLayer *layer;
@property(nonatomic, strong) CAMetalLayer *previousLayer;
@property(nonatomic, strong) id<MTLDevice> device;
@property(nonatomic, strong) NSLock *lock;
@property(nonatomic, strong) NSMutableArray *observers;
@property(nonatomic, strong) NSMutableDictionary<NSNumber *,PCJFDisplayObservation *> *observations;
@property(nonatomic) uint64_t ownerIdentity;
@property(nonatomic) PCJitFreeDisplaySnapshot evidence;
@end
@implementation PCJFDisplayState
- (void)dealloc {
    for(id observer in self.observers)[NSNotificationCenter.defaultCenter removeObserver:observer];
}
@end

struct PCJitFreeDisplayHost { void *state; };
// Main-queue owned. The C owner and outstanding native observation blocks keep
// their state alive; this registry creates no independent lifetime cycle.
static __weak PCJFDisplayState *active_state;

static double uptime(void) {
    struct timespec now;
    if(clock_gettime(CLOCK_MONOTONIC,&now))return 0;
    return (double)now.tv_sec+(double)now.tv_nsec/1e9;
}
static int dimensions_valid(uint32_t width,uint32_t height) {
    return width && height && width<=4096 && height<=4096;
}
static void on_main(void (^block)(void)) {
    if(NSThread.isMainThread)block();else dispatch_sync(dispatch_get_main_queue(),block);
}
static PCJFDisplayState *owned_state(PCJitFreeDisplayHost *host,uint64_t owner) {
    if(!host || !host->state || !owner)return nil;
    PCJFDisplayState *state=(__bridge PCJFDisplayState *)host->state;
    return state.ownerIdentity==owner ? state : nil;
}
static UIWindow *foreground_window(void) {
    if(UIApplication.sharedApplication.applicationState!=UIApplicationStateActive)return nil;
    for(UIScene *scene in UIApplication.sharedApplication.connectedScenes) {
        if(![scene isKindOfClass:UIWindowScene.class] || scene.activationState!=UISceneActivationStateForegroundActive)continue;
        for(UIWindow *window in ((UIWindowScene *)scene).windows)
            if(window.isKeyWindow && !window.hidden && window.rootViewController.view)return window;
    }
    return nil;
}
static void refresh_visibility(PCJFDisplayState *state) {
    // Main thread only; notifications may hide a live surface, never destroy it.
    BOOL foreground=state.container.window && UIApplication.sharedApplication.applicationState==UIApplicationStateActive &&
        state.container.window.windowScene.activationState==UISceneActivationStateForegroundActive;
    BOOL landscape=state.container.bounds.size.width>=state.container.bounds.size.height &&
        state.container.bounds.size.height>0;
    [state.lock lock];
    PCJitFreeDisplaySnapshot evidence=state.evidence;
    evidence.foreground=foreground;evidence.landscape=landscape;
    state.evidence=evidence;
    BOOL visible=evidence.active && foreground && landscape;
    [state.lock unlock];
    state.container.hidden=!visible;
}

uint32_t pc_jf_display_host_prepare(uint64_t owner,uint32_t width,uint32_t height,
    uint64_t native_device,PCJitFreeDisplayHost **output) {
    if(!output)return INVALID_PARAMETER;
    *output=NULL;
    if(!owner || !dimensions_valid(width,height) || !native_device)return INVALID_PARAMETER;
    PCJitFreeDisplayHost *host=calloc(1,sizeof(*host));
    if(!host)return INSUFFICIENT_RESOURCES;
    __block PCJFDisplayState *state=nil;
    __block uint32_t status=SUCCESS;
    on_main(^{
        @try {
            UIWindow *window=foreground_window();
            if(!window) { status=DEVICE_NOT_READY;return; }
            id<MTLDevice> device=(__bridge id<MTLDevice>)(void *)(uintptr_t)native_device;
            if(![device conformsToProtocol:@protocol(MTLDevice)]) { status=INVALID_HANDLE;return; }
            state=[PCJFDisplayState new];state.ownerIdentity=owner;state.lock=[NSLock new];
            state.observers=[NSMutableArray new];state.observations=[NSMutableDictionary new];
            state.device=device;
            UIView *parent=window.rootViewController.view;
            PCJFDisplayContainer *container=[[PCJFDisplayContainer alloc] initWithFrame:parent.bounds];
            container.autoresizingMask=UIViewAutoresizingFlexibleWidth|UIViewAutoresizingFlexibleHeight;
            container.userInteractionEnabled=NO;container.hidden=YES;container.backgroundColor=UIColor.blackColor;
            CAMetalLayer *layer=[CAMetalLayer layer];layer.device=device;
            layer.pixelFormat=MTLPixelFormatBGRA8Unorm;layer.framebufferOnly=NO;
            layer.opaque=YES;layer.contentsScale=window.screen.scale;
            layer.drawableSize=CGSizeMake(width,height);layer.allowsNextDrawableTimeout=YES;
            container.surface=layer;[container.layer addSublayer:layer];
            state.container=container;state.layer=layer;
            PCJitFreeDisplaySnapshot evidence={0};
            evidence.owner_identity=owner;evidence.width=width;evidence.height=height;
            evidence.prepared=1;evidence.prepared_uptime=uptime();state.evidence=evidence;
            [parent addSubview:container];[container setNeedsLayout];[container layoutIfNeeded];
            __weak PCJFDisplayState *weakState=state;
            for(NSNotificationName name in @[UIApplicationWillResignActiveNotification,
                UIApplicationDidEnterBackgroundNotification,UIApplicationDidBecomeActiveNotification]) {
                id token=[NSNotificationCenter.defaultCenter addObserverForName:name object:nil
                    queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note) {
                        PCJFDisplayState *live=weakState;
                        if(!live)return;
                        if([note.name isEqualToString:UIApplicationWillResignActiveNotification] ||
                           [note.name isEqualToString:UIApplicationDidEnterBackgroundNotification]) {
                            [live.lock lock];PCJitFreeDisplaySnapshot value=live.evidence;value.foreground=0;live.evidence=value;[live.lock unlock];
                            live.container.hidden=YES;
                        } else refresh_visibility(live);
                    }];
                [state.observers addObject:token];
            }
            refresh_visibility(state);
        } @catch(NSException *exception) {
            (void)exception;[state.container removeFromSuperview];state=nil;status=UNSUCCESSFUL;
        }
    });
    if(status || !state) { free(host);return status ? status : INSUFFICIENT_RESOURCES; }
    host->state=(void *)CFBridgingRetain(state);*output=host;return SUCCESS;
}

uint32_t pc_jf_display_host_activate(PCJitFreeDisplayHost *host,uint64_t owner,
    uint64_t window,uint32_t width,uint32_t height,uint64_t previous_native_layer) {
    PCJFDisplayState *state=owned_state(host,owner);
    if(!state)return INVALID_HANDLE;
    if(!window || !dimensions_valid(width,height))return INVALID_PARAMETER;
    __block uint32_t status=SUCCESS;
    on_main(^{
        @try {
            refresh_visibility(state);
            [state.lock lock];PCJitFreeDisplaySnapshot evidence=state.evidence;[state.lock unlock];
            if(active_state || evidence.active) { status=DEVICE_BUSY;return; }
            if(!evidence.foreground || !evidence.landscape || !state.container.window) { status=DEVICE_NOT_READY;return; }
            CAMetalLayer *previous=previous_native_layer ? (__bridge CAMetalLayer *)(void *)(uintptr_t)previous_native_layer : nil;
            if(previous && (![previous isKindOfClass:CAMetalLayer.class] || previous==state.layer)) { status=INVALID_HANDLE;return; }
            state.previousLayer=previous;
            state.layer.drawableSize=CGSizeMake(width,height);
            [state.container setNeedsLayout];[state.container layoutIfNeeded];
            madeira_display_set_layer(state.layer);active_state=state;
            [state.lock lock];evidence=state.evidence;
            evidence.window_identity=window;evidence.width=width;evidence.height=height;
            evidence.active=1;evidence.shim_registered=1;evidence.activated_uptime=uptime();state.evidence=evidence;
            [state.lock unlock];refresh_visibility(state);
        } @catch(NSException *exception) { (void)exception;status=UNSUCCESSFUL; }
    });
    return status;
}

uint32_t pc_jf_display_host_resize(PCJitFreeDisplayHost *host,uint64_t owner,
    uint64_t window,uint32_t width,uint32_t height) {
    PCJFDisplayState *state=owned_state(host,owner);
    if(!state)return INVALID_HANDLE;
    if(!dimensions_valid(width,height))return INVALID_PARAMETER;
    __block uint32_t status=SUCCESS;
    on_main(^{
        [state.lock lock];PCJitFreeDisplaySnapshot evidence=state.evidence;[state.lock unlock];
        if(!window || !evidence.active || evidence.window_identity!=window || active_state!=state) { status=INVALID_HANDLE;return; }
        state.layer.drawableSize=CGSizeMake(width,height);
        [state.container setNeedsLayout];[state.container layoutIfNeeded];
        [state.lock lock];evidence=state.evidence;evidence.width=width;evidence.height=height;state.evidence=evidence;[state.lock unlock];
        refresh_visibility(state);
    });
    return status;
}

uint32_t pc_jf_display_host_native_layer(PCJitFreeDisplayHost *host,uint64_t owner,
    uint64_t window,uint64_t *native_layer) {
    if(!native_layer)return INVALID_PARAMETER;
    *native_layer=0;PCJFDisplayState *state=owned_state(host,owner);
    if(!state)return INVALID_HANDLE;
    __block uint32_t status=SUCCESS;
    on_main(^{
        refresh_visibility(state);
        [state.lock lock];PCJitFreeDisplaySnapshot evidence=state.evidence;[state.lock unlock];
        if(!window || evidence.window_identity!=window || !evidence.active || active_state!=state) { status=INVALID_HANDLE;return; }
        if(!evidence.foreground || !evidence.landscape || state.container.hidden) { status=DEVICE_NOT_READY;return; }
        *native_layer=(uint64_t)(uintptr_t)(__bridge void *)state.layer;
    });
    return status;
}

uint32_t pc_jf_display_host_observe_present(PCJitFreeDisplayHost *host,uint64_t owner,
    uint64_t window,uint64_t native_command_buffer,uint64_t native_drawable) {
    PCJFDisplayState *state=owned_state(host,owner);
    if(!state)return INVALID_HANDLE;
    uint64_t live_layer=0;
    uint32_t ready=pc_jf_display_host_native_layer(host,owner,window,&live_layer);
    if(ready)return ready;
    if(!native_command_buffer || !native_drawable)return INVALID_PARAMETER;
    @autoreleasepool {
        PCJFDisplayObservation *observation=nil;
        @try {
            id<MTLCommandBuffer> command=(__bridge id<MTLCommandBuffer>)(void *)(uintptr_t)native_command_buffer;
            id<CAMetalDrawable> drawable=(__bridge id<CAMetalDrawable>)(void *)(uintptr_t)native_drawable;
            if(![command conformsToProtocol:@protocol(MTLCommandBuffer)] || ![drawable conformsToProtocol:@protocol(CAMetalDrawable)] ||
                command.device!=state.device || drawable.layer!=state.layer || drawable.texture.device!=state.device ||
                command.status>=MTLCommandBufferStatusCommitted)return INVALID_HANDLE;
            [state.lock lock];PCJitFreeDisplaySnapshot evidence=state.evidence;
            NSNumber *key=@(native_command_buffer);
            BOOL dimensions=drawable.texture.width==evidence.width && drawable.texture.height==evidence.height;
            if(state.observations[key]) { [state.lock unlock];return DEVICE_BUSY; }
            if(!dimensions || evidence.present_observations==UINT32_MAX || evidence.pending_gpu>=32 || evidence.pending_display>=32) {
                [state.lock unlock];return dimensions ? INSUFFICIENT_RESOURCES : INVALID_PARAMETER;
            }
            observation=[PCJFDisplayObservation new];observation.key=key;state.observations[key]=observation;
            evidence.present_observations++;evidence.pending_gpu++;evidence.pending_display++;state.evidence=evidence;[state.lock unlock];
            [drawable addPresentedHandler:^(id<MTLDrawable> presented) {
                double actual=presented.presentedTime,observed=uptime();
                [state.lock lock];PCJitFreeDisplaySnapshot value=state.evidence;
                if(!observation.cancelled && !observation.displayFinished) {
                    observation.displayFinished=YES;if(value.pending_display)value.pending_display--;
                    if(actual>0) {
                        value.actual_presentations++;
                        if(!value.first_presentation_uptime) { value.first_presentation_uptime=observed;value.first_drawable_presentation_time=actual; }
                    } else value.missing_presentation_time++;
                    state.evidence=value;
                }
                if(observation.displayFinished && observation.gpuFinished)[state.observations removeObjectForKey:observation.key];
                [state.lock unlock];
            }];
            [command addCompletedHandler:^(id<MTLCommandBuffer> completed) {
                double observed=uptime();[state.lock lock];PCJitFreeDisplaySnapshot value=state.evidence;
                if(!observation.cancelled && !observation.gpuFinished) {
                    observation.gpuFinished=YES;if(value.pending_gpu)value.pending_gpu--;
                    if(completed.status==MTLCommandBufferStatusCompleted) {
                        value.gpu_completions++;if(!value.first_gpu_completion_uptime)value.first_gpu_completion_uptime=observed;
                    } else {
                        value.gpu_errors++;
                        if(!observation.displayFinished) { observation.displayFinished=YES;if(value.pending_display)value.pending_display--; }
                    }
                    state.evidence=value;
                }
                if(observation.displayFinished && observation.gpuFinished)[state.observations removeObjectForKey:observation.key];
                [state.lock unlock];
            }];
            return SUCCESS;
        } @catch(NSException *exception) {
            // Registration can partially succeed. Cancel its bookkeeping so
            // any previously installed callback cannot publish late evidence.
            (void)exception;
            [state.lock lock];PCJitFreeDisplaySnapshot value=state.evidence;
            value.observation_registration_failures++;
            if(observation && !observation.cancelled) {
                observation.cancelled=YES;
                if(!observation.gpuFinished && value.pending_gpu)value.pending_gpu--;
                if(!observation.displayFinished && value.pending_display)value.pending_display--;
                [state.observations removeObjectForKey:observation.key];
            }
            state.evidence=value;[state.lock unlock];return UNSUCCESSFUL;
        }
    }
}

uint32_t pc_jf_display_host_cancel_uncommitted(PCJitFreeDisplayHost *host,uint64_t owner,
    uint64_t window,uint64_t native_command_buffer) {
    PCJFDisplayState *state=owned_state(host,owner);
    if(!state || !native_command_buffer)return INVALID_HANDLE;
    @autoreleasepool {
        @try {
            id<MTLCommandBuffer> command=(__bridge id<MTLCommandBuffer>)(void *)(uintptr_t)native_command_buffer;
            if(![command conformsToProtocol:@protocol(MTLCommandBuffer)] || command.device!=state.device ||
               command.status>=MTLCommandBufferStatusCommitted)return INVALID_HANDLE;
            [state.lock lock];PCJitFreeDisplaySnapshot value=state.evidence;
            PCJFDisplayObservation *observation=state.observations[@(native_command_buffer)];
            if(!window || value.window_identity!=window || !observation || observation.cancelled) { [state.lock unlock];return INVALID_HANDLE; }
            observation.cancelled=YES;
            if(!observation.gpuFinished && value.pending_gpu)value.pending_gpu--;
            if(!observation.displayFinished && value.pending_display)value.pending_display--;
            value.cancelled_uncommitted++;state.evidence=value;
            [state.observations removeObjectForKey:observation.key];[state.lock unlock];return SUCCESS;
        } @catch(NSException *exception) { (void)exception;return UNSUCCESSFUL; }
    }
}

uint32_t pc_jf_display_host_snapshot(PCJitFreeDisplayHost *host,uint64_t owner,
    PCJitFreeDisplaySnapshot *output) {
    if(!output)return INVALID_PARAMETER;
    PCJFDisplayState *state=owned_state(host,owner);
    if(!state)return INVALID_HANDLE;
    on_main(^{ refresh_visibility(state); });
    [state.lock lock];*output=state.evidence;[state.lock unlock];return SUCCESS;
}

uint32_t pc_jf_display_host_deactivate(PCJitFreeDisplayHost *host,uint64_t owner) {
    PCJFDisplayState *state=owned_state(host,owner);
    if(!state)return INVALID_HANDLE;
    __block uint32_t status=SUCCESS;
    on_main(^{
        [state.lock lock];PCJitFreeDisplaySnapshot evidence=state.evidence;[state.lock unlock];
        if(!evidence.active || active_state!=state) { status=INVALID_HANDLE;return; }
        madeira_display_set_layer(state.previousLayer);active_state=nil;
        state.previousLayer=nil;
        [state.lock lock];evidence=state.evidence;evidence.active=0;evidence.shim_registered=0;state.evidence=evidence;[state.lock unlock];
        refresh_visibility(state);
    });
    return status;
}

uint32_t pc_jf_display_host_destroy(PCJitFreeDisplayHost **host_pointer,uint64_t owner) {
    if(!host_pointer)return INVALID_PARAMETER;
    PCJitFreeDisplayHost *host=*host_pointer;PCJFDisplayState *state=owned_state(host,owner);
    if(!state)return INVALID_HANDLE;
    __block uint32_t status=SUCCESS;
    on_main(^{
        [state.lock lock];PCJitFreeDisplaySnapshot evidence=state.evidence;[state.lock unlock];
        if(evidence.active || evidence.pending_gpu || evidence.pending_display || active_state==state) { status=DEVICE_BUSY;return; }
        [state.container removeFromSuperview];
    });
    if(status)return status;
    CFBridgingRelease(host->state);host->state=NULL;free(host);*host_pointer=NULL;return SUCCESS;
}

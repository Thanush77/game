#include "PreparedMetalSurface.h"
#include "PreparedFrameBudget.h"
#import <QuartzCore/QuartzCore.h>
#include <pthread.h>
#include <math.h>

@class JNPreparedMetalSurface;
@interface JNPreparedDisplayLinkProxy : NSObject
@property(weak) JNPreparedMetalSurface *surface;
- (void)tick:(CADisplayLink *)link;
@end
@interface JNPreparedMetalSurface : UIView
@property NSCondition *lock;
@property dispatch_group_t pending;
@property CADisplayLink *displayLink;
@property JNPreparedDisplayLinkProxy *proxy;
@property(atomic) BOOL attached;
@property BOOL applicationActive;
@property unsigned maximumFPS,submitted,presented,skipped,nonMonotonic,displayTicks;
@property JNPreparedFrameBudget budget;
@property double firstTime,lastTime,longestInterval;
@property NSMutableArray<NSDictionary *> *samples;
- (void)record:(id<MTLDrawable>)drawable sequence:(unsigned)sequence;
- (unsigned)refreshFrameBudget;
- (void)applyDisplayBudget;
- (void)powerStateChanged:(NSNotification *)notification;
@end
static pthread_mutex_t surface_lock=PTHREAD_MUTEX_INITIALIZER;
static __weak JNPreparedMetalSurface *active_surface;
static JNPreparedMetalSurface *surface(void) {
    pthread_mutex_lock(&surface_lock);JNPreparedMetalSurface *result=active_surface;pthread_mutex_unlock(&surface_lock);return result;
}
@implementation JNPreparedDisplayLinkProxy
- (void)tick:(CADisplayLink *)link {
    JNPreparedMetalSurface *view=self.surface;
    if(!view) { [link invalidate];return; }
    [view refreshFrameBudget];
    [view.lock lock];view.displayTicks++;[view.lock unlock];
}
@end
@implementation JNPreparedMetalSurface
+ (Class)layerClass { return CAMetalLayer.class; }
- (instancetype)initWithFrame:(CGRect)frame {
    self=[super initWithFrame:frame];
    if(self) {
        _lock=[NSCondition new];_pending=dispatch_group_create();_samples=[NSMutableArray array];
        _maximumFPS=(unsigned)UIScreen.mainScreen.maximumFramesPerSecond;
        _applicationActive=UIApplication.sharedApplication.applicationState==UIApplicationStateActive;
        jn_prepared_budget_update(&_budget,_maximumFPS,120,
            (int)NSProcessInfo.processInfo.thermalState,NSProcessInfo.processInfo.lowPowerModeEnabled,
            NSProcessInfo.processInfo.systemUptime);
        CAMetalLayer *layer=(CAMetalLayer *)self.layer;
        layer.device=MTLCreateSystemDefaultDevice();layer.pixelFormat=MTLPixelFormatBGRA8Unorm;
        layer.framebufferOnly=NO;layer.drawableSize=CGSizeMake(800,600);layer.maximumDrawableCount=3;layer.opaque=YES;
        _proxy=[JNPreparedDisplayLinkProxy new];_proxy.surface=self;
        _displayLink=[CADisplayLink displayLinkWithTarget:_proxy selector:@selector(tick:)];
        float target=(float)_budget.effectiveFPS;
        _displayLink.preferredFrameRateRange=CAFrameRateRangeMake(target,target,target);
        _displayLink.paused=YES;
        [_displayLink addToRunLoop:NSRunLoop.mainRunLoop forMode:NSRunLoopCommonModes];
        NSNotificationCenter *center=NSNotificationCenter.defaultCenter;
        for(NSString *name in @[NSProcessInfoThermalStateDidChangeNotification,NSProcessInfoPowerStateDidChangeNotification,
                               UIApplicationDidBecomeActiveNotification,UIApplicationWillResignActiveNotification])
            [center addObserver:self selector:@selector(powerStateChanged:) name:name object:nil];
    }
    return self;
}
- (void)didMoveToWindow {
    [super didMoveToWindow];
    [self.lock lock];self.attached=self.window!=nil;[self.lock broadcast];[self.lock unlock];
    [self applyDisplayBudget];
}
- (void)dealloc { [NSNotificationCenter.defaultCenter removeObserver:self];[_displayLink invalidate]; }
- (void)applyDisplayBudget {
    NSAssert(NSThread.isMainThread,@"Display policy belongs to the main thread");
    [self.lock lock];unsigned fps=self.budget.effectiveFPS;BOOL active=self.applicationActive;[self.lock unlock];
    float target=(float)fps;
    self.displayLink.preferredFrameRateRange=CAFrameRateRangeMake(target,target,target);
    self.displayLink.paused=!self.attached || !active;
}
- (void)powerStateChanged:(NSNotification *)notification {
    if(!NSThread.isMainThread) {
        dispatch_async(dispatch_get_main_queue(),^{ [self powerStateChanged:notification]; });return;
    }
    // WillResign arrives before applicationState necessarily changes.
    [self.lock lock];
    if([notification.name isEqualToString:UIApplicationWillResignActiveNotification])self.applicationActive=NO;
    if([notification.name isEqualToString:UIApplicationDidBecomeActiveNotification])self.applicationActive=YES;
    [self.lock broadcast];[self.lock unlock];
    [self refreshFrameBudget];
    [self applyDisplayBudget];
}
- (unsigned)refreshFrameBudget {
    NSProcessInfo *process=NSProcessInfo.processInfo;
    [self.lock lock];JNPreparedFrameBudget budget=self.budget;unsigned previous=budget.effectiveFPS;
    jn_prepared_budget_update(&budget,self.maximumFPS,budget.requestedFPS,
        (int)process.thermalState,process.lowPowerModeEnabled,process.systemUptime);
    self.budget=budget;[self.lock unlock];
    if(previous!=budget.effectiveFPS) {
        // Read the latest policy when the block runs, rather than applying a
        // stale queued rate after a more recent thermal reduction.
        if(NSThread.isMainThread)[self applyDisplayBudget];
        else dispatch_async(dispatch_get_main_queue(),^{ [self applyDisplayBudget]; });
    }
    return budget.effectiveFPS;
}
- (void)record:(id<MTLDrawable>)drawable sequence:(unsigned)sequence {
    double time=drawable.presentedTime;
    [self.lock lock];
    if(!isfinite(time) || time<=0)self.skipped++;
    else {
        if(self.presented && time<=self.lastTime)self.nonMonotonic++;
        if(self.presented && time>self.lastTime)self.longestInterval=MAX(self.longestInterval,time-self.lastTime);
        if(!self.presented)self.firstTime=time;
        self.lastTime=MAX(self.lastTime,time);self.presented++;
    }
    // Bounded observations; total counts/timing continue after this ring fills.
    if(self.samples.count==4096)[self.samples removeObjectAtIndex:0];
    [self.samples addObject:@{@"sequence":@(sequence),@"drawableID":@(drawable.drawableID),@"presentedTime":@(time)}];
    [self.lock unlock];dispatch_group_leave(self.pending);
}
@end
UIView *jn_prepared_metal_surface_create(void) {
    if(!NSThread.isMainThread)return nil;
    JNPreparedMetalSurface *view=[[JNPreparedMetalSurface alloc] initWithFrame:CGRectZero];
    pthread_mutex_lock(&surface_lock);active_surface=view;pthread_mutex_unlock(&surface_lock);return view;
}
int jn_prepared_metal_surface_active(void) { return surface().attached; }
int jn_prepared_metal_surface_set_frame_limit(unsigned limit) {
    JNPreparedMetalSurface *view=surface();if(!view || !limit || limit>120)return 0;
    [view.lock lock];JNPreparedFrameBudget budget=view.budget;budget.requestedFPS=limit;view.budget=budget;[view.lock unlock];
    [view refreshFrameBudget];return 1;
}
int jn_prepared_metal_surface_begin(void) {
    JNPreparedMetalSurface *view=surface();if(!view.attached)return 0;
    if(dispatch_group_wait(view.pending,dispatch_time(DISPATCH_TIME_NOW,3*NSEC_PER_SEC)))return 0;
    [view.lock lock];view.submitted=0;view.presented=0;view.skipped=0;view.nonMonotonic=0;view.displayTicks=0;
    view.firstTime=0;view.lastTime=0;view.longestInterval=0;[view.samples removeAllObjects];[view.lock unlock];return 1;
}
int jn_prepared_metal_surface_present(id<MTLTexture> texture,id<MTLCommandQueue> queue,unsigned interval) {
    JNPreparedMetalSurface *view=surface();
    if(!view.attached || !texture || !queue || interval>1 || texture.width!=800 || texture.height!=600 || texture.pixelFormat!=MTLPixelFormatBGRA8Unorm)return 0;
    // The game worker sleeps while the app is inactive, rather than rendering
    // into an invisible surface. Detach/foreground notifications wake it.
    [view.lock lock];
    while(view.attached && !view.applicationActive && !NSThread.isMainThread)[view.lock wait];
    BOOL available=view.attached && view.applicationActive;[view.lock unlock];
    if(!available)return 0;
    unsigned fps=[view refreshFrameBudget];
    CAMetalLayer *layer=(CAMetalLayer *)view.layer;
    id<CAMetalDrawable> drawable=[layer nextDrawable];if(!drawable)return 0;
    id<MTLCommandBuffer> command=[queue commandBuffer];id<MTLBlitCommandEncoder> blit=[command blitCommandEncoder];if(!blit)return 0;
    [blit copyFromTexture:texture sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0)
        sourceSize:MTLSizeMake(800,600,1) toTexture:drawable.texture destinationSlice:0 destinationLevel:0 destinationOrigin:MTLOriginMake(0,0,0)];
    [blit endEncoding];
    [view.lock lock];unsigned sequence=++view.submitted;[view.lock unlock];
    dispatch_group_enter(view.pending);
    [drawable addPresentedHandler:^(id<MTLDrawable> shown) { [view record:shown sequence:sequence]; }];
    // Apply the engine power ceiling even to a game's uncapped Present(0).
    // Bounded drawables provide backpressure to this synchronous render path.
    [command presentDrawable:drawable afterMinimumDuration:1.0/fps];
    [command commit];[command waitUntilCompleted];
    return command.status==MTLCommandBufferStatusCompleted && !command.error;
}
int jn_prepared_metal_surface_write_report(const char *path) {
    JNPreparedMetalSurface *view=surface();if(!view || !path)return 0;
    long pending=dispatch_group_wait(view.pending,dispatch_time(DISPATCH_TIME_NOW,3*NSEC_PER_SEC));
    [view refreshFrameBudget];
    [view.lock lock];double span=view.lastTime-view.firstTime;JNPreparedFrameBudget budget=view.budget;
    NSDictionary *report=@{@"schema":@"jsnow.native-metal-presentation/1",@"maximumScreenFPS":@(view.maximumFPS),@"requestedFPS":@(budget.requestedFPS),
        @"effectiveFrameCeiling":@(budget.effectiveFPS),@"thermalState":@(budget.thermalState),@"lowPowerMode":@(budget.lowPower!=0),
        @"frameCeilingReductions":@(budget.reductions),@"frameCeilingRecoveries":@(budget.recoveries),@"recoveryDelaySeconds":@30,
        @"framePolicy":@"nominal=request; fair<=60; serious<=30; critical/unknown<=15; low-power<=60; stable recovery30s; policy is not measured thermal qualification",
        @"submitted":@(view.submitted),@"presented":@(view.presented),@"skippedOrUnknown":@(view.skipped),@"nonMonotonicCallbacks":@(view.nonMonotonic),
        @"pendingTimedOut":@(pending!=0),@"firstPresentedTime":@(view.firstTime),@"lastPresentedTime":@(view.lastTime),@"spanSeconds":@(span),
        @"presentedPerSecond":@(span>0 && view.presented>1 ? (view.presented-1)/span:0),@"longestIntervalSeconds":@(view.longestInterval),
        @"displayLinkTicks":@(view.displayTicks),@"samples":[view.samples copy],@"observationCapacity":@4096,
        @"timingSource":@"MTLDrawable presentedTime; zero times excluded; not a physical-camera latency measurement"};
    [view.lock unlock];
    NSData *data=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
    return data && [data writeToFile:[NSString stringWithUTF8String:path] options:NSDataWritingAtomic error:nil];
}

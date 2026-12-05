#import "AndroidDisplay.h"
#import "CSConnection.h"
#import "CSConnectionDelegate.h"
#import "CSDisplay+Renderer.h"
#import "CSInput.h"
#import "CSMain.h"
#import "CSScreenshot.h"
#import "CSMetalRenderer.h"
#import <MetalKit/MetalKit.h>

@interface HALLOWObservedRenderer : CSMetalRenderer
@property (nonatomic, copy) dispatch_block_t updated;
@end
@implementation HALLOWObservedRenderer
- (void)invalidateRenderSource:(id<CSRenderSource>)source withCompletion:(completionCallback_t)completion {
    __weak typeof(self) weakSelf=self;
    [super invalidateRenderSource:source withCompletion:^{
        if (completion) completion();
        if (weakSelf.updated) weakSelf.updated();
    }];
}
- (void)renderSouce:(id<CSRenderSource>)source copyBuffer:(id<MTLBuffer>)buffer
             region:(MTLRegion)region sourceOffset:(NSUInteger)offset
  sourceBytesPerRow:(NSUInteger)stride completion:(completionCallback_t)completion {
    __weak typeof(self) weakSelf=self;
    [super renderSouce:source copyBuffer:buffer region:region sourceOffset:offset
      sourceBytesPerRow:stride completion:^{
        if (completion) completion();
        if (weakSelf.updated) weakSelf.updated();
    }];
}
@end

@interface HALLOWAndroidDisplayView () <CSConnectionDelegate>
@property (nonatomic, strong) MTKView *metalView;
@property (nonatomic, strong) HALLOWObservedRenderer *renderer;
@property (nonatomic, strong) CSConnection *connection;
@property (nonatomic, strong) CSDisplay *display;
@property (nonatomic, strong) CSInput *input;
@property (nonatomic, strong) NSTimer *connectTimer;
@property (nonatomic, strong) NSURL *reportURL;
@property (nonatomic, strong) NSDate *started;
@property (nonatomic, strong) NSDate *lastReport;
@property (nonatomic) NSUInteger completedUpdates;
@property (nonatomic) NSUInteger attempts;
@property (nonatomic) BOOL connected;
@property (nonatomic) BOOL screenshotRequested;
@end

@implementation HALLOWAndroidDisplayView
- (instancetype)initWithFrame:(CGRect)frame {
    if ((self=[super initWithFrame:frame])) {
        self.backgroundColor=UIColor.blackColor;
        _metalView=[[MTKView alloc] initWithFrame:self.bounds device:MTLCreateSystemDefaultDevice()];
        _metalView.autoresizingMask=UIViewAutoresizingFlexibleWidth|UIViewAutoresizingFlexibleHeight;
        _metalView.colorPixelFormat=MTLPixelFormatBGRA8Unorm;
        _metalView.preferredFramesPerSecond=30;
        _metalView.clearColor=MTLClearColorMake(0,0,0,1);
        _metalView.paused=YES;
        [self addSubview:_metalView];
        if (_metalView.device) {
            _renderer=[[HALLOWObservedRenderer alloc] initWithMetalKitView:_metalView];
            _metalView.delegate=_renderer;
            __weak typeof(self) weakSelf=self;
            _renderer.updated=^{ [weakSelf receivedDisplayUpdate]; };
        }
    }
    return self;
}
- (void)layoutSubviews {
    [super layoutSubviews];
    [self fitDisplay];
}
- (void)fitDisplay {
    CGSize size=self.display.displaySize, drawable=self.metalView.drawableSize;
    if (size.width>0 && size.height>0 && drawable.width>0 && drawable.height>0) {
        self.renderer.viewportScale=MIN(drawable.width/size.width,drawable.height/size.height);
        self.renderer.viewportOrigin=CGPointZero;
    }
}
- (void)record:(NSString *)stage error:(NSString *)error {
    if (!self.reportURL) return;
    CGSize size=self.display.displaySize;
    NSMutableDictionary *result=[@{
        @"buildID":[NSBundle.mainBundle objectForInfoDictionaryKey:@"CFBundleVersion"] ?: @"unknown",
        @"stage":stage,@"connected":@(self.connected),
        @"width":@(size.width),@"height":@(size.height),
        @"completedDisplayUpdates":@(self.completedUpdates),
        @"elapsedMilliseconds":@(-[self.started timeIntervalSinceNow]*1000),
        @"nativeJITSetupRequested":@NO,@"networkRequested":@NO,
        @"gameplayQualified":@NO,@"fpsQualified":@NO,
        @"renderer":self.metalView.device.name ?: @"unavailable"
    } mutableCopy];
    if (error) result[@"error"]=error;
    NSData *data=[NSJSONSerialization dataWithJSONObject:result options:NSJSONWritingSortedKeys error:NULL];
    [data writeToURL:self.reportURL options:NSDataWritingAtomic error:NULL];
    self.lastReport=NSDate.date;
}
- (void)receivedDisplayUpdate {
    dispatch_async(dispatch_get_main_queue(), ^{
        self.completedUpdates++;
        if (!self.lastReport || -[self.lastReport timeIntervalSinceNow]>=10 || self.completedUpdates==1) {
            [self record:@"displayUpdatesCompleted" error:nil];
        }
        // An owned PNG copy is evidence of the source, not an FPS claim.
        // Encode synchronously inside CocoaSpice's callback, before its
        // borrowed software canvas may be replaced. Never retain that canvas.
        if (!self.screenshotRequested && self.display.displaySize.width>8 && self.completedUpdates>=2) {
            self.screenshotRequested=YES;
            NSURL *url=[[self.reportURL URLByDeletingLastPathComponent] URLByAppendingPathComponent:@"android-display.png"];
            [self.display screenshotWithCompletion:^(CSScreenshot *shot) {
                NSData *png=shot ? UIImagePNGRepresentation(shot.image) : nil;
                if (png) [png writeToURL:url options:NSDataWritingAtomic error:NULL];
            }];
        }
    });
}
- (void)startWithSocketURL:(NSURL *)socketURL reportURL:(NSURL *)reportURL {
    NSAssert(NSThread.isMainThread,@"Display lifecycle must run on main thread");
    if (self.connection || self.connectTimer) return;
    self.reportURL=reportURL;self.started=NSDate.date;
    [NSFileManager.defaultManager removeItemAtURL:[[reportURL URLByDeletingLastPathComponent] URLByAppendingPathComponent:@"android-display.png"] error:NULL];
    if (!self.renderer || ![CSMain.sharedInstance spiceStart]) {
        [self record:@"displayStartupFailed" error:@"Metal device or SPICE context unavailable"];return;
    }
    [self record:@"waitingForLocalDisplaySocket" error:nil];
    __weak typeof(self) weakSelf=self;
    self.connectTimer=[NSTimer scheduledTimerWithTimeInterval:0.5 repeats:YES block:^(NSTimer *timer) {
        typeof(self) self=weakSelf;
        if (!self) { [timer invalidate];return; }
        if (![NSFileManager.defaultManager fileExistsAtPath:socketURL.path]) {
            if (++self.attempts>=120) {
                [timer invalidate];self.connectTimer=nil;
                [self record:@"displaySocketTimedOut" error:@"VM display socket did not appear"];
            }
            return;
        }
        [timer invalidate];self.connectTimer=nil;
        self.connection=[[CSConnection alloc] initWithUnixSocketFile:socketURL];
        self.connection.delegate=self;
        self.connection.audioEnabled=NO;
        if (![self.connection connect]) [self record:@"displayConnectionFailed" error:@"Local SPICE connection rejected"];
    }];
}
- (void)stop {
    [self.connectTimer invalidate];self.connectTimer=nil;
    [self.input releaseKeys];
    if (self.display) [self.display removeRenderer:self.renderer];
    [self.connection disconnect];self.connection.delegate=nil;
    self.connection=nil;self.display=nil;self.input=nil;
    self.metalView.paused=YES;
}
- (void)spiceConnected:(CSConnection *)connection {
    (void)connection;dispatch_async(dispatch_get_main_queue(), ^{
        self.connected=YES;[self record:@"localDisplayConnected" error:nil];
    });
}
- (void)spiceDisconnected:(CSConnection *)connection {
    (void)connection;dispatch_async(dispatch_get_main_queue(), ^{
        self.connected=NO;self.metalView.paused=YES;[self record:@"localDisplayDisconnected" error:nil];
    });
}
- (void)spiceError:(CSConnection *)connection code:(CSConnectionError)code message:(NSString *)message {
    (void)connection;dispatch_async(dispatch_get_main_queue(), ^{
        [self record:@"localDisplayError" error:message ?: [NSString stringWithFormat:@"SPICE error %ld",(long)code]];
    });
}
- (void)spiceDisplayCreated:(CSConnection *)connection display:(CSDisplay *)display {
    (void)connection;dispatch_async(dispatch_get_main_queue(), ^{
        if (self.display && self.display!=display) return;
        self.display=display;[display addRenderer:self.renderer];
        self.metalView.paused=NO;[self fitDisplay];[self record:@"displayCreated" error:nil];
    });
}
- (void)spiceDisplayUpdated:(CSConnection *)connection display:(CSDisplay *)display {
    (void)connection;dispatch_async(dispatch_get_main_queue(), ^{
        if (self.display==display) { [self fitDisplay];[self record:@"displayConfigured" error:nil]; }
    });
}
- (void)spiceDisplayDestroyed:(CSConnection *)connection display:(CSDisplay *)display {
    (void)connection;dispatch_async(dispatch_get_main_queue(), ^{
        if (self.display==display) { [display removeRenderer:self.renderer];self.display=nil;self.metalView.paused=YES; }
    });
}
- (void)spiceInputAvailable:(CSConnection *)connection input:(CSInput *)input {
    (void)connection;dispatch_async(dispatch_get_main_queue(), ^{ self.input=input; });
}
- (void)spiceInputUnavailable:(CSConnection *)connection input:(CSInput *)input {
    (void)connection;dispatch_async(dispatch_get_main_queue(), ^{ if (self.input==input) self.input=nil; });
}
- (void)spiceAgentConnected:(CSConnection *)connection supportingFeatures:(CSConnectionAgentFeature)features { (void)connection;(void)features; }
- (void)spiceAgentDisconnected:(CSConnection *)connection { (void)connection; }
- (void)spiceForwardedPortOpened:(CSConnection *)connection port:(CSPort *)port { (void)connection;(void)port; }
- (void)spiceForwardedPortClosed:(CSConnection *)connection port:(CSPort *)port { (void)connection;(void)port; }
@end

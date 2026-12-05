#import <UIKit/UIKit.h>

NS_ASSUME_NONNULL_BEGIN
// Private diagnostic frontend; uses only the VM's own local Unix socket.
@interface HALLOWAndroidDisplayView : UIView
- (void)startWithSocketURL:(NSURL *)socketURL reportURL:(NSURL *)reportURL NS_SWIFT_NAME(start(withSocket:report:));
- (void)stop;
@end
NS_ASSUME_NONNULL_END

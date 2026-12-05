// SPDX-License-Identifier: GPL-2.0-or-later
// Isolated, public-API CPU comparison app. No gameplay changes or debugger prep.
#import <UIKit/UIKit.h>
#import <sys/sysctl.h>
#import <unistd.h>
extern int pc_cpu_benchmark_run_file(const char *,const char *);
static int debugger_state(void) {
    int mib[4]={CTL_KERN,KERN_PROC,KERN_PROC_PID,getpid()};
    struct kinfo_proc info={0}; size_t bytes=sizeof(info);
    if (sysctl(mib,4,&info,&bytes,NULL,0)) return -1;
    return (info.kp_proc.p_flag & P_TRACED) ? 1 : 0;
}
@interface PCCpuController : UIViewController
@property(nonatomic,strong) UILabel *label;
@end
@implementation PCCpuController
- (void)viewDidLoad {
    [super viewDidLoad];
    self.view.backgroundColor=UIColor.blackColor;
    self.label=[[UILabel alloc] initWithFrame:self.view.bounds];
    self.label.autoresizingMask=UIViewAutoresizingFlexibleWidth|UIViewAutoresizingFlexibleHeight;
    self.label.textColor=UIColor.whiteColor; self.label.numberOfLines=0;
    self.label.textAlignment=NSTextAlignmentCenter;
    self.label.text=@"Comparing JIT-free CPU cores\nWindows routines only; no GTA test";
    [self.view addSubview:self.label];
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{
        int before=debugger_state();
        NSString *root=NSSearchPathForDirectoriesInDomains(NSDocumentDirectory,NSUserDomainMask,YES).firstObject;
        NSString *path=[root stringByAppendingPathComponent:@"cpu-cases.jsonl"];
        NSString *dll=[NSBundle.mainBundle pathForResource:@"ntdll" ofType:@"dll"];
        int result=dll ? pc_cpu_benchmark_run_file(dll.fileSystemRepresentation,path.fileSystemRepresentation) : 3;
        int after=debugger_state();
        NSMutableArray *cases=[NSMutableArray array];
        NSString *lines=[NSString stringWithContentsOfFile:path encoding:NSUTF8StringEncoding error:nil];
        for (NSString *line in [lines componentsSeparatedByString:@"\n"]) {
            if (!line.length) continue;
            id value=[NSJSONSerialization JSONObjectWithData:[line dataUsingEncoding:NSUTF8StringEncoding] options:0 error:nil];
            if ([value isKindOfClass:NSDictionary.class]) [cases addObject:value];
        }
        BOOL passed=result==0 && cases.count==18 && before==0 && after==0;
        for (NSDictionary *c in cases) {
            passed=passed && [c[@"blink"][@"passed"] boolValue] && [c[@"tci"][@"passed"] boolValue];
        }
        char model[128]={0}; size_t bytes=sizeof(model);
        sysctlbyname("hw.machine",model,&bytes,NULL,0);
        NSDictionary *report=@{@"scope":@"PHYSICAL IPHONE CPU LEAF FUNCTIONS ONLY",
            @"runID":NSUUID.UUID.UUIDString,@"recordedAt":[NSISO8601DateFormatter.new stringFromDate:NSDate.date],
            @"hardwareModel":@(model),@"osVersion":NSProcessInfo.processInfo.operatingSystemVersionString,
            @"passed":@(passed),@"exitCode":@(result),@"debuggerBefore":@(before),@"debuggerAfter":@(after),
            @"jitEnabled":@NO,@"networkRequested":@NO,@"debuggerPreparationRequested":@NO,
            @"hostExecutableAllocationRequested":@NO,@"gtaVTested":@NO,
            @"standaloneGta60SecondsQualified":@NO,@"fullWindowsIntegrationQualified":@NO,
            @"offlineDisconnectedTested":@NO,@"cases":cases};
        NSData *json=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted error:nil];
        [json writeToFile:[root stringByAppendingPathComponent:@"cpu-comparison.json"] atomically:YES];
        dispatch_async(dispatch_get_main_queue(),^{
            self.label.text=passed ? @"CPU comparison passed\n18 original Windows routine cases\nNo debugger preparation\nGTA startup not tested" : @"CPU comparison failed\nSee cpu-comparison.json\nGTA startup not tested";
        });
    });
}
@end
@interface PCCpuDelegate : UIResponder <UIApplicationDelegate>
@property(nonatomic,strong) UIWindow *window;
@end
@implementation PCCpuDelegate
- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)options {
    (void)app; (void)options;
    self.window=[[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    self.window.rootViewController=PCCpuController.new;
    [self.window makeKeyAndVisible]; return YES;
}
@end
int main(int argc,char **argv) {
    @autoreleasepool { return UIApplicationMain(argc,argv,nil,NSStringFromClass(PCCpuDelegate.class)); }
}

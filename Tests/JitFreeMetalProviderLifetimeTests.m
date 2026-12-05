// SPDX-License-Identifier: GPL-2.0-or-later
// Real Objective-C autorelease/deallocation across the provider's ARC boundary.
// Factory stand-ins implement the pinned DXMT ownership contract. No GPU/game.
#import <Foundation/Foundation.h>
#include "JitFreeMetalBridge.h"
#include <stdio.h>
static unsigned live, failures, checks;
@interface ProviderLifetimeObject : NSObject
@end
@implementation ProviderLifetimeObject
- (instancetype)init { self=[super init]; if (self) live++; return self; }
- (void)dealloc { live--; [super dealloc]; }
@end
static int32_t retainObject(void *args) {
    [(id)(uintptr_t)*(uint64_t *)args retain]; return 0;
}
static int32_t releaseObject(void *args) {
    [(id)(uintptr_t)*(uint64_t *)args release]; return 0;
}
static int32_t borrowedName(void *args) {
    ((uint64_t *)args)[1]=(uintptr_t)[[[ProviderLifetimeObject alloc] init] autorelease]; return 0;
}
static int32_t borrowedString(void *args) {
    ((uint64_t *)args)[2]=(uintptr_t)[[[ProviderLifetimeObject alloc] init] autorelease]; return 0;
}
static int32_t ownedString(void *args) {
    ((uint64_t *)args)[2]=(uintptr_t)[[ProviderLifetimeObject alloc] init]; return 0;
}
static int32_t ownedAndBorrowedError(void *args) {
    ((uint64_t *)args)[2]=(uintptr_t)[[[ProviderLifetimeObject alloc] init] autorelease];
    ((uint64_t *)args)[3]=(uintptr_t)[[ProviderLifetimeObject alloc] init]; return 0;
}
const void *dxmt_winemetal_unix_call_funcs[142] = {
    [0]=retainObject,[1]=releaseObject,[7]=borrowedName,[11]=borrowedName,
    [25]=ownedAndBorrowedError,[60]=borrowedString,[61]=ownedString,[90]=borrowedName
};
size_t pc_jf_metal_argument_bytes(uint32_t code) {
    switch(code) { case 0: case 1:return 8;case 7:case 11:case 90:return 16;
        case 25:return 32;case 60:case 61:return 24;default:return 0; }
}
static void check(const char *name,int passed) {
    checks++; if (!passed) failures++;
    printf("{\"case\":\"%s\",\"passed\":%s}\n",name,passed ? "true":"false");
}
int main(void) {
    @autoreleasepool {
        PCJitFreeMetalProvider p=pc_jf_metal_ios_provider();
        unsigned codes[]={7,60,61,11,90};
        const char *names[]={"device-name-survives-provider-pool","borrowed-string-survives-provider-pool",
            "owned-string-released-once","borrowed-command-buffer-retained","borrowed-logs-survive-provider-pool"};
        for (unsigned i=0;i<5;i++) {
            uint64_t args[4]={0}; unsigned output=(codes[i]==7 || codes[i]==11 || codes[i]==90) ? 1:2;
            int32_t status=p.call(p.context,codes[i],args,pc_jf_metal_argument_bytes(codes[i]));
            check(names[i],!status && args[output] && live==1);
            // Old provider intentionally fails the first two without sending
            // a message to its dangling pointer; the negative control stays safe.
            if (live) releaseObject(&args[output]);
            check("factory-lease-releases-without-leak",live==0);
        }
        uint64_t args[4]={0};
        int32_t status=p.call(p.context,25,args,sizeof(args));
        check("owned-library-and-borrowed-error-survive-pool",!status && live==2);
        if (live==2) { releaseObject(&args[2]); releaseObject(&args[3]); }
        check("owned-result-and-error-cleanup-balanced",live==0);
    }
    printf("{\"summary\":true,\"checks\":%u,\"failures\":%u}\n",checks,failures);
    return failures ? 1:0;
}

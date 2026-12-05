// Independent public Foundation reference, not a guest conversion substitute.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <TargetConditionals.h>
#include <stdlib.h>
#include <string.h>
#define DXMT_NATIVE 1
#include "../ThirdParty/downloads/madeira/research/dxmt/src/winemetal/winemetal_thunks.h"
#include "WebKitMetalStringOracle.h"
_Static_assert(sizeof(struct unixcall_nsstring_getcstring)==40,"original string ABI size");
_Static_assert(offsetof(struct unixcall_nsstring_getcstring,encoding)==24,"original encoding offset");
_Static_assert(offsetof(struct unixcall_nsstring_getcstring,ret)==32,"original BOOL offset");
char *pc_webkit_metal_string_oracle(void) {
    @autoreleasepool {
#if TARGET_OS_IOS
        id<MTLDevice> device=MTLCreateSystemDefaultDevice();
#else
        NSArray *devices=MTLCopyAllDevices();id<MTLDevice> device=devices.count?[devices[0] retain]:nil;[devices release];
#endif
        if(!device)return NULL;
        @try {
            NSString *name=device.name;NSMutableArray *cases=[NSMutableArray array];
            for(NSNumber *encoding in @[@(NSASCIIStringEncoding),@(NSUTF8StringEncoding),
                @(NSUTF16LittleEndianStringEncoding),@(NSUTF32LittleEndianStringEncoding)]) {
                NSUInteger n=[name lengthOfBytesUsingEncoding:encoding.unsignedLongLongValue];
                NSArray *sizes=@[@0,@1,@2,@(n?n-1:0),@(n),@(n+1),@(n+17),@4096];
                for(NSNumber *length in sizes) {
                    NSUInteger size=length.unsignedIntegerValue;uint8_t bytes[4096];memset(bytes,0xa5,sizeof(bytes));
                    BOOL converted=[name getCString:(char *)bytes maxLength:size encoding:encoding.unsignedLongLongValue];
                    NSMutableArray *values=[NSMutableArray array];
                    for(NSUInteger i=0;i<size;i++)[values addObject:@(bytes[i])];
                    [cases addObject:@{@"encoding":encoding,@"length":length,@"result":@(converted),@"bytes":values}];
                }
            }
            NSDictionary *e=@{@"name":name,@"cases":cases,@"reference":@"independent public Foundation getCString"};
            NSData *data=[NSJSONSerialization dataWithJSONObject:e options:0 error:NULL];if(!data)return NULL;
            char *copy=malloc(data.length+1);if(copy){memcpy(copy,data.bytes,data.length);copy[data.length]=0;}return copy;
        } @finally {[device release];}
    }
}

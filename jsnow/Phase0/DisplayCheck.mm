// SPDX-License-Identifier: GPL-3.0-or-later
// Mac bakery verification of the same display shader using a real game frame.
#import <AppKit/AppKit.h>
#import <Metal/Metal.h>
#import <CommonCrypto/CommonDigest.h>
#include <algorithm>
#include <cmath>

static NSString *digest(NSData *data) {
    unsigned char bytes[32]; CC_SHA256(data.bytes,(CC_LONG)data.length,bytes);
    NSMutableString *out=[NSMutableString string];
    for (unsigned char c:bytes) [out appendFormat:@"%02x",c];
    return out;
}
int main(int argc,const char **argv) {
    @autoreleasepool {
        if (argc!=4) return 2;
        [NSApplication sharedApplication];
        NSString *input=[NSString stringWithUTF8String:argv[1]],*libraryPath=[NSString stringWithUTF8String:argv[2]];
        NSString *destination=[NSString stringWithUTF8String:argv[3]];
        NSMutableDictionary *report=[@{@"passed":@NO,@"phoneUsed":@NO,@"fps120Qualified":@NO} mutableCopy];
        NSError *error=nil;
        do {
            NSData *data=[NSData dataWithContentsOfFile:input options:0 error:&error];
            if (data.length!=128000) { report[@"failure"]=@"Expected the original 320x200 RGB565 game capture"; break; }
            id<MTLDevice> device=MTLCreateSystemDefaultDevice();
            if (!device) { report[@"failure"]=@"No physical Mac Metal device in this launch context"; break; }
            report[@"device"]=device.name; report[@"inputSHA256"]=digest(data);
            id<MTLLibrary> library=[device newLibraryWithURL:[NSURL fileURLWithPath:libraryPath] error:&error];
            if (!library) break;
            MTLRenderPipelineDescriptor *pipeline=[[MTLRenderPipelineDescriptor alloc] init];
            pipeline.vertexFunction=[library newFunctionWithName:@"phase0_vertex"];
            pipeline.fragmentFunction=[library newFunctionWithName:@"phase0_pixel"];
            pipeline.colorAttachments[0].pixelFormat=MTLPixelFormatBGRA8Unorm;
            id<MTLRenderPipelineState> state=[device newRenderPipelineStateWithDescriptor:pipeline error:&error];
            if (!state) break;
            MTLTextureDescriptor *texture=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatR16Uint width:320 height:200 mipmapped:NO];
            texture.storageMode=MTLStorageModeShared; texture.usage=MTLTextureUsageShaderRead;
            id<MTLTexture> source=[device newTextureWithDescriptor:texture];
            texture.pixelFormat=MTLPixelFormatBGRA8Unorm;texture.usage=MTLTextureUsageRenderTarget;
            id<MTLTexture> output=[device newTextureWithDescriptor:texture];
            if (!source || !output) { report[@"failure"]=@"Actual GPU texture allocation failed"; break; }
            [source replaceRegion:MTLRegionMake2D(0,0,320,200) mipmapLevel:0 withBytes:data.bytes bytesPerRow:640];
            id<MTLCommandQueue> queue=[device newCommandQueue];
            id<MTLCommandBuffer> command=[queue commandBuffer];
            MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];
            pass.colorAttachments[0].texture=output;pass.colorAttachments[0].loadAction=MTLLoadActionClear;
            pass.colorAttachments[0].storeAction=MTLStoreActionStore;
            id<MTLRenderCommandEncoder> encoder=[command renderCommandEncoderWithDescriptor:pass];
            if (!encoder) { report[@"failure"]=@"Actual GPU encoder unavailable"; break; }
            [encoder setRenderPipelineState:state]; [encoder setFragmentTexture:source atIndex:0];
            [encoder drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
            [encoder endEncoding];[command commit];[command waitUntilCompleted];
            if (command.status!=MTLCommandBufferStatusCompleted) { error=command.error;break; }
            NSMutableData *pixels=[NSMutableData dataWithLength:256000];
            [output getBytes:pixels.mutableBytes bytesPerRow:1280 fromRegion:MTLRegionMake2D(0,0,320,200) mipmapLevel:0];
            auto raw=(const uint16_t *)data.bytes;auto result=(const uint8_t *)pixels.bytes;
            int maximum=0;
            for (unsigned i=0;i<64000;i++) {
                int value=raw[i];int expected[4]={(int)std::round((value&31)*255.0/31),(int)std::round(((value>>5)&63)*255.0/63),(int)std::round(((value>>11)&31)*255.0/31),255};
                for (unsigned c=0;c<4;c++) maximum=std::max(maximum,std::abs((int)result[i*4+c]-expected[c]));
            }
            report[@"maximumChannelDifference"]=@(maximum);report[@"checkedPixels"]=@64000;
            report[@"gpuOutputSHA256"]=digest(pixels);report[@"passed"]=@(maximum<=1);
            [pixels writeToFile:[destination stringByAppendingPathExtension:@"bgra8"] atomically:YES];
        } while (false);
        if (error) report[@"failure"]=error.localizedDescription;
        NSData *json=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
        [json writeToFile:destination atomically:YES];
        return [report[@"passed"] boolValue] ? 0 : 1;
    }
}

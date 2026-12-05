// SPDX-License-Identifier: GPL-3.0-or-later
// Mac-only semantic dependency check: load already-baked libraries; no compiler.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <cstdio>
#include <TargetConditionals.h>
#include "ShaderPixelProof.h"
static id<MTLFunction> load(id<MTLDevice> device,const char *path){
 NSData *bytes=[NSData dataWithContentsOfFile:[NSString stringWithUTF8String:path]];
 if(!bytes)return nil;
 dispatch_data_t data=dispatch_data_create(bytes.bytes,bytes.length,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{(void)bytes.length;});
 NSError *error=nil;id<MTLLibrary> library=[device newLibraryWithData:data error:&error];
 if(error){fprintf(stderr,"%s\n",error.localizedDescription.UTF8String);return nil;}
 return [library newFunctionWithName:@"jsnow_baked_entry"];
}
extern "C" int jn_baked_shader_pixels(const char *vertex,const char *pixel,const char *metadata,const char *output){@autoreleasepool{
 NSMutableDictionary *report=[@{@"passed":@NO,@"scope":@"Baked shader GPU pixels only; no game or FPS result",@"platform":TARGET_OS_IPHONE?@"iOS":@"macOS"} mutableCopy];
 int result=1;
 @try {do{
 id<MTLDevice> device=MTLCreateSystemDefaultDevice();
 if(!device){report[@"error"]=@"no-Metal-device";break;}
 report[@"device"]=device.name;
 id<MTLFunction> vs=load(device,vertex),ps=load(device,pixel);
 if(!vs || !ps){report[@"error"]=@"baked-Metal-function-unavailable";break;}
 NSData *meta=[NSData dataWithContentsOfFile:[NSString stringWithUTF8String:metadata]];
 NSDictionary *reflection=meta?[NSJSONSerialization JSONObjectWithData:meta options:0 error:nil]:nil;
 if(!reflection || [reflection[@"constantCount"] unsignedIntValue]!=1 || [reflection[@"constantTable"] unsignedIntValue]>30){report[@"error"]=@"unexpected-reflection";break;}
 unsigned slot=[reflection[@"constantTable"] unsignedIntValue];
 MTLRenderPipelineDescriptor *desc=[MTLRenderPipelineDescriptor new];desc.vertexFunction=vs;desc.fragmentFunction=ps;
 desc.colorAttachments[0].pixelFormat=MTLPixelFormatRGBA8Unorm;
 MTLVertexDescriptor *layout=[MTLVertexDescriptor new];layout.attributes[0].format=MTLVertexFormatFloat4;
 layout.attributes[0].bufferIndex=0;layout.layouts[0].stride=16;desc.vertexDescriptor=layout;
 NSError *error=nil;id<MTLRenderPipelineState> pipeline=[device newRenderPipelineStateWithDescriptor:desc error:&error];
 if(!pipeline || error){report[@"error"]=error.localizedDescription?:@"pipeline-unavailable";break;}
 id<MTLCommandQueue> queue=[device newCommandQueue];
 MTLTextureDescriptor *td=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:64 height:64 mipmapped:NO];
 td.storageMode=MTLStorageModeShared;td.usage=MTLTextureUsageRenderTarget;id<MTLTexture> target=[device newTextureWithDescriptor:td];
 const float positions[3][4]={{-0.8f,-0.8f,0,1},{0.8f,-0.8f,0,1},{0,0.8f,0,1}};
 id<MTLBuffer> vertices=[device newBufferWithBytes:positions length:sizeof(positions) options:MTLResourceStorageModeShared];
 id<MTLArgumentEncoder> arguments=[ps newArgumentEncoderWithBufferIndex:slot];
 if(!queue || !target || !vertices || !arguments){report[@"error"]=@"resource-or-argument-encoder-unavailable";break;}
 NSMutableArray *frames=[NSMutableArray array];BOOL match=YES;
 for(unsigned frame=0;frame<2;frame++){
  const float color[4]={frame?0.0f:1.0f,frame?1.0f:0.0f,0,1};
  id<MTLBuffer> constant=[device newBufferWithBytes:color length:sizeof(color) options:MTLResourceStorageModeShared];
  id<MTLBuffer> table=[device newBufferWithLength:arguments.encodedLength options:MTLResourceStorageModeShared];
  if(!constant || !table){report[@"error"]=@"constant-buffer-allocation";match=NO;break;}
  [arguments setArgumentBuffer:table offset:0];[arguments setBuffer:constant offset:0 atIndex:0];
  MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor new];pass.colorAttachments[0].texture=target;
  pass.colorAttachments[0].loadAction=MTLLoadActionClear;pass.colorAttachments[0].storeAction=MTLStoreActionStore;
  pass.colorAttachments[0].clearColor=MTLClearColorMake(0,0,0,1);
  id<MTLCommandBuffer> command=[queue commandBuffer];id<MTLRenderCommandEncoder> encoder=[command renderCommandEncoderWithDescriptor:pass];
  if(!command || !encoder){report[@"error"]=@"command-unavailable";match=NO;break;}
  [encoder setRenderPipelineState:pipeline];[encoder setCullMode:MTLCullModeNone];
  [encoder setVertexBuffer:vertices offset:0 atIndex:0];[encoder setFragmentBuffer:table offset:0 atIndex:slot];
  [encoder useResource:constant usage:MTLResourceUsageRead stages:MTLRenderStageFragment];
  [encoder drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];[encoder endEncoding];[command commit];[command waitUntilCompleted];
  if(command.status!=MTLCommandBufferStatusCompleted || command.error){report[@"error"]=command.error.localizedDescription?:@"GPU-command-failed";match=NO;break;}
  uint32_t pixels[4096];[target getBytes:pixels bytesPerRow:256 fromRegion:MTLRegionMake2D(0,0,64,64) mipmapLevel:0];
  uint32_t expected=frame?0xff00ff00U:0xff0000ffU;
  BOOL ok=pixels[2080]==expected && pixels[0]==0xff000000U;match&=ok;
  [frames addObject:@{@"frame":@(frame),@"centerRGBA":@(pixels[2080]),@"cornerRGBA":@(pixels[0]),@"expectedCenterRGBA":@(expected),@"passed":@(ok)}];
 }
 report[@"frames"]=frames;report[@"passed"]=@(match && frames.count==2);result=[report[@"passed"] boolValue]?0:1;
 }while(0);} @catch(NSException *e){report[@"error"]=e.reason?:@"Metal-exception";}
 NSData *data=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
 if(!data)return 2;
 if(output){if(![data writeToFile:[NSString stringWithUTF8String:output] options:NSDataWritingAtomic error:nil])return 2;}
 else {fwrite(data.bytes,1,data.length,stdout);fputc('\n',stdout);}
 return result;
}}

#if TARGET_OS_OSX
int main(int argc,char **argv){if(argc!=4)return 2;return jn_baked_shader_pixels(argv[1],argv[2],argv[3],nullptr);}
#endif

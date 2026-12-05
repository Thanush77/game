// SPDX-License-Identifier: GPL-3.0-or-later
// Mac-only oracle for two owned DXBC ICB loads. No original game shader draw.
#import <AppKit/AppKit.h>
#import <Metal/Metal.h>
#include <cstdio>
#include <cstring>

static id<MTLFunction> load(id<MTLDevice> device,const char *path,NSError **error) {
  NSData *data=[NSData dataWithContentsOfFile:[NSString stringWithUTF8String:path]];
  if(!data || data.length>16*1024*1024)return nil;
  dispatch_data_t bytes=dispatch_data_create(data.bytes,data.length,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{(void)data.length;});
  id<MTLLibrary> library=[device newLibraryWithData:bytes error:error];
  return library?[library newFunctionWithName:@"jsnow_baked_entry"]:nil;
}
int main(int argc,char **argv) {@autoreleasepool {
  if(argc!=5)return 2;
  [NSApplication sharedApplication];[NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];[NSApp finishLaunching];
  NSMutableDictionary *report=[@{@"passed":@NO,@"originalGameShaderDrawn":@NO,@"gameFrameProduced":@NO,
      @"phoneUsed":@NO,@"scope":@"two owned SM4 immediate-constant vector loads on Mac GPU"} mutableCopy];
  int result=1;
  @try {do {
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();if(!device){report[@"error"]=@"no-device";break;}
    report[@"device"]=device.name;NSError *error=nil;
    id<MTLFunction> vertex=load(device,argv[1],&error);
    id<MTLCommandQueue> queue=[device newCommandQueue];
    const float points[3][4]={{-.8f,-.8f,0,1},{.8f,-.8f,0,1},{0,.8f,0,1}};
    id<MTLBuffer> vertices=[device newBufferWithBytes:points length:sizeof(points) options:MTLResourceStorageModeShared];
    if(!vertex||!queue||!vertices){report[@"error"]=error.localizedDescription?:@"missing-resources";break;}
    const uint32_t expected[2][4]={{0x3e000000,0x3e800000,0x3f000000,0x3f800000},
                                  {0x3f400000,0x3f000000,0x3e800000,0x3f800000}};
    NSMutableArray *cases=[NSMutableArray array];BOOL all=YES;
    for(unsigned index=0;index<2;index++) {
      id<MTLFunction> pixel=load(device,argv[2+index],&error);
      MTLRenderPipelineDescriptor *descriptor=[MTLRenderPipelineDescriptor new];
      descriptor.vertexFunction=vertex;descriptor.fragmentFunction=pixel;descriptor.colorAttachments[0].pixelFormat=MTLPixelFormatRGBA32Float;
      MTLVertexDescriptor *layout=[MTLVertexDescriptor new];layout.attributes[0].format=MTLVertexFormatFloat4;
      layout.attributes[0].offset=0;layout.attributes[0].bufferIndex=0;layout.layouts[0].stride=16;descriptor.vertexDescriptor=layout;
      id<MTLRenderPipelineState> pipeline=pixel?[device newRenderPipelineStateWithDescriptor:descriptor error:&error]:nil;
      if(!pipeline||error){report[@"error"]=error.localizedDescription?:@"pipeline-rejected";all=NO;break;}
      MTLTextureDescriptor *td=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA32Float width:64 height:64 mipmapped:NO];
      td.storageMode=MTLStorageModeShared;td.usage=MTLTextureUsageRenderTarget;
      id<MTLTexture> texture=[device newTextureWithDescriptor:td];
      MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor new];pass.colorAttachments[0].texture=texture;
      pass.colorAttachments[0].loadAction=MTLLoadActionClear;pass.colorAttachments[0].storeAction=MTLStoreActionStore;
      pass.colorAttachments[0].clearColor=MTLClearColorMake(0,0,0,1);
      id<MTLCommandBuffer> command=[queue commandBuffer];id<MTLRenderCommandEncoder> encoder=[command renderCommandEncoderWithDescriptor:pass];
      if(!texture||!command||!encoder){report[@"error"]=@"draw-resources-unavailable";all=NO;break;}
      [encoder setRenderPipelineState:pipeline];[encoder setCullMode:MTLCullModeNone];
      [encoder setVertexBuffer:vertices offset:0 atIndex:0];
      [encoder drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];[encoder endEncoding];
      [command commit];[command waitUntilCompleted];
      if(command.status!=MTLCommandBufferStatusCompleted||command.error){report[@"error"]=command.error.localizedDescription?:@"gpu-command-failed";all=NO;break;}
      uint32_t data[64*64*4];[texture getBytes:data bytesPerRow:64*16 fromRegion:MTLRegionMake2D(0,0,64,64) mipmapLevel:0];
      unsigned center=(32*64+32)*4;BOOL match=!memcmp(data+center,expected[index],16);
      const uint32_t clear[4]={0,0,0,0x3f800000};match=match&&!memcmp(data,clear,16);all=all&&match;
      NSMutableArray *actual=[NSMutableArray array],*wanted=[NSMutableArray array];
      for(unsigned c=0;c<4;c++){[actual addObject:@(data[center+c])];[wanted addObject:@(expected[index][c])];}
      [cases addObject:@{@"case":@(index),@"centerBits":actual,@"expectedBits":wanted,@"cornerMatchesClear":@(!memcmp(data,clear,16)),@"passed":@(match)}];
    }
    report[@"cases"]=cases;report[@"passed"]=@(all&&cases.count==2);result=[report[@"passed"] boolValue]?0:1;
  }while(0);}@catch(NSException *error){report[@"error"]=error.reason?:@"Metal-exception";}
  NSData *data=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
  if(!data||![data writeToFile:[NSString stringWithUTF8String:argv[4]] options:NSDataWritingAtomic error:nil])return 2;
  return result;
}}

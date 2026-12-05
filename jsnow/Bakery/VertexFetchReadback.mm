// SPDX-License-Identifier: GPL-3.0-or-later
// Mac component check: original mesh bytes through Metal vertex fetch.
// The owned probe shader writes attributes to a buffer; no game pixels.
#import <AppKit/AppKit.h>
#import <Metal/Metal.h>
#include <cstdio>
#include <cstring>

static NSDictionary *readJSON(NSString *path) {
  NSData *data=[NSData dataWithContentsOfFile:path];
  return data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:nil]:nil;
}
static MTLVertexFormat format(NSString *name,unsigned *size) {
  if([name isEqual:@"float2"]){*size=8;return MTLVertexFormatFloat2;}
  if([name isEqual:@"float3"]){*size=12;return MTLVertexFormatFloat3;}
  if([name isEqual:@"uchar4Normalized"]){*size=4;return MTLVertexFormatUChar4Normalized;}
  *size=0;return MTLVertexFormatInvalid;
}
int main(int argc,char **argv) { @autoreleasepool {
  [NSApplication sharedApplication]; [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited]; [NSApp finishLaunching];
  NSString *input=nil,*output=nil;
  for(int i=1;i+1<argc;i++){
    if(!strcmp(argv[i],"--input"))input=[NSString stringWithUTF8String:argv[++i]];
    else if(!strcmp(argv[i],"--output"))output=[NSString stringWithUTF8String:argv[++i]];
  }
  if(!input || !output)return 2;
  NSMutableDictionary *report=[@{@"passed":@NO,@"gameFrameProduced":@NO,
    @"originalShaderExecuted":@NO,@"originalIndexedDrawExecuted":@NO,@"rasterizationEnabled":@NO,
    @"phoneUsed":@NO,@"probeVertexShaderExecuted":@NO} mutableCopy];
  int result=1;
  @try { do {
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();id<MTLCommandQueue> queue=[device newCommandQueue];
    NSDictionary *document=readJSON(input);NSArray *cases=document[@"cases"];
    if(!device || !queue || !cases.count || cases.count>2048){report[@"error"]=@"missing-bounded-input-or-device";break;}
    report[@"device"]=device.name;
    NSMutableDictionary *cache=[NSMutableDictionary dictionary];NSMutableArray *rows=[NSMutableArray array];BOOL all=YES;
    for(NSDictionary *entry in cases) { @autoreleasepool {
      NSDictionary *recipe=entry[@"plan"];NSArray *attrs=recipe[@"attributes"];
      NSUInteger stride=[recipe[@"vertexStride"] unsignedIntegerValue],count=[recipe[@"vertexCount"] unsignedIntegerValue];
      NSMutableDictionary *row=[@{@"key":entry[@"key"],@"passed":@NO} mutableCopy];[rows addObject:row];
      NSData *bytes=[NSData dataWithContentsOfFile:entry[@"vertexPath"]];
      NSUInteger length=count*attrs.count*16;
      if(!stride || stride>256 || !count || count>65535 || !attrs.count || attrs.count>16 ||
         bytes.length!=count*stride || length>32*1024*1024){row[@"error"]=@"buffer-bound";all=NO;continue;}
      NSString *key=entry[@"layoutKey"];
      id<MTLRenderPipelineState> pipeline=cache[key];NSError *error=nil;
      if(!pipeline){
        MTLVertexDescriptor *descriptor=[MTLVertexDescriptor new];unsigned seen=0;BOOL valid=YES;
        NSMutableString *source=[NSMutableString stringWithString:@"#include <metal_stdlib>\nusing namespace metal;\nstruct Probe {\n"];
        for(NSUInteger n=0;n<attrs.count;n++){
          NSDictionary *a=attrs[n];unsigned reg=[a[@"register"] unsignedIntValue],size=0;
          NSUInteger offset=[a[@"offset"] unsignedIntegerValue];MTLVertexFormat type=format(a[@"metalFormat"],&size);
          if(reg>=31 || !size || offset>stride || size>stride-offset || (seen&(1U<<reg))){valid=NO;break;}
          seen|=1U<<reg;descriptor.attributes[reg].format=type;descriptor.attributes[reg].offset=offset;
          descriptor.attributes[reg].bufferIndex=0;
          [source appendFormat:@"float4 a%lu [[attribute(%u)]];\n",(unsigned long)n,reg];
        }
        if(!valid){row[@"error"]=@"attribute-bound";all=NO;continue;}
        [source appendString:@"};\nvertex void fetch(Probe v [[stage_in]], uint id [[vertex_id]], device float4 *out [[buffer(1)]]) {\n"];
        for(NSUInteger n=0;n<attrs.count;n++)[source appendFormat:@"out[id * %lu + %lu] = v.a%lu;\n",(unsigned long)attrs.count,(unsigned long)n,(unsigned long)n];
        [source appendString:@"}\n"];
        id<MTLLibrary> library=[device newLibraryWithSource:source options:nil error:&error];
        MTLRenderPipelineDescriptor *p=[MTLRenderPipelineDescriptor new];
        p.vertexFunction=[library newFunctionWithName:@"fetch"];p.rasterizationEnabled=NO;
        descriptor.layouts[0].stride=stride;descriptor.layouts[0].stepFunction=MTLVertexStepFunctionPerVertex;
        p.vertexDescriptor=descriptor;
        pipeline=[device newRenderPipelineStateWithDescriptor:p error:&error];
        if(!pipeline){row[@"error"]=error.localizedDescription?:@"probe-pipeline";all=NO;continue;}
        cache[key]=pipeline;
      }
      id<MTLBuffer> vertices=[device newBufferWithBytes:bytes.bytes length:bytes.length options:MTLResourceStorageModeShared];
      id<MTLBuffer> fetched=[device newBufferWithLength:length options:MTLResourceStorageModeShared];
      if(!vertices || !fetched){row[@"error"]=@"buffer-allocation";all=NO;continue;}
      memset(fetched.contents,0xcd,length);
      MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];
      pass.renderTargetWidth=1;pass.renderTargetHeight=1;
      id<MTLCommandBuffer> command=[queue commandBuffer];id<MTLRenderCommandEncoder> encoder=[command renderCommandEncoderWithDescriptor:pass];
      if(!encoder){row[@"error"]=@"vertex-only-encoder";all=NO;continue;}
      [encoder setRenderPipelineState:pipeline];[encoder setVertexBuffer:vertices offset:0 atIndex:0];
      [encoder setVertexBuffer:fetched offset:0 atIndex:1];
      [encoder drawPrimitives:MTLPrimitiveTypePoint vertexStart:0 vertexCount:count];[encoder endEncoding];
      [command commit];[command waitUntilCompleted];
      if(command.status!=MTLCommandBufferStatusCompleted){row[@"error"]=command.error.localizedDescription?:@"command-failed";all=NO;continue;}
      NSString *name=[NSString stringWithFormat:@"fetch-%04lu.bin",(unsigned long)(rows.count-1)];
      NSString *dest=[[output stringByDeletingLastPathComponent] stringByAppendingPathComponent:name];
      NSData *data=[NSData dataWithBytes:fetched.contents length:length];
      if(![data writeToFile:dest options:NSDataWritingAtomic error:nil]){row[@"error"]=@"readback-write";all=NO;continue;}
      row[@"output"]=name;row[@"bytes"]=@(length);row[@"vertices"]=@(count);row[@"attributes"]=@(attrs.count);row[@"passed"]=@YES;
      report[@"probeVertexShaderExecuted"]=@YES;
    } }
    report[@"cases"]=rows;report[@"pipelineCount"]=@(cache.count);report[@"passed"]=@(all && rows.count==cases.count);
    result=[report[@"passed"] boolValue]?0:1;
  } while(0); } @catch(NSException *exception){report[@"error"]=exception.reason?:@"Metal-exception";}
  NSData *data=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
  if(!data || ![data writeToFile:output options:NSDataWritingAtomic error:nil])return 2;
  return result;
} }

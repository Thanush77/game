// SPDX-License-Identifier: GPL-3.0-or-later
// Mac-only original interleaved mesh/stage interface check; no game draw.
#import <AppKit/AppKit.h>
#import <Metal/Metal.h>
#include <cstdio>
#include <cstring>

static NSDictionary *json(NSString *path) {
  NSData *data=[NSData dataWithContentsOfFile:path];
  return data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:nil]:nil;
}
static id<MTLFunction> function(id<MTLDevice> device,NSString *path,NSError **error) {
  NSData *data=[NSData dataWithContentsOfFile:path]; if(!data || data.length>16*1024*1024) return nil;
  dispatch_data_t bytes=dispatch_data_create(data.bytes,data.length,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{(void)data.length;});
  id<MTLLibrary> library=[device newLibraryWithData:bytes error:error];
  return library ? [library newFunctionWithName:@"jsnow_baked_entry"]:nil;
}
static MTLVertexFormat format(NSString *name,unsigned *bytes) {
  const char *names[]={"float","float2","float3","float4","half2","half4","uchar4","uchar4Normalized","char4Normalized"};
  const MTLVertexFormat formats[]={MTLVertexFormatFloat,MTLVertexFormatFloat2,MTLVertexFormatFloat3,MTLVertexFormatFloat4,
    MTLVertexFormatHalf2,MTLVertexFormatHalf4,MTLVertexFormatUChar4,MTLVertexFormatUChar4Normalized,MTLVertexFormatChar4Normalized};
  const unsigned sizes[]={4,8,12,16,4,8,4,4,4};
  for(unsigned i=0;i<9;i++)if([name isEqual:[NSString stringWithUTF8String:names[i]]]){*bytes=sizes[i];return formats[i];}
  *bytes=0;return MTLVertexFormatInvalid;
}
int main(int argc,char **argv) { @autoreleasepool {
  [NSApplication sharedApplication]; [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited]; [NSApp finishLaunching];
  NSString *libraries=nil,*inputs=nil,*layouts=nil,*output=nil;
  for(int i=1;i+1<argc;i++) {
    if(!strcmp(argv[i],"--libraries")) libraries=[NSString stringWithUTF8String:argv[++i]];
    else if(!strcmp(argv[i],"--inputs")) inputs=[NSString stringWithUTF8String:argv[++i]];
    else if(!strcmp(argv[i],"--layouts")) layouts=[NSString stringWithUTF8String:argv[++i]];
    else if(!strcmp(argv[i],"--output")) output=[NSString stringWithUTF8String:argv[++i]];
  }
  if(!libraries || !inputs || !layouts || !output) return 2;
  NSMutableDictionary *report=[@{@"passed":@NO,@"gameDrawIssued":@NO,@"gameFrameProduced":@NO,
    @"gameplayQualified":@NO,@"phoneUsed":@NO,@"originalRenderStatesQualified":@NO,
    @"vertexFormatConversionExecuted":@NO,
    @"variant":@"Original interleaved mesh offsets/strides; typed32-bit MRT compatibility only; no original draw state"} mutableCopy];
  int result=1;
  @try { do {
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();
    if(!device) {report[@"error"]=@"no-Metal-device"; break;}
    report[@"device"]=device.name;
    NSDictionary *original=json(inputs),*layout=json(layouts);
    if(!original || !layout) {report[@"error"]=@"missing-bounded-candidate-input"; break;}
    NSMutableArray *rows=[NSMutableArray array]; BOOL all=YES;
    for(NSDictionary *pass in original[@"passes"]) {
      NSString *vertexHash=nil,*pixelHash=nil;
      for(NSDictionary *binding in pass[@"bindings"]) {
        if([binding[@"stage"] isEqual:@"vertex"]) vertexHash=binding[@"sha256"];
        else if([binding[@"stage"] isEqual:@"pixel"]) pixelHash=binding[@"sha256"];
      }
      NSMutableDictionary *row=[@{@"effect":pass[@"fxc"],@"technique":pass[@"technique"],@"passIndex":pass[@"passIndex"],@"passed":@NO} mutableCopy];
      row[@"recipeKey"]=pass[@"recipeKey"]?:@"missing";
      row[@"control"]=pass[@"control"]?:@NO;
      [rows addObject:row];
      if(!vertexHash || !pixelHash) {row[@"error"]=@"missing-original-stage-binding";all=NO;continue;}
      row[@"vertexSHA256"]=vertexHash;row[@"pixelSHA256"]=pixelHash;
      NSError *error=nil;
      id<MTLFunction> vs=function(device,pass[@"vertexLibraryPath"],&error);
      id<MTLFunction> ps=function(device,pass[@"pixelLibraryPath"],&error);
      if(!vs || !ps || vs.functionType!=MTLFunctionTypeVertex || ps.functionType!=MTLFunctionTypeFragment) {
        row[@"error"]=error.localizedDescription?:@"original-stage-unavailable";all=NO;continue;
      }
      NSDictionary *vertexLayout=nil,*pixelLayout=nil;
      for(NSDictionary *candidate in layout[@"programs"]) {
        if([candidate[@"programSHA256"] isEqual:vertexHash]) vertexLayout=candidate[@"layout"];
        if([candidate[@"programSHA256"] isEqual:pixelHash]) pixelLayout=candidate[@"layout"];
      }
      if(!vertexLayout || !pixelLayout) {row[@"error"]=@"missing-original-vertex-signature";all=NO;continue;}
      MTLRenderPipelineDescriptor *descriptor=[MTLRenderPipelineDescriptor new];
      descriptor.vertexFunction=vs;descriptor.fragmentFunction=ps;
      unsigned targetMask=0;BOOL validTargets=YES;
      for(NSDictionary *element in pixelLayout[@"outputs"]) {
        if(![[(NSString *)element[@"semantic"] lowercaseString] isEqual:@"sv_target"])continue;
        unsigned index=[element[@"index"] unsignedIntValue],type=[element[@"componentType"] unsignedIntValue];
        if(index>=8 || type<1 || type>3 || (targetMask&(1U<<index))){validTargets=NO;break;}
        descriptor.colorAttachments[index].pixelFormat=type==1?MTLPixelFormatRGBA32Uint:type==2?MTLPixelFormatRGBA32Sint:MTLPixelFormatRGBA32Float;
        targetMask|=1U<<index;
      }
      if(!validTargets || !targetMask){row[@"error"]=@"unsupported-original-target-signature";all=NO;continue;}
      row[@"renderTargetMask"]=@(targetMask);
      NSDictionary *recipe=pass[@"vertexRecipe"];
      MTLVertexDescriptor *attributes=[MTLVertexDescriptor new]; BOOL valid=recipe!=nil;
      NSUInteger stride=[recipe[@"vertexStride"] unsignedIntegerValue];unsigned present=0;
      if(!stride || stride>256)valid=NO;
      for(NSDictionary *input in recipe[@"attributes"]) {
        unsigned reg=[input[@"register"] unsignedIntValue],bytes=0;
        NSUInteger offset=[input[@"offset"] unsignedIntegerValue];
        MTLVertexFormat type=format(input[@"metalFormat"],&bytes);
        if(reg>=31 || type==MTLVertexFormatInvalid || !bytes || offset>stride || bytes>stride-offset ||
           (present&(1U<<reg)) || [input[@"bufferIndex"] unsignedIntValue]!=0) {valid=NO;break;}
        present|=1U<<reg;attributes.attributes[reg].format=type;
        attributes.attributes[reg].bufferIndex=0;attributes.attributes[reg].offset=offset;
      }
      NSMutableArray *observed=[NSMutableArray array];
      for(MTLAttribute *attribute in vs.stageInputAttributes) {
        [observed addObject:@{@"index":@(attribute.attributeIndex),@"active":@(attribute.active),@"type":@(attribute.attributeType)}];
        if(attribute.active && (attribute.attributeIndex>=31 || !(present&(1U<<attribute.attributeIndex))))valid=NO;
      }
      for(NSDictionary *missing in recipe[@"unusedMissingAttributes"]) {
        NSUInteger index=[missing[@"register"] unsignedIntegerValue];
        if(index>=31 || [missing[@"consumedMask"] unsignedIntValue]!=0)valid=NO;
        for(MTLAttribute *attribute in vs.stageInputAttributes)if(attribute.attributeIndex==index && attribute.active)valid=NO;
      }
      row[@"observedVertexAttributes"]=observed;
      if(!valid) {row[@"error"]=@"original-vertex-recipe-or-active-attribute-rejected";all=NO;continue;}
      attributes.layouts[0].stride=stride;attributes.layouts[0].stepFunction=MTLVertexStepFunctionPerVertex;
      descriptor.vertexDescriptor=attributes;
      MTLRenderPipelineReflection *reflection=nil;
      id<MTLRenderPipelineState> pipeline=[device newRenderPipelineStateWithDescriptor:descriptor options:MTLPipelineOptionBindingInfo reflection:&reflection error:&error];
      if(!pipeline || error) {row[@"error"]=error.localizedDescription?:@"pipeline-rejected";all=NO;continue;}
      row[@"vertexStride"]=@(stride);row[@"passed"]=@YES;
      row[@"vertexBindingCount"]=@(reflection.vertexBindings.count);
      row[@"fragmentBindingCount"]=@(reflection.fragmentBindings.count);
    }
    report[@"pipelines"]=rows;report[@"passed"]=@(all && rows.count==[original[@"passes"] count] && rows.count>0);result=[report[@"passed"] boolValue]?0:1;
  } while(0); } @catch(NSException *error) {report[@"error"]=error.reason?:@"Metal-exception";}
  NSData *data=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
  if(!data || ![data writeToFile:output options:NSDataWritingAtomic error:nil]) return 2;
  return result;
} }

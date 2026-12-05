// SPDX-License-Identifier: GPL-3.0-or-later
// Mac-only original material-family stage interfaces; no game draw.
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
static MTLVertexFormat format(unsigned component,unsigned width) {
  const MTLVertexFormat formats[3][4]={
    {MTLVertexFormatUInt,MTLVertexFormatUInt2,MTLVertexFormatUInt3,MTLVertexFormatUInt4},
    {MTLVertexFormatInt,MTLVertexFormatInt2,MTLVertexFormatInt3,MTLVertexFormatInt4},
    {MTLVertexFormatFloat,MTLVertexFormatFloat2,MTLVertexFormatFloat3,MTLVertexFormatFloat4}};
  return component>=1 && component<=3 && width>=1 && width<=4 ? formats[component-1][width-1]:MTLVertexFormatInvalid;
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
    @"variant":@"SM4 original material stages; declared typed32-bit MRT targets, no blend/multisampling"} mutableCopy];
  int result=1;
  @try { do {
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();
    if(!device) {report[@"error"]=@"no-Metal-device"; break;}
    report[@"device"]=device.name;
    NSDictionary *original=json(inputs),*layout=json(layouts),*compiled=json([libraries stringByAppendingPathComponent:@"receipt.json"]);
    if(!original || !layout || !compiled) {report[@"error"]=@"missing-bounded-candidate-input"; break;}
    NSMutableArray *rows=[NSMutableArray array]; BOOL all=YES;
    for(NSDictionary *pass in original[@"passes"]) {
      NSString *vertexHash=nil,*pixelHash=nil;
      for(NSDictionary *binding in pass[@"bindings"]) {
        if([binding[@"stage"] isEqual:@"vertex"]) vertexHash=binding[@"sha256"];
        else if([binding[@"stage"] isEqual:@"pixel"]) pixelHash=binding[@"sha256"];
      }
      NSMutableDictionary *row=[@{@"effect":pass[@"fxc"],@"technique":pass[@"technique"],@"passIndex":pass[@"passIndex"],@"passed":@NO} mutableCopy];
      [rows addObject:row];
      if(!vertexHash || !pixelHash) {row[@"error"]=@"missing-original-stage-binding";all=NO;continue;}
      row[@"vertexSHA256"]=vertexHash;row[@"pixelSHA256"]=pixelHash;
      NSError *error=nil;
      id<MTLFunction> vs=function(device,[libraries stringByAppendingPathComponent:[@"macos/" stringByAppendingString:[vertexHash stringByAppendingString:@".metallib"]]],&error);
      id<MTLFunction> ps=function(device,[libraries stringByAppendingPathComponent:[@"macos/" stringByAppendingString:[pixelHash stringByAppendingString:@".metallib"]]],&error);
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
      MTLVertexDescriptor *attributes=[MTLVertexDescriptor new]; unsigned offset=0; BOOL valid=YES;
      for(NSDictionary *input in vertexLayout[@"inputs"]) {
        if([input[@"systemValue"] unsignedIntValue]) continue;
        unsigned reg=[input[@"register"] unsignedIntValue],mask=[input[@"mask"] unsignedIntValue];
        unsigned width=__builtin_popcount(mask);
        MTLVertexFormat type=format([input[@"componentType"] unsignedIntValue],width);
        if(reg>=31 || !width || mask!=((1U<<width)-1) || type==MTLVertexFormatInvalid) {valid=NO;break;}
        attributes.attributes[reg].format=type;attributes.attributes[reg].bufferIndex=0;
        attributes.attributes[reg].offset=offset;offset+=16;
      }
      if(!valid) {row[@"error"]=@"unsupported-original-vertex-layout";all=NO;continue;}
      if(offset){attributes.layouts[0].stride=offset;descriptor.vertexDescriptor=attributes;}
      MTLRenderPipelineReflection *reflection=nil;
      id<MTLRenderPipelineState> pipeline=[device newRenderPipelineStateWithDescriptor:descriptor options:MTLPipelineOptionBindingInfo reflection:&reflection error:&error];
      if(!pipeline || error) {row[@"error"]=error.localizedDescription?:@"pipeline-rejected";all=NO;continue;}
      row[@"vertexStride"]=@(offset);row[@"passed"]=@YES;
      row[@"vertexBindingCount"]=@(reflection.vertexBindings.count);
      row[@"fragmentBindingCount"]=@(reflection.fragmentBindings.count);
    }
    report[@"pipelines"]=rows;report[@"passed"]=@(all && rows.count==[original[@"passes"] count] && rows.count>0);result=[report[@"passed"] boolValue]?0:1;
  } while(0); } @catch(NSException *error) {report[@"error"]=error.reason?:@"Metal-exception";}
  NSData *data=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
  if(!data || ![data writeToFile:output options:NSDataWritingAtomic error:nil]) return 2;
  return result;
} }

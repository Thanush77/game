#include "../Graphics/PreparedShaders.h"
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
extern "C" int jn_cpu_debugger_state(void);

static id<MTLFunction> function_for(id<MTLDevice> device,const JNPreparedShader *shader) {
    NSData *bytes=[NSData dataWithBytes:shader->library length:shader->library_bytes];
    dispatch_data_t data=dispatch_data_create(bytes.bytes,bytes.length,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{ (void)bytes.length; });
    NSError *error=nil;id<MTLLibrary> library=[device newLibraryWithData:data error:&error];
    if(error)return nil;
    return [library newFunctionWithName:[NSString stringWithUTF8String:shader->function_name]];
}
static NSDictionary *render_triangle(const JNPreparedShader *vertex,const JNPreparedShader *pixel) {
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();
    id<MTLFunction> vs=function_for(device,vertex),ps=function_for(device,pixel);
    if(!device || !vs || !ps)return @{@"passed":@NO,@"error":@"prepared-function-unavailable"};
    MTLRenderPipelineDescriptor *description=[MTLRenderPipelineDescriptor new];
    description.vertexFunction=vs;description.fragmentFunction=ps;description.colorAttachments[0].pixelFormat=MTLPixelFormatRGBA8Unorm;
    MTLVertexDescriptor *layout=[MTLVertexDescriptor new];
    layout.attributes[0].format=MTLVertexFormatFloat4;layout.attributes[0].offset=0;layout.attributes[0].bufferIndex=0;
    layout.layouts[0].stride=16;description.vertexDescriptor=layout;
    NSError *error=nil;id<MTLRenderPipelineState> pipeline=[device newRenderPipelineStateWithDescriptor:description error:&error];
    if(!pipeline || error)return @{@"passed":@NO,@"error":error.localizedDescription ?: @"pipeline-unavailable"};
    id<MTLCommandQueue> queue=[device newCommandQueue];
    MTLTextureDescriptor *texture_description=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:64 height:64 mipmapped:NO];
    texture_description.storageMode=MTLStorageModeShared;texture_description.usage=MTLTextureUsageRenderTarget;
    id<MTLTexture> target=[device newTextureWithDescriptor:texture_description];
    const float points[3][4]={{-0.8f,-0.8f,0,1},{0.8f,-0.8f,0,1},{0,0.8f,0,1}};
    id<MTLBuffer> vertices=[device newBufferWithBytes:points length:sizeof(points) options:MTLResourceStorageModeShared];
    if(!queue || !target || !vertices)return @{@"passed":@NO,@"error":@"render-resources-unavailable"};
    NSMutableArray *frames=[NSMutableArray array];BOOL passed=YES;
    for(unsigned frame=0;frame<2;frame++) {
        const float color[4]={frame ? 0.0f : 1.0f,frame ? 1.0f : 0.0f,0,1};
        id<MTLBuffer> constant=[device newBufferWithBytes:color length:sizeof(color) options:MTLResourceStorageModeShared];
        if(!constant || pixel->constant_count!=1 || pixel->constant_table>30)return @{@"passed":@NO,@"error":@"unexpected-constant-layout"};
        uint64_t address=constant.gpuAddress;
        MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor new];
        pass.colorAttachments[0].texture=target;pass.colorAttachments[0].loadAction=MTLLoadActionClear;
        pass.colorAttachments[0].storeAction=MTLStoreActionStore;pass.colorAttachments[0].clearColor=MTLClearColorMake(0,0,0,1);
        id<MTLCommandBuffer> command=[queue commandBuffer];id<MTLRenderCommandEncoder> encoder=[command renderCommandEncoderWithDescriptor:pass];
        if(!command || !encoder)return @{@"passed":@NO,@"error":@"command-unavailable"};
        [encoder setRenderPipelineState:pipeline];[encoder setCullMode:MTLCullModeNone];
        [encoder setVertexBuffer:vertices offset:0 atIndex:0];
        [encoder setFragmentBytes:&address length:sizeof(address) atIndex:pixel->constant_table];
        [encoder useResource:constant usage:MTLResourceUsageRead stages:MTLRenderStageFragment];
        [encoder drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];[encoder endEncoding];
        [command commit];[command waitUntilCompleted];
        if(command.status!=MTLCommandBufferStatusCompleted || command.error)return @{@"passed":@NO,@"error":command.error.localizedDescription ?: @"gpu-command-failed"};
        uint32_t pixels[64*64];[target getBytes:pixels bytesPerRow:64*4 fromRegion:MTLRegionMake2D(0,0,64,64) mipmapLevel:0];
        uint32_t center=pixels[32*64+32],corner=pixels[0],expected=frame ? 0xff00ff00U : 0xff0000ffU;
        BOOL match=center==expected && corner==0xff000000U;passed&=match;
        [frames addObject:@{@"frame":@(frame),@"centerRGBA":@(center),@"cornerRGBA":@(corner),@"expectedCenterRGBA":@(expected),@"passed":@(match)}];
    }
    return @{@"passed":@(passed),@"frames":frames,@"scope":@"Actual GPU pixels from prepared DXBC vertex/pixel shaders; no Windows process or gameplay"};
}
int jn_prepared_shader_device_checks(const char *fixture_directory,const char *cache_directory,const char *report_path) {
    @autoreleasepool {
        NSMutableDictionary *report=[@{@"schema":@"jsnow.prepared-shaders-device/1",@"runID":NSUUID.UUID.UUIDString,
            @"processID":@(NSProcessInfo.processInfo.processIdentifier),@"build":[NSBundle.mainBundle objectForInfoDictionaryKey:@"CFBundleVersion"] ?: @"unknown",
            @"scope":@"M4 shader-preparation dependency only; not a prepared Windows D3D11 process",@"gameplayQualified":@NO,@"fpsQualified":@NO,
            @"fullM4Qualified":@NO,@"uploadIntegrated":@NO} mutableCopy];
        int debugger_before=jn_cpu_debugger_state();report[@"debuggerBefore"]=@(debugger_before);
        BOOL passed=NO;JNPreparedShader vertex={},pixel={},cached_vertex={},cached_pixel={},variant={},rejected={};
        do {
            if(debugger_before!=0) { report[@"error"]=@"debugger-precondition";break; }
            NSString *folder=[NSString stringWithUTF8String:fixture_directory];
            NSData *vs=[NSData dataWithContentsOfFile:[folder stringByAppendingPathComponent:@"vertex.dxbc"]];
            NSData *ps=[NSData dataWithContentsOfFile:[folder stringByAppendingPathComponent:@"pixel.dxbc"]];
            if(!vs || !ps) { report[@"error"]=@"missing-fixture-bytecode";break; }
            JNShaderRequest vs_request={(const uint8_t *)vs.bytes,nullptr,vs.length,0,1,UINT32_MAX,0};
            JNShaderRequest ps_request={(const uint8_t *)ps.bytes,(const uint8_t *)vs.bytes,ps.length,vs.length,0,UINT32_MAX,1};
            CFAbsoluteTime began=CFAbsoluteTimeGetCurrent();
            int first=jn_shader_prepare(&vs_request,cache_directory,&vertex);
            int second=jn_shader_prepare(&ps_request,cache_directory,&pixel);
            report[@"preparationMilliseconds"]=@((CFAbsoluteTimeGetCurrent()-began)*1000);
            report[@"vertexStatus"]=@(first);report[@"pixelStatus"]=@(second);
            report[@"initialVertexCacheHit"]=@(vertex.cache_hit);report[@"initialPixelCacheHit"]=@(pixel.cache_hit);
            if(first || second)break;
            int reuse_vs=jn_shader_prepare(&vs_request,cache_directory,&cached_vertex);
            int reuse_ps=jn_shader_prepare(&ps_request,cache_directory,&cached_pixel);
            BOOL reused=!reuse_vs && !reuse_ps && cached_vertex.cache_hit && cached_pixel.cache_hit &&
                vertex.library_bytes==cached_vertex.library_bytes && pixel.library_bytes==cached_pixel.library_bytes &&
                !memcmp(vertex.library,cached_vertex.library,vertex.library_bytes) && !memcmp(pixel.library,cached_pixel.library,pixel.library_bytes);
            report[@"byteExactCacheReuse"]=@(reused);report[@"vertexLibraryBytes"]=@(vertex.library_bytes);report[@"pixelLibraryBytes"]=@(pixel.library_bytes);
            report[@"vertexCacheKey"]=[NSString stringWithUTF8String:vertex.cache_key];report[@"pixelCacheKey"]=[NSString stringWithUTF8String:pixel.cache_key];
            JNShaderRequest changed=ps_request;changed.sample_mask=1;
            BOOL variant_separate=!jn_shader_prepare(&changed,cache_directory,&variant) && strcmp(variant.cache_key,pixel.cache_key);
            report[@"pipelineVariantKeySeparated"]=@(variant_separate);
            JNShaderRequest wrong_stage=vs_request;wrong_stage.stage=0;
            BOOL stage_rejected=jn_shader_prepare(&wrong_stage,cache_directory,&rejected)==JN_SHADER_INPUT && !rejected.library;
            NSMutableData *invalid=[vs mutableCopy];((uint8_t *)invalid.mutableBytes)[24]^=1;
            JNShaderRequest bad=vs_request;bad.bytecode=(const uint8_t *)invalid.bytes;
            BOOL malformed_rejected=jn_shader_prepare(&bad,cache_directory,&rejected)==JN_SHADER_INPUT && !rejected.library;
            report[@"wrongStageRejected"]=@(stage_rejected);report[@"malformedContainerRejected"]=@(malformed_rejected);
            NSString *cache=[NSString stringWithUTF8String:cache_directory];
            NSString *variant_path=[cache stringByAppendingPathComponent:[[NSString stringWithUTF8String:variant.cache_key] stringByAppendingString:@".json"]];
            NSData *variant_original=[NSData dataWithContentsOfFile:variant_path];
            BOOL corrupt_rejected=NO;
            if(variant_original && [@"invalid-json" writeToFile:variant_path atomically:YES encoding:NSUTF8StringEncoding error:nil]) {
                corrupt_rejected=jn_shader_prepare(&changed,cache_directory,&rejected)==JN_SHADER_CACHE && !rejected.library;
                if(![variant_original writeToFile:variant_path options:NSDataWritingAtomic error:nil])corrupt_rejected=NO;
            }
            report[@"corruptedCacheRejectedAndFixtureRestored"]=@(corrupt_rejected);
            NSDictionary *rendered=render_triangle(&vertex,&pixel);report[@"gpuReadback"]=rendered;
            passed=reused && variant_separate && stage_rejected && malformed_rejected && corrupt_rejected && [rendered[@"passed"] boolValue];
        } while(0);
        jn_shader_release(&vertex);jn_shader_release(&pixel);jn_shader_release(&cached_vertex);jn_shader_release(&cached_pixel);jn_shader_release(&variant);jn_shader_release(&rejected);
        int debugger_after=jn_cpu_debugger_state();report[@"debuggerAfter"]=@(debugger_after);passed=passed && debugger_after==0;
        report[@"passed"]=@(passed);report[@"status"]=passed ? @"PREPARED_SHADER_CACHE_AND_GPU_PIXELS_PASS" : @"PREPARED_SHADER_CHECK_INCOMPLETE";
        NSData *encoded=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
        if(!encoded || ![encoded writeToFile:[NSString stringWithUTF8String:report_path] options:NSDataWritingAtomic error:nil])return 2;
        return passed ? 0 : 1;
    }
}

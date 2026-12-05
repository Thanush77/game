#include "PreparedD3D11.h"
#include "PreparedShaders.h"
#include "PreparedGraphicsBackend.h"
#include "PreparedMetalSurface.h"
#include "airconv_public.h"
#include "../Windows/PreparedAddressSpace.h"
extern "C" {
#include "../Windows/PreparedPE.h"
}
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <UIKit/UIKit.h>
#include <CommonCrypto/CommonDigest.h>
#include <math.h>
#include <unistd.h>

extern "C" int jn_cpu_debugger_state(void);
static const uint64_t object_base=JN_PREPARED_GRAPHICS_OBJECT_BASE,mapped_base=JN_PREPARED_GRAPHICS_MAP_BASE;
static const uint64_t method_base=UINT64_C(0x7ffe00000000),service_base=UINT64_C(0x7fff00000000);
enum { DEVICE=1,CONTEXT=2,BUFFER=3,TEXTURE=4,VERTEX=5,PIXEL=6,LAYOUT=7,VIEW=8,RASTERIZER=9,SWAPCHAIN=10,RESOURCE_VIEW=11,SAMPLER=12 };
static uint32_t word32(const void *pointer) { uint32_t value;memcpy(&value,pointer,4);return value; }
static uint64_t word64(const void *pointer) { uint64_t value;memcpy(&value,pointer,8);return value; }
static NSString *digest(NSData *data) {
    uint8_t bytes[CC_SHA256_DIGEST_LENGTH];CC_SHA256(data.bytes,(CC_LONG)data.length,bytes);
    NSMutableString *result=[NSMutableString string];
    for(unsigned index=0;index<sizeof(bytes);index++)[result appendFormat:@"%02x",bytes[index]];
    return result;
}
static BOOL arguments(JNPreparedCPU *cpu,unsigned count,uint64_t values[12]) {
    const unsigned registers[]={1,2,8,9};
    if(count>12)return NO;
    for(unsigned index=0;index<count;index++) {
        if(index<4)values[index]=cpu->reg[registers[index]];
        else {
            if(cpu->reg[4]>UINT64_MAX-40-8*(index-4))return NO;
            uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4]+40+8*(index-4),8,0);
            if(!slot)return NO;values[index]=word64(slot);
        }
    }
    return YES;
}
static id<MTLFunction> shader_function(id<MTLDevice> device,JNPreparedShader *shader) {
    NSData *data=[NSData dataWithBytes:shader->library length:shader->library_bytes];
    dispatch_data_t bytes=dispatch_data_create(data.bytes,data.length,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{ (void)data.length; });
    NSError *error=nil;id<MTLLibrary> library=[device newLibraryWithData:bytes error:&error];
    return error ? nil : [library newFunctionWithName:[NSString stringWithUTF8String:shader->function_name]];
}
@interface JNPreparedD3DObject : NSObject {
@public JNPreparedShader prepared;
@public MTL_SHADER_REFLECTION reflection;
}
@property unsigned kind,references,index,bind,usage,width,height,format,rowPitch,elements;
@property BOOL mapped;
@property id<MTLBuffer> buffer;
@property id<MTLTexture> texture;
@property NSData *bytecode;
@property NSMutableData *readback;
@property NSData *arguments,*compiledPeer;
@property id<MTLSamplerState> sampler;
@property JNPreparedD3DObject *backing;
@end
@implementation JNPreparedD3DObject
- (void)dealloc { jn_shader_release(&prepared); }
@end
@interface JNPreparedD3DState : NSObject
@property id<MTLDevice> metal;
@property id<MTLCommandQueue> queue;
@property NSMutableArray<JNPreparedD3DObject *> *objects;
@property NSMutableData *objectMemory;
@property NSString *cache,*failure;
@property NSMutableArray<NSDictionary *> *frames;
@property NSMutableSet<NSString *> *uniqueFrames;
@property NSMutableSet<NSString *> *methodNames;
@property JNPreparedD3DObject *vertex,*pixel,*inputLayout,*vertexBuffer,*constantBuffer,*renderView,*rasterizer;
@property JNPreparedD3DObject *latestVertex,*resourceView,*sampler;
@property id<MTLRenderPipelineState> pipeline;
@property unsigned topology,vertexStride,vertexOffset,draws,presents,shaderCacheHits;
@property NSUInteger textureBytes;
@property BOOL nativePresentation;
@property MTLViewport viewport;
- (uint8_t *)memory:(uint64_t)address bytes:(size_t)bytes write:(BOOL)write;
- (BOOL)accepts:(uint64_t)target;
- (BOOL)invoke:(JNPreparedCPU *)cpu target:(uint64_t)target;
@end
@implementation JNPreparedD3DState
- (instancetype)init {
    self=[super init];
    if(self) {
        _metal=MTLCreateSystemDefaultDevice();_queue=[_metal newCommandQueue];
        _objects=[NSMutableArray array];_objectMemory=[NSMutableData dataWithLength:JN_PREPARED_GRAPHICS_OBJECT_BYTES];
        _frames=[NSMutableArray array];_uniqueFrames=[NSMutableSet set];_methodNames=[NSMutableSet set];
        _viewport=(MTLViewport){0,0,128,128,0,1};
    }
    return self;
}
- (BOOL)fail:(NSString *)message { self.failure=message;return NO; }
- (JNPreparedD3DObject *)object:(uint64_t)address kind:(unsigned)kind {
    if(address<=object_base || (address-object_base)%16)return nil;
    uint64_t index=(address-object_base)/16-1;
    if(index>=self.objects.count)return nil;
    JNPreparedD3DObject *object=self.objects[(NSUInteger)index];
    return object.references && (!kind || object.kind==kind) ? object : nil;
}
- (JNPreparedD3DObject *)create:(unsigned)kind {
    if(!kind || kind>12 || self.objects.count>=JN_PREPARED_GRAPHICS_OBJECT_LIMIT)return nil;
    JNPreparedD3DObject *object=[JNPreparedD3DObject new];
    object.kind=kind;object.references=1;object.index=(unsigned)self.objects.count;
    uint64_t table=object_base+4096+kind*1024;
    memcpy((uint8_t *)self.objectMemory.mutableBytes+16*(object.index+1),&table,8);
    for(unsigned slot=0;slot<128;slot++) {
        uint64_t token=method_base+kind*256+slot;
        memcpy((uint8_t *)self.objectMemory.mutableBytes+4096+kind*1024+slot*8,&token,8);
    }
    [self.objects addObject:object];return object;
}
- (BOOL)publish:(JNPreparedD3DObject *)object cpu:(JNPreparedCPU *)cpu address:(uint64_t)address {
    uint8_t *output=jn_prepared_memory(cpu,address,8,1);
    if(!output || !object)return [self fail:@"invalid-object-output"];
    uint64_t handle=object_base+16*(object.index+1);memcpy(output,&handle,8);return YES;
}
- (uint8_t *)memory:(uint64_t)address bytes:(size_t)bytes write:(BOOL)write {
    if(!write && bytes<=self.objectMemory.length && address>=object_base && address-object_base<=self.objectMemory.length-bytes)
        return (uint8_t *)self.objectMemory.mutableBytes+(address-object_base);
    for(JNPreparedD3DObject *object in self.objects) {
        uint64_t base=mapped_base+(object.index+1)*JN_PREPARED_GRAPHICS_MAP_STRIDE;
        if(object.references && object.mapped && object.usage==2 && object.buffer && bytes<=object.buffer.length && address>=base && address-base<=object.buffer.length-bytes)
            return (uint8_t *)object.buffer.contents+(address-base);
        if(write)continue;
        if(object.references && object.mapped && bytes<=object.readback.length && address>=base && address-base<=object.readback.length-bytes)
            return (uint8_t *)object.readback.mutableBytes+(address-base);
    }
    return nullptr;
}
- (BOOL)accepts:(uint64_t)target {
    if(target==service_base+4 || target==service_base+5 || target==service_base+100)return YES;
    for(size_t index=0;index<jn_prepared_import_count;index++)if(target==service_base+jn_prepared_imports[index].function &&
        !strcmp(jn_prepared_imports[index].library,"d3d11.dll") && !strcmp(jn_prepared_imports[index].name,"D3D11CreateDeviceAndSwapChain"))return YES;
    return target>=method_base+256 && target<method_base+13*256 && (target-method_base)%256<128;
}
- (JNPreparedD3DObject *)textureWidth:(unsigned)width height:(unsigned)height format:(unsigned)format usage:(unsigned)usage bind:(unsigned)bind {
    if(!width || !height || width>4096 || height>4096 || (format!=28 && format!=87))return nil;
    MTLPixelFormat pixel=format==87 ? MTLPixelFormatBGRA8Unorm : MTLPixelFormatRGBA8Unorm;
    NSUInteger row=(NSUInteger)width*4;
    if(usage==2) {
        NSUInteger alignment=[self.metal minimumLinearTextureAlignmentForPixelFormat:pixel];
        if(!alignment || (alignment&(alignment-1)) || alignment>65536)return nil;
        row=(row+alignment-1)&~(alignment-1);
    }
    NSUInteger bytes=row*height;
    if(bytes>64*1024*1024 || self.textureBytes>64*1024*1024-bytes)return nil;
    JNPreparedD3DObject *texture=[self create:TEXTURE];if(!texture)return nil;
    texture.width=width;texture.height=height;texture.format=format;texture.usage=usage;texture.bind=bind;texture.rowPitch=(unsigned)row;
    MTLTextureDescriptor *description=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:pixel width:width height:height mipmapped:NO];
    description.storageMode=MTLStorageModeShared;description.usage=bind==32 ? MTLTextureUsageRenderTarget : bind==8 ? MTLTextureUsageShaderRead : MTLTextureUsageUnknown;
    if(usage==2) {
        texture.buffer=[self.metal newBufferWithLength:bytes options:MTLResourceStorageModeShared];
        texture.texture=[texture.buffer newTextureWithDescriptor:description offset:0 bytesPerRow:row];
    } else texture.texture=[self.metal newTextureWithDescriptor:description];
    if(!texture.texture) { texture.references=0;return nil; }
    self.textureBytes+=bytes;return texture;
}
- (BOOL)inspectShader:(JNPreparedD3DObject *)shader {
    if(jn_shader_bytecode_stage((const uint8_t *)shader.bytecode.bytes,shader.bytecode.length)!=(shader.kind==VERTEX ? 1 : 0))return [self fail:@"shader-stage-mismatch"];
    sm50_shader_t decoded=nullptr;sm50_error_t error=nullptr;
    int status=SM50Initialize(shader.bytecode.bytes,shader.bytecode.length,&decoded,&shader->reflection,&error);
    BOOL valid=!status && decoded && shader->reflection.NumConstantBuffers<=16 && shader->reflection.NumArguments<=128 && shader->reflection.ArgumentTableQwords<=1024;
    if(valid) {
        NSMutableData *constants=[NSMutableData dataWithLength:shader->reflection.NumConstantBuffers*sizeof(MTL_SM50_SHADER_ARGUMENT)];
        NSMutableData *argumentsData=[NSMutableData dataWithLength:shader->reflection.NumArguments*sizeof(MTL_SM50_SHADER_ARGUMENT)];
        if(shader->reflection.NumConstantBuffers || shader->reflection.NumArguments)
            SM50GetArgumentsInfo(decoded,(MTL_SM50_SHADER_ARGUMENT *)constants.mutableBytes,(MTL_SM50_SHADER_ARGUMENT *)argumentsData.mutableBytes);
        shader.arguments=argumentsData;
    }
    if(error)SM50FreeError(error);if(decoded)SM50Destroy(decoded);
    return valid ? YES : [self fail:@"shader-reflection-subset"];
}
- (BOOL)prepareShader:(JNPreparedD3DObject *)shader peer:(NSData *)peer {
    if(shader->prepared.library && ((!peer && !shader.compiledPeer) || [peer isEqualToData:shader.compiledPeer]))return YES;
    jn_shader_release(&shader->prepared);
    JNShaderRequest request={(const uint8_t *)shader.bytecode.bytes,(const uint8_t *)peer.bytes,shader.bytecode.length,peer.length,
        shader.kind==VERTEX ? 1U : 0U,UINT32_MAX,shader.kind==PIXEL ? 1U : 0U};
    if(jn_shader_prepare(&request,self.cache.UTF8String,&shader->prepared))return [self fail:@"prepared-shader-creation"];
    shader.compiledPeer=peer;self.shaderCacheHits+=shader->prepared.cache_hit ? 1 : 0;return YES;
}
- (BOOL)complete:(id<MTLCommandBuffer>)command {
    if(!command)return [self fail:@"missing-metal-command"];
    [command commit];[command waitUntilCompleted];
    return command.status==MTLCommandBufferStatusCompleted && !command.error ? YES :
        [self fail:command.error.localizedDescription ?: @"metal-command-incomplete"];
}
- (BOOL)drawCount:(unsigned)count {
    BOOL textured=count==6;
    if(!self.vertex || !self.pixel || !self.vertexBuffer || !self.inputLayout || !self.renderView || self.topology!=4 ||
       self.vertexOffset || (count!=3 && count!=6) || self.vertexStride!=(textured ? 20U : 16U) ||
       self.vertexBuffer.buffer.length<(NSUInteger)count*self.vertexStride || self.inputLayout.elements!=(textured ? 2U : 1U) ||
       (!textured && (!self.constantBuffer || !self.rasterizer || self.constantBuffer.buffer.length!=16)))
        return [self fail:@"unsupported-or-incomplete-draw-state"];
    if(![self prepareShader:self.vertex peer:nil] || ![self prepareShader:self.pixel peer:self.vertex.bytecode])return NO;
    if(self.vertex->prepared.constant_count || self.vertex->prepared.argument_count)return [self fail:@"unsupported-vertex-resources"];
    if(self.viewport.width>self.renderView.texture.width || self.viewport.height>self.renderView.texture.height ||
       self.viewport.width<=0 || self.viewport.height<=0)return [self fail:@"draw-viewport-extent"];
    if(!self.pipeline) {
        MTLRenderPipelineDescriptor *description=[MTLRenderPipelineDescriptor new];
        description.vertexFunction=shader_function(self.metal,&self.vertex->prepared);
        description.fragmentFunction=shader_function(self.metal,&self.pixel->prepared);
        description.colorAttachments[0].pixelFormat=self.renderView.texture.pixelFormat;
        MTLVertexDescriptor *layout=[MTLVertexDescriptor new];
        layout.attributes[0].format=textured ? MTLVertexFormatFloat3 : MTLVertexFormatFloat4;layout.attributes[0].bufferIndex=0;
        if(textured) { layout.attributes[1].format=MTLVertexFormatFloat2;layout.attributes[1].bufferIndex=0;layout.attributes[1].offset=12; }
        layout.layouts[0].stride=self.vertexStride;description.vertexDescriptor=layout;
        NSError *error=nil;self.pipeline=[self.metal newRenderPipelineStateWithDescriptor:description error:&error];
        if(!self.pipeline || error)return [self fail:error.localizedDescription ?: @"pipeline-creation"];
    }
    JNPreparedShader *pixel=&self.pixel->prepared;
    uint64_t argumentTable[64]={0};unsigned argumentWords=0;
    if(textured) {
        MTL_SHADER_REFLECTION *reflection=&self.pixel->reflection;
        if(!self.resourceView || !self.sampler || self.resourceView.backing.mapped || self.resourceView.texture.width!=self.renderView.texture.width ||
           self.resourceView.texture.height!=self.renderView.texture.height || pixel->constant_count || pixel->argument_count!=2 || pixel->argument_table>30 ||
           reflection->NumArguments!=2 || reflection->NumConstantBuffers || reflection->ArgumentBufferBindIndex!=pixel->argument_table ||
           !reflection->ArgumentTableQwords || reflection->ArgumentTableQwords>64 || self.pixel.arguments.length!=2*sizeof(MTL_SM50_SHADER_ARGUMENT))
            return [self fail:@"unsupported-textured-pixel-layout"];
        argumentWords=reflection->ArgumentTableQwords;
        const MTL_SM50_SHADER_ARGUMENT *entries=(const MTL_SM50_SHADER_ARGUMENT *)self.pixel.arguments.bytes;
        uint64_t occupied=0;BOOL textureSeen=NO,samplerSeen=NO;
        for(unsigned index=0;index<2;index++) {
            const auto &entry=entries[index];unsigned offset=entry.StructurePtrOffset;
            unsigned words=entry.Type==SM50BindingType::Sampler ? 3 : entry.Type==SM50BindingType::SRV ? 2 : 0;
            if(!words || entry.SM50BindingSlot || words>argumentWords || offset>argumentWords-words)return [self fail:@"pixel-argument-range"];
            uint64_t mask=((UINT64_C(1)<<words)-1)<<offset;
            if(occupied&mask)return [self fail:@"aliased-pixel-arguments"];occupied|=mask;
            if(entry.Type==SM50BindingType::Sampler) {
                if(samplerSeen || entry.Flags)return [self fail:@"unsupported-sampler-argument"];samplerSeen=YES;
                uint64_t identifier=self.sampler.sampler.gpuResourceID._impl;
                if(!identifier)return [self fail:@"missing-metal-sampler-identifier"];
                argumentTable[offset]=identifier;argumentTable[offset+1]=identifier;argumentTable[offset+2]=0;
            } else {
                unsigned expected=MTL_SM50_SHADER_ARGUMENT_TEXTURE|MTL_SM50_SHADER_ARGUMENT_TEXTURE_MINLOD_CLAMP|MTL_SM50_SHADER_ARGUMENT_READ_ACCESS;
                if(textureSeen || entry.Flags!=expected)return [self fail:@"unsupported-texture-argument"];textureSeen=YES;
                argumentTable[offset]=self.resourceView.texture.gpuResourceID._impl;
                argumentTable[offset+1]=UINT64_C(1)<<32;
                if(!argumentTable[offset])return [self fail:@"missing-metal-texture-identifier"];
            }
        }
        if(!textureSeen || !samplerSeen)return [self fail:@"missing-textured-pixel-bindings"];
    } else if(pixel->constant_count!=1 || pixel->argument_count || pixel->constant_table>30)return [self fail:@"unsupported-pixel-constant-layout"];
    MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor new];
    pass.colorAttachments[0].texture=self.renderView.texture;
    pass.colorAttachments[0].loadAction=MTLLoadActionLoad;pass.colorAttachments[0].storeAction=MTLStoreActionStore;
    id<MTLCommandBuffer> command=[self.queue commandBuffer];id<MTLRenderCommandEncoder> encoder=[command renderCommandEncoderWithDescriptor:pass];
    if(!encoder)return [self fail:@"draw-encoder"];
    [encoder setRenderPipelineState:self.pipeline];[encoder setCullMode:textured ? MTLCullModeBack : MTLCullModeNone];
    [encoder setFrontFacingWinding:MTLWindingClockwise];[encoder setViewport:self.viewport];
    [encoder setVertexBuffer:self.vertexBuffer.buffer offset:0 atIndex:0];
    if(textured) {
        [encoder setFragmentBytes:argumentTable length:argumentWords*8 atIndex:pixel->argument_table];
        [encoder useResource:self.resourceView.texture usage:MTLResourceUsageRead stages:MTLRenderStageFragment];
    } else {
        uint64_t address=self.constantBuffer.buffer.gpuAddress;
        [encoder setFragmentBytes:&address length:8 atIndex:pixel->constant_table];
        [encoder useResource:self.constantBuffer.buffer usage:MTLResourceUsageRead stages:MTLRenderStageFragment];
    }
    [encoder drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:count];[encoder endEncoding];
    if(![self complete:command])return NO;self.draws++;return YES;
}
- (BOOL)capture:(JNPreparedD3DObject *)object {
    size_t bytes=(size_t)object.width*object.height*4;
    object.readback=[NSMutableData dataWithLength:bytes];
    [object.texture getBytes:object.readback.mutableBytes bytesPerRow:object.width*4
        fromRegion:MTLRegionMake2D(0,0,object.width,object.height) mipmapLevel:0];
    NSString *hash=digest(object.readback);[self.uniqueFrames addObject:hash];
    const uint8_t *pixels=(const uint8_t *)object.readback.bytes;
    uint32_t center=word32(pixels+((object.height/2)*object.width+object.width/2)*4),corner=word32(pixels);
    [self.frames addObject:@{@"frame":@(self.frames.count),@"centerRGBA":@(center),@"cornerRGBA":@(corner),@"pixelSHA256":hash,@"format":@(object.format)}];
    // Native presentation is independent of diagnostic PNG/UI work. Retain
    // the bounded raw GPU hash samples, without scheduling image/file updates.
    if(self.nativePresentation)return YES;
    CGColorSpaceRef color=CGColorSpaceCreateDeviceRGB();
    CGDataProviderRef provider=CGDataProviderCreateWithCFData((__bridge CFDataRef)object.readback);
    // A windowed BGRA swap chain ignores alpha. Preserve raw GPU bytes/hash;
    // use the window's opaque composition rule only for the diagnostic image.
    CGBitmapInfo bitmap=object.format==87 ?
        (CGBitmapInfo)((uint32_t)kCGBitmapByteOrder32Little|(uint32_t)kCGImageAlphaNoneSkipFirst) :
        (CGBitmapInfo)((uint32_t)kCGBitmapByteOrder32Big|(uint32_t)kCGImageAlphaLast);
    CGImageRef image=CGImageCreate(object.width,object.height,8,32,object.width*4,color,bitmap,provider,nullptr,NO,kCGRenderingIntentDefault);
    NSData *png=image ? UIImagePNGRepresentation([UIImage imageWithCGImage:image]) : nil;
    if(image)CGImageRelease(image);if(provider)CGDataProviderRelease(provider);if(color)CGColorSpaceRelease(color);
    if(png)dispatch_async(dispatch_get_main_queue(),^{
        [NSNotificationCenter.defaultCenter postNotificationName:@"JSnowPreparedD3DFrame" object:nil userInfo:@{@"png":png}];
    });
    return YES;
}
- (BOOL)invoke:(JNPreparedCPU *)cpu target:(uint64_t)target {
    uint64_t values[12]={};
    if(target==service_base+4) {
        if(!arguments(cpu,1,values) || (uint32_t)values[0]>100)return [self fail:@"unsupported-sleep-duration"];
        usleep((useconds_t)(uint32_t)values[0]*1000);cpu->reg[0]=0;return YES;
    }
    if(target==service_base+5)return [self fail:@"input-service-not-yet-bound"];
    BOOL swapService=NO;
    for(size_t index=0;index<jn_prepared_import_count;index++)if(target==service_base+jn_prepared_imports[index].function &&
        !strcmp(jn_prepared_imports[index].library,"d3d11.dll") && !strcmp(jn_prepared_imports[index].name,"D3D11CreateDeviceAndSwapChain"))swapService=YES;
    if(swapService) {
        if(!arguments(cpu,12,values) || values[0] || (uint32_t)values[1]!=1 || values[2] || (uint32_t)values[3] || values[4] || (uint32_t)values[5] || (uint32_t)values[6]!=7 ||
           !jn_prepared_memory(cpu,values[8],8,1) || !jn_prepared_memory(cpu,values[9],8,1) || !jn_prepared_memory(cpu,values[11],8,1) ||
           (values[10] && !jn_prepared_memory(cpu,values[10],4,1)))return [self fail:@"unsupported-swap-chain-device-arguments"];
        uint8_t *description=jn_prepared_memory(cpu,values[7],72,0);
        if(!description || !word32(description+8) || !word32(description+12) || word32(description+20) || word32(description+24) ||
           word32(description+28)!=1 || word32(description+32) || word32(description+36)!=32 || word32(description+40)!=1 ||
           word64(description+48)!=UINT64_C(0x76000003) || word32(description+56)!=1 || word32(description+60) || word32(description+64))
            return [self fail:@"unsupported-windowed-swap-chain-descriptor"];
        JNPreparedD3DObject *back=[self textureWidth:word32(description) height:word32(description+4) format:word32(description+16) usage:0 bind:32];
        JNPreparedD3DObject *swap=[self create:SWAPCHAIN],*device=[self create:DEVICE],*context=[self create:CONTEXT];
        if(!back || !swap || !device || !context)return [self fail:@"swap-chain-resource-allocation"];
        swap.backing=back;
        if(![self publish:swap cpu:cpu address:values[8]] || ![self publish:device cpu:cpu address:values[9]] || ![self publish:context cpu:cpu address:values[11]])return NO;
        if(values[10]) { uint32_t level=0xb000;memcpy(jn_prepared_memory(cpu,values[10],4,1),&level,4); }
        [self.methodNames addObject:@"D3D11CreateDeviceAndSwapChain"];cpu->reg[0]=0;return YES;
    }
    if(target==service_base+100) {
        if(!arguments(cpu,10,values) || values[0] || (uint32_t)values[1]!=1 || values[2] || (uint32_t)values[3] || values[4] || (uint32_t)values[5] || (uint32_t)values[6]!=7 ||
           !jn_prepared_memory(cpu,values[7],8,1) || !jn_prepared_memory(cpu,values[9],8,1) ||
           (values[8] && !jn_prepared_memory(cpu,values[8],4,1)))return [self fail:@"unsupported-device-arguments"];
        JNPreparedD3DObject *device=[self create:DEVICE],*context=[self create:CONTEXT];
        if(![self publish:device cpu:cpu address:values[7]] || ![self publish:context cpu:cpu address:values[9]])return NO;
        if(values[8]) { uint32_t level=0xb000;memcpy(jn_prepared_memory(cpu,values[8],4,1),&level,4); }
        [self.methodNames addObject:@"D3D11CreateDevice"];cpu->reg[0]=0;return YES;
    }
    if(!arguments(cpu,1,values))return [self fail:@"missing-this-argument"];
    JNPreparedD3DObject *object=[self object:values[0] kind:0];
    unsigned kind=(unsigned)((target-method_base)/256),slot=(unsigned)((target-method_base)%256);
    if(!object || object.kind!=kind)return [self fail:@"invalid-object-or-method-token"];
    [self.methodNames addObject:[NSString stringWithFormat:@"%u:%u",kind,slot]];
    cpu->reg[0]=0;
    if(slot==1) { if(object.references==UINT32_MAX)return NO;cpu->reg[0]=++object.references;return YES; }
    if(slot==2) {
        cpu->reg[0]=--object.references;
        if(!object.references && object.backing && object.backing.references)object.backing.references--;
        return YES;
    }
    if(kind==SWAPCHAIN) {
        if(slot==9) {
            if(!arguments(cpu,4,values) || (uint32_t)values[1])return NO;
            const uint8_t textureIID[]={0xf2,0xaa,0x15,0x6f,0x08,0xd2,0x89,0x4e,0x9a,0xb4,0x48,0x95,0x35,0xd3,0x4f,0x9c};
            uint8_t *identifier=jn_prepared_memory(cpu,values[2],16,0);
            if(!identifier || memcmp(identifier,textureIID,16) || !jn_prepared_memory(cpu,values[3],8,1) || object.backing.references==UINT32_MAX)return [self fail:@"swap-chain-buffer-query"];
            object.backing.references++;return [self publish:object.backing cpu:cpu address:values[3]];
        }
        if(slot==8) {
            if(!arguments(cpu,3,values) || (uint32_t)values[1]>1 || (uint32_t)values[2] || self.renderView.texture!=object.backing.texture)return [self fail:@"unsupported-present-arguments"];
            if(self.nativePresentation) {
                if(!jn_prepared_metal_surface_present(object.backing.texture,self.queue,(uint32_t)values[1]))return [self fail:@"native-metal-presentation"];
                // Preserve actual GPU correctness samples without retaining or
                // PNG-encoding every frame of a long native display session.
                if(self.presents<17 && ![self capture:object.backing])return NO;
            } else if(![self capture:object.backing])return NO;
            self.presents++;return YES;
        }
        if(slot==10) { if(!arguments(cpu,3,values) || (uint32_t)values[1] || values[2])return NO;return YES; }
    }
    if(kind==DEVICE) {
        if(slot==3) {
            if(!arguments(cpu,4,values))return NO;
            uint8_t *description=jn_prepared_memory(cpu,values[1],24,0);
            if(!description || !jn_prepared_memory(cpu,values[3],8,1))return [self fail:@"buffer-descriptor-range"];
            uint32_t length=word32(description),bind=word32(description+8);
            if(!length || length>65536 || word32(description+4) || (bind!=1 && bind!=4) || word32(description+12) || word32(description+16) || word32(description+20))return [self fail:@"buffer-descriptor-subset"];
            JNPreparedD3DObject *buffer=[self create:BUFFER];if(!buffer)return NO;
            buffer.bind=bind;buffer.buffer=[self.metal newBufferWithLength:length options:MTLResourceStorageModeShared];
            if(!buffer.buffer)return [self fail:@"metal-buffer-allocation"];
            memset(buffer.buffer.contents,0,length);
            if(values[2]) {
                uint8_t *initial=jn_prepared_memory(cpu,values[2],16,0);
                uint8_t *data=initial ? jn_prepared_memory(cpu,word64(initial),length,0) : nullptr;
                if(!data)return [self fail:@"initial-buffer-range"];memcpy(buffer.buffer.contents,data,length);
            }
            return [self publish:buffer cpu:cpu address:values[3]];
        }
        if(slot==5) {
            if(!arguments(cpu,4,values))return NO;
            uint8_t *description=jn_prepared_memory(cpu,values[1],44,0);
            if(!description || values[2] || !jn_prepared_memory(cpu,values[3],8,1))return [self fail:@"texture-descriptor-range"];
            uint32_t width=word32(description),height=word32(description+4),usage=word32(description+28),bind=word32(description+32);
            if(word32(description+8)!=1 || word32(description+12)!=1 || (word32(description+16)!=28 && word32(description+16)!=87) ||
               word32(description+20)!=1 || word32(description+24) || word32(description+40) ||
               !((usage==0 && bind==32 && !word32(description+36)) || (usage==3 && !bind && word32(description+36)==0x20000) ||
                 (usage==2 && bind==8 && word32(description+36)==0x10000)))return [self fail:@"texture-descriptor-subset"];
            JNPreparedD3DObject *texture=[self textureWidth:width height:height format:word32(description+16) usage:usage bind:bind];if(!texture)return [self fail:@"texture-allocation"];
            return [self publish:texture cpu:cpu address:values[3]];
        }
        if(slot==7) {
            if(!arguments(cpu,4,values))return NO;
            JNPreparedD3DObject *texture=[self object:values[1] kind:TEXTURE];
            uint8_t *description=jn_prepared_memory(cpu,values[2],24,0);
            if(!texture || texture.bind!=8 || !description || word32(description)!=texture.format || word32(description+4)!=4 || word32(description+8) ||
               word32(description+12)!=1 || word32(description+16) || word32(description+20) || texture.references==UINT32_MAX)return [self fail:@"shader-resource-view-subset"];
            JNPreparedD3DObject *view=[self create:RESOURCE_VIEW];if(!view)return NO;
            view.texture=texture.texture;view.backing=texture;texture.references++;
            return [self publish:view cpu:cpu address:values[3]];
        }
        if(slot==9) {
            if(!arguments(cpu,4,values))return NO;
            JNPreparedD3DObject *texture=[self object:values[1] kind:TEXTURE];
            if(!texture || texture.bind!=32 || values[2])return [self fail:@"render-view-arguments"];
            if(texture.references==UINT32_MAX)return NO;
            JNPreparedD3DObject *view=[self create:VIEW];if(!view)return NO;view.texture=texture.texture;view.backing=texture;texture.references++;
            return [self publish:view cpu:cpu address:values[3]];
        }
        if(slot==12 || slot==15) {
            if(!arguments(cpu,5,values) || !values[2] || values[2]>4*1024*1024 || values[3])return NO;
            uint8_t *bytecode=jn_prepared_memory(cpu,values[1],(size_t)values[2],0);
            if(!bytecode || !jn_prepared_memory(cpu,values[4],8,1))return [self fail:@"shader-bytecode-range"];
            JNPreparedD3DObject *shader=[self create:slot==12 ? VERTEX : PIXEL];if(!shader)return NO;
            shader.bytecode=[NSData dataWithBytes:bytecode length:(NSUInteger)values[2]];
            if(![self inspectShader:shader])return NO;
            NSData *peer=slot==15 ? self.latestVertex.bytecode : nil;
            if((slot==12 || peer) && ![self prepareShader:shader peer:peer])return NO;
            if(slot==12)self.latestVertex=shader;
            return [self publish:shader cpu:cpu address:values[4]];
        }
        if(slot==11) {
            if(!arguments(cpu,6,values) || ((uint32_t)values[2]!=1 && (uint32_t)values[2]!=2))return NO;
            unsigned count=(uint32_t)values[2];uint8_t *description=jn_prepared_memory(cpu,values[1],32*count,0);
            uint8_t *name=description ? jn_prepared_memory(cpu,word64(description),9,0) : nullptr;
            uint8_t *bytecode=values[4] && values[4]<=4*1024*1024 ? jn_prepared_memory(cpu,values[3],(size_t)values[4],0) : nullptr;
            if(!description || !name || memcmp(name,"POSITION",9) || word32(description+8) || word32(description+12)!=(count==2 ? 6U : 2U) ||
               word32(description+16) || word32(description+20) || word32(description+24) || word32(description+28) ||
               !bytecode || self.latestVertex.bytecode.length!=values[4] || memcmp(bytecode,self.latestVertex.bytecode.bytes,(size_t)values[4]))return [self fail:@"input-layout-subset"];
            if(count==2) {
                uint8_t *second=description+32,*semantic=jn_prepared_memory(cpu,word64(second),9,0);
                if(!semantic || memcmp(semantic,"TEXCOORD",9) || word32(second+8) || word32(second+12)!=16 || word32(second+16) ||
                   word32(second+20)!=12 || word32(second+24) || word32(second+28))return [self fail:@"texture-coordinate-input-subset"];
            }
            JNPreparedD3DObject *layout=[self create:LAYOUT];layout.elements=count;
            return [self publish:layout cpu:cpu address:values[5]];
        }
        if(slot==22) {
            if(!arguments(cpu,3,values))return NO;
            uint8_t *description=jn_prepared_memory(cpu,values[1],40,0);
            const uint32_t expected[]={3,1,0,0,0,0,1,0,0,0};
            if(!description || memcmp(description,expected,sizeof(expected)))return [self fail:@"rasterizer-subset"];
            return [self publish:[self create:RASTERIZER] cpu:cpu address:values[2]];
        }
        if(slot==23) {
            if(!arguments(cpu,3,values))return NO;
            uint8_t *description=jn_prepared_memory(cpu,values[1],52,0);if(!description)return NO;
            float bias=0,minimum=0,maximum=0;memcpy(&bias,description+16,4);memcpy(&minimum,description+44,4);memcpy(&maximum,description+48,4);
            if(word32(description) || word32(description+4)!=3 || word32(description+8)!=3 || word32(description+12)!=3 || bias || word32(description+20) ||
               word32(description+24)!=1 || word32(description+28) || word32(description+32) || word32(description+36) || word32(description+40) ||
               minimum || !isfinite(maximum) || maximum<1)return [self fail:@"point-clamp-sampler-subset"];
            JNPreparedD3DObject *sampler=[self create:SAMPLER];if(!sampler)return NO;
            MTLSamplerDescriptor *metal=[MTLSamplerDescriptor new];metal.minFilter=MTLSamplerMinMagFilterNearest;metal.magFilter=MTLSamplerMinMagFilterNearest;
            metal.mipFilter=MTLSamplerMipFilterNearest;metal.sAddressMode=MTLSamplerAddressModeClampToEdge;metal.tAddressMode=MTLSamplerAddressModeClampToEdge;
            metal.rAddressMode=MTLSamplerAddressModeClampToEdge;metal.lodMinClamp=minimum;metal.lodMaxClamp=maximum;metal.supportArgumentBuffers=YES;
            sampler.sampler=[self.metal newSamplerStateWithDescriptor:metal];if(!sampler.sampler)return [self fail:@"metal-sampler-allocation"];
            return [self publish:sampler cpu:cpu address:values[2]];
        }
    }
    if(kind==CONTEXT) {
        if(slot==11 || slot==9) {
            if(!arguments(cpu,4,values) || values[2] || (uint32_t)values[3])return NO;
            JNPreparedD3DObject *shader=[self object:values[1] kind:slot==11 ? VERTEX : PIXEL];if(!shader)return NO;
            if(slot==11) { if(self.vertex!=shader)self.pipeline=nil;self.vertex=shader; }
            else { if(self.pixel!=shader)self.pipeline=nil;self.pixel=shader; }return YES;
        }
        if(slot==17 || slot==43) {
            if(!arguments(cpu,2,values))return NO;
            JNPreparedD3DObject *state=[self object:values[1] kind:slot==17 ? LAYOUT : RASTERIZER];if(!state)return NO;
            if(slot==17) { if(self.inputLayout!=state)self.pipeline=nil;self.inputLayout=state; }
            else self.rasterizer=state;return YES;
        }
        if(slot==8 || slot==10) {
            if(!arguments(cpu,4,values) || (uint32_t)values[1] || (uint32_t)values[2]!=1)return NO;
            uint8_t *pointer=jn_prepared_memory(cpu,values[3],8,0);
            JNPreparedD3DObject *binding=pointer ? [self object:word64(pointer) kind:slot==8 ? RESOURCE_VIEW : SAMPLER] : nil;
            if(!binding)return [self fail:@"pixel-resource-binding-subset"];
            if(slot==8)self.resourceView=binding;else self.sampler=binding;return YES;
        }
        if(slot==24) { if(!arguments(cpu,2,values) || (uint32_t)values[1]!=4)return NO;self.topology=4;return YES; }
        if(slot==18 || slot==16) {
            unsigned count=slot==18 ? 6 : 4;if(!arguments(cpu,count,values) || (uint32_t)values[1] || (uint32_t)values[2]!=1)return NO;
            uint8_t *pointer=jn_prepared_memory(cpu,values[3],8,0);
            JNPreparedD3DObject *buffer=pointer ? [self object:word64(pointer) kind:BUFFER] : nil;
            if(!buffer || buffer.bind!=(slot==18 ? 1U : 4U))return NO;
            if(slot==18) {
                uint8_t *stride=jn_prepared_memory(cpu,values[4],4,0),*offset=jn_prepared_memory(cpu,values[5],4,0);
                if(!stride || !offset)return NO;
                if(self.vertexStride!=word32(stride))self.pipeline=nil;
                self.vertexBuffer=buffer;self.vertexStride=word32(stride);self.vertexOffset=word32(offset);
            } else self.constantBuffer=buffer;
            return YES;
        }
        if(slot==33) {
            if(!arguments(cpu,4,values) || (uint32_t)values[1]!=1 || values[3])return NO;
            uint8_t *pointer=jn_prepared_memory(cpu,values[2],8,0);
            JNPreparedD3DObject *view=pointer ? [self object:word64(pointer) kind:VIEW] : nil;
            if(!view)return NO;
            if(self.renderView.texture.pixelFormat!=view.texture.pixelFormat)self.pipeline=nil;
            self.renderView=view;return YES;
        }
        if(slot==44) {
            if(!arguments(cpu,3,values) || (uint32_t)values[1]!=1)return NO;
            uint8_t *data=jn_prepared_memory(cpu,values[2],24,0);if(!data)return NO;
            float fields[6];memcpy(fields,data,24);
            if(fields[0]!=0 || fields[1]!=0 || !isfinite(fields[2]) || !isfinite(fields[3]) || fields[2]<=0 || fields[3]<=0 ||
               fields[2]>4096 || fields[3]>4096 || fields[4]!=0 || fields[5]!=1)return NO;
            self.viewport=(MTLViewport){fields[0],fields[1],fields[2],fields[3],fields[4],fields[5]};return YES;
        }
        if(slot==48) {
            if(!arguments(cpu,7,values) || (uint32_t)values[2] || values[3] || (uint32_t)values[5] || (uint32_t)values[6])return NO;
            JNPreparedD3DObject *buffer=[self object:values[1] kind:BUFFER];
            uint8_t *data=buffer ? jn_prepared_memory(cpu,values[4],buffer.buffer.length,0) : nullptr;
            if(!data)return [self fail:@"update-subresource-range"];memcpy(buffer.buffer.contents,data,buffer.buffer.length);return YES;
        }
        if(slot==50) {
            if(!arguments(cpu,3,values))return NO;
            JNPreparedD3DObject *view=[self object:values[1] kind:VIEW];uint8_t *data=jn_prepared_memory(cpu,values[2],16,0);
            if(!view || !data)return NO;
            float color[4];memcpy(color,data,16);
            for(unsigned index=0;index<4;index++)if(!isfinite(color[index]) || color[index]<0 || color[index]>1)return NO;
            MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor new];pass.colorAttachments[0].texture=view.texture;
            pass.colorAttachments[0].loadAction=MTLLoadActionClear;pass.colorAttachments[0].storeAction=MTLStoreActionStore;
            pass.colorAttachments[0].clearColor=MTLClearColorMake(color[0],color[1],color[2],color[3]);
            id<MTLCommandBuffer> command=[self.queue commandBuffer];id<MTLRenderCommandEncoder> encoder=[command renderCommandEncoderWithDescriptor:pass];
            if(!encoder)return NO;[encoder endEncoding];return [self complete:command];
        }
        if(slot==13) {
            if(!arguments(cpu,3,values) || ((uint32_t)values[1]!=3 && (uint32_t)values[1]!=6) || (uint32_t)values[2])return NO;
            return [self drawCount:(uint32_t)values[1]];
        }
        if(slot==47) {
            if(!arguments(cpu,3,values))return NO;
            JNPreparedD3DObject *destination=[self object:values[1] kind:TEXTURE],*source=[self object:values[2] kind:TEXTURE];
            if(!destination || !source || destination.usage!=3 || source.usage || destination.mapped ||
               destination.width!=source.width || destination.height!=source.height || destination.format!=source.format)return NO;
            id<MTLCommandBuffer> command=[self.queue commandBuffer];id<MTLBlitCommandEncoder> encoder=[command blitCommandEncoder];
            if(!encoder)return NO;
            [encoder copyFromTexture:source.texture sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0)
                sourceSize:MTLSizeMake(source.width,source.height,1) toTexture:destination.texture destinationSlice:0 destinationLevel:0 destinationOrigin:MTLOriginMake(0,0,0)];
            [encoder endEncoding];return [self complete:command];
        }
        if(slot==14) {
            if(!arguments(cpu,6,values) || (uint32_t)values[2] || (uint32_t)values[4])return NO;
            JNPreparedD3DObject *texture=[self object:values[1] kind:TEXTURE];
            uint8_t *output=jn_prepared_memory(cpu,values[5],16,1);
            if(!texture || texture.mapped || !output)return NO;
            if(texture.usage==3 && (uint32_t)values[3]==1) { if(![self capture:texture])return NO; }
            else if(texture.usage==2 && (uint32_t)values[3]==4 && texture.buffer) { /* Shared Metal buffer is the actual mapped storage. */ }
            else return [self fail:@"texture-map-permission-subset"];
            texture.mapped=YES;uint64_t pointer=mapped_base+(texture.index+1)*JN_PREPARED_GRAPHICS_MAP_STRIDE;
            uint32_t row=texture.rowPitch,depth=row*texture.height;
            memcpy(output,&pointer,8);memcpy(output+8,&row,4);memcpy(output+12,&depth,4);return YES;
        }
        if(slot==15) {
            if(!arguments(cpu,3,values) || (uint32_t)values[2])return NO;
            JNPreparedD3DObject *texture=[self object:values[1] kind:TEXTURE];if(!texture || !texture.mapped)return NO;
            texture.mapped=NO;return YES;
        }
        if(slot==110) {
            self.vertex=nil;self.pixel=nil;self.inputLayout=nil;self.vertexBuffer=nil;self.constantBuffer=nil;
            self.renderView=nil;self.rasterizer=nil;self.resourceView=nil;self.sampler=nil;self.pipeline=nil;
            self.topology=0;self.vertexStride=0;self.vertexOffset=0;self.viewport=(MTLViewport){0,0,0,0,0,1};return YES;
        }
    }
    return [self fail:[NSString stringWithFormat:@"unsupported-D3D11-method-%u-%u",kind,slot]];
}
@end
static uint8_t *backend_memory(void *context,uint64_t address,size_t bytes,int write) {
    return [(__bridge JNPreparedD3DState *)context memory:address bytes:bytes write:write!=0];
}
static int backend_accepts(void *context,uint64_t target) { return [(__bridge JNPreparedD3DState *)context accepts:target]; }
static int backend_invoke(void *context,JNPreparedCPU *cpu,uint64_t target) {
    JNPreparedD3DState *state=(__bridge JNPreparedD3DState *)context;
    @try { try {
            BOOL accepted=[state invoke:cpu target:target];
            if(!accepted && !state.failure)[state fail:[NSString stringWithFormat:@"graphics-call-arguments-%llx",target]];
            return accepted;
        }
        catch(...) { return [state fail:@"native-graphics-exception"]; }
    } @catch(NSException *exception) { return [state fail:exception.reason ?: @"graphics-exception"]; }
}
struct JNPreparedGraphics { void *state; };
JNPreparedGraphics *jn_prepared_graphics_create(const char *cache) {
    if(!cache || !*cache)return nullptr;
    @autoreleasepool {
        JNPreparedD3DState *state=[JNPreparedD3DState new];if(!state.queue)return nullptr;
        state.nativePresentation=jn_prepared_metal_surface_active()!=0;
        state.cache=[NSString stringWithUTF8String:cache];if(!state.cache)return nullptr;
        JNPreparedGraphics *graphics=(JNPreparedGraphics *)calloc(1,sizeof(*graphics));if(!graphics)return nullptr;
        graphics->state=(__bridge_retained void *)state;return graphics;
    }
}
JNPreparedBackend jn_prepared_graphics_backend(JNPreparedGraphics *graphics) {
    if(!graphics)return (JNPreparedBackend){};
    return (JNPreparedBackend){graphics->state,backend_memory,backend_accepts,backend_invoke};
}
void jn_prepared_graphics_stats(JNPreparedGraphics *graphics,JNPreparedGraphicsStats *output) {
    if(!output)return;memset(output,0,sizeof(*output));if(!graphics)return;
    JNPreparedD3DState *state=(__bridge JNPreparedD3DState *)graphics->state;
    output->draws=state.draws;output->presents=state.presents;output->captured_frames=(unsigned)state.frames.count;
    output->unique_frames=(unsigned)state.uniqueFrames.count;output->shader_cache_hits=state.shaderCacheHits;
    for(JNPreparedD3DObject *object in state.objects)output->live_handles+=object.references!=0;
    if(state.failure)snprintf(output->failure,sizeof(output->failure),"%s",state.failure.UTF8String);
}
int jn_prepared_graphics_write_report(JNPreparedGraphics *graphics,const char *path) {
    if(!graphics || !path)return 0;
    JNPreparedD3DState *state=(__bridge JNPreparedD3DState *)graphics->state;
    NSDictionary *report=@{@"frames":state.frames,@"methods":[[state.methodNames allObjects] sortedArrayUsingSelector:@selector(compare:)],
        @"failure":state.failure ?: @"",@"draws":@(state.draws),@"presents":@(state.presents)};
    NSData *data=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
    return data && [data writeToFile:[NSString stringWithUTF8String:path] options:NSDataWritingAtomic error:nil];
}
void jn_prepared_graphics_destroy(JNPreparedGraphics *graphics) {
    if(!graphics)return;CFBridgingRelease(graphics->state);free(graphics);
}
int jn_prepared_d3d11_device_run(const char *bundle,const char *cache,const char *path) {
    @autoreleasepool {
        int before=jn_cpu_debugger_state();
        JNPreparedD3DState *state=[JNPreparedD3DState new];state.cache=[NSString stringWithUTF8String:cache];
        NSMutableDictionary *report=[@{@"schema":@"jsnow.prepared-d3d11-device/1",@"runID":NSUUID.UUID.UUIDString,
            @"build":[NSBundle.mainBundle objectForInfoDictionaryKey:@"CFBundleVersion"] ?: @"unknown",@"processID":@(getpid()),
            @"debuggerBefore":@(before),@"scope":@"Owned Windows D3D11 sample prepared before signing; original CPU calls draw real Metal pixels",
            @"gameplayQualified":@NO,@"fpsQualified":@NO,@"longSessionHeatQualified":@NO,@"uploadIntegrated":@NO} mutableCopy];
        JNPreparedResult result={};int status=JN_PREPARED_INPUT;
        unsigned session_slices=0,session_yields=0;
        NSString *folder=[NSString stringWithUTF8String:bundle];NSData *original=[NSData dataWithContentsOfFile:[folder stringByAppendingPathComponent:@"triangle.exe"]];
        NSData *vs=[NSData dataWithContentsOfFile:[folder stringByAppendingPathComponent:@"vertex.dxbc"]],*ps=[NSData dataWithContentsOfFile:[folder stringByAppendingPathComponent:@"pixel.dxbc"]];
        JNPreparedShader prepared_vertex={},prepared_pixel={};
        JNShaderRequest vertex_request={(const uint8_t *)vs.bytes,nullptr,vs.length,0,1,UINT32_MAX,0};
        JNShaderRequest pixel_request={(const uint8_t *)ps.bytes,(const uint8_t *)vs.bytes,ps.length,vs.length,0,UINT32_MAX,1};
        int vertex_status=JN_SHADER_INPUT,pixel_status=JN_SHADER_INPUT;
        if(before==0 && original && vs && ps && state.queue) {
            vertex_status=jn_shader_prepare(&vertex_request,cache,&prepared_vertex);
            pixel_status=jn_shader_prepare(&pixel_request,cache,&prepared_pixel);
            if(!vertex_status && !pixel_status) {
                JNPreparedBackend backend={(__bridge void *)state,backend_memory,backend_accepts,backend_invoke};
                CFAbsoluteTime began=CFAbsoluteTimeGetCurrent();
                JNPreparedSession *session=jn_prepared_session_create((const uint8_t *)original.bytes,original.length,&backend,&status);
                if(session) {
                    do {
                        status=jn_prepared_session_step(session,127,&result);session_slices++;
                        if(status==JN_PREPARED_BUDGET)session_yields++;
                    } while(status==JN_PREPARED_BUDGET && session_slices<10000);
                    jn_prepared_session_destroy(session);
                }
                report[@"loopSeconds"]=@(CFAbsoluteTimeGetCurrent()-began);
            }
        }
        jn_shader_release(&prepared_vertex);jn_shader_release(&prepared_pixel);
        unsigned live=0;for(JNPreparedD3DObject *object in state.objects)live+=object.references!=0;
        BOOL pixels=state.frames.count==96;
        for(NSUInteger index=0;index<state.frames.count;index++) {
            NSDictionary *frame=state.frames[index];
            pixels=pixels && [frame[@"centerRGBA"] unsignedIntValue]==(index&1 ? 0xff00ff00U : 0xff0000ffU) &&
                [frame[@"cornerRGBA"] unsignedIntValue]==0xff000000U;
        }
        int after=jn_cpu_debugger_state();
        BOOL passed=before==0 && after==0 && !status && !vertex_status && !pixel_status && result.exited && !result.exit_code &&
            result.native_instructions && !result.interpreter_instructions && state.draws==96 && pixels && state.uniqueFrames.count>=16 &&
            state.shaderCacheHits==2 && live==0 && session_slices>1 && session_yields==session_slices-1;
        report[@"passed"]=@(passed);report[@"status"]=passed ? @"PREPARED_WINDOWS_D3D11_TRIANGLE_PASS" : @"PREPARED_WINDOWS_D3D11_INCOMPLETE";
        report[@"debuggerAfter"]=@(after);report[@"runtimeStatus"]=@(status);report[@"windowsExitCode"]=@(result.exit_code);report[@"windowsExited"]=@(result.exited);
        report[@"nativeInstructions"]=@(result.native_instructions);report[@"interpreterInstructions"]=@(result.interpreter_instructions);report[@"apiCalls"]=@(result.api_calls);
        report[@"sessionSlices"]=@(session_slices);report[@"sessionYields"]=@(session_yields);report[@"sliceInstructionQuota"]=@127;
        report[@"draws"]=@(state.draws);report[@"uniqueGPUImages"]=@(state.uniqueFrames.count);report[@"frames"]=state.frames;
        report[@"shaderCacheHitsInWindowsCalls"]=@(state.shaderCacheHits);report[@"liveGuestObjectHandles"]=@(live);
        report[@"preparedVertexStatus"]=@(vertex_status);report[@"preparedPixelStatus"]=@(pixel_status);
        report[@"methods"]=[[state.methodNames allObjects] sortedArrayUsingSelector:@selector(compare:)];
        report[@"inputSHA256"]=original ? digest(original) : @"";
        if(state.failure)report[@"error"]=state.failure;
        NSData *encoded=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
        return encoded && [encoded writeToFile:[NSString stringWithUTF8String:path] options:NSDataWritingAtomic error:nil] ? (passed ? 0 : 1) : 2;
    }
}

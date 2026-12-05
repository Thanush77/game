// SPDX-License-Identifier: GPL-3.0-or-later
// Local development experiment using real Metal; NOT Telegram or PC gameplay.
#import <Foundation/Foundation.h>
#import <AppKit/AppKit.h>
#import <Metal/Metal.h>
#include "RenderReuse.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstring>
#include <iostream>
#include <numeric>
#include <set>
#include <stdexcept>
#include <vector>

using namespace hallow::reuse;
using Clock=std::chrono::steady_clock;
namespace {
constexpr unsigned Width=640,Height=360,Frames=96,TimingFrames=480;
const char* Shader=R"METAL(
#include <metal_stdlib>
using namespace metal;
struct Vertex { float4 p [[position]]; };
vertex Vertex full(uint vertexIndex [[vertex_id]]) {
    float2 p[3]={float2(-1,-1),float2(3,-1),float2(-1,3)};
    return {float4(p[vertexIndex],0,1)};
}
fragment uint4 background(Vertex in [[stage_in]],
    constant uint* source [[buffer(0)]],constant uint& seed [[buffer(1)]]) {
    uint x=uint(in.p.x),y=uint(in.p.y);
    uint v=source[(x+3*y)&63]^(x*317u+y*1237u+seed*77u);
    // Deliberately expensive deterministic fixture, not a proxy for a PC game.
    for (uint i=0;i<96;i++) v=((v^(v>>13))*1664525u+1013904223u)^(seed+i);
    return uint4(v&255,(v>>8)&255,(v>>16)&255,255);
}
kernel void compose(texture2d<uint,access::read> bg [[texture(0)]],
    texture2d<uint,access::write> out [[texture(1)]],
    constant uint& frame [[buffer(0)]],uint2 xy [[thread_position_in_grid]]) {
    if (xy.x>=out.get_width() || xy.y>=out.get_height()) return;
    uint4 value=bg.read(xy);
    // Every final frame has a changing foreground even when background is reused.
    if (xy.x<out.get_width()/4 && xy.y<out.get_height()/4)
        value=uint4((value.xyz+uint3(frame,frame*3,frame*7))&255,255);
    out.write(value,xy);
}
)METAL";
void require(bool condition,const char* why) { if (!condition) throw std::runtime_error(why); }
double ms(Clock::time_point start) { return std::chrono::duration<double,std::milli>(Clock::now()-start).count(); }
double percentile(std::vector<double> values,double quantile) {
    require(!values.empty(),"empty timing series");std::sort(values.begin(),values.end());
    return values[static_cast<std::size_t>((values.size()-1)*quantile)];
}
NSDictionary* summary(const std::vector<double>& values) {
    double total=std::accumulate(values.begin(),values.end(),0.0);
    return @{ @"samples":@(values.size()),@"meanMs":@(total/values.size()),
        @"p50Ms":@(percentile(values,.5)),@"p95Ms":@(percentile(values,.95)),
        @"p99Ms":@(percentile(values,.99)),@"totalMs":@(total) };
}
NSArray* samples(const std::vector<double>& values) {
    NSMutableArray* result=[NSMutableArray arrayWithCapacity:values.size()];
    for (const auto value:values) [result addObject:@(value)];return result;
}
std::uint64_t imageHash(const std::vector<unsigned char>& bytes) {
    std::uint64_t hash=14695981039346656037ULL;
    for (auto value:bytes) { hash^=value;hash*=1099511628211ULL; }return hash;
}
struct TextureOutput final:Output {
    id<MTLTexture> texture;
    explicit TextureOutput(id<MTLTexture> value):texture(value) {}
    std::size_t bytes() const noexcept override { return Width*Height*4; }
    std::size_t residentBytes() const noexcept override { return texture.allocatedSize; }
};
struct Measurement {
    double gpuMs=0,wallMs=0;
    std::vector<unsigned char> pixels;
    bool hit=false;
};
class Probe {
public:
    id<MTLDevice> device;
    Engine reuse;
    Resource sourceResource,targetResource;
    View sourceView,targetView,sourceAlias;
    std::size_t backgroundPasses=0,restores=0,cacheCopies=0,residentBindings=0,poolBytes=0;
    explicit Probe(bool resident):reuse(Width*Height*4*4,resident?2:4),residentMode(resident) {
        device=MTLCreateSystemDefaultDevice();
        if (!device) { auto devices=MTLCopyAllDevices(); if (devices.count) device=devices[0]; }
        require(device!=nil,"Metal device unavailable (default and enumerated)");
        queue=[device newCommandQueue];require(queue!=nil,"Metal queue unavailable");
        NSError* error=nil;
        id<MTLLibrary> library=[device newLibraryWithSource:[NSString stringWithUTF8String:Shader] options:nil error:&error];
        if (!library) throw std::runtime_error(error.localizedDescription.UTF8String ?: "Metal compile failure");
        MTLRenderPipelineDescriptor* descriptor=[MTLRenderPipelineDescriptor new];
        descriptor.vertexFunction=[library newFunctionWithName:@"full"];
        descriptor.fragmentFunction=[library newFunctionWithName:@"background"];
        descriptor.colorAttachments[0].pixelFormat=MTLPixelFormatRGBA8Uint;
        pipeline=[device newRenderPipelineStateWithDescriptor:descriptor error:&error];
        if (!pipeline) throw std::runtime_error(error.localizedDescription.UTF8String ?: "Metal render pipeline failure");
        compute=[device newComputePipelineStateWithFunction:[library newFunctionWithName:@"compose"] error:&error];
        require(compute!=nil,"Metal compose pipeline unavailable");
        background=texture(MTLTextureUsageRenderTarget|MTLTextureUsageShaderRead);
        finalImage=texture(MTLTextureUsageShaderRead|MTLTextureUsageShaderWrite);
        if (residentMode) for (auto& slot:pool) {
            slot=texture(MTLTextureUsageRenderTarget|MTLTextureUsageShaderRead);poolBytes+=slot.allocatedSize;
        }
        source=[device newBufferWithLength:64*4 options:MTLResourceStorageModeShared];
        readback=[device newBufferWithLength:Width*Height*4 options:MTLResourceStorageModeShared];
        require(source!=nil && readback!=nil,"Metal buffers unavailable");
        sourceResource=reuse.createResource(64*4,"uint32[64]");
        targetResource=reuse.createResource(Width*Height*4,"RGBA8Uint/640x360/sample1");
        sourceView=reuse.createView(sourceResource,"fragment-buffer0-whole");
        sourceAlias=reuse.createView(sourceResource,"cpu-write-alias-whole");
        targetView=reuse.createView(targetResource,"attachment0-whole-rgba8uint");
        implementation=std::string(device.name.UTF8String)+":"+
            NSProcessInfo.processInfo.operatingSystemVersionString.UTF8String+":Metal/default-compile-options";
    }
    void beginTrial() { reuse.clearCache();sourceEpoch=~0u; }
    void injectUntrackedWriteForNegativeControl() {
        auto* words=static_cast<unsigned*>(source.contents);
        for (unsigned i=0;i<64;++i) words[i]^=0xffffffffu;
    }
    Measurement frame(unsigned index,bool optimized,bool capture) {
        const auto start=Clock::now();
        const unsigned currentEpoch=index/17,seed=index/9;
        if (currentEpoch!=sourceEpoch) {
            auto* words=static_cast<unsigned*>(source.contents);
            for (unsigned i=0;i<64;++i) words[i]=(i*971u+currentEpoch*17u)^0x918ab3d5u;
            reuse.write(sourceAlias);sourceEpoch=currentEpoch;
        }
        Decision decision;
        if (optimized) {
            Request request{implementation,Shader,"seed="+std::to_string(seed)+";full-triangle;viewport640x360;rgba8uint;sample1;no-depth;blend-off",{sourceView},targetView,RequiredProof,0};
            decision=reuse.prepare(request);require(decision.disposition!=Disposition::Bypass,"fixture eligibility unexpectedly bypassed");
        }
        id<MTLCommandBuffer> command=[queue commandBuffer];require(command!=nil,"Metal command unavailable");
        std::shared_ptr<TextureOutput> cached;
        id<MTLTexture> selectedBackground=background;
        if (optimized && decision.disposition==Disposition::Hit) {
            auto resident=std::dynamic_pointer_cast<const TextureOutput>(decision.output);
            require(resident!=nullptr,"wrong cache artifact type");
            if (residentMode) { selectedBackground=resident->texture;++residentBindings; }
            else { copy(command,resident->texture,background);++restores; }
        } else {
            if (optimized && residentMode) { cached=pooledOutput();selectedBackground=cached->texture; }
            MTLRenderPassDescriptor* render=[MTLRenderPassDescriptor renderPassDescriptor];
            render.colorAttachments[0].texture=selectedBackground;
            render.colorAttachments[0].loadAction=MTLLoadActionDontCare;
            render.colorAttachments[0].storeAction=MTLStoreActionStore;
            id<MTLRenderCommandEncoder> encoder=[command renderCommandEncoderWithDescriptor:render];
            require(encoder!=nil,"Metal render encoder unavailable");
            [encoder setRenderPipelineState:pipeline];[encoder setFragmentBuffer:source offset:0 atIndex:0];
            [encoder setFragmentBytes:&seed length:sizeof(seed) atIndex:1];
            [encoder setViewport:MTLViewport{0,0,Width,Height,0,1}];
            [encoder drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];[encoder endEncoding];++backgroundPasses;
            if (optimized && !residentMode) { cached=std::make_shared<TextureOutput>(texture(MTLTextureUsageShaderRead));
                copy(command,background,cached->texture);++cacheCopies; }
        }
        id<MTLComputeCommandEncoder> compose=[command computeCommandEncoder];require(compose!=nil,"compose encoder unavailable");
        [compose setComputePipelineState:compute];[compose setTexture:selectedBackground atIndex:0];[compose setTexture:finalImage atIndex:1];
        [compose setBytes:&index length:sizeof(index) atIndex:0];
        [compose dispatchThreads:MTLSizeMake(Width,Height,1) threadsPerThreadgroup:MTLSizeMake(8,8,1)];[compose endEncoding];
        if (capture) {
            id<MTLBlitCommandEncoder> blit=[command blitCommandEncoder];require(blit!=nil,"readback encoder unavailable");
            [blit copyFromTexture:finalImage sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0)
                sourceSize:MTLSizeMake(Width,Height,1) toBuffer:readback destinationOffset:0
                destinationBytesPerRow:Width*4 destinationBytesPerImage:Width*Height*4];[blit endEncoding];
        }
        [command commit];[command waitUntilCompleted];
        require(command.status==MTLCommandBufferStatusCompleted,"GPU command failed");
        const double gpu=(command.GPUEndTime-command.GPUStartTime)*1000;
        require(std::isfinite(gpu) && gpu>0 && command.GPUStartTime>0,"GPU timestamps unavailable/invalid");
        if (optimized) {
            const auto completed=reuse.finish(decision.ticket,cached);
            require(completed.accepted,"GPU output became stale; not safe to consume");
        } else reuse.write(targetView);
        Measurement measured;measured.gpuMs=gpu;measured.wallMs=ms(start);measured.hit=optimized && decision.disposition==Disposition::Hit;
        if (capture) { const auto* bytes=static_cast<const unsigned char*>(readback.contents);
            measured.pixels.assign(bytes,bytes+Width*Height*4); }
        return measured;
    }
private:
    id<MTLCommandQueue> queue;
    id<MTLRenderPipelineState> pipeline;
    id<MTLComputePipelineState> compute;
    id<MTLTexture> background,finalImage;
    id<MTLBuffer> source,readback;
    unsigned sourceEpoch=~0u;
    bool residentMode;
    std::array<id<MTLTexture>,3> pool{};
    std::array<std::weak_ptr<const Output>,3> poolLeases{};
    std::string implementation;
    std::shared_ptr<TextureOutput> pooledOutput() {
        for (std::size_t i=0;i<pool.size();++i) if (poolLeases[i].expired()) {
            auto value=std::make_shared<TextureOutput>(pool[i]);poolLeases[i]=value;return value;
        }
        throw std::runtime_error("resident texture pool exhausted; refuse to overwrite a live cache artifact");
    }
    id<MTLTexture> texture(MTLTextureUsage usage) {
        auto* descriptor=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Uint width:Width height:Height mipmapped:NO];
        descriptor.usage=usage;descriptor.storageMode=MTLStorageModePrivate;
        auto value=[device newTextureWithDescriptor:descriptor];require(value!=nil,"texture allocation failed");return value;
    }
    static void copy(id<MTLCommandBuffer> command,id<MTLTexture> from,id<MTLTexture> to) {
        id<MTLBlitCommandEncoder> blit=[command blitCommandEncoder];require(blit!=nil,"cache copy encoder unavailable");
        [blit copyFromTexture:from sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0)
            sourceSize:MTLSizeMake(Width,Height,1) toTexture:to destinationSlice:0 destinationLevel:0 destinationOrigin:MTLOriginMake(0,0,0)];
        [blit endEncoding];
    }
};
}

int main(int argc,char** argv) {
    @autoreleasepool {
        try {
            require(argc==2 || argc==3,"expected fresh report JSON path and optional --resident");
            const bool resident=argc==3 && std::string(argv[2])=="--resident";
            require(argc==2 || resident,"unknown probe mode");
            [NSApplication sharedApplication];[NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
            NSString* output=[NSString stringWithUTF8String:argv[1]];
            require(![NSFileManager.defaultManager fileExistsAtPath:output],"report already exists");
            Probe probe(resident);
            std::size_t compared=0;std::set<std::uint64_t> unique;
            probe.beginTrial();
            for (unsigned i=0;i<Frames;++i) {
                auto reference=probe.frame(i,false,true);auto optimized=probe.frame(i,true,true);
                require(reference.pixels==optimized.pixels,"real GPU output mismatch");
                compared+=reference.pixels.size();unique.insert(imageHash(reference.pixels));
            }
            require(unique.size()==Frames,"foreground did not change every diagnostic frame");
            require(probe.restores+probe.residentBindings>0,"real GPU positive cache-hit control failed");
            // Deliberately violate the adapter contract once. The independent
            // GPU comparison must detect a stale result, then invalidation repairs it.
            std::size_t negativeDifferences=0;
            {
                Probe negative(resident);negative.beginTrial();(void)negative.frame(0,true,true);
                negative.injectUntrackedWriteForNegativeControl();
                auto changed=negative.frame(1,false,true);auto stale=negative.frame(1,true,true);
                for (std::size_t i=0;i<changed.pixels.size();++i) negativeDifferences+=changed.pixels[i]!=stale.pixels[i];
                require(negativeDifferences>0,"untracked-write negative control did not detect stale GPU pixels");
                negative.reuse.unknownWrite();auto repaired=negative.frame(1,true,true);
                require(changed.pixels==repaired.pixels,"unknown-write invalidation did not repair GPU output");
            }
            // Prove the oracle notices corruption; this is not cache integrity enforcement.
            auto witness=probe.frame(Frames,false,true).pixels;auto corrupt=witness;corrupt[3]^=1;
            require(witness!=corrupt,"byte-comparison corruption control failed");
            NSMutableArray* trials=[NSMutableArray array];
            for (unsigned trial=0;trial<3;++trial) {
                std::vector<double> baseGPU,optGPU,baseWall,optWall;std::size_t trialHits=0;
                for (unsigned position=0;position<2;++position) {
                    bool optimized=((trial+position)%2)==1;probe.beginTrial();
                    for (unsigned warm=0;warm<3;++warm) (void)probe.frame(warm,false,false);
                    // Cold cache at start of each measured optimized sequence.
                    probe.beginTrial();
                    for (unsigned i=0;i<TimingFrames;++i) {
                        auto measure=probe.frame(i,optimized,false);
                        (optimized?optGPU:baseGPU).push_back(measure.gpuMs);
                        (optimized?optWall:baseWall).push_back(measure.wallMs);trialHits+=measure.hit;
                    }
                }
                const double baseline=std::accumulate(baseGPU.begin(),baseGPU.end(),0.0);
                const double optimized=std::accumulate(optGPU.begin(),optGPU.end(),0.0);
                [trials addObject:@{@"trial":@(trial+1),@"framesPerMode":@(TimingFrames),@"cacheHits":@(trialHits),
                    @"baselineGPU":summary(baseGPU),@"optimizedGPU":summary(optGPU),
                    @"baselineWall":summary(baseWall),@"optimizedWall":summary(optWall),
                    @"timingSeries":@{@"baselineGPUMs":samples(baseGPU),@"optimizedGPUMs":samples(optGPU),
                        @"baselineWallMs":samples(baseWall),@"optimizedWallMs":samples(optWall)},
                    @"gpuServiceReductionPercent":@((1-optimized/baseline)*100),
                    @"order":trial%2?@"optimized-then-baseline":@"baseline-then-optimized"}];
            }
            auto counts=probe.reuse.statistics();
            NSDictionary* report=@{@"status":@"PASS_METAL_FIXTURE_CORRECTNESS_ONLY",@"executionScope":@"development Mac Metal GPU; no Telegram executor or PC game",
                @"device":probe.device.name,@"width":@(Width),@"height":@(Height),
                @"correctnessFrames":@(Frames),@"comparedBytes":@(compared),@"pixelMismatches":@0,
                @"reuseBackend":resident?@"resident output binding with a three-texture pool":@"copy restoration",
                @"residentPoolBytes":@(probe.poolBytes),@"residentPoolTextures":resident?@3:@0,
                @"allResidentBindings":@(probe.residentBindings),
                @"distinctFinalFrameHashes":@(unique.size()),@"corruptionOracleControl":@YES,
                @"untrackedWriteNegativeControl":@{@"staleOutputDetected":@YES,@"expectedDifferingBytes":@(negativeDifferences),@"invalidationRepairExact":@YES},
                @"trials":trials,@"cachedBytesAtEnd":@(counts.residentBytes),@"cacheBudgetBytes":@(Width*Height*4*4),
                @"allBackgroundPasses":@(probe.backgroundPasses),@"allCacheRestores":@(probe.restores),@"allMissCaptureCopies":@(probe.cacheCopies),
                @"gpuTiming":@"completed-command GPUEndTime-GPUStartTime; positive/finite required; copies and dynamic composition included",
                @"wallTiming":@"synchronous frame service including tracking, command construction, miss allocation, copies, wait and completion; correctness readback excluded from timed trials",
                @"limitations":@"restricted authored workload with explicitly declared dependencies; no automatic D3D interception, game CPU, encode/network/phone/display timing or real-game cache hit rate",
                @"telegramExecution":@NO,@"gameExecuted":@NO,@"phoneUsed":@NO,@"gameplay120Qualified":@NO,@"noveltyEstablished":@NO};
            NSError* error=nil;NSData* data=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:&error];
            require(data!=nil && [data writeToFile:output options:NSDataWritingAtomic error:&error],"failed to write GPU report");
            std::cout<<"PASS real GPU exactness: "<<Frames<<" frames; "<<compared<<" bytes; 0 mismatches\n";
        } catch (const std::exception& e) {
            std::cerr<<"FAIL "<<e.what()<<'\n';
            if (argc>=2) {
                NSString* errorPath=[[NSString stringWithUTF8String:argv[1]] stringByAppendingString:@".error.txt"];
                if (![NSFileManager.defaultManager fileExistsAtPath:errorPath])
                    [[NSString stringWithUTF8String:e.what()] writeToFile:errorPath atomically:YES encoding:NSUTF8StringEncoding error:nil];
            }
            return 1;
        }
    }
}

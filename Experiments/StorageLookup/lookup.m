// SPDX-License-Identifier: GPL-2.0-or-later
// Authored Mac microbenchmark. No Telegram, game, iPhone or remote execution.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <CommonCrypto/CommonDigest.h>
#include <math.h>
#include <time.h>

static const size_t width = 1024, height = 512, samples = 9;
static volatile double sink;
static void require(BOOL ok, NSString *message) {
    if (!ok) { fprintf(stderr, "%s\n", message.UTF8String); exit(1); }
}
static double now(void) {
    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec * 1e-9;
}
static NSString *digest(NSData *data) {
    unsigned char hash[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(data.bytes, (CC_LONG)data.length, hash);
    NSMutableString *out = [NSMutableString string];
    for (size_t i=0; i<sizeof hash; ++i) [out appendFormat:@"%02x",hash[i]];
    return out;
}
static NSDictionary *stats(NSArray<NSNumber *> *values) {
    NSArray *s=[values sortedArrayUsingSelector:@selector(compare:)];
    return @{@"samplesMs":values,@"minimumMs":s.firstObject,
             @"medianMs":s[s.count/2],@"maximumMs":s.lastObject};
}
static float linear8(uint8_t x) {
    float c=x/255.0f;
    return c<=0.04045f ? c/12.92f : powf((c+0.055f)/1.055f,2.4f);
}
static double reference(uint8_t x) {
    double c=x/255.0;
    return c<=0.04045 ? c/12.92 : pow((c+0.055)/1.055,2.4);
}
__attribute__((noinline)) static void direct(const uint8_t *in,float *out,size_t n) {
    for(size_t i=0;i<n;++i) {
        for(size_t c=0;c<3;++c) out[i*4+c]=linear8(in[i*4+c]);
        out[i*4+3]=in[i*4+3]/255.0f;
    }
}
__attribute__((noinline)) static void lookup(const uint8_t *in,float *out,const float *table,size_t n) {
    for(size_t i=0;i<n;++i) {
        for(size_t c=0;c<3;++c) out[i*4+c]=table[in[i*4+c]];
        out[i*4+3]=in[i*4+3]/255.0f;
    }
}
__attribute__((noinline)) static void add_direct(const uint8_t *in,uint16_t *out,size_t n) {
    for(size_t i=0;i<n;++i) out[i]=(uint16_t)in[i*4]+in[i*4+1];
}
__attribute__((noinline)) static void add_lookup(const uint8_t *in,uint16_t *out,const uint16_t *table,size_t n) {
    for(size_t i=0;i<n;++i) out[i]=table[((size_t)in[i*4]<<8)|in[i*4+1]];
}
static BOOL valid(NSData *data, NSDictionary *manifest, NSString *algorithm) {
    return [manifest[@"algorithm"] isEqual:algorithm] &&
        data.length==1024 && [manifest[@"bytes"] unsignedLongLongValue]==data.length &&
        [manifest[@"sha256"] isEqual:digest(data)];
}
static double error(const uint8_t *input,const float *output,size_t n) {
    double maximum=0;
    for(size_t i=0;i<n*4;++i) {
        require(isfinite(output[i]),@"Nonfinite result");
        double expected=i%4==3 ? input[i]/255.0 : reference(input[i]);
        maximum=fmax(maximum,fabs(output[i]-expected));
    }
    return maximum;
}

int main(int argc,const char **argv) { @autoreleasepool {
    require(argc==2,@"Usage: lookup <existing output directory>");
    NSString *folder=@(argv[1]),*algorithm=@"srgb8-to-linear32-piecewise-v1";
    const size_t n=width*height;
    uint8_t *input=malloc(n*4);
    float *cpu=malloc(n*4*sizeof(float)),*cached=malloc(n*4*sizeof(float));
    uint16_t *addA=malloc(n*2),*addB=malloc(n*2),*addTable=malloc(65536*2);
    require(input&&cpu&&cached&&addA&&addB&&addTable,@"Host allocation failed");
    uint32_t rng=0x4917a3u;
    for(size_t i=0;i<n*4;++i) { rng^=rng<<13; rng^=rng>>17; rng^=rng<<5; input[i]=rng&255; }
    float table[256];double began=now();
    for(int i=0;i<256;++i) table[i]=linear8(i);
    double preparationMs=(now()-began)*1000, tableError=0;
    for(int i=0;i<256;++i) tableError=fmax(tableError,fabs(table[i]-reference(i)));
    for(size_t a=0;a<256;++a) for(size_t b=0;b<256;++b) addTable[(a<<8)|b]=a+b;
    NSData *data=[NSData dataWithBytes:table length:sizeof table];
    NSDictionary *manifest=@{@"algorithm":algorithm,@"bytes":@(data.length),@"sha256":digest(data),
        @"domain":@"one unsigned eight-bit colour channel",@"representation":@"IEEE754 float32 little endian",
        @"inputColourSpace":@"sRGB",@"alpha":@"unchanged normalized value",
        @"maximumAbsoluteErrorVsDouble":@(tableError)};
    NSError *err=nil;NSString *path=[folder stringByAppendingPathComponent:@"srgb8-v1.bin"];
    began=now();require([data writeToFile:path options:NSDataWritingAtomic error:&err],err.description?:@"Cache write failed");
    double writeMs=(now()-began)*1000;
    NSData *manifestData=[NSJSONSerialization dataWithJSONObject:manifest options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:&err];
    require([manifestData writeToFile:[folder stringByAppendingPathComponent:@"manifest.json"] atomically:YES],@"Manifest write failed");
    NSMutableArray *loadTimes=[NSMutableArray array];
    for(size_t k=0;k<samples;++k) {
        began=now();NSData *loaded=[NSData dataWithContentsOfFile:path options:0 error:&err];
        require(loaded&&valid(loaded,manifest,algorithm),@"Persisted table invalid");
        memcpy(table,loaded.bytes,sizeof table);[loadTimes addObject:@((now()-began)*1000)];
    }
    NSMutableData *corrupt=[data mutableCopy];((uint8_t *)corrupt.mutableBytes)[101]^=1;
    require(!valid(corrupt,manifest,algorithm),@"Corrupted data accepted");
    require(!valid(data,manifest,@"different-algorithm"),@"Wrong semantics accepted");
    require(!valid([data subdataWithRange:NSMakeRange(0,1000)],manifest,algorithm),@"Truncated data accepted");
    direct(input,cpu,n);lookup(input,cached,table,n);
    require(memcmp(cpu,cached,n*4*sizeof(float))==0,@"CPU lookup differs from original float function");
    add_direct(input,addA,n);add_lookup(input,addB,addTable,n);
    require(memcmp(addA,addB,n*2)==0,@"Addition table differs");
    double cpuError=error(input,cpu,n);require(cpuError<0.000001,@"CPU transfer function error");
    NSMutableArray *cpuDirect=[NSMutableArray array],*cpuLookup=[NSMutableArray array],*cheapDirect=[NSMutableArray array],*cheapLookup=[NSMutableArray array];
    for(size_t k=0;k<samples;++k) for(size_t v=0;v<2;++v) {
        BOOL useTable=(k+v)&1;began=now();
        if(useTable)lookup(input,cached,table,n);else direct(input,cpu,n);
        [(useTable?cpuLookup:cpuDirect) addObject:@((now()-began)*1000)];
        sink+=(useTable?cached:cpu)[(k*701)%(n*4)];
        began=now();if(useTable)add_lookup(input,addB,addTable,n);else add_direct(input,addA,n);
        [(useTable?cheapLookup:cheapDirect) addObject:@((now()-began)*1000)];
        sink+=(useTable?addB:addA)[(k*997)%n];
    }
    NSDictionary *cpuResult=@{@"passed":@YES,@"scope":@"CPU-only Mac microbenchmark",
      @"telegramMeasured":@NO,@"iphoneMeasured":@NO,@"gameplayMeasured":@NO,
      @"tableBytes":@(sizeof table),@"pixelsPerPass":@(n),@"tablePreparationMs":@(preparationMs),
      @"cpuDirect":stats(cpuDirect),@"cpuLookup":stats(cpuLookup),@"cpuBitExact":@YES,
      @"maxAbsoluteErrorVsDouble":@(cpuError),@"additionDirect":stats(cheapDirect),@"additionLookup":stats(cheapLookup),
      @"additionTableBytes":@(65536*2),@"additionExact":@YES,
      @"tableReadAndSHA256WarmFilesystem":stats(loadTimes),@"corruptionRejected":@YES,
      @"truncationRejected":@YES,@"wrongSemanticsRejected":@YES};
    NSData *checkpoint=[NSJSONSerialization dataWithJSONObject:cpuResult options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:&err];
    require([checkpoint writeToFile:[folder stringByAppendingPathComponent:@"cpu-result.json"] atomically:YES],@"CPU evidence write failed");
    fprintf(stderr,"CPU and file checks passed; starting public Metal comparison.\n");
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();
    if(!device)device=MTLCopyAllDevices().firstObject;
    require(device!=nil,@"No Metal GPU available");
    NSString *source=@"#include <metal_stdlib>\nusing namespace metal;\n"
      "float linear8(uchar b){float c=float(b)/255.0f;return c<=0.04045f?c/12.92f:pow((c+0.055f)/1.055f,2.4f);}\n"
      "kernel void direct(device const uchar4* in[[buffer(0)]],device float4* out[[buffer(1)]],constant uint& count[[buffer(3)]],uint id[[thread_position_in_grid]]){if(id<count){uchar4 c=in[id];out[id]=float4(linear8(c.x),linear8(c.y),linear8(c.z),float(c.w)/255.0f);}}\n"
      "kernel void lookup(device const uchar4* in[[buffer(0)]],device float4* out[[buffer(1)]],constant float* table[[buffer(2)]],constant uint& count[[buffer(3)]],uint id[[thread_position_in_grid]]){if(id<count){uchar4 c=in[id];out[id]=float4(table[c.x],table[c.y],table[c.z],float(c.w)/255.0f);}}\n"
      "kernel void texture_decode(texture2d<float,access::read> image[[texture(0)]],device float4* out[[buffer(1)]],constant uint& count[[buffer(3)]],uint id[[thread_position_in_grid]]){if(id<count)out[id]=image.read(uint2(id%1024,id/1024));}\n";
    MTLCompileOptions *options=[MTLCompileOptions new];options.fastMathEnabled=NO;
    began=now();id<MTLLibrary> library=[device newLibraryWithSource:source options:options error:&err];
    require(library!=nil,err.description?:@"Metal library failed");
    NSArray *names=@[@"direct",@"lookup",@"texture_decode"];NSMutableArray *pipelines=[NSMutableArray array];
    for(NSString *name in names) {
        id<MTLComputePipelineState> p=[device newComputePipelineStateWithFunction:[library newFunctionWithName:name] error:&err];
        require(p!=nil,err.description?:@"Compute pipeline failed");[pipelines addObject:p];
    }
    // A normal graphics build may permit fast math. Benchmark that baseline
    // too rather than comparing the table only with strict transcendental math.
    options.fastMathEnabled=YES;
    id<MTLLibrary> fastLibrary=[device newLibraryWithSource:source options:options error:&err];
    require(fastLibrary!=nil,err.description?:@"Fast-math library failed");
    id<MTLComputePipelineState> fastPipeline=[device newComputePipelineStateWithFunction:[fastLibrary newFunctionWithName:@"direct"] error:&err];
    require(fastPipeline!=nil,err.description?:@"Fast-math pipeline failed");
    names=[names arrayByAddingObject:@"direct_fast_math"];
    [pipelines addObject:fastPipeline];
    double pipelineMs=(now()-began)*1000;
    id<MTLCommandQueue> queue=[device newCommandQueue];
    id<MTLBuffer> src=[device newBufferWithBytes:input length:n*4 options:MTLResourceStorageModeShared];
    id<MTLBuffer> dst=[device newBufferWithLength:n*4*sizeof(float) options:MTLResourceStorageModeShared];
    began=now();id<MTLBuffer> lut=[device newBufferWithBytes:table length:sizeof table options:MTLResourceStorageModeShared];
    double uploadMs=(now()-began)*1000;
    MTLTextureDescriptor *td=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm_sRGB width:width height:height mipmapped:NO];
    td.usage=MTLTextureUsageShaderRead;td.storageMode=MTLStorageModeManaged;
    id<MTLTexture> texture=[device newTextureWithDescriptor:td];
    require(src&&dst&&lut&&queue&&texture,@"Metal resources unavailable");
    began=now();[texture replaceRegion:MTLRegionMake2D(0,0,width,height) mipmapLevel:0 withBytes:input bytesPerRow:width*4];
    double textureUploadMs=(now()-began)*1000;
    NSMutableArray *wall[4],*gpu[4];double errors[4]={0};BOOL timestampAvailable=YES;
    for(int v=0;v<4;++v) {wall[v]=[NSMutableArray array];gpu[v]=[NSMutableArray array];}
    for(size_t k=0;k<samples+2;++k) for(size_t step=0;step<4;++step) { @autoreleasepool {
        size_t v=(step+k)%4;id<MTLComputePipelineState> pipeline=pipelines[v];uint32_t count=(uint32_t)n;
        began=now();id<MTLCommandBuffer> command=[queue commandBuffer];id<MTLComputeCommandEncoder> enc=[command computeCommandEncoder];
        [enc setComputePipelineState:pipeline];[enc setBuffer:src offset:0 atIndex:0];[enc setBuffer:dst offset:0 atIndex:1];
        [enc setBuffer:lut offset:0 atIndex:2];[enc setBytes:&count length:sizeof count atIndex:3];
        if(v==2)[enc setTexture:texture atIndex:0];
        NSUInteger threads=MIN((NSUInteger)256,pipeline.maxTotalThreadsPerThreadgroup);
        [enc dispatchThreadgroups:MTLSizeMake((n+threads-1)/threads,1,1) threadsPerThreadgroup:MTLSizeMake(threads,1,1)];
        [enc endEncoding];[command commit];[command waitUntilCompleted];
        double elapsed=(now()-began)*1000;require(command.status==MTLCommandBufferStatusCompleted,command.error.description?:@"GPU work failed");
        if(k>=2) {
            [wall[v] addObject:@(elapsed)];double duration=command.GPUEndTime-command.GPUStartTime;
            if(duration>0)[gpu[v] addObject:@(duration*1000)];else timestampAvailable=NO;
        }
        if(k==0 || k==samples+1) {
            errors[v]=error(input,dst.contents,n);
            // sRGB fixed-function hardware is allowed lower conversion precision.
            require(errors[v]<(v==2?0.005:0.000001),@"GPU/reference error exceeds declared threshold");
        }
        sink+=((float *)dst.contents)[(k*733)%(n*4)];
    }}
    NSMutableDictionary *metal=[NSMutableDictionary dictionary];
    for(int v=0;v<4;++v) metal[names[v]]=@{@"wall":stats(wall[v]),@"gpu":gpu[v].count?stats(gpu[v]):(id)[NSNull null],@"maxAbsoluteErrorVsDouble":@(errors[v])};
    NSDictionary *result=@{@"passed":@YES,@"scope":@"Synthetic Mac CPU/GPU transfer-function microbenchmark",
      @"telegramMeasured":@NO,@"iphoneMeasured":@NO,@"gameplayMeasured":@NO,@"remoteComputeUsed":@NO,
      @"gpu":device.name,@"os":[NSProcessInfo processInfo].operatingSystemVersionString,
      @"pixelsPerPass":@(n),@"width":@(width),@"height":@(height),@"tableBytes":@(sizeof table),
      @"inputBytes":@(n*4),@"outputBytes":@(n*16),@"cpuCompiler":@"clang -O3, default vectorization, no fast math",
      @"metalFastMath":@"Disabled except direct_fast_math baseline",@"pipelineCreationMs":@(pipelineMs),@"tablePreparationMs":@(preparationMs),
      @"tableWriteMs":@(writeMs),@"tableReadAndSHA256WarmFilesystem":stats(loadTimes),
      @"tableGPUBufferCreationMs":@(uploadMs),@"nativeTextureUploadMs":@(textureUploadMs),
      @"cpuDirect":stats(cpuDirect),@"cpuLookup":stats(cpuLookup),@"cpuBitExact":@YES,@"cpuMaxAbsoluteErrorVsDouble":@(cpuError),
      @"additionDirect":stats(cheapDirect),@"additionLookup":stats(cheapLookup),@"additionTableBytes":@(65536*2),
      @"additionExact":@YES,@"corruptionRejected":@YES,@"truncationRejected":@YES,@"wrongSemanticsRejected":@YES,
      @"metal":metal,@"gpuTimestampsAvailable":@(timestampAvailable),@"consumedOutput":@(sink),
      @"timingNotes":@"Preallocated GPU buffers, two warmup passes, rotating variant order, nine measured passes. Wall includes encode/submit/wait; initial buffer uploads and pipelines reported separately. File reads may hit OS cache. Network not tested. No energy measurement. Native texture uses hardware sRGB precision; other paths tolerance 1e-6."};
    NSData *json=[NSJSONSerialization dataWithJSONObject:result options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:&err];
    require(json!=nil,err.description?:@"JSON serialization failed");
    fwrite(json.bytes,1,json.length,stdout);fputc('\n',stdout);
    free(input);free(cpu);free(cached);free(addA);free(addB);free(addTable);
    return 0;
}}

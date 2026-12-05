#include "PreparedShaders.h"
#include "PreparedShaderCompilerIdentity.h"
#include "airconv_public.h"
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <CommonCrypto/CommonDigest.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

static const size_t library_limit=16*1024*1024;
struct ShaderResources {
    int directory=-1;
    sm50_shader_t shader=nullptr;
    sm50_bitcode_t bitcode=nullptr;
    sm50_error_t error=nullptr;
    ~ShaderResources() {
        if(error)SM50FreeError(error);
        if(bitcode)SM50DestroyBitcode(bitcode);
        if(shader)SM50Destroy(shader);
        if(directory>=0)close(directory);
    }
};
static uint32_t word32(const uint8_t *bytes) { uint32_t value;memcpy(&value,bytes,4);return value; }
static int shader_stage(const uint8_t *bytes,size_t count) {
    if(!bytes || count<36 || count>4*1024*1024 || memcmp(bytes,"DXBC",4) || word32(bytes+24)!=count)return -1;
    uint32_t chunks=word32(bytes+28);
    if(!chunks || chunks>64 || chunks>(count-32)/4)return -1;
    size_t starts[64],ends[64];int stage=-1;
    for(uint32_t index=0;index<chunks;index++) {
        size_t offset=word32(bytes+32+4*index);
        if(offset<32+4*chunks || offset>count || count-offset<8)return -1;
        size_t length=word32(bytes+offset+4);
        if(length>count-offset-8)return -1;
        starts[index]=offset;ends[index]=offset+8+length;
        for(uint32_t prior=0;prior<index;prior++)if(offset<ends[prior] && starts[prior]<ends[index])return -1;
        if(!memcmp(bytes+offset,"SHDR",4) || !memcmp(bytes+offset,"SHEX",4)) {
            if(stage!=-1 || length<8 || (length&3) || word32(bytes+offset+12)!=length/4)return -1;
            uint32_t version=word32(bytes+offset+8);stage=(int)(version>>16);
            if(((version>>4)&15)<4 || ((version>>4)&15)>5)return -1;
        }
    }
    return stage;
}
int jn_shader_bytecode_stage(const uint8_t *bytes,size_t count) { return shader_stage(bytes,count); }
static NSString *digest(NSData *data) {
    uint8_t bytes[CC_SHA256_DIGEST_LENGTH];CC_SHA256(data.bytes,(CC_LONG)data.length,bytes);
    NSMutableString *encoded=[NSMutableString stringWithCapacity:64];
    for(unsigned index=0;index<sizeof(bytes);index++)[encoded appendFormat:@"%02x",bytes[index]];
    return encoded;
}
static NSData *canonical(id value) {
    return [NSJSONSerialization dataWithJSONObject:value options:NSJSONWritingSortedKeys error:nil];
}
static int cache_root(const char *path) {
    if(!path || !*path)return -1;
    if(mkdir(path,0700) && errno!=EEXIST)return -1;
    int descriptor=open(path,O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);
    struct stat info;
    if(descriptor>=0 && (fstat(descriptor,&info) || info.st_uid!=getuid() || !S_ISDIR(info.st_mode))) {
        close(descriptor);descriptor=-1;
    }
    return descriptor;
}
static NSData *cache_read(int root,NSString *name,int *state) {
    *state=0;int descriptor=openat(root,name.UTF8String,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if(descriptor<0) { if(errno!=ENOENT)*state=-1;return nil; }
    struct stat info;
    if(fstat(descriptor,&info) || !S_ISREG(info.st_mode) || info.st_uid!=getuid() || info.st_size<1 || info.st_size>24*1024*1024) {
        close(descriptor);*state=-1;return nil;
    }
    NSMutableData *data=[NSMutableData dataWithLength:(NSUInteger)info.st_size];size_t total=0;
    while(total<data.length) {
        ssize_t count=read(descriptor,(uint8_t *)data.mutableBytes+total,data.length-total);
        if(count<0 && errno==EINTR)continue;
        if(count<=0) { *state=-1;break; }
        total+=(size_t)count;
    }
    close(descriptor);if(*state)return nil;*state=1;return data;
}
static int cache_write(int root,NSString *name,NSData *bytes) {
    NSString *temporary=[@".prepare-" stringByAppendingString:NSUUID.UUID.UUIDString];
    int descriptor=openat(root,temporary.UTF8String,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600);
    if(descriptor<0)return 0;
    size_t total=0;int valid=1;
    while(total<bytes.length) {
        ssize_t count=write(descriptor,(const uint8_t *)bytes.bytes+total,bytes.length-total);
        if(count<0 && errno==EINTR)continue;
        if(count<=0) { valid=0;break; }total+=(size_t)count;
    }
    if(valid && fsync(descriptor))valid=0;
    close(descriptor);
    if(valid && renameat(root,temporary.UTF8String,root,name.UTF8String))valid=0;
    if(valid && fsync(root))valid=0;
    if(!valid)unlinkat(root,temporary.UTF8String,0);
    return valid;
}
static int load_library(id<MTLDevice> device,NSData *bytes,NSString *name,unsigned stage) {
    if(bytes.length<4 || bytes.length>library_limit || memcmp(bytes.bytes,"MTLB",4))return 0;
    dispatch_data_t data=dispatch_data_create(bytes.bytes,bytes.length,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{ (void)bytes.length; });
    NSError *error=nil;id<MTLLibrary> library=[device newLibraryWithData:data error:&error];
    id<MTLFunction> function=[library newFunctionWithName:name];
    return !error && function && function.functionType==(stage ? MTLFunctionTypeVertex : MTLFunctionTypeFragment);
}
static int publish(NSData *library,NSDictionary *metadata,NSString *key,NSString *function,BOOL hit,JNPreparedShader *output) {
    if(!library.length || library.length>library_limit)return JN_SHADER_CACHE;
    NSArray *fields=@[@"constantTable",@"argumentTable",@"constantCount",@"argumentCount"];
    for(NSString *field in fields)if(![metadata[field] isKindOfClass:NSNumber.class] || [metadata[field] unsignedLongLongValue]>UINT32_MAX)return JN_SHADER_CACHE;
    output->constant_table=[metadata[@"constantTable"] unsignedIntValue];output->argument_table=[metadata[@"argumentTable"] unsignedIntValue];
    output->constant_count=[metadata[@"constantCount"] unsignedIntValue];output->argument_count=[metadata[@"argumentCount"] unsignedIntValue];
    if(output->constant_count>16 || output->argument_count>1024 ||
       (output->constant_count && output->constant_table>30) || (output->argument_count && output->argument_table>30))return JN_SHADER_CACHE;
    output->library=(uint8_t *)malloc(library.length);if(!output->library)return JN_SHADER_MEMORY;
    memcpy(output->library,library.bytes,library.length);output->library_bytes=library.length;output->cache_hit=hit;
    strlcpy(output->cache_key,key.UTF8String,sizeof(output->cache_key));strlcpy(output->function_name,function.UTF8String,sizeof(output->function_name));
    return JN_SHADER_OK;
}
static int prepare(const JNShaderRequest *request,const char *directory,JNPreparedShader *output) {
    if(!output)return JN_SHADER_INPUT;memset(output,0,sizeof(*output));
    if(!request || request->stage>1 || shader_stage(request->bytecode,request->bytecode_bytes)!=(int)request->stage)return JN_SHADER_INPUT;
    if((request->vertex_bytes || request->vertex_bytecode) && (request->stage!=0 || shader_stage(request->vertex_bytecode,request->vertex_bytes)!=1))return JN_SHADER_INPUT;
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();if(!device)return JN_SHADER_METAL;
    NSData *source=[NSData dataWithBytes:request->bytecode length:request->bytecode_bytes];
    NSString *source_hash=digest(source);
    NSString *vertex_hash=request->vertex_bytes ? digest([NSData dataWithBytes:request->vertex_bytecode length:request->vertex_bytes]) : @"";
    NSDictionary *identity=@{@"schema":@1,@"source":source_hash,@"vertex":vertex_hash,@"stage":@(request->stage),
        @"sampleMask":@(request->sample_mask),@"unormMask":@(request->unorm_output_mask),@"compiler":@JN_PREPARED_SHADER_COMPILER_ID,
        @"target":@"ios18-metal3.1",@"device":@(device.registryID),@"os":NSProcessInfo.processInfo.operatingSystemVersionString};
    NSString *key=digest(canonical(identity));NSString *name=[key stringByAppendingString:@".json"];
    NSString *function=[NSString stringWithFormat:@"jsnow_%@_%@",request->stage ? @"vs" : @"ps",[key substringToIndex:32]];
    ShaderResources resources;resources.directory=cache_root(directory);
    int root=resources.directory;if(root<0)return JN_SHADER_CACHE;
    int found=0;NSData *cached=cache_read(root,name,&found);
    if(found) {
        int status=JN_SHADER_CACHE;
        if(found>0) {
            id envelope=[NSJSONSerialization JSONObjectWithData:cached options:0 error:nil];
            if([envelope isKindOfClass:NSDictionary.class] && [envelope[@"body"] isKindOfClass:NSDictionary.class]) {
                NSDictionary *body=envelope[@"body"];
                if([body[@"key"] isEqual:key] && [body[@"function"] isEqual:function] &&
                   [envelope[@"bodySHA256"] isEqual:digest(canonical(body))] && [body[@"library"] isKindOfClass:NSString.class] &&
                   [body[@"reflection"] isKindOfClass:NSDictionary.class]) {
                    NSData *library=[[NSData alloc] initWithBase64EncodedString:body[@"library"] options:0];
                    if(library && load_library(device,library,function,request->stage))
                        status=publish(library,body[@"reflection"],key,function,YES,output);
                }
            }
        }
        return status;
    }
    auto &shader=resources.shader;auto &bitcode=resources.bitcode;auto &error=resources.error;
    MTL_SHADER_REFLECTION reflection={};int status=JN_SHADER_COMPILE;
    if(!SM50Initialize(source.bytes,source.length,&shader,&reflection,&error) && shader) {
        SM50_SHADER_COMMON_DATA common={nullptr,SM50_SHADER_COMMON,SM50_SHADER_METAL_310};
        SM50_SHADER_PSO_VERTEX_INTERFACE_DATA peer={&common,SM50_SHADER_PSO_VERTEX_INTERFACE,request->vertex_bytecode,(uint32_t)request->vertex_bytes};
        SM50_SHADER_PSO_PIXEL_SHADER_DATA pixel={request->vertex_bytes ? (void *)&peer : (void *)&common,
            SM50_SHADER_PSO_PIXEL_SHADER,request->sample_mask,false,false,request->unorm_output_mask};
        auto arguments=(SM50_SHADER_COMPILATION_ARGUMENT_DATA *)(request->stage ? (void *)&common : (void *)&pixel);
        if(!SM50Compile(shader,arguments,function.UTF8String,&bitcode,&error) && bitcode) {
            SM50_COMPILED_BITCODE compiled={};SM50GetCompiledBitcode(bitcode,&compiled);
            if(compiled.Data && compiled.Size && compiled.Size<=library_limit) {
                NSData *library=[NSData dataWithBytes:compiled.Data length:(NSUInteger)compiled.Size];
                if(load_library(device,library,function,request->stage)) {
                    NSDictionary *fields=@{@"constantTable":@(reflection.ConstanttBufferTableBindIndex),@"argumentTable":@(reflection.ArgumentBufferBindIndex),
                        @"constantCount":@(reflection.NumConstantBuffers),@"argumentCount":@(reflection.NumArguments)};
                    NSDictionary *body=@{@"key":key,@"function":function,@"library":[library base64EncodedStringWithOptions:0],@"reflection":fields};
                    NSData *encoded=canonical(@{@"body":body,@"bodySHA256":digest(canonical(body))});
                    status=cache_write(root,name,encoded) ? publish(library,fields,key,function,NO,output) : JN_SHADER_CACHE;
                } else status=JN_SHADER_METAL;
            }
        }
    }
    return status;
}
int jn_shader_prepare(const JNShaderRequest *request,const char *directory,JNPreparedShader *output) {
    @autoreleasepool {
        @try {
            try { return prepare(request,directory,output); }
            catch(...) { if(output)jn_shader_release(output);return JN_SHADER_COMPILE; }
        } @catch(NSException *exception) {
            (void)exception;if(output)jn_shader_release(output);return JN_SHADER_CACHE;
        }
    }
}
void jn_shader_release(JNPreparedShader *shader) {
    if(shader) { free(shader->library);memset(shader,0,sizeof(*shader)); }
}

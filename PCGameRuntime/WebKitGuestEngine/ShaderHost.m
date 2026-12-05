// SPDX-License-Identifier: GPL-2.0-or-later
#include "ShaderHost.h"
#include "WebKitShaderSnapshots.h"
#import <Foundation/Foundation.h>
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
enum { WK_SHADER_MAX_TRANSFER=16*1024*1024+512, WK_SHADER_MAX_INPUT=16, WK_SHADER_MAX_OUTPUT=4 };
typedef struct { uint64_t token;const void *data;size_t bytes; } CopiedSpan;
typedef struct { PCJitFreeShaderBridge *bridge;pthread_mutex_t lock;uint64_t last_id,calls,rejected,parses,compiles,argument_queries,span_serial,bitcode_queries,exported_bytes;CopiedSpan spans[PC_JF_SHADER_OBJECT_LIMIT];int poisoned; } ShaderHost;
static int word(id value,uint64_t *result) {
    if(![value isKindOfClass:[NSString class]] || [value length]!=16)return 0;
    const char *s=[value UTF8String];uint64_t v=0;
    for(unsigned i=0;i<16;i++){unsigned c=(unsigned char)s[i],n;if(c>='0'&&c<='9')n=c-'0';else if(c>='a'&&c<='f')n=c-'a'+10;else return 0;v=(v<<4)|n;}
    *result=v;return 1;
}
static int integer(id n,uint64_t max,uint64_t *out) {
    if(![n isKindOfClass:[NSNumber class]] || CFGetTypeID((CFTypeRef)n)==CFBooleanGetTypeID())return 0;
    double d=[n doubleValue];uint64_t v=[n unsignedLongLongValue];if(d<0 || d>(double)max || d!=(double)v)return 0;*out=v;return 1;
}
static int valid(uint64_t a,size_t n){return a && n && a<=UINT64_MAX-n;}
static int overlap(uint64_t a,size_t an,uint64_t b,size_t bn){return a<b+bn && b<a+an;}
static char *encode(id object) {
    NSData *d=[NSJSONSerialization dataWithJSONObject:object options:0 error:NULL];if(!d)return NULL;
    char *s=malloc(d.length+1);if(s){memcpy(s,d.bytes,d.length);s[d.length]=0;}return s;
}
static uint32_t copy_map(void *v,void *p,size_t n,uint64_t *a){
    ShaderHost *s=v;if(!p || !n || n>32*1024*1024 || s->span_serial>=UINT64_C(0x00ffffffffffffff))return 0xc000000d;
    for(unsigned i=0;i<PC_JF_SHADER_OBJECT_LIMIT;i++)if(!s->spans[i].token){
        uint64_t token=UINT64_C(0x4200000000000000)|++s->span_serial;
        s->spans[i]=(CopiedSpan){token,p,n};*a=token;return 0;
    }
    return 0xc000009a;
}
static uint32_t copy_unmap(void *v,uint64_t a,size_t n){
    ShaderHost *s=v;for(unsigned i=0;i<PC_JF_SHADER_OBJECT_LIMIT;i++)if(s->spans[i].token==a){
        if(s->spans[i].bytes!=n)return 0xc000000d;s->spans[i]=(CopiedSpan){0};return 0;
    }return 0xc0000008;
}
void *pc_webkit_shader_create(const PCJitFreeMetalProvider *provider) {
    ShaderHost *s=calloc(1,sizeof(*s));if(!s)return NULL;
    if(pthread_mutex_init(&s->lock,NULL)){free(s);return NULL;}
    PCJitFreeMetalSharedMemory m={s,copy_map,copy_unmap};s->bridge=pc_jf_shader_create(provider,&m);
    if(!s->bridge){pthread_mutex_destroy(&s->lock);free(s);return NULL;}return s;
}
static char *handle(ShaderHost *s,const char *json) {
    if(s->poisoned || !json || strnlen(json,64*1024*1024+16384)==64*1024*1024+16384)return NULL;
    NSData *data=[NSData dataWithBytes:json length:strlen(json)];id r=[NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
    uint64_t version,identifier;
    if(![r isKindOfClass:[NSDictionary class]] || !integer(r[@"version"],1,&version) || version!=1 ||
       !integer(r[@"id"],9007199254740991ULL,&identifier) || !identifier || identifier<=s->last_id ||
       ![r[@"kind"] isEqual:@"syscall"] || ![r[@"state"] isKindOfClass:[NSDictionary class]])return NULL;
    id rawRegs=r[@"state"][@"registers"];if(![rawRegs isKindOfClass:[NSArray class]] || [rawRegs count]!=16)return NULL;
    uint64_t regs[16];for(unsigned i=0;i<16;i++)if(!word(rawRegs[i],&regs[i]))return NULL;
    if(regs[0]!=0x7fff0010 || regs[10]!=PC_JF_METAL_MODULE_TOKEN || regs[2]>UINT32_MAX)return NULL;
    uint32_t op=(uint32_t)regs[2];if(op!=74 && op!=75 && op!=76 && op!=77 && op!=78 && op!=79 && op!=80 && op!=88)return NULL;
    size_t argBytes=pc_jf_shader_argument_bytes(op);uint64_t address=regs[8];if(!valid(address,argBytes))return NULL;
    id rawInput=r[@"input"],rawOutput=r[@"output"];
    if(![rawInput isKindOfClass:[NSArray class]] || ![rawOutput isKindOfClass:[NSArray class]] ||
       ![rawInput count] || [rawInput count]>WK_SHADER_MAX_INPUT || [rawOutput count]>WK_SHADER_MAX_OUTPUT)return NULL;
    PCWKShaderInput input[WK_SHADER_MAX_INPUT]={0};PCWKShaderOutput output[WK_SHADER_MAX_OUTPUT]={0};size_t ni=[rawInput count],no=[rawOutput count],total=0;
    NSMutableArray *copies=[NSMutableArray array];
    for(NSUInteger i=0;i<ni;i++) {
        id entry=rawInput[i],bytes;uint64_t a;
        if(![entry isKindOfClass:[NSDictionary class]] || !word(entry[@"address"],&a) ||
           ![(bytes=entry[@"bytes"]) isKindOfClass:[NSArray class]])return NULL;
        size_t n=[bytes count];if(!valid(a,n) || n>WK_SHADER_MAX_TRANSFER-total)return NULL;total+=n;
        for(NSUInteger j=0;j<i;j++)if(overlap(a,n,input[j].address,input[j].bytes))return NULL;
        NSMutableData *copy=[NSMutableData dataWithLength:n];uint8_t *dst=copy.mutableBytes;
        for(NSUInteger j=0;j<n;j++){uint64_t b;if(!integer(bytes[j],255,&b))return NULL;dst[j]=(uint8_t)b;}
        [copies addObject:copy];input[i]=(PCWKShaderInput){a,n,copy.bytes};
    }
    if(input[0].address!=address || input[0].bytes!=argBytes)return NULL;
    uint64_t a[6]={0};memcpy(a,input[0].data,argBytes);
    PCWKShaderInput expectedInput[WK_SHADER_MAX_INPUT]={{address,argBytes,NULL}};PCWKShaderOutput expectedOutput[WK_SHADER_MAX_OUTPUT]={0};size_t ein=1,eout=0;
    uint32_t earlyStatus=0;
    if(op==74) {
        if(!a[1] || a[1]>16*1024*1024 || !valid(a[0],(size_t)a[1]))return NULL;
        expectedInput[ein++]=(PCWKShaderInput){a[0],(size_t)a[1],NULL};
        for(unsigned j=0;j<3;j++) {
            size_t n=j==1?72:8;
            if(!valid(a[j+2],n) || overlap(a[j+2],n,address,argBytes) || overlap(a[j+2],n,a[0],(size_t)a[1]))return NULL;
            expectedInput[ein++]=(PCWKShaderInput){a[j+2],n,NULL};expectedOutput[eout++]=(PCWKShaderOutput){a[j+2],n};
        }
        if(overlap(a[0],(size_t)a[1],address,argBytes))return NULL;
        expectedOutput[eout++]=(PCWKShaderOutput){address+40,4};
    } else if(op==76) {
        if(ein>=ni || input[ein].address!=a[2] || input[ein].bytes<2 || input[ein].bytes>1024 ||
           strnlen((const char *)input[ein].data,input[ein].bytes)!=input[ein].bytes-1)return NULL;
        expectedInput[ein]=(PCWKShaderInput){a[2],input[ein].bytes,NULL};ein++;
        uint64_t node=a[1],seen[16]={0};unsigned nodes=0;
        static const size_t nodeSizes[]={0,48,16,24,32,24,16,16,32};
        while(node) {
            if(nodes==16 || ein>=ni || ein>=WK_SHADER_MAX_INPUT || input[ein].address!=node || input[ein].bytes<16)return NULL;
            for(unsigned j=0;j<nodes;j++)if(seen[j]==node)return NULL;seen[nodes++]=node;
            uint32_t type;memcpy(&type,(const uint8_t *)input[ein].data+8,4);
            if(!type || type>=sizeof(nodeSizes)/sizeof(nodeSizes[0]) || input[ein].bytes!=nodeSizes[type])return NULL;
            const uint8_t *bytes=input[ein].data;uint64_t next,extra=0;uint32_t count=0,limit=0;size_t stride=0;
            memcpy(&next,bytes,8);expectedInput[ein]=(PCWKShaderInput){node,nodeSizes[type],NULL};ein++;
            if(type==1){memcpy(&limit,bytes+12,4);memcpy(&count,bytes+16,4);memcpy(&extra,bytes+40,8);stride=16;if(limit>4 || count>256)return NULL;}
            if(type==4){memcpy(&limit,bytes+12,4);memcpy(&count,bytes+20,4);memcpy(&extra,bytes+24,8);stride=20;if(limit>2 || count>32)return NULL;}
            if(type==8){memcpy(&count,bytes+24,4);memcpy(&extra,bytes+16,8);stride=1;if(count>16*1024*1024)return NULL;}
            if(count){if(ein>=ni || ein>=WK_SHADER_MAX_INPUT || !valid(extra,count*stride))return NULL;
                expectedInput[ein++]=(PCWKShaderInput){extra,count*stride,NULL};}
            node=next;
        }
        for(unsigned j=0;j<2;j++){
            if(ein>=WK_SHADER_MAX_INPUT || !valid(a[j+3],8) || overlap(a[j+3],8,address,argBytes))return NULL;
            for(size_t k=1;k<ein;k++)if(overlap(a[j+3],8,expectedInput[k].address,expectedInput[k].bytes))return NULL;
            expectedInput[ein++]=(PCWKShaderInput){a[j+3],8,NULL};expectedOutput[eout++]=(PCWKShaderOutput){a[j+3],8};
        }
        expectedOutput[eout++]=(PCWKShaderOutput){address+40,4};
    } else if(op==77) {
        if(!valid(a[1],16) || overlap(a[1],16,address,argBytes))return NULL;
        expectedInput[ein++]=(PCWKShaderInput){a[1],16,NULL};expectedOutput[eout++]=(PCWKShaderOutput){a[1],16};
    } else if(op==79) {
        if(!a[2] || a[2]>65536 || !valid(a[1],(size_t)a[2]) || overlap(a[1],(size_t)a[2],address,argBytes))return NULL;
        expectedInput[ein++]=(PCWKShaderInput){a[1],(size_t)a[2],NULL};
        expectedOutput[eout++]=(PCWKShaderOutput){a[1],(size_t)a[2]};expectedOutput[eout++]=(PCWKShaderOutput){address+24,8};
    } else if(op==88) {
        PCJitFreeShaderArgumentCounts counts={0};earlyStatus=pc_jf_shader_argument_counts(s->bridge,a[0],&counts);
        if(!earlyStatus)for(unsigned j=0;j<2;j++) {
            size_t n=(j?counts.arguments:counts.constants)*16;
            if(!a[j+1] || !n)continue;
            if(!valid(a[j+1],n) || overlap(a[j+1],n,address,argBytes))return NULL;
            expectedInput[ein++]=(PCWKShaderInput){a[j+1],n,NULL};expectedOutput[eout++]=(PCWKShaderOutput){a[j+1],n};
        }
    }
    if(ni!=ein || no!=eout)return NULL;
    for(NSUInteger i=0;i<ni;i++)if(input[i].address!=expectedInput[i].address || input[i].bytes!=expectedInput[i].bytes)return NULL;
    for(NSUInteger i=0;i<no;i++) {
        id entry=rawOutput[i];uint64_t aout,n;id partial=[entry isKindOfClass:[NSDictionary class]]?entry[@"partial"]:nil;
        BOOL partialExpected=op==79 && i==0;
        if(![entry isKindOfClass:[NSDictionary class]] || !word(entry[@"address"],&aout) || !integer(entry[@"size"],65536,&n) ||
           aout!=expectedOutput[i].address || n!=expectedOutput[i].bytes || !valid(aout,(size_t)n) || n>WK_SHADER_MAX_TRANSFER-total ||
           (partialExpected ? !(partial && CFGetTypeID((CFTypeRef)partial)==CFBooleanGetTypeID() && [partial boolValue]) : partial!=nil))return NULL;
        total+=(size_t)n;output[i]=(PCWKShaderOutput){aout,(size_t)n};
    }
    PCWKShaderSnapshots *snap=pc_wk_shader_snapshots_create(input,ni,output,no);if(!snap)return NULL;
    PCJitFreeMetalGuestMemory memory=pc_wk_shader_snapshots_memory(snap);uint32_t status=earlyStatus;
    int32_t error=earlyStatus?0:pc_jf_shader_call(s->bridge,op,address,&memory,&status);
    pc_wk_shader_snapshots_finish(snap,error,status);NSMutableArray *published=[NSMutableArray array];
    BOOL validReply=YES;
    for(NSUInteger i=0;i<no && !error;i++) {
        const uint8_t *bytes;size_t capacity,written;
        if(!pc_wk_shader_snapshots_output(snap,i,&bytes,&capacity,&written)){validReply=NO;break;}
        BOOL partial=op==79 && i==0;
        if(written>capacity || (!partial && written!=capacity)){validReply=NO;break;}
        if(partial && !status) {
            const uint8_t *lengthData;size_t lengthCapacity,lengthWritten;uint64_t length;
            if(!pc_wk_shader_snapshots_output(snap,1,&lengthData,&lengthCapacity,&lengthWritten) || lengthCapacity!=8 || lengthWritten!=8){validReply=NO;break;}
            memcpy(&length,lengthData,8);
            if(length>=capacity || written!=length+1 || bytes[length]!=0){validReply=NO;break;}
        }
        NSMutableArray *values=[NSMutableArray arrayWithCapacity:written];for(size_t j=0;j<written;j++)[values addObject:@(bytes[j])];
        [published addObject:@{@"address":rawOutput[i][@"address"],@"bytes":values}];
    }
    uint64_t exportedSize=0;char *reply=NULL;NSMutableDictionary *result=[@{@"version":@1,@"id":@(identifier),@"handled":@YES,
        @"result":[NSString stringWithFormat:@"%016llx",(unsigned long long)status],@"output":published} mutableCopy];
    if(!error && validReply && !status && op==77){
        const uint8_t *bytes;size_t n,written;uint64_t values[2]={0};const CopiedSpan *span=NULL;
        if(!pc_wk_shader_snapshots_output(snap,0,&bytes,&n,&written) || n!=16 || written!=16)validReply=NO;
        else{memcpy(values,bytes,16);for(unsigned i=0;i<PC_JF_SHADER_OBJECT_LIMIT;i++)if(s->spans[i].token==values[0])span=&s->spans[i];
            if(!span || !values[1] || values[1]>span->bytes || values[1]>32*1024*1024)validReply=NO;
            else {exportedSize=values[1];result[@"compiledData"]=@{@"token":[NSString stringWithFormat:@"%016llx",(unsigned long long)values[0]],@"size":@(values[1]),
                @"base64":[[NSData dataWithBytes:span->data length:(size_t)values[1]] base64EncodedStringWithOptions:0]};}}
    }
    if(!error && validReply)reply=encode(result);[result release];
    if(!reply)s->poisoned=1;else{
        s->last_id=identifier;s->calls++;
        if(!status && op==88)s->argument_queries++;
        if(!status && op==77){s->bitcode_queries++;s->exported_bytes+=exportedSize;}
        if(!status && (op==74 || op==76)){const uint8_t *bytes;size_t n,written;
            if(pc_wk_shader_snapshots_output(snap,0,&bytes,&n,&written)&&n==8&&written==8){uint64_t handle;memcpy(&handle,bytes,8);if(handle){if(op==74)s->parses++;else s->compiles++;}}}
    }
    pc_wk_shader_snapshots_destroy(snap);return reply;
}
char *pc_webkit_shader_handle(void *host,const char *json) {
    ShaderHost *s=host;if(!s)return NULL;pthread_mutex_lock(&s->lock);char *reply=NULL;
    @autoreleasepool{@try{reply=handle(s,json);}@catch(NSException *exception){(void)exception;s->poisoned=1;}}
    if(!reply)s->rejected++;pthread_mutex_unlock(&s->lock);return reply;
}
char *pc_webkit_shader_stats(void *host) {
    ShaderHost *s=host;if(!s)return NULL;pthread_mutex_lock(&s->lock);PCJitFreeShaderStats stats={0};pc_jf_shader_stats(s->bridge,&stats);char *reply;
    uint64_t spans=0;for(unsigned i=0;i<PC_JF_SHADER_OBJECT_LIMIT;i++)if(s->spans[i].token)spans++;
    @autoreleasepool{reply=encode(@{@"liveObjects":@(stats.live_objects),@"liveBytes":@(stats.live_bytes),@"calls":@(s->calls),@"rejected":@(s->rejected),@"poisoned":@(s->poisoned),@"lastID":@(s->last_id),@"parsedShaders":@(s->parses),@"compiledShaders":@(s->compiles),@"argumentQueries":@(s->argument_queries),@"liveCopiedSpans":@(spans),@"bitcodeQueries":@(s->bitcode_queries),@"exportedBitcodeBytes":@(s->exported_bytes)});}
    pthread_mutex_unlock(&s->lock);return reply;
}
uint32_t pc_webkit_shader_destroy(void **host) {
    if(!host)return 0xc000000d;ShaderHost *s=*host;if(!s)return 0;pthread_mutex_lock(&s->lock);
    uint32_t status=pc_jf_shader_destroy(&s->bridge);pthread_mutex_unlock(&s->lock);
    if(status)return status;pthread_mutex_destroy(&s->lock);free(s);*host=NULL;return 0;
}

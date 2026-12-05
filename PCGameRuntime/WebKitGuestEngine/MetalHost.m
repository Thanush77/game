// SPDX-License-Identifier: GPL-2.0-or-later
// Public WebKit messages carry snapshots, never guest/native pointer casts.
#include "MetalHost.h"
#include "WebKitRenderSnapshots.h"
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
#import <Foundation/Foundation.h>
typedef struct {
    PCJitFreeMetalBridge *bridge;
    pthread_mutex_t lock;
    uint64_t last_id;
    uint64_t last_texture;
    uint64_t os_version_calls;
    uint64_t mapping_serial;
    uint64_t surface_window;
    uint32_t surface_width,surface_height;
    int surfaces_enabled;
    struct { uint64_t token, shadow; void *storage; size_t length; } maps[PC_JF_METAL_MAX_HANDLES];
} Host;
static uint32_t map_buffer(void *context,void *storage,size_t length,uint64_t *address) {
    Host *h=context;if(!storage || !length || length>64ULL*1024*1024 || h->mapping_serial>=0xffffff)return 0xc000009a;
    for(size_t i=0;i<PC_JF_METAL_MAX_HANDLES;i++)if(!h->maps[i].token) {
        // A token also addresses the bytes in this mapping. Keep successive
        // ranges disjoint even for the maximum 64 MiB allocation.
        uint64_t token=UINT64_C(0x4300000000000000)|(++h->mapping_serial<<26);
        h->maps[i].token=token;h->maps[i].storage=storage;h->maps[i].length=length;*address=token;return 0;
    }
    return 0xc000009a;
}
static uint32_t unmap_buffer(void *context,uint64_t address,size_t length) {
    Host *h=context;
    for(size_t i=0;i<PC_JF_METAL_MAX_HANDLES;i++)if(h->maps[i].token==address && h->maps[i].length==length) {
        memset(&h->maps[i],0,sizeof(h->maps[i]));return 0;
    }
    return 0xc000000d;
}
typedef struct { NSArray *input, *output; } Snapshots;
static int word(id value,uint64_t *result) {
    if(![value isKindOfClass:[NSString class]] || [value length]!=16)return 0;
    const char *s=[value UTF8String];uint64_t v=0;
    for(unsigned i=0;i<16;i++) {
        unsigned c=(unsigned char)s[i],n;
        if(c>='0' && c<='9')n=c-'0';else if(c>='a' && c<='f')n=c-'a'+10;else return 0;
        v=(v<<4)|n;
    }
    *result=v;return 1;
}
static int integer(id n,uint64_t maximum,uint64_t *value) {
    if(![n isKindOfClass:[NSNumber class]] || CFGetTypeID((CFTypeRef)n)==CFBooleanGetTypeID())return 0;
    double d=[n doubleValue];uint64_t v=[n unsignedLongLongValue];
    if(d<0 || d>(double)maximum || d!=(double)v)return 0;
    *value=v;return 1;
}
static int range(NSDictionary *r,uint64_t address,size_t bytes,uint64_t *offset) {
    uint64_t base=[r[@"base"] unsignedLongLongValue],n=[r[@"size"] unsignedLongLongValue];
    if(address<base || address-base>n || bytes>n-(address-base))return 0;
    *offset=address-base;return 1;
}
static int access_memory(void *context,uint64_t address,size_t bytes,uint32_t permission) {
    Snapshots *s=context;uint64_t offset;
    if(permission&PC_JF_METAL_READ) {int ok=0;for(NSDictionary *r in s->input)if(range(r,address,bytes,&offset)){ok=1;break;}if(!ok)return 0;}
    if(permission&PC_JF_METAL_WRITE) {int ok=0;for(NSDictionary *r in s->output)if(range(r,address,bytes,&offset)){ok=1;break;}if(!ok)return 0;}
    return 1;
}
static int32_t read_memory(void *context,uint64_t address,void *destination,size_t bytes) {
    Snapshots *s=context;uint64_t offset;
    for(NSDictionary *r in s->input)if(range(r,address,bytes,&offset)) {
        memcpy(destination,(const uint8_t *)[r[@"data"] bytes]+offset,bytes);return 0;
    }
    return (int32_t)0xc0000005;
}
static int32_t write_memory(void *context,uint64_t address,const void *source,size_t bytes) {
    Snapshots *s=context;uint64_t offset;
    for(NSDictionary *r in s->output)if(range(r,address,bytes,&offset)) {
        memcpy((uint8_t *)[r[@"data"] mutableBytes]+offset,source,bytes);return 0;
    }
    return (int32_t)0xc0000005;
}
static char *encode(id object) {
    NSData *data=[NSJSONSerialization dataWithJSONObject:object options:0 error:NULL];
    if(!data)return NULL;
    char *result=malloc(data.length+1);if(!result)return NULL;
    memcpy(result,data.bytes,data.length);result[data.length]=0;return result;
}
static id stats_dict(const PCJitFreeMetalStats *s) {
    return @{@"totalCalls":@(s->total_calls),@"nativeCalls":@(s->native_calls),
        @"liveHandles":@(s->live_handles),@"nativeReferences":@(s->native_references),
        @"rejectedHandles":@(s->rejected_handles),@"rejectedPointers":@(s->rejected_pointers),
        @"rejectedCodes":@(s->rejected_codes),@"providerFailures":@(s->provider_failures),
        @"cleanupFailures":@(s->cleanup_failures),@"libraryDataBytes":@(s->library_data_bytes),
        @"dispatchDataCalls":@(s->dispatch_data_calls),@"libraryCreateCalls":@(s->library_create_calls),
        @"functionCreateCalls":@(s->function_create_calls),@"nativeLibraryErrors":@(s->native_library_errors),
        @"queueCreateCalls":@(s->queue_create_calls),@"commandBufferCalls":@(s->command_buffer_calls),
        @"commitCalls":@(s->commit_calls),@"lastCommandBufferStatus":@(s->last_command_buffer_status),
        @"textureCreateCalls":@(s->texture_create_calls),@"renderEncoderCalls":@(s->render_encoder_calls),
        @"endEncodingCalls":@(s->end_encoding_calls),@"clearReadbackCalls":@(s->clear_readback_calls),
        @"clearReadbackFailures":@(s->clear_readback_failures),
        @"poolsCreated":@(s->pools_created),@"poolsDrained":@(s->pools_drained),
        @"computePipelineCreateCalls":@(s->compute_pipeline_create_calls),@"nativeComputePipelineErrors":@(s->native_compute_pipeline_errors),
        @"renderPipelineCreateCalls":@(s->render_pipeline_create_calls),@"nativeRenderPipelineErrors":@(s->native_render_pipeline_errors),
        @"sharedEventCreateCalls":@(s->shared_event_create_calls),@"sharedEventValueCalls":@(s->shared_event_value_calls),
        @"signalEventCalls":@(s->signal_event_calls),@"samplerCreateCalls":@(s->sampler_create_calls),
        @"depthStencilCreateCalls":@(s->depth_stencil_create_calls),@"bufferCreateCalls":@(s->buffer_create_calls),
        @"bufferUploadCalls":@(s->buffer_upload_calls),@"bufferUploadedBytes":@(s->buffer_uploaded_bytes),@"bufferDataBytes":@(s->buffer_data_bytes),
        @"compilerHintCalls":@(s->compiler_hint_calls),@"renderCommandBatches":@(s->render_command_batches),
        @"blitEncoderCalls":@(s->blit_encoder_calls),@"blitCommandBatches":@(s->blit_command_batches),
        @"windowSurfaceCreateCalls":@(s->window_surface_create_calls),@"windowSurfaceDetachCalls":@(s->window_surface_detach_calls),
        @"layerPropertyCalls":@(s->layer_property_calls),@"drawableCalls":@(s->drawable_calls),
        @"drawableNilCalls":@(s->drawable_nil_calls),@"presentCalls":@(s->present_calls)};
}
static int surface_window_query(void *context,uint64_t hwnd,uint32_t *width,uint32_t *height) {
    Host *h=context;if(!hwnd||hwnd!=h->surface_window)return 0;
    *width=h->surface_width;*height=h->surface_height;return 1;
}
int pc_webkit_metal_enable_surfaces(void *host,const PCJitFreeMetalSurfaceProvider *surface,
                                  const PCJitFreeMetalPresentationProvider *presentation) {
    Host *h=host;if(!h||!surface||!presentation)return 0;
    pthread_mutex_lock(&h->lock);
    int ok=!h->surfaces_enabled&&pc_jf_metal_enable_window_surfaces(h->bridge,surface)&&
        pc_jf_metal_bind_windows(h->bridge,h,surface_window_query)&&pc_jf_metal_enable_presentation(h->bridge,presentation);
    if(ok)h->surfaces_enabled=1;pthread_mutex_unlock(&h->lock);return ok;
}
void *pc_webkit_metal_create(const PCJitFreeMetalProvider *provider) {
    Host *h=calloc(1,sizeof(*h));if(!h)return NULL;
    if(pthread_mutex_init(&h->lock,NULL)){free(h);return NULL;}
    h->bridge=pc_jf_metal_create(provider,PC_JF_METAL_MODULE_TOKEN,PC_JF_METAL_MAX_HANDLES);
    PCJitFreeMetalSharedMemory mappings={h,map_buffer,unmap_buffer};
    if(!h->bridge || !pc_jf_metal_enable_command_submission(h->bridge) || !pc_jf_metal_enable_library_loading(h->bridge) ||
        !pc_jf_metal_enable_clear_rendering(h->bridge) || !pc_jf_metal_enable_device_properties(h->bridge) ||
        !pc_jf_metal_enable_autorelease_pools(h->bridge) || !pc_jf_metal_enable_compute_pipelines(h->bridge) ||
        !pc_jf_metal_enable_render_pipelines(h->bridge) || !pc_jf_metal_enable_shared_events(h->bridge) ||
        !pc_jf_metal_enable_sampler_states(h->bridge) || !pc_jf_metal_enable_depth_stencil_states(h->bridge) ||
        !pc_jf_metal_enable_producer_buffers(h->bridge) ||
        !pc_jf_metal_bind_shared_memory(h->bridge,&mappings) ||
        !pc_jf_metal_enable_copied_buffers(h->bridge) ||
        !pc_jf_metal_set_buffer_budget(h->bridge,64ULL*1024*1024,256ULL*1024*1024) ||
        !pc_jf_metal_enable_dxmt_queues(h->bridge)) {
        if(h->bridge)pc_jf_metal_destroy(h->bridge,NULL);
        pthread_mutex_destroy(&h->lock);free(h);return NULL;
    }
    return h;
}
static int overlaps(uint64_t a,uint64_t n,uint64_t b,uint64_t m) {
    return a<b+m && b<a+n;
}
// The caller supplies a copied shadow address, never a native pointer. Bind
// it once to its native mapping identity and reject later rebinding/aliasing.
static int shadow_address(Host *h,id declaration,const PCJitFreeMetalBufferState *s,uint64_t *address) {
    uint64_t handle,token,base;
    if(![declaration isKindOfClass:[NSDictionary class]] || [declaration count]!=3 ||
        !word(declaration[@"handle"],&handle) || handle!=s->handle ||
        !word(declaration[@"mapping"],&token) || token!=s->mapping ||
        !word(declaration[@"address"],&base) || !base || (base&4095) || base>UINT64_MAX-s->length)return 0;
    for(size_t i=0;i<PC_JF_METAL_MAX_HANDLES;i++)if(h->maps[i].token==token) {
        if(h->maps[i].length!=s->length || (h->maps[i].shadow && h->maps[i].shadow!=base))return 0;
        for(size_t j=0;j<PC_JF_METAL_MAX_HANDLES;j++)if(j!=i && h->maps[j].shadow &&
            overlaps(base,s->length,h->maps[j].shadow,h->maps[j].length))return 0;
        // Publication happens only after the complete request is validated.
        *address=base;return 1;
    }
    return 0;
}
static id buffer_records(Host *h) {
    PCJitFreeMetalBufferState states[PC_JF_METAL_MAX_HANDLES];size_t count=0;
    if(pc_jf_metal_buffer_states(h->bridge,states,PC_JF_METAL_MAX_HANDLES,&count))return nil;
    NSMutableArray *records=[NSMutableArray array];
    for(size_t i=0;i<count;i++) {
        PCJitFreeMetalBufferState *s=&states[i];
        [records addObject:@{@"handle":[NSString stringWithFormat:@"%016llx",(unsigned long long)s->handle],
            @"source":[NSString stringWithFormat:@"%016llx",(unsigned long long)s->source],
            @"mapping":[NSString stringWithFormat:@"%016llx",(unsigned long long)s->mapping],
            @"length":@(s->length),@"references":@(s->references),@"internalReferences":@(s->internal_references)}];
    }
    return records;
}
static id writeback_records(Host *h) {
    PCJitFreeMetalWritebackState states[256];size_t count=0;
    if(pc_jf_metal_writeback_states(h->bridge,states,256,&count))return nil;
    NSMutableArray *records=[NSMutableArray array];
    for(size_t i=0;i<count;i++) {
        PCJitFreeMetalWritebackState *s=&states[i];
        [records addObject:@{@"command":[NSString stringWithFormat:@"%016llx",(unsigned long long)s->command],
            @"buffer":[NSString stringWithFormat:@"%016llx",(unsigned long long)s->buffer],
            @"offset":@(s->offset),@"length":@(s->length),@"committed":@(s->committed)}];
    }
    return records;
}
static char *handle(Host *h,const char *json) {
    const size_t maximum_json=64*1024*1024+16384;
    if(!json || strnlen(json,maximum_json)==maximum_json)return NULL;
    NSData *data=[NSData dataWithBytes:json length:strlen(json)];
    id request=[NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
    if(![request isKindOfClass:[NSDictionary class]])return NULL;
    uint64_t version,identifier;
    if(!integer(request[@"version"],1,&version) || version!=1 ||
       !integer(request[@"id"],9007199254740991ULL,&identifier) || !identifier || identifier<=h->last_id ||
       ![request[@"kind"] isEqual:@"syscall"] || ![request[@"state"] isKindOfClass:[NSDictionary class]])return NULL;
    id registers=request[@"state"][@"registers"];
    if(![registers isKindOfClass:[NSArray class]] || [registers count]!=16)return NULL;
    uint64_t regs[16];for(unsigned i=0;i<16;i++)if(!word(registers[i],regs+i))return NULL;
    if(regs[0]!=0x7fff0010 || regs[10]!=PC_JF_METAL_MODULE_TOKEN || regs[2]>UINT32_MAX)return NULL;
    uint32_t code=(uint32_t)regs[2];size_t argument_bytes=code==111?24:pc_jf_metal_argument_bytes(code),out_offset=0,out_size=0;
    switch(code) {
    case 0:case 1:case 12:case 13:case 17:case 33:case 36:case 38:case 47:case 48:case 70:case 71:case 73:case 86:case 87:case 102:case 107:break;
    case 4:case 10:out_size=8;break;
    case 3:case 5:case 6:case 7:case 11:case 14:case 15:case 16:case 30:case 40:case 41:case 50:case 52:case 66:case 67:case 90:case 125:out_offset=8;out_size=8;break;
    case 8:out_offset=32;out_size=4;break;
    case 91:out_offset=32;out_size=8;break;
    case 2:case 9:case 18:case 19:case 20:case 21:case 24:case 26:case 27:case 32:case 49:case 51:case 60:case 61:case 114:out_offset=16;out_size=8;break;
    case 22:out_offset=32;out_size=8;break;
    case 25:case 29:case 34:out_offset=16;out_size=16;break;
    case 72:out_offset=16;out_size=16;break;
    case 101:out_offset=8;out_size=32;break;
    case 111:out_size=24;break;
    default:return NULL;
    }
    id inputs=request[@"input"],outputs=request[@"output"];
    if(![inputs isKindOfClass:[NSArray class]] || ![outputs isKindOfClass:[NSArray class]] ||
       ![inputs count] || [inputs count]>((code==36||code==38)?PC_WK_RENDER_MAX_INPUTS:16) ||
       ((code!=8 && code!=18 && code!=12 && code!=13 && code!=14 && code!=107 && code!=36 && code!=38 && code!=91) && [inputs count]!=(code==70 || code==71 || code==60 || code==61 || code==114 || code==26 || code==19 || code==20 || code==21 || code==22 || code==32 || code==29 || code==34?2:1)) ||
       [outputs count]>16 || (code!=8 && code!=13 && code!=14 && code!=107 && code!=91 && [outputs count]!=([@[@18,@19,@21,@22] containsObject:@(code)]?2:code==71?1:(out_size?1:0))))return NULL;
    NSMutableArray *in=[NSMutableArray array],*out=[NSMutableArray array];uint64_t total=0;
    const uint64_t maximum_input=code==114?16*1024*1024:(code==18 || code==13 || code==14)?8*1024*1024:(code==12 || code==107 || code==36 || code==38)?1024*1024:65536,
        maximum_total=(code==114 || code==12 || code==13 || code==14)?16*1024*1024+64:code==107?3*1024*1024+64:(code==36 || code==38)?1024*1024:code==18?maximum_input+128:65536;
    for(id r in inputs) {
        uint64_t base;id bytes;
        if(![r isKindOfClass:[NSDictionary class]] || !word(r[@"address"],&base) ||
           ![(bytes=r[@"bytes"]) isKindOfClass:[NSArray class]] || [bytes count]>maximum_input ||
           base>UINT64_MAX-[bytes count] || (total+=[bytes count])>maximum_total)return NULL;
        NSMutableData *copy=[NSMutableData dataWithLength:[bytes count]];uint8_t *dst=copy.mutableBytes;
        for(NSUInteger i=0;i<[bytes count];i++){uint64_t b;if(!integer(bytes[i],255,&b))return NULL;dst[i]=(uint8_t)b;}
        [in addObject:[NSMutableDictionary dictionaryWithDictionary:@{@"base":@(base),@"size":@([bytes count]),@"data":copy}]];
    }
    if([in[0][@"base"] unsignedLongLongValue]!=regs[8] || [in[0][@"size"] unsignedLongLongValue]!=argument_bytes)return NULL;
    const uint8_t *arg=[in[0][@"data"] bytes];uint64_t packed[5]={0};memcpy(packed,arg,argument_bytes);
    uint64_t window_handle=0,window_width=0,window_height=0;
    if(code==72) {
        id w=request[@"window"];
        if(!h->surfaces_enabled||![w isKindOfClass:[NSDictionary class]]||[w count]!=3||
           !word(w[@"handle"],&window_handle)||!window_handle||window_handle!=packed[0]||
           !integer(w[@"width"],4096,&window_width)||!window_width||
           !integer(w[@"height"],4096,&window_height)||!window_height)return NULL;
    }else if(request[@"window"])return NULL;
    if(code==70||code==71) {
        if(!packed[1]||packed[1]>UINT64_MAX-40||[in[1][@"base"] unsignedLongLongValue]!=packed[1]||
           [in[1][@"size"] unsignedLongLongValue]!=40||overlaps(packed[1],40,regs[8],16))return NULL;
    }
    if(code==60||code==61) {
        NSData *string=in[1][@"data"];const uint8_t *b=string.bytes;
        if(!packed[0]||(packed[1]!=1&&packed[1]!=4)||[in[1][@"base"] unsignedLongLongValue]!=packed[0]||
           !string.length||string.length>PC_JF_METAL_MAX_STRING_BYTES||b[string.length-1]||memchr(b,0,string.length-1)||
           overlaps(packed[0],string.length,regs[8],argument_bytes))return NULL;
    }
    if(code==8) {
        if(packed[2]>PC_JF_METAL_MAX_STRING_BYTES || [in count]!=(packed[2]?2:1) ||
           [outputs count]!=(packed[2]?2:1))return NULL;
        if(packed[2] && (!packed[1] || packed[1]>UINT64_MAX-packed[2] ||
           overlaps(packed[1],packed[2],regs[8],40) ||
           [in[1][@"base"] unsignedLongLongValue]!=packed[1] ||
           [in[1][@"size"] unsignedLongLongValue]!=packed[2]))return NULL;
    }
    if(code==91) {
        if(packed[2]>32 || packed[1]>UINT64_MAX-packed[2] ||
           [in count]!=(packed[2]?2:1) || [outputs count]!=(packed[2]?2:1))return NULL;
        if(packed[2] && (!packed[3] || packed[3]>UINT64_MAX-packed[2]*8 ||
           overlaps(packed[3],packed[2]*8,regs[8],40) ||
           [in[1][@"base"] unsignedLongLongValue]!=packed[3] || [in[1][@"size"] unsignedLongLongValue]!=packed[2]*8))return NULL;
    }
    if(code==36 || code==38) {
        PCWKRenderInput graph[PC_WK_RENDER_MAX_INPUTS];
        for(NSUInteger i=0;i<[in count];i++)graph[i]=(PCWKRenderInput){[in[i][@"base"] unsignedLongLongValue],
            (size_t)[in[i][@"size"] unsignedLongLongValue],[in[i][@"data"] bytes]};
        if(!(code==36?pc_wk_blit_snapshots_validate(regs[8],graph,[in count]):pc_wk_render_snapshots_validate(regs[8],graph,[in count])))return NULL;
    }
    if(code==114 && ([in[1][@"base"] unsignedLongLongValue]!=packed[0] ||
        [in[1][@"size"] unsignedLongLongValue]!=packed[1] || !packed[1]))return NULL;
    if(code==26) {
        NSData *name=in[1][@"data"];const uint8_t *b=name.bytes;
        if([in[1][@"base"] unsignedLongLongValue]!=packed[1] || name.length<2 || name.length>1024 ||
           b[name.length-1] || memchr(b,0,name.length-1))return NULL;
    }
    if([@[@18,@19,@20,@21,@22,@32,@29,@34] containsObject:@(code)]) {
        uint64_t n=code==18 || code==19 || code==29?32:code==20?16:code==34?168:(code==21 || code==22)?48:664;
        if(!packed[1] || packed[1]>UINT64_MAX-n || [in[1][@"base"] unsignedLongLongValue]!=packed[1] ||
           [in[1][@"size"] unsignedLongLongValue]!=n ||
           (packed[1]<regs[8]+argument_bytes && regs[8]<packed[1]+n))return NULL;
    }
    int allocated_shared=0;
    if(code==18) {
        uint64_t info[4];memcpy(info,[in[1][@"data"] bytes],32);
        allocated_shared=!info[2] && !(info[1]&0x30);
        // Large native-owned allocations carry only their descriptor here;
        // DXMT's argument buffer supplies 4 MiB of guest-owned data. Keep
        // that copied path bounded independently from 64 MiB mapped buffers.
        if(!info[0] || info[0]>64ULL*1024*1024 || (info[2] && info[0]>8ULL*1024*1024) || [in count]!=(info[2]?3:2))return NULL;
        if(info[2] && (info[2]>UINT64_MAX-info[0] ||
           [in[2][@"base"] unsignedLongLongValue]!=info[2] || [in[2][@"size"] unsignedLongLongValue]!=info[0] ||
           (info[2]<regs[8]+argument_bytes && regs[8]<info[2]+info[0]) ||
           (info[2]<packed[1]+32 && packed[1]<info[2]+info[0])))return NULL;
    }
    PCJitFreeMetalBufferState states[PC_JF_METAL_MAX_HANDLES],*updated=NULL;size_t state_count=0;
    id declarations=request[@"bufferMappings"];
    if(declarations && ![declarations isKindOfClass:[NSArray class]])return NULL;
    size_t mapping_count=0;uint64_t update_shadow=0;
    uint64_t wb_address[15],wb_native[15];size_t wb_length[15],wb_count=0;
    if(code==13 || code==14) {
        PCJitFreeMetalWritebackState writebacks[256];size_t count=0;
        if(pc_jf_metal_buffer_states(h->bridge,states,PC_JF_METAL_MAX_HANDLES,&state_count) ||
           pc_jf_metal_writeback_states(h->bridge,writebacks,256,&count))return NULL;
        for(size_t i=0;i<count;i++) {
            PCJitFreeMetalWritebackState *w=&writebacks[i];if(w->command!=packed[0])continue;
            if(!w->committed || wb_count==15 || !w->length || w->length>8ULL*1024*1024)return NULL;
            PCJitFreeMetalBufferState *s=NULL;
            for(size_t j=0;j<state_count;j++)if(states[j].handle==w->buffer)s=&states[j];
            if(!s || !s->internal_references || w->offset>s->length || w->length>s->length-w->offset)return NULL;
            uint64_t base=s->source;
            if(s->mapping && (mapping_count>=[declarations count] || !shadow_address(h,declarations[mapping_count++],s,&base)))return NULL;
            size_t index=wb_count+1;
            if(index>=[in count] || [in[index][@"base"] unsignedLongLongValue]!=base+w->offset ||
               [in[index][@"size"] unsignedLongLongValue]!=w->length || overlaps(base+w->offset,w->length,regs[8],argument_bytes))return NULL;
            wb_address[wb_count]=base+w->offset;wb_native[wb_count]=(s->mapping?s->mapping:s->source)+w->offset;wb_length[wb_count]=(size_t)w->length;
            if(s->mapping)in[index][@"base"]=@(wb_native[wb_count]);wb_count++;
        }
        if([in count]!=wb_count+1 || [outputs count]!=wb_count+(out_size?1:0))return NULL;
    }
    id compact=request[@"bufferSnapshots"];
    if(compact && (code!=12 || ![compact isKindOfClass:[NSArray class]] || [in count]!=1))return NULL;
    if(code==12 || code==107) {
        if(pc_jf_metal_buffer_states(h->bridge,states,PC_JF_METAL_MAX_HANDLES,&state_count))return NULL;
        if(code==12) {
            size_t input_index=1,compact_index=0;uint64_t nonzero_bytes=0,decoded_bytes=0;
            for(size_t i=0;i<state_count;i++) {
                PCJitFreeMetalBufferState *s=&states[i];
                if((!s->references && !s->internal_references) || (!s->source && !s->mapping))continue;
                uint64_t base=s->source;
                if(s->mapping && (mapping_count>=[declarations count] ||
                    !shadow_address(h,declarations[mapping_count++],s,&base)))return NULL;
                if(compact) {
                    uint64_t handle,length;
                    if(compact_index>=[compact count])return NULL;
                    id r=compact[compact_index++],chunks;
                    if(![r isKindOfClass:[NSDictionary class]] || [r count]!=3 ||
                        !word(r[@"handle"],&handle) || handle!=s->handle ||
                        !integer(r[@"length"],64*1024*1024,&length) || length!=s->length ||
                        (decoded_bytes+=length)>256ULL*1024*1024 ||
                        ![(chunks=r[@"chunks"]) isKindOfClass:[NSArray class]] || [chunks count]>(length+16383)/16384)return NULL;
                    NSMutableData *data=[NSMutableData dataWithLength:(NSUInteger)length];uint64_t end=0;
                    for(id c in chunks) {
                        uint64_t offset;id encoded;
                        if(![c isKindOfClass:[NSDictionary class]] || [c count]!=2 ||
                            !integer(c[@"offset"],length,&offset) || (offset&16383) || offset<end || offset>=length ||
                            ![(encoded=c[@"data"]) isKindOfClass:[NSString class]] || [encoded length]>21848)return NULL;
                        NSData *bytes=[[[NSData alloc] initWithBase64EncodedString:encoded options:0] autorelease];
                        size_t n=(size_t)(length-offset<16384?length-offset:16384);
                        if(!bytes || bytes.length!=n || ![[bytes base64EncodedStringWithOptions:0] isEqual:encoded] ||
                            (nonzero_bytes+=n)>16*1024*1024)return NULL;
                        memcpy((uint8_t *)data.mutableBytes+offset,bytes.bytes,n);end=offset+n;
                    }
                    [in addObject:[NSMutableDictionary dictionaryWithDictionary:@{@"base":@(base),@"size":@(length),@"data":data}]];
                }
                if(input_index>=[in count] || [in[input_index][@"base"] unsignedLongLongValue]!=base ||
                    [in[input_index][@"size"] unsignedLongLongValue]!=s->length || overlaps(base,s->length,regs[8],argument_bytes))return NULL;
                if(s->mapping)in[input_index][@"base"]=@(s->mapping);
                input_index++;
            }
            if(input_index!=[in count] || (compact && compact_index!=[compact count]))return NULL;
        } else {
            for(size_t i=0;i<state_count;i++)if(states[i].handle==packed[0])updated=&states[i];
            if(!updated || !updated->references || (!updated->source && !updated->mapping) ||
                packed[1]>updated->length || packed[3]>updated->length-packed[1] || packed[3]>1024*1024)return NULL;
            update_shadow=updated->source;
            if(updated->mapping && (mapping_count>=[declarations count] ||
                !shadow_address(h,declarations[mapping_count++],updated,&update_shadow)))return NULL;
            if([in count]!=(packed[3]?3:1) || [outputs count]!=(packed[3]?1:0))return NULL;
            if(packed[3]) {
                if(!packed[2] || packed[2]>UINT64_MAX-packed[3] ||
                    [in[1][@"base"] unsignedLongLongValue]!=packed[2] || [in[1][@"size"] unsignedLongLongValue]!=packed[3] ||
                    [in[2][@"base"] unsignedLongLongValue]!=update_shadow+packed[1] || [in[2][@"size"] unsignedLongLongValue]!=packed[3] ||
                    overlaps(packed[2],packed[3],regs[8],argument_bytes) || overlaps(update_shadow+packed[1],packed[3],regs[8],argument_bytes))return NULL;
                if(updated->mapping)in[2][@"base"]=@(updated->mapping+packed[1]);
            }
        }
    }
    if(mapping_count!=[declarations count])return NULL;
    for(NSUInteger i=0;i<[declarations count];i++)for(NSUInteger j=i+1;j<[declarations count];j++) {
        uint64_t a,b,ta,tb;word(declarations[i][@"address"],&a);word(declarations[j][@"address"],&b);
        word(declarations[i][@"mapping"],&ta);word(declarations[j][@"mapping"],&tb);
        size_t na=0,nb=0;
        for(size_t k=0;k<PC_JF_METAL_MAX_HANDLES;k++){if(h->maps[k].token==ta)na=h->maps[k].length;if(h->maps[k].token==tb)nb=h->maps[k].length;}
        if(!na || !nb || overlaps(a,na,b,nb))return NULL;
    }
    NSUInteger output_index=0;
    for(id r in outputs) {
        uint64_t base,size;
        uint64_t expected_base=regs[8]+out_offset;size_t expected_size=out_size;
        const uint8_t *initial=arg+out_offset;
        if(code==71){expected_base=packed[1];expected_size=40;initial=[in[1][@"data"] bytes];}
        if(code==8 && output_index==1){expected_base=packed[1];expected_size=(size_t)packed[2];initial=[in[1][@"data"] bytes];}
        if((code==21 || code==22) && output_index==1){expected_base=packed[1]+36;expected_size=12;initial=(const uint8_t *)[in[1][@"data"] bytes]+36;}
        if((code==18 || code==19) && output_index==1){expected_base=packed[1]+(allocated_shared?16:24);expected_size=allocated_shared?16:8;initial=(const uint8_t *)[in[1][@"data"] bytes]+(allocated_shared?16:24);}
        if(code==107){expected_base=update_shadow+packed[1];expected_size=(size_t)packed[3];initial=[in[2][@"data"] bytes];}
        if(code==91 && output_index==1){expected_base=packed[3];expected_size=(size_t)packed[2]*8;initial=[in[1][@"data"] bytes];}
        size_t wb_index=SIZE_MAX;
        if((code==13 || code==14) && output_index>=(out_size?1U:0U)) {
            wb_index=output_index-(out_size?1U:0U);
            if(wb_index>=wb_count)return NULL;
            expected_base=wb_address[wb_index];expected_size=wb_length[wb_index];initial=[in[wb_index+1][@"data"] bytes];
        }
        if(![r isKindOfClass:[NSDictionary class]] || !word(r[@"address"],&base) ||
           !integer(r[@"size"],maximum_input,&size) || r[@"partial"] ||
           regs[8]>UINT64_MAX-out_offset || base!=expected_base || size!=expected_size ||
           base>UINT64_MAX-size || (total+=size)>maximum_total)return NULL;
        NSMutableData *copy=[NSMutableData dataWithBytes:initial length:expected_size];
        uint64_t native_base=wb_index!=SIZE_MAX?wb_native[wb_index]:code==107 && updated->mapping?updated->mapping+packed[1]:base;
        [out addObject:@{@"base":@(native_base),@"size":@(size),@"address":r[@"address"],@"data":copy}];
        output_index++;
    }
    uint64_t guest_thread=0;
    if(request[@"state"][@"gsBase"] && !word(request[@"state"][@"gsBase"],&guest_thread))return NULL;
    for(id d in declarations) {
        uint64_t token,base;word(d[@"mapping"],&token);word(d[@"address"],&base);
        for(size_t i=0;i<PC_JF_METAL_MAX_HANDLES;i++)if(h->maps[i].token==token)h->maps[i].shadow=base;
    }
    // The serialized CPU publishes its guest TEB identity as data. Native
    // pools are per-message; only logical leases survive and belong to this TEB.
    pc_jf_metal_set_thread(h->bridge,guest_thread);
    Snapshots snapshots={in,out};PCJitFreeMetalGuestMemory memory={&snapshots,access_memory,read_memory,write_memory};
    uint32_t status=0;int32_t error;
    if(code==111) {
        NSOperatingSystemVersion version=NSProcessInfo.processInfo.operatingSystemVersion;
        uint64_t values[3]={(uint64_t)version.majorVersion,(uint64_t)version.minorVersion,(uint64_t)version.patchVersion};
        error=write_memory(&snapshots,regs[8],values,sizeof(values));if(!error)h->os_version_calls++;
    } else {
        h->surface_window=window_handle;h->surface_width=(uint32_t)window_width;h->surface_height=(uint32_t)window_height;
        @try {error=pc_jf_metal_call(h->bridge,PC_JF_METAL_MODULE_TOKEN,code,regs[8],argument_bytes,&memory,&status);}
        @finally {h->surface_window=0;h->surface_width=h->surface_height=0;}
    }
    if(error)return NULL;
    if(code==21 && !status)memcpy(&h->last_texture,[out[0][@"data"] bytes],8);
    h->last_id=identifier;NSMutableArray *published=[NSMutableArray array];
    for(NSDictionary *r in out) {
        NSData *bytes=r[@"data"];const uint8_t *b=bytes.bytes;NSMutableArray *values=[NSMutableArray arrayWithCapacity:bytes.length];
        for(NSUInteger i=0;i<bytes.length;i++)[values addObject:@(b[i])];
        [published addObject:@{@"address":r[@"address"],@"bytes":values}];
    }
    return encode(@{@"version":@1,@"id":@(identifier),@"handled":@YES,
        @"result":[NSString stringWithFormat:@"%016llx",(unsigned long long)status],@"output":published,
        @"bufferStates":buffer_records(h),@"writebackStates":writeback_records(h)});
}
char *pc_webkit_metal_handle(void *host,const char *json) {
    Host *h=host;if(!h)return NULL;pthread_mutex_lock(&h->lock);
    char *result=NULL;
    @autoreleasepool { @try {result=handle(h,json);} @catch(NSException *e){(void)e;} }
    pthread_mutex_unlock(&h->lock);return result;
}
char *pc_webkit_metal_stats(void *host) {
    Host *h=host;if(!h)return NULL;
    // Observation must never block UIKit while the serialized renderer is
    // holding this lock and synchronously creating/configuring a UIKit view.
    // Busy snapshots are explicitly unavailable and can be retried later.
    if(pthread_mutex_trylock(&h->lock))return NULL;
    PCJitFreeMetalStats s={0};pc_jf_metal_stats(h->bridge,&s);char *json;
    @autoreleasepool {
        NSMutableDictionary *stats=[NSMutableDictionary dictionaryWithDictionary:stats_dict(&s)];
        stats[@"handleCapacity"]=@(PC_JF_METAL_MAX_HANDLES);
        stats[@"osVersionCalls"]=@(h->os_version_calls);
        // Independent readback of retained native Shared data, never a pointer.
        NSMutableArray *copies=[NSMutableArray array];
        for(size_t i=0;i<PC_JF_METAL_MAX_HANDLES;i++)if(h->maps[i].token) {
            const uint8_t *bytes=h->maps[i].storage;uint32_t hash=2166136261U;
            for(size_t j=0;j<h->maps[i].length;j++)hash=(hash^bytes[j])*16777619U;
            NSMutableArray *head=[NSMutableArray array];
            for(size_t j=0;j<64 && j<h->maps[i].length;j++)[head addObject:@(bytes[j])];
            [copies addObject:@{@"mapping":[NSString stringWithFormat:@"%016llx",(unsigned long long)h->maps[i].token],
                @"length":@(h->maps[i].length),@"fnv1a":@(hash),@"head":head}];
        }
        stats[@"mappedBufferEvidence"]=copies;
        char *evidence=pc_webkit_metal_device_evidence();
        if(evidence) {
            NSData *data=[NSData dataWithBytes:evidence length:strlen(evidence)];
            id object=[NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
            if([object isKindOfClass:[NSDictionary class]])stats[@"deviceEvidence"]=object;
            free(evidence);
        }
        if(h->last_texture) {
            PCJitFreeMetalClearSnapshot snapshot={0};
            uint32_t status=pc_jf_metal_clear_snapshot(h->bridge,h->last_texture,NULL,0,&snapshot);
            if(!status && snapshot.rgba_bytes && snapshot.rgba_bytes<=256*256*4) {
                uint8_t *pixels=malloc(snapshot.rgba_bytes);uint32_t red=0;
                if(pixels) {
                    status=pc_jf_metal_clear_snapshot(h->bridge,h->last_texture,pixels,snapshot.rgba_bytes,&snapshot);
                    if(!status)for(uint32_t i=0;i+3<snapshot.rgba_bytes;i+=4)
                        red+=pixels[i]==255 && pixels[i+1]==0 && pixels[i+2]==0 && pixels[i+3]==255;
                    free(pixels);
                } else status=0xc000009a;
                stats[@"clearEvidence"]=@{@"status":@(status),@"width":@(snapshot.width),@"height":@(snapshot.height),
                    @"rgbaBytes":@(snapshot.rgba_bytes),@"redPixels":@(red),@"nativeReadback":@YES};
            }
        }
        json=encode(stats);
    }
    pthread_mutex_unlock(&h->lock);return json;
}
char *pc_webkit_metal_destroy(void *host) {
    Host *h=host;if(!h)return NULL;pthread_mutex_lock(&h->lock);
    PCJitFreeMetalStats s={0};pc_jf_metal_destroy(h->bridge,&s);char *json;
    @autoreleasepool {json=encode(stats_dict(&s));}
    pthread_mutex_unlock(&h->lock);pthread_mutex_destroy(&h->lock);free(h);return json;
}

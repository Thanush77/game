// SPDX-License-Identifier: GPL-2.0-or-later
// Real normal Wine/DXMT device diagnostic; no pixel or GTA success claims.
#include "JitFreeWineBridge.h"
#include "JitFreePEImage.h"
#include "JitFreeMetalBridge.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include <time.h>
#ifndef PC_JF_METAL_TEST_PROVIDER
#error The diagnostic requires an explicit signed native Metal provider
#endif
extern PCJitFreeMetalProvider PC_JF_METAL_TEST_PROVIDER(void);
#ifdef PC_JF_METAL_TRACE_FILE
// Opt-in diagnostics only: the actual provider and all its context arguments
// are forwarded unchanged. A flushed before record survives a native call
// that hangs; neither record is a rendering or factory-success claim.
typedef struct {
    PCJitFreeMetalProvider underlying;
    FILE *journal;
    unsigned long long sequence;
} MetalTraceProvider;
static unsigned long long trace_microseconds(void) {
    struct timespec now;
    if(clock_gettime(CLOCK_MONOTONIC,&now))return 0;
    return (unsigned long long)now.tv_sec*1000000ULL+(unsigned long long)now.tv_nsec/1000;
}
static int32_t traced_call(void *context,uint32_t code,void *arguments,size_t bytes) {
    MetalTraceProvider *trace=context;
    unsigned long long sequence=++trace->sequence;
    unsigned long long began=trace_microseconds();
    fprintf(trace->journal,"before sequence=%llu code=%u bytes=%zu monotonicUs=%llu\n",sequence,code,bytes,began);
    fflush(trace->journal);
    int32_t status=trace->underlying.call(trace->underlying.context,code,arguments,bytes);
    unsigned long long ended=trace_microseconds();
    fprintf(trace->journal,"after sequence=%llu code=%u status=%d durationUs=%llu",sequence,code,status,
            ended>=began ? ended-began : 0);
    if((code==25 || code==29 || code==34) && arguments && bytes>=32) {
        uint64_t outputs[2];memcpy(outputs,(const uint8_t *)arguments+16,sizeof(outputs));
        // Record only presence, not raw native addresses or object identity.
        fprintf(trace->journal," errorNonzero=%u resultNonzero=%u",outputs[0]!=0,outputs[1]!=0);
    } else if(code==20 && arguments && bytes==24) {
        uint64_t output;memcpy(&output,(const uint8_t *)arguments+16,sizeof(output));
        fprintf(trace->journal," resultNonzero=%u",output!=0);
    }
    fprintf(trace->journal,"\n");fflush(trace->journal);
    return status;
}
static int32_t traced_read_texture(void *context,uint64_t texture,uint32_t width,
                                   uint32_t height,void *rgba,size_t bytes) {
    MetalTraceProvider *trace=context;
    return trace->underlying.read_texture(trace->underlying.context,texture,width,height,rgba,bytes);
}
#endif
static uint32_t u32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static uint16_t u16(const uint8_t *p) { uint16_t v;memcpy(&v,p,2);return v; }
static uint32_t exported(PCJitFreePEImage *image,const char *name) {
    uint8_t *b=image->bytes;uint32_t pe=u32(b+60),rva=u32(b+pe+24+112);
    if(!rva)return 0;
    const uint8_t *e=b+rva;uint32_t count=u32(e+24),names=u32(e+32),ordinals=u32(e+36),functions=u32(e+28);
    for(uint32_t i=0;i<count;i++)if(!strcmp((char *)b+u32(b+names+i*4),name))
        return u32(b+functions+u16(b+ordinals+i*2)*4);
    return 0;
}
static int read_file(int root,const char *name,uint8_t **bytes,size_t *length) {
    int fd=openat(root,name,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);struct stat st;
    if(fd<0 || fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_size<=0 || st.st_size>64*1024*1024) {
        if(fd>=0)close(fd);return 0;
    }
    *length=(size_t)st.st_size;*bytes=malloc(*length);
    if(!*bytes) { close(fd);return 0; }
    size_t done=0;
    while(done<*length) { ssize_t got=read(fd,*bytes+done,*length-done);if(got<=0)break;done+=(size_t)got; }
    close(fd);
    if(done!=*length) { free(*bytes);*bytes=NULL;return 0; }
    return 1;
}
static PCJitFreePEImage *image_at(int root,const char *name) {
    int fd=openat(root,name,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);struct stat st;PCJitFreePEImage *image=NULL;
    if(fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode))pc_jf_pe_read(fd,(uint64_t)st.st_size,&image);
    if(fd>=0)close(fd);return image;
}
int main(int argc,char **argv) {
    if(argc!=4)return 2;
    int code=0,root=-1,nls_fd=-1,metal_fd=-1;FILE *output=NULL;
#ifdef PC_JF_NT_TRACE_FILE
    int original_stderr=-1;
    const char *nt_suffix=".nttrace";size_t nt_length=strlen(argv[3]);
    if(nt_length>SIZE_MAX-strlen(nt_suffix)-1)return 9;
    char *nt_path=malloc(nt_length+strlen(nt_suffix)+1);
    if(!nt_path)return 9;
    memcpy(nt_path,argv[3],nt_length);memcpy(nt_path+nt_length,nt_suffix,strlen(nt_suffix)+1);
    int nt_fd=open(nt_path,O_WRONLY|O_CREAT|O_APPEND|O_CLOEXEC,0600);free(nt_path);
    if(nt_fd<0)return 9;
    original_stderr=dup(STDERR_FILENO);
    if(original_stderr<0 || dup2(nt_fd,STDERR_FILENO)<0) {
        if(original_stderr>=0)close(original_stderr);close(nt_fd);return 9;
    }
    close(nt_fd);
    fprintf(stderr,"begin original Wine/DXMT NT diagnostic\n");fflush(stderr);
#endif
#ifdef PC_JF_METAL_TRACE_FILE
    MetalTraceProvider trace={0};
#endif
    PCJitFreePEImage *images[2]={0};PCJitFreeMetalBridge *metal=NULL;
    uint8_t *schema=NULL;size_t schema_bytes=0;PCJitFreeNlsData nls[7]={0};
    root=open(argv[1],O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    nls_fd=open(argv[2],O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(root<0 || nls_fd<0) { code=3;goto cleanup; }
    images[0]=image_at(root,"windows/system32/ntdll.dll");images[1]=image_at(root,"d3d-main.exe");
    if(!images[0] || !images[1] || !read_file(root,"apiset.bin",&schema,&schema_bytes)) { code=4;goto cleanup; }
    const char *nls_names[]={"locale.nls","sortdefault.nls","l_intl.nls","c_1252.nls","c_437.nls","c_20127.nls","normnfc.nls"};
    const unsigned types[]={0,9,10,11,11,11,12},ids[]={0,0,0,1252,437,20127,1};
    for(unsigned i=0;i<7;i++) {
        uint8_t *bytes=NULL;size_t length=0;
        if(!read_file(nls_fd,nls_names[i],&bytes,&length)) { code=5;goto cleanup; }
        nls[i]=(PCJitFreeNlsData){types[i],ids[i],bytes,length};
    }
    PCJitFreeModule modules[2]={0};
    for(unsigned i=0;i<2;i++) {
        PCJitFreePEMetadata *m=&images[i]->metadata;
        modules[i]=(PCJitFreeModule){.image=images[i]->bytes,.length=m->size,.base=m->preferred_base,
            .entry_rva=m->entry_rva,.is_dll=!!(m->characteristics&0x2000),.sections=m->sections,.section_count=m->section_count};
    }
    uint32_t loader=exported(images[0],"LdrInitializeThunk"),user=exported(images[0],"RtlUserThreadStart"),callback=exported(images[0],"KiUserCallbackDispatcher");
    if(!loader || !user || !callback) { code=6;goto cleanup; }
    PCJitFreeMetalProvider provider=PC_JF_METAL_TEST_PROVIDER();
#ifdef PC_JF_METAL_TRACE_FILE
    const char *suffix=".metaltrace";size_t length=strlen(argv[3]);
    if(length>SIZE_MAX-strlen(suffix)-1) { code=9;goto cleanup; }
    char *trace_path=malloc(length+strlen(suffix)+1);
    if(!trace_path) { code=9;goto cleanup; }
    memcpy(trace_path,argv[3],length);memcpy(trace_path+length,suffix,strlen(suffix)+1);
    trace.journal=fopen(trace_path,"a");free(trace_path);
    if(!trace.journal || !provider.call) { code=9;goto cleanup; }
    fprintf(trace.journal,"begin original Wine/DXMT native-provider diagnostic\n");fflush(trace.journal);
    trace.underlying=provider;
    provider=(PCJitFreeMetalProvider){&trace,traced_call,provider.read_texture?traced_read_texture:NULL};
#endif
    metal=pc_jf_metal_create(&provider,PC_JF_METAL_MODULE_TOKEN,128);
    metal_fd=openat(root,"windows/system32/winemetal.dll",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if(!metal || metal_fd<0 || !pc_jf_metal_enable_clear_rendering(metal) ||
       !pc_jf_metal_enable_device_properties(metal) || !pc_jf_metal_enable_dxmt_queues(metal) ||
       !pc_jf_metal_enable_library_loading(metal) || !pc_jf_metal_enable_compute_pipelines(metal) ||
       !pc_jf_metal_enable_depth_stencil_states(metal) || !pc_jf_metal_enable_render_pipelines(metal)) { code=7;goto cleanup; }
    static const uint16_t path[]={'C',':','\\','d','3','d','-','m','a','i','n','.','e','x','e'};
    static const uint16_t dir[]={'C',':','\\'};
    static const uint16_t environment[]={'W','I','N','D','I','R','=','C',':','\\','w','i','n','d','o','w','s',0,
        'S','Y','S','T','E','M','R','O','O','T','=','C',':','\\','w','i','n','d','o','w','s',0,0};
    const char *names[]={"ntdll.dll","d3d-main.exe"};
    PCJitFreeProcessConfig config={.image_path=path,.command_line=path,.current_directory=dir,.environment=environment,
        .image_path_chars=sizeof(path)/2,.command_line_chars=sizeof(path)/2,.current_directory_chars=3,.environment_chars=sizeof(environment)/2,
        .module_names=names,.module_name_count=2,.nls=nls,.nls_count=7,.locale_id=0x409,.file_access_enabled=1,.file_root_fd=root,
        .metal_bridge=metal,.metal_dynamic_binding=1,.metal_library_fd=metal_fd,.unix_dispatcher_rva=0x9cb80,.execution_timeout_ms=10000,
        .wine_loader_entry=modules[0].base+loader,.wine_user_thread_entry=modules[0].base+user,.wine_main_file_size=images[1]->metadata.file_size,
        .api_set_schema=schema,.api_set_schema_bytes=schema_bytes,.wine_callback_entry=modules[0].base+callback,
        .user_screen_width=1024,.user_screen_height=768,.user_screen_dpi=96};
    PCJitFreeResult result;pc_jit_free_wine_run_process(modules,2,1,&config,&result);
    PCJitFreeMetalStats stats={0};pc_jf_metal_destroy(metal,&stats);metal=NULL;
    output=fopen(argv[3],"w");if(!output) { code=8;goto cleanup; }
    fprintf(output,"{\"scope\":\"Original AMD64 Wine/DXMT device diagnostic\",\"passed\":false,\"gtaVTested\":false,\"physicalIPhoneTested\":false,"
        "\"fullDirect3DQualified\":false,\"renderedPixelsVerified\":false,\"adapterStatus\":%d,\"engineError\":%d,"
        "\"returned\":%u,\"returnValue\":%llu,\"faultInstructionPointer\":%llu,\"faultAddress\":%llu,"
        "\"ntCalls\":%u,\"ntUnimplementedCalls\":%u,\"lastNtSyscall\":%u,\"lastNtStatus\":%u,\"imagesMapped\":%u,"
        "\"unixCalls\":%u,\"unixUnimplementedCalls\":%u,\"metalNativeCalls\":%u,\"metalUnsupportedCalls\":%u,"
        "\"metalReferencesAfterCleanup\":%llu,\"metalCleanupFailures\":%u,\"threadsCreated\":%u,"
        "\"metalRejectedHandles\":%u,\"metalRejectedPointers\":%u,\"metalProviderFailures\":%u,"
        "\"metalBudgetFailures\":%u,\"metalQueuesCreated\":%u,\"metalLibrariesCreated\":%u,"
        "\"metalFunctionsCreated\":%u,\"metalLibraryErrors\":%u,\"metalLibraryDataBytesAfterCleanup\":%llu,"
        "\"metalComputePipelinesCreated\":%u,\"metalComputePipelineErrors\":%u,\"metalDepthStencilStatesCreated\":%u,"
        "\"metalRenderPipelinesCreated\":%u,\"metalRenderPipelineErrors\":%u}",
        result.status,result.engine_error,result.returned,(unsigned long long)result.return_value,
        (unsigned long long)result.fault_instruction_pointer,(unsigned long long)result.fault_address,result.nt_syscall_calls,
        result.nt_unimplemented_calls,result.last_nt_syscall,result.last_nt_status,result.image_views_mapped,result.unix_library_calls,
        result.unix_unimplemented_calls,stats.native_calls,stats.rejected_codes,(unsigned long long)stats.native_references,stats.cleanup_failures,result.threads_created,
        stats.rejected_handles,stats.rejected_pointers,stats.provider_failures,stats.queue_budget_failures,stats.queue_create_calls,
        stats.library_create_calls,stats.function_create_calls,stats.native_library_errors,(unsigned long long)stats.library_data_bytes,
        stats.compute_pipeline_create_calls,stats.native_compute_pipeline_errors,stats.depth_stencil_create_calls,
        stats.render_pipeline_create_calls,stats.native_render_pipeline_errors);
    // Append fixture witnesses without treating device creation as pixel proof.
    fseek(output,-1,SEEK_CUR);
    const char *fields[]={"D3DProcessStage","D3DProcessChecks","D3DProcessError","D3DProcessHRESULT","D3DProcessFeatureLevel"};
    for(unsigned i=0;i<5;i++) { uint32_t rva=exported(images[1],fields[i]);
        fprintf(output,",\"%s\":%u",fields[i],rva ? u32(images[1]->bytes+rva) : 0); }
    fprintf(output,"}\n");
cleanup:
    if(output)fclose(output);
    if(metal)pc_jf_metal_destroy(metal,NULL);
#ifdef PC_JF_METAL_TRACE_FILE
    if(trace.journal) {
        fprintf(trace.journal,"end diagnostic cleanup code=%d\n",code);
        fflush(trace.journal);fclose(trace.journal);
    }
#endif
    if(metal_fd>=0)close(metal_fd);
    if(root>=0)close(root);
    if(nls_fd>=0)close(nls_fd);
    free(schema);
    for(unsigned i=0;i<7;i++)free((void *)nls[i].bytes);
    for(unsigned i=0;i<2;i++)pc_jf_pe_destroy(images[i]);
#ifdef PC_JF_NT_TRACE_FILE
    fprintf(stderr,"end original Wine/DXMT NT diagnostic code=%d\n",code);fflush(stderr);
    if(original_stderr>=0) { if(dup2(original_stderr,STDERR_FILENO)<0)code=9;close(original_stderr); }
#endif
    return code;
}

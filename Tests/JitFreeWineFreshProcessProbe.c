// SPDX-License-Identifier: GPL-2.0-or-later
// Host integration harness for a normal Wine process start.
#include "JitFreeWineBridge.h"
#include "JitFreePEImage.h"
#ifdef PC_JF_METAL_PROBE
#include "JitFreeMetalBridge.h"
extern PCJitFreeMetalProvider PC_JF_METAL_TEST_PROVIDER(void);
#endif
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
static uint32_t u32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static uint16_t u16(const uint8_t *p) { uint16_t v;memcpy(&v,p,2);return v; }
static PCJitFreePEImage *image(const char *root,const char *name) {
    char path[4096];struct stat st;PCJitFreePEImage *result=0;
    if(snprintf(path,sizeof(path),"%s/%s",root,name)>=(int)sizeof(path))return 0;
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if(fd<0 || fstat(fd,&st) || st.st_size<=0) { if(fd>=0)close(fd);return 0; }
    uint32_t status=pc_jf_pe_read(fd,(uint64_t)st.st_size,&result);close(fd);
    if(status)fprintf(stderr,"PE parse failed: %s %x\n",name,status);
    return result;
}
static uint32_t export_rva(PCJitFreePEImage *image,const char *name) {
    uint32_t pe=u32(image->bytes+0x3c),rva=u32(image->bytes+pe+24+112);
    if(!rva || rva>image->metadata.size-40)return 0;
    const uint8_t *e=image->bytes+rva;
    uint32_t count=u32(e+24),names=u32(e+32),ordinals=u32(e+36),functions=u32(e+28),functions_count=u32(e+20);
    if(count>65536 || names>image->metadata.size || ordinals>image->metadata.size || functions>image->metadata.size ||
       count*4>image->metadata.size-names || count*2>image->metadata.size-ordinals ||
       functions_count>65536 || functions_count*4>image->metadata.size-functions)return 0;
    for(uint32_t i=0;i<count;i++) {
        uint32_t n=u32(image->bytes+names+i*4);
        if(n>=image->metadata.size)continue;
        size_t left=image->metadata.size-n,length=strnlen((char *)image->bytes+n,left);
        if(length==left || strcmp((char *)image->bytes+n,name))continue;
        unsigned ordinal=u16(image->bytes+ordinals+i*2);
        if(ordinal>=functions_count)return 0;
        return u32(image->bytes+functions+ordinal*4);
    }
    return 0;
}
int main(int argc,char **argv) {
    if(argc!=4 && argc!=5)return 2;
    const char *root=argv[1],*nls_folder=argv[2];
    const char *executable=argc==5 ? argv[4] : "fresh-main.exe";
    unsigned expected_checks=511,expected_exit=0;
    if(!strcmp(executable,"snapshot-main.exe"))expected_checks=1023;
    else if(!strcmp(executable,"memory-status.exe"))expected_checks=0x1fffe;
    else if(!strcmp(executable,"fresh-exit.exe") || !strcmp(executable,"fresh-nt-exit.exe")) { expected_checks=7;expected_exit=22; }
    else if(!strcmp(executable,"render-main.exe")) {
#ifdef PC_JF_METAL_PROBE
        expected_checks=255;
#else
        return 2;
#endif
    } else if(!strcmp(executable,"window-main.exe") || !strcmp(executable,"window-gdi.exe"))expected_checks=511;
    else if(strcmp(executable,"fresh-main.exe"))return 2;
    int harness_code=0,root_fd=-1,schema_fd=-1;
    uint8_t *schema=NULL;
    FILE *report=NULL;
    PCJitFreeNlsData nls[7]={0};
#ifdef PC_JF_METAL_PROBE
    PCJitFreeMetalBridge *metal=NULL;
    int metal_fd=-1,metal_used=0;
#endif
    PCJitFreePEImage *images[2]={image(root,"windows/system32/ntdll.dll"),image(root,executable)};
    if(!images[0] || !images[1]) { harness_code=3;goto cleanup; }
    PCJitFreeModule modules[2];memset(modules,0,sizeof(modules));
    for(unsigned i=0;i<2;i++) {
        PCJitFreePEMetadata *m=&images[i]->metadata;
        modules[i]=(PCJitFreeModule){.image=images[i]->bytes,.length=m->size,.base=m->preferred_base,
            .entry_rva=m->entry_rva,.is_dll=!!(m->characteristics&0x2000),.sections=m->sections,.section_count=m->section_count};
    }
    const char *nls_names[]={"locale.nls","sortdefault.nls","l_intl.nls","c_1252.nls","c_437.nls","c_20127.nls","normnfc.nls"};
    const unsigned types[]={0,9,10,11,11,11,12},ids[]={0,0,0,1252,437,20127,1};
    for(unsigned i=0;i<7;i++) {
        char path[4096];struct stat st;
        if(snprintf(path,sizeof(path),"%s/%s",nls_folder,nls_names[i])>=(int)sizeof(path)) { harness_code=4;goto cleanup; }
        int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
        if(fd<0 || fstat(fd,&st) || st.st_size<=0 || st.st_size>16*1024*1024) {
            if(fd>=0)close(fd);harness_code=4;goto cleanup;
        }
        size_t bytes=(size_t)st.st_size;uint8_t *data=malloc(bytes);
        if(!data || read(fd,data,bytes)!=(ssize_t)bytes) { free(data);close(fd);harness_code=4;goto cleanup; }
        close(fd);nls[i]=(PCJitFreeNlsData){types[i],ids[i],data,bytes};
    }
    uint16_t path[64]={'C',':','\\'};size_t path_chars=strlen(executable)+3;
    for(size_t i=3;i<path_chars;i++)path[i]=(unsigned char)executable[i-3];
    static const uint16_t dir[]={'C',':','\\'};
    static const uint16_t environment[]={ 'W','I','N','D','I','R','=','C',':','\\','w','i','n','d','o','w','s',0,
        'S','Y','S','T','E','M','R','O','O','T','=','C',':','\\','w','i','n','d','o','w','s',0,0 };
    const char *names[]={"ntdll.dll",executable};
    root_fd=open(root,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);if(root_fd<0) { harness_code=5;goto cleanup; }
    uint32_t loader=export_rva(images[0],"LdrInitializeThunk"),user=export_rva(images[0],"RtlUserThreadStart");
    uint32_t callback=export_rva(images[0],"KiUserCallbackDispatcher");
    if(!loader || !user || !callback) { harness_code=6;goto cleanup; }
    char schema_path[4096];struct stat schema_stat;
    if(snprintf(schema_path,sizeof(schema_path),"%s/apiset.bin",root)>=(int)sizeof(schema_path)) { harness_code=8;goto cleanup; }
    schema_fd=open(schema_path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if(schema_fd<0 || fstat(schema_fd,&schema_stat) || schema_stat.st_size<28 || schema_stat.st_size>1024*1024) { harness_code=8;goto cleanup; }
    size_t schema_bytes=(size_t)schema_stat.st_size;schema=malloc(schema_bytes);
    if(!schema || read(schema_fd,schema,schema_bytes)!=(ssize_t)schema_bytes) { harness_code=8;goto cleanup; }
    close(schema_fd);schema_fd=-1;
    PCJitFreeProcessConfig config={.image_path=path,.command_line=path,.current_directory=dir,.environment=environment,
        .image_path_chars=path_chars,.command_line_chars=path_chars,.current_directory_chars=sizeof(dir)/2,
        .environment_chars=sizeof(environment)/2,.module_names=names,.module_name_count=2,.nls=nls,.nls_count=7,.locale_id=0x409,
        .file_access_enabled=1,.file_root_fd=root_fd,.unix_dispatcher_rva=0x9cb80,.execution_timeout_ms=10000,
        .wine_loader_entry=modules[0].base+loader,.wine_user_thread_entry=modules[0].base+user,.wine_main_file_size=images[1]->metadata.file_size,
        .api_set_schema=schema,.api_set_schema_bytes=schema_bytes};
    config.wine_callback_entry=modules[0].base+callback;
    if(!strcmp(executable,"window-main.exe") || !strcmp(executable,"window-gdi.exe")) {
        config.user_screen_width=1024;config.user_screen_height=768;config.user_screen_dpi=96;
    }
#ifdef PC_JF_METAL_PROBE
    if(!strcmp(executable,"render-main.exe")) {
        metal_fd=openat(root_fd,"windows/system32/winemetal.dll",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
        PCJitFreeMetalProvider provider=PC_JF_METAL_TEST_PROVIDER();
        metal=pc_jf_metal_create(&provider,PC_JF_METAL_MODULE_TOKEN,128);
        if(metal_fd<0 || !metal || !pc_jf_metal_enable_clear_rendering(metal)) { harness_code=9;goto cleanup; }
        metal_used=1;
        config.metal_bridge=metal;config.metal_dynamic_binding=1;config.metal_library_fd=metal_fd;
    }
#endif
    PCJitFreeResult result;
    pc_jit_free_wine_run_process(modules,2,1,&config,&result);
    uint32_t checks_rva=export_rva(images[1],!strcmp(executable,"window-main.exe") ? "WindowProcessChecks" :
        !strcmp(executable,"memory-status.exe") ? "MemoryStatusChecks" : "FreshProcessChecks");
    uint32_t checks=checks_rva ? u32(images[1]->bytes+checks_rva) : 0;
    report=fopen(argv[3],"w");if(!report) { harness_code=7;goto cleanup; }
    int passed=!result.status && !result.engine_error && result.returned && result.return_value==expected_exit && checks==expected_checks &&
        !result.outstanding_threads && !result.outstanding_kernel_handles;
    if(!strcmp(executable,"snapshot-main.exe"))passed=passed &&
        result.section_creates==result.section_closes && result.anonymous_sections_created==2 &&
        result.anonymous_views_mapped==19 && result.anonymous_views_unmapped==19 &&
        !result.outstanding_anonymous_section_handles && !result.outstanding_anonymous_section_views;
    if(!strcmp(executable,"window-main.exe")) {
        uint32_t conformance=export_rva(images[1],"WindowProcessConformanceChecks");
        uint32_t errors=export_rva(images[1],"WindowProcessCallbackErrors");
        passed=passed && conformance && u32(images[1]->bytes+conformance)==2047 && errors && !u32(images[1]->bytes+errors) &&
            !result.outstanding_user_windows && !result.outstanding_user_classes && result.user_callbacks_completed;
    }
    if(!strcmp(executable,"window-gdi.exe"))passed=0; // Requires an actual display pixel witness, not return codes.
#ifdef PC_JF_METAL_PROBE
    PCJitFreeMetalStats metal_stats={0};
    unsigned rendered=0;
    uint64_t texture_handle=0;
    PCJitFreeMetalClearSnapshot snapshot={0};uint8_t pixels[16*16*4]={0};
    if(metal) {
        uint32_t rva=export_rva(images[1],"RenderTextureHandle");
        if(rva && rva<=images[1]->metadata.size-8)memcpy(&texture_handle,images[1]->bytes+rva,8);
        rendered=pc_jf_metal_clear_snapshot(metal,texture_handle,pixels,sizeof(pixels),&snapshot)==0 &&
            snapshot.width==16 && snapshot.height==16 && snapshot.rgba_bytes==sizeof(pixels);
        for(size_t i=0;i<sizeof(pixels);i+=4)if(pixels[i]!=255 || pixels[i+1] || pixels[i+2] || pixels[i+3]!=255)rendered=0;
        pc_jf_metal_destroy(metal,&metal_stats);metal=NULL;close(metal_fd);metal_fd=-1;
        passed=passed && rendered && !metal_stats.cleanup_failures && !metal_stats.native_references && !metal_stats.live_handles;
    }
#endif
    fprintf(report,"{\"passed\":%s,\"scope\":\"Original Wine normal process loader\",\"executable\":\"%s\",\"gtaVTested\":false,"
        "\"adapterStatus\":%d,\"engineError\":%d,\"returned\":%u,\"returnValue\":%llu,\"checks\":%u,"
        "\"faultInstructionPointer\":%llu,\"faultAddress\":%llu,\"lastNtSyscall\":%u,\"lastNtStatus\":%u,"
        "\"ntCalls\":%u,\"ntUnimplementedCalls\":%u,\"imagesMapped\":%u,\"threadsCreated\":%u,\"threadsExited\":%u,"
        "\"outstandingThreads\":%u,\"outstandingKernelHandles\":%u,\"unixCalls\":%u,\"unixUnsupportedCalls\":%u,"
        "\"sectionCreates\":%u,\"sectionCloses\":%u,\"sectionMaps\":%u,\"sectionUnmaps\":%u,"
        "\"anonymousSectionsCreated\":%u,\"anonymousViewsMapped\":%u,\"anonymousViewsUnmapped\":%u,"
        "\"outstandingAnonymousSectionHandles\":%u,\"outstandingAnonymousSectionViews\":%u",
        passed?"true":"false",executable,result.status,result.engine_error,result.returned,(unsigned long long)result.return_value,checks,
        (unsigned long long)result.fault_instruction_pointer,(unsigned long long)result.fault_address,result.last_nt_syscall,result.last_nt_status,
        result.nt_syscall_calls,result.nt_unimplemented_calls,result.image_views_mapped,result.threads_created,result.threads_exited,
        result.outstanding_threads,result.outstanding_kernel_handles,result.unix_library_calls,result.unix_unimplemented_calls,
        result.section_creates,result.section_closes,result.section_maps,result.section_unmaps,
        result.anonymous_sections_created,result.anonymous_views_mapped,result.anonymous_views_unmapped,
        result.outstanding_anonymous_section_handles,result.outstanding_anonymous_section_views);
#ifdef PC_JF_METAL_PROBE
    if(metal_used)fprintf(report,",\"renderedPixelsVerified\":%s,\"textureHandle\":%llu,\"metalNativeCalls\":%u,\"metalReferencesAfterCleanup\":%llu,"
        "\"metalCleanupFailures\":%u,\"clearReadbackCalls\":%u,\"lastCommandStatus\":%u",
        rendered?"true":"false",(unsigned long long)texture_handle,metal_stats.native_calls,
        (unsigned long long)metal_stats.native_references,metal_stats.cleanup_failures,metal_stats.clear_readback_calls,metal_stats.last_command_buffer_status);
#endif
    if(!strcmp(executable,"window-main.exe")) {
        fprintf(report,",\"userKernelCalls\":%u,\"userWindowsCreated\":%u,\"userWindowsDestroyed\":%u,\"windowDisplayPresented\":false,"
            "\"outstandingUserWindows\":%u,\"outstandingUserClasses\":%u,\"userCallbacksCompleted\":%u,\"userCallbackMaxDepth\":%u",
                result.user_kernel_calls,result.user_windows_created,result.user_windows_destroyed,
                result.outstanding_user_windows,result.outstanding_user_classes,result.user_callbacks_completed,result.user_callback_max_depth);
        const char *fields[]={"WindowProcessStage","WindowProcessError","WindowProcessCallbackMask","WindowProcessCallbackErrors",
            "WindowProcessScreenWidth","WindowProcessScreenHeight","WindowProcessClientWidth","WindowProcessClientHeight",
            "WindowProcessConformanceChecks","WindowProcessConformanceStage","WindowProcessPointerChecks",
            "WindowProcessAtomicChecks","WindowProcessQueueChecks","WindowProcessLifecycleCallbackMask",
            "WindowProcessNCCreateVetoCount","WindowProcessCreateVetoCount","WindowProcessVetoDestroyCount",
            "WindowProcessVetoNCDestroyCount","WindowProcessSelfDestroyCount","WindowProcessStaleHandleChecks",
            "WindowProcessConformanceMessages"};
        for(unsigned i=0;i<sizeof(fields)/sizeof(fields[0]);i++) { uint32_t rva=export_rva(images[1],fields[i]);
            fprintf(report,",\"%s\":%u",fields[i],rva ? u32(images[1]->bytes+rva) : 0); }
        uint32_t message_result=export_rva(images[1],"WindowProcessMessageResult");uint64_t message_value=0;
        if(message_result)memcpy(&message_value,images[1]->bytes+message_result,8);
        fprintf(report,",\"WindowProcessMessageResult\":%llu",(unsigned long long)message_value);
    }
    if(!strcmp(executable,"window-gdi.exe")) {
        const char *fields[]={"WindowProcessGdiStage","WindowProcessGdiError","WindowProcessGdiPatBltResult","WindowProcessGdiReleaseResult"};
        for(unsigned i=0;i<4;i++) { uint32_t rva=export_rva(images[1],fields[i]);
            fprintf(report,",\"%s\":%u",fields[i],rva ? u32(images[1]->bytes+rva) : 0); }
        uint32_t dc=export_rva(images[1],"WindowProcessGdiDC");uint64_t handle=0;
        if(dc)memcpy(&handle,images[1]->bytes+dc,8);
        fprintf(report,",\"WindowProcessGdiDC\":%llu,\"gdiPixelsVerified\":false",(unsigned long long)handle);
    }
    if(!strcmp(executable,"memory-status.exe")) {
        const char *fields[]={"MemoryStatusStage","MemoryStatusFailedStage","MemoryStatusDetail","MemoryStatusError","MemoryStatusNtStatus"};
        for(unsigned i=0;i<sizeof(fields)/sizeof(fields[0]);i++) {
            uint32_t rva=export_rva(images[1],fields[i]);fprintf(report,",\"%s\":",fields[i]);
            if(rva && rva<=images[1]->metadata.size-4)fprintf(report,"%u",u32(images[1]->bytes+rva));else fputs("null",report);
        }
        const char *arrays[]={"MemoryStatusGlobal","MemoryStatusSnapshots","MemoryStatusPsapi"};
        const unsigned counts[]={8,84,9};
        for(unsigned i=0;i<3;i++) {
            uint32_t rva=export_rva(images[1],arrays[i]);fprintf(report,",\"%s\":",arrays[i]);
            if(!rva || rva>images[1]->metadata.size-counts[i]*8) { fputs("null",report);continue; }
            fputc('[',report);for(unsigned j=0;j<counts[i];j++) { uint64_t v;memcpy(&v,images[1]->bytes+rva+j*8,8);
                fprintf(report,"%s%llu",j ? "," : "",(unsigned long long)v); }fputc(']',report);
        }
    }
    fprintf(report,"}\n");
cleanup:
#ifdef PC_JF_METAL_PROBE
    if(metal)pc_jf_metal_destroy(metal,NULL);
    if(metal_fd>=0)close(metal_fd);
#endif
    if(report)fclose(report);
    if(root_fd>=0)close(root_fd);
    if(schema_fd>=0)close(schema_fd);
    free(schema);
    for(unsigned i=0;i<2;i++)pc_jf_pe_destroy(images[i]);
    for(unsigned i=0;i<7;i++)free((void *)nls[i].bytes);
    return harness_code; // Guest failures stay in their JSON report.
}

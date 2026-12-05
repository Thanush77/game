// SPDX-License-Identifier: GPL-2.0-or-later
// Isolated unchanged Windows executable startup through original AMD64 Wine.
// Build with the pinned JIT-free Blink adapter, genuine native providers, and
// PC_JF_NT_TRACE / PC_JF_FILE_TRACE on their respective bridge source files.
// This is a loader/initial-startup diagnostic, never gameplay qualification.
#include "JitFreeWineBridge.h"
#include "JitFreeFileSystem.h"
#include "JitFreeFastClock.h"
#include "JitFreeSession.h"
#include "JitFreePEImage.h"
#include "JitFreeMetalBridge.h"
#ifdef PC_JSNOW_NATIVE_MAIN
#include "../jsnow/Runtime/NativeSessionControl.h"
#endif
#ifdef PC_JF_NATIVE_OBJECT_CACHE
#include "JitFreeNativeObjectCache.h"
#endif
#ifdef PC_JF_GTA_WINDOW_SURFACES
#include "JitFreeMetalSurfaceProvider.h"
#endif
#include "JitFreeNativeMemoryProbe.h"
#ifdef PC_JF_WINSOCK
#include "JitFreeWinsockBridge.h"
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
#include "JitFreeOpenGLLifecycle.h"
#endif
#ifdef PC_JF_CRYPT32
#include "JitFreeCrypt32Bridge.h"
#endif
#include <unicorn/unicorn.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>

#ifndef PC_JF_METAL_TEST_PROVIDER
#error The startup diagnostic requires an explicit genuine native Metal provider
#endif
#ifndef PC_JF_GTA_ENGINE_NAME
#define PC_JF_GTA_ENGINE_NAME "unspecified; consult build manifest"
#endif
#ifndef PC_JF_GTA_API_BACKING_UPDATES
#define PC_JF_GTA_API_BACKING_UPDATES 0
#endif
#ifndef PC_JF_GTA_SESSION
#define PC_JF_GTA_SESSION 0
#endif
#ifndef PC_JF_GTA_PRIVATE_MEMORY_LIMIT_BYTES
#define PC_JF_GTA_PRIVATE_MEMORY_LIMIT_BYTES (64ULL*1024*1024)
#endif
#ifndef PC_JF_GTA_NATIVE_CALL_LIMIT
#define PC_JF_GTA_NATIVE_CALL_LIMIT 4096U
#endif
extern PCJitFreeMetalProvider PC_JF_METAL_TEST_PROVIDER(void);
typedef struct { const char *name; unsigned bytes,count; } AuthoredExport;
static const AuthoredExport authored_exports[]={
    {"PresentProcessStage",4,1},{"PresentProcessChecks",4,1},{"PresentProcessFailedStage",4,1},
    {"PresentProcessHRESULT",4,1},{"PresentProcessError",4,1},{"PresentProcessFrameTarget",4,1},
    {"PresentProcessFramesPresented",4,1},{"PresentProcessPresentFailures",4,1},
    {"PresentProcessGeometryHRESULT",4,1},{"PresentProcessColourHRESULT",4,1},{"PresentProcessTextureHRESULT",4,1},
    {"PresentProcessReadbackHRESULT",4,1},{"PresentProcessFirstPresentHRESULT",4,1},
    {"PresentProcessPixels",4,12},{"PresentProcessPixelMismatch",4,2},
    {"PresentProcessFenceHRESULT",4,1},{"PresentProcessFenceWait",4,3},{"PresentProcessFenceEarlyWait",4,1},
    {"PresentProcessFenceCompletedValue",8,1},{"PresentProcessCleanupStep",4,1},
    {"PresentProcessDeviceReferencesLeft",4,1},{"PresentProcessStartupMicroseconds",8,1},
    {"PresentProcessLoopMicroseconds",8,1},{"PresentProcessMinPresentMicroseconds",4,1},
    {"PresentProcessMaxPresentMicroseconds",4,1},{"PresentProcessFenceWaitMicroseconds",8,3},
    {"PresentProcessMessages",4,1},{"PresentProcessClientWidth",4,1},{"PresentProcessClientHeight",4,1},
    {"PresentProcessFeatureLevel",4,1},{"PresentProcessLastNonOkPresentHRESULT",4,1},
    {"MemoryStatusStage",4,1},{"MemoryStatusChecks",4,1},{"MemoryStatusFailedStage",4,1},
    {"MemoryStatusError",4,1},{"MemoryStatusDetail",4,1},{"MemoryStatusNtStatus",4,1},
    {"MemoryStatusGlobal",8,8},{"MemoryStatusSnapshots",8,84},{"MemoryStatusReturnLength",4,3},
    {"MemoryStatusErrorStatus",4,5},{"MemoryStatusPsapi",8,9}
};
#define AUTHORED_EXPORT_COUNT (sizeof(authored_exports)/sizeof(authored_exports[0]))

typedef struct {
    int code, attempted, completed;
    const char *phase, *setup_error;
    const char *wine_root, *game_root, *relative_exe, *guest_path;
    uint32_t timeout_ms,slice_instructions,separate_game_root,pe_status[2];
    uint64_t began_us, run_began_us, run_ended_us, loader_pc, main_entry_pc;
    PCJitFreePEImage *images[2];
    PCJitFreeResult result;
    PCJitFreeMetalStats metal_stats;
    PCJitFreeNativeMemory *native_memory;
    PCJitFreeNativeMemoryStats native_stats;
    uint32_t session_state,process_count;
    uint32_t process_states[PC_JF_SESSION_PROCESS_LIMIT];
    uint8_t process_terminal_threads_logged[PC_JF_SESSION_PROCESS_LIMIT];
    uint8_t process_stall_threads_logged[PC_JF_SESSION_PROCESS_LIMIT];
    uint32_t process_last_present_calls[PC_JF_SESSION_PROCESS_LIMIT];
    uint64_t process_present_change_us[PC_JF_SESSION_PROCESS_LIMIT];
    uint64_t process_entry_observed_us[PC_JF_SESSION_PROCESS_LIMIT];
    uint16_t process_names[PC_JF_SESSION_PROCESS_LIMIT][1024];
    PCJitFreeResult process_results[PC_JF_SESSION_PROCESS_LIMIT];
    uint8_t process_fault_bytes[PC_JF_SESSION_PROCESS_LIMIT][16];
    uint32_t process_fault_byte_counts[PC_JF_SESSION_PROCESS_LIMIT];
    uint64_t process_fault_byte_addresses[PC_JF_SESSION_PROCESS_LIMIT];
    PCJitFreeMetalStats process_metal[PC_JF_SESSION_PROCESS_LIMIT];
    PCJitFreeExecutionSnapshot process_execution[PC_JF_SESSION_PROCESS_LIMIT];
    PCJitFreeNativeMemoryStats process_native[PC_JF_SESSION_PROCESS_LIMIT];
    uint8_t fixture_values[AUTHORED_EXPORT_COUNT][672];
    uint8_t fixture_read[AUTHORED_EXPORT_COUNT];
#ifdef PC_JF_WINSOCK
    PCJitFreeWinsockStats process_winsock[PC_JF_SESSION_PROCESS_LIMIT];
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    PCJitFreeOpenGLStats process_opengl[PC_JF_SESSION_PROCESS_LIMIT];
#endif
#ifdef PC_JF_CRYPT32
    PCJitFreeCrypt32Stats process_crypt32[PC_JF_SESSION_PROCESS_LIMIT];
#endif
} Probe;
#ifdef PC_BLINK_OPCODE_HISTOGRAM
// Diagnostic only, one engine per app: kept off the engine thread's stack.
static uint64_t process_opcodes[PC_JF_SESSION_PROCESS_LIMIT][PC_BLINK_OPCODE_HISTOGRAM_ENTRIES];
static uint32_t process_ip_buckets[PC_JF_SESSION_PROCESS_LIMIT][PC_BLINK_IP_HISTOGRAM_ENTRIES];
static uint64_t process_ip_counts[PC_JF_SESSION_PROCESS_LIMIT][PC_BLINK_IP_HISTOGRAM_ENTRIES];
static uint64_t thread_retired[PC_JF_SESSION_PROCESS_LIMIT][128];
static uint32_t thread_ids[PC_JF_SESSION_PROCESS_LIMIT][128],thread_counts[PC_JF_SESSION_PROCESS_LIMIT];
#endif

// Same clock as the session kernel: the session deadline is computed here.
static uint64_t monotonic_us(void) { return pc_jf_monotonic_us(); }
static uint16_t read16(const uint8_t *p) { uint16_t v;memcpy(&v,p,2);return v; }
static uint32_t read32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static int relative_valid(const char *path) {
    if(!path || !*path || *path=='/' || strlen(path)>=PATH_MAX)return 0;
    const char *begin=path;
    for(const char *p=path;;p++) {
        unsigned char ch=(unsigned char)*p;
        if(ch && (ch<32 || ch==127 || ch=='\\' || ch==':' || ch=='"'))return 0;
        if(ch=='/' || !ch) {
            size_t n=(size_t)(p-begin);
            if(!n || (n==1 && begin[0]=='.') || (n==2 && begin[0]=='.' && begin[1]=='.'))return 0;
            if(!ch)return 1;
            begin=p+1;
        }
    }
}
// Open each component without following symlinks, as the guest filesystem does.
static int open_relative(int root,const char *path) {
    if(!relative_valid(path)) { errno=EINVAL;return -1; }
    char *copy=strdup(path);
    int directory=dup(root);
    if(!copy || directory<0) { free(copy);if(directory>=0)close(directory);return -1; }
    char *component=copy;
    for(;;) {
        char *slash=strchr(component,'/');
        if(slash)*slash=0;
        int next=openat(directory,component,O_RDONLY|O_NOFOLLOW|O_CLOEXEC|(slash ? O_DIRECTORY : 0));
        close(directory);
        if(next<0) { free(copy);return -1; }
        if(!slash) { free(copy);return next; }
        directory=next;component=slash+1;
    }
}
static int read_blob(int root,const char *path,uint8_t **out,size_t *length) {
    *out=NULL;*length=0;
    int fd=open_relative(root,path);struct stat st;
    if(fd<0 || fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_size<=0 || st.st_size>16*1024*1024) {
        if(fd>=0)close(fd);return 0;
    }
    size_t bytes=(size_t)st.st_size,done=0;
    uint8_t *data=malloc(bytes);
    if(!data) { close(fd);return 0; }
    while(done<bytes) {
        ssize_t n=read(fd,data+done,bytes-done);
        if(n<0 && errno==EINTR)continue;
        if(n<=0)break;
        done+=(size_t)n;
    }
    close(fd);
    if(done!=bytes) { free(data);return 0; }
    *out=data;*length=bytes;return 1;
}
static uint32_t read_image(int root,const char *path,PCJitFreePEImage **out) {
    *out=NULL;
    int fd=open_relative(root,path);struct stat st;
    uint32_t status=UINT32_C(0xc0000185);
    if(fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_size>0)
        status=pc_jf_pe_read(fd,(uint64_t)st.st_size,out);
    if(fd>=0)close(fd);
    // pc_jf_pe_read checks AMD64 PE32+ AND rejects CHPE/ARM64EC metadata.
    return status;
}
static uint32_t exported(const PCJitFreePEImage *image,const char *name,uint32_t permissions,size_t bytes) {
    const uint8_t *b=image->bytes;
    uint32_t size=image->metadata.size;
    if(size<64)return 0;
    uint32_t pe=read32(b+60);
    if(size<144 || pe>size-144)return 0;
    uint32_t rva=read32(b+pe+24+112),span=read32(b+pe+24+116);
    if(!rva || !pc_jf_pe_access(&image->metadata,rva,40,1))return 0;
    const uint8_t *e=b+rva;
    uint32_t count=read32(e+24),names=read32(e+32),ordinals=read32(e+36);
    uint32_t functions=read32(e+28),function_count=read32(e+20);
    if(count>65536 || function_count>65536 ||
       !pc_jf_pe_access(&image->metadata,names,(size_t)count*4,1) ||
       !pc_jf_pe_access(&image->metadata,ordinals,(size_t)count*2,1) ||
       !pc_jf_pe_access(&image->metadata,functions,(size_t)function_count*4,1))return 0;
    for(uint32_t i=0;i<count;i++) {
        uint32_t n=read32(b+names+i*4);
        if(n>=size)continue;
        size_t length=strnlen((const char *)b+n,size-n);
        if(length==size-n || !pc_jf_pe_access(&image->metadata,n,length+1,1) ||
           strcmp((const char *)b+n,name))continue;
        unsigned ordinal=read16(b+ordinals+i*2);
        if(ordinal>=function_count)return 0;
        uint32_t result=read32(b+functions+ordinal*4);
        if(result>=rva && (uint64_t)result<(uint64_t)rva+span)return 0; // Forwarder, not code/data.
        return pc_jf_pe_access(&image->metadata,result,bytes,permissions) ? result : 0;
    }
    return 0;
}
static int beneath(const char *root,const char *path) {
    if(!root || !path)return 0;
    if(!strcmp(root,"/"))return path[0]=='/';
    size_t n=strlen(root);
    return !strncmp(root,path,n) && (!path[n] || path[n]=='/');
}
static char *combined_relative(const char *wine,const char *game,const char *exe) {
    if(!beneath(wine,game) || !relative_valid(exe))return NULL;
    const char *prefix="";
    if(strcmp(wine,game))prefix=game+strlen(wine)+(!strcmp(wine,"/") ? 0 : 1);
    size_t a=strlen(prefix),b=strlen(exe);
    if(a+b+2>=PATH_MAX)return NULL;
    char *result=malloc(a+b+2);
    if(result)snprintf(result,a+b+2,"%s%s%s",prefix,a ? "/" : "",exe);
    return result;
}
static uint16_t *utf16(const char *s,size_t *chars) {
    size_t bytes=strlen(s),n=0;
    if(bytes>8192)return NULL;
    uint16_t *result=calloc(bytes+1,sizeof(*result));
    if(!result)return NULL;
    for(size_t i=0;i<bytes;) {
        uint32_t c=(unsigned char)s[i++],minimum=0;unsigned continuation=0;
        if(c<0x80) { if(!c)goto bad; }
        else if(c>=0xc2 && c<=0xdf) { c&=31;continuation=1;minimum=0x80; }
        else if(c>=0xe0 && c<=0xef) { c&=15;continuation=2;minimum=0x800; }
        else if(c>=0xf0 && c<=0xf4) { c&=7;continuation=3;minimum=0x10000; }
        else goto bad;
        if(continuation>bytes-i)goto bad;
        for(unsigned j=0;j<continuation;j++) {
            unsigned char next=(unsigned char)s[i++];
            if((next&0xc0)!=0x80)goto bad;
            c=(c<<6)|(next&63);
        }
        if(c<minimum || c>0x10ffff || (c>=0xd800 && c<=0xdfff))goto bad;
        if(c>0xffff) { c-=0x10000;result[n++]=(uint16_t)(0xd800+(c>>10));result[n++]=(uint16_t)(0xdc00+(c&1023)); }
        else result[n++]=(uint16_t)c;
        if(n>2048)goto bad;
    }
    *chars=n;return result;
bad:
    free(result);return NULL;
}
static void json_string(FILE *f,const char *s) {
    if(!s) { fputs("null",f);return; }
    fputc('"',f);
    for(const unsigned char *p=(const unsigned char *)s;*p;p++) {
        if(*p=='"' || *p=='\\') { fputc('\\',f);fputc(*p,f); }
        else if(*p<32 || *p==127)fprintf(f,"\\u%04x",*p);
        else fputc(*p,f);
    }
    fputc('"',f);
}
static void json_key(FILE *f,const char *key) { fputs(",\n  ",f);json_string(f,key);fputc(':',f); }
static void json_number(FILE *f,const char *key,uint64_t value) { json_key(f,key);fprintf(f,"%llu",(unsigned long long)value); }
static void json_text(FILE *f,const char *key,const char *value) { json_key(f,key);json_string(f,value); }
// Reports are outside input roots. Do not truncate symlinks or hardlinked inputs.
static FILE *open_output(const char *path,const char *wine,const char *nls,const char *game) {
    char *copy=strdup(path),*parent=NULL;
    if(!copy)return NULL;
    char *slash=strrchr(copy,'/');
    const char *leaf=slash ? slash+1 : copy;
    if(!*leaf || !strcmp(leaf,".") || !strcmp(leaf,"..")) { free(copy);return NULL; }
    if(slash) { if(slash==copy)parent=realpath("/",NULL);else { *slash=0;parent=realpath(copy,NULL);*slash='/'; } }
    else parent=realpath(".",NULL);
    if(!parent || beneath(wine,parent) || beneath(nls,parent) || beneath(game,parent)) { free(parent);free(copy);return NULL; }
    int fd=open(path,O_WRONLY|O_CREAT|O_NOFOLLOW|O_CLOEXEC,0600);struct stat st;
    free(parent);free(copy);
    if(fd<0)return NULL;
    if(fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_nlink!=1 || ftruncate(fd,0)) { close(fd);return NULL; }
    FILE *f=fdopen(fd,"w");if(!f)close(fd);return f;
}
static int write_report(FILE *f,const Probe *p) {
    if(fseek(f,0,SEEK_SET))return 0;
    fputs("{\n  \"schemaVersion\":1",f);
    json_text(f,"scope","Original unchanged Windows executable through AMD64 Wine normal loader; initial startup only");
    json_text(f,"engine",PC_JF_GTA_ENGINE_NAME);
    json_text(f,"phase",p->phase);json_text(f,"setupError",p->setup_error);
    json_number(f,"harnessExitCode",(uint64_t)p->code);
    json_text(f,"wineCombinedRoot",p->wine_root);json_text(f,"gameRoot",p->game_root);
    json_text(f,"relativeExecutable",p->relative_exe);json_text(f,"guestImagePath",p->guest_path);
    json_key(f,"fixtureExports");fputc('{',f);unsigned fixture_fields=0;
    for(unsigned i=0;i<AUTHORED_EXPORT_COUNT;i++)if(p->fixture_read[i]) {
        const AuthoredExport *field=&authored_exports[i];
        fprintf(f,"%s\"%s\":",fixture_fields++ ? "," : "",field->name);
        if(field->count>1)fputc('[',f);
        for(unsigned j=0;j<field->count;j++) {
            uint64_t v=0;memcpy(&v,p->fixture_values[i]+j*field->bytes,field->bytes);
            fprintf(f,"%s%llu",j ? "," : "",(unsigned long long)v);
        }
        if(field->count>1)fputc(']',f);
    }
    fputc('}',f);
    fputs(",\n  \"passed\":false,\"gameplayVerified\":false,\"gtaVTested\":false,"
          "\"standaloneGta60SecondsQualified\":false,\"offlineDisconnectedTested\":false,"
          "\"physicalIPhoneTested\":false,\"renderedPixelsVerified\":false,"
          "\"fullDirect3DQualified\":false,\"fullWindowsIntegrationQualified\":false,"
          "\"gameFilesModified\":false,\"protectionChangesApplied\":false,"
          "\"lastDecodedInstruction\":null,\"lastDecodedInstructionAvailable\":false",f);
    uint64_t instructions=0;int counting_available=p->process_count!=0;
    for(uint32_t i=0;i<p->process_count;i++) {
        counting_available &= p->process_execution[i].available!=0;
        uint64_t count=p->process_execution[i].retired_instructions;
        instructions=count>UINT64_MAX-instructions ? UINT64_MAX : instructions+count;
    }
    json_key(f,"guestInstructionCount");
    if(counting_available)fprintf(f,"%llu",(unsigned long long)instructions);else fputs("null",f);
    json_key(f,"guestInstructionCountingAvailable");fputs(counting_available ? "true" : "false",f);
    json_text(f,"guestInstructionCountScope","Completed interpreted instructions; completed REP counts once; native hook work and faulting/interrupted instructions excluded");
    json_key(f,"singleReadOnlyFilesystemRoot");fputs(p->separate_game_root ? "false" : "true",f);
    json_text(f,"readOnlyGameDrive",p->separate_game_root ? "D" : "C");
    json_number(f,"guestSliceInstructionBudget",p->slice_instructions);
    json_key(f,"startupAttempted");fputs(p->attempted ? "true" : "false",f);
    json_key(f,"gameEntryReached");
    int gta_entry=!strcmp(p->relative_exe,"GTA5.exe") && p->result.main_entry_started;
    for(uint32_t i=0;i<p->process_count;i++) {
        const uint16_t gta[]={'G','T','A','5','.','e','x','e',0};
        if(!memcmp(p->process_names[i],gta,sizeof(gta)) && p->process_results[i].main_entry_started)gta_entry=1;
    }
    if(p->completed)fputs(gta_entry ? "true" : "false",f);else fputs("null",f);
    json_key(f,"initialImageEntryReached");fputs(p->result.main_entry_started ? "true" : "false",f);
    json_key(f,"nativeMemorySpecializationEnabled");fputs(p->native_memory ? "true" : "false",f);
    json_key(f,"apiBackingUpdatesContract");fputs(PC_JF_GTA_API_BACKING_UPDATES ? "true" : "false",f);
    json_key(f,"nativeOwnedChildSessionEnabled");fputs(PC_JF_GTA_SESSION ? "true" : "false",f);
    json_number(f,"sessionState",p->session_state);json_number(f,"processCount",p->process_count);
    json_key(f,"processes");fputc('[',f);
    for(uint32_t i=0;i<p->process_count;i++) {
        const PCJitFreeResult *child=&p->process_results[i];char name[1024];
        for(size_t j=0;j<1024;j++) { uint16_t c=p->process_names[i][j];name[j]=c<128 ? (char)c : '?'; }
        name[1023]=0;
        if(i)fputc(',',f);
        fprintf(f,"{\"processID\":%u,\"imageName\":",i+1);json_string(f,name);
        fputs(",\"entryFirstObservedMilliseconds\":",f);
        if(p->process_entry_observed_us[i]>=p->began_us && p->process_entry_observed_us[i])
            fprintf(f,"%.3f",(p->process_entry_observed_us[i]-p->began_us)/1000.0);
        else fputs("null",f);
        fprintf(f,",\"stateAtSnapshot\":%u,\"adapterStatus\":%d,\"engineError\":%d,"
            "\"entryReached\":%s,\"returned\":%u,\"returnValue\":%llu,\"lastNtSyscall\":%u,\"lastNtStatus\":%u,"
            "\"imagesMapped\":%u,\"faultPC\":%llu,\"faultAddress\":%llu,\"metalCallsBeforeCleanup\":%u,"
            "\"nativeMemcpyCalls\":%llu,\"nativeMemmoveCalls\":%llu,\"nativeMemsetCalls\":%llu",
            p->process_states[i],child->status,child->engine_error,child->main_entry_started ? "true" : "false",child->returned,
            (unsigned long long)child->return_value,child->last_nt_syscall,child->last_nt_status,child->image_views_mapped,
            (unsigned long long)child->fault_instruction_pointer,(unsigned long long)child->fault_address,
            p->process_metal[i].total_calls,(unsigned long long)p->process_native[i].calls[0],
            (unsigned long long)p->process_native[i].calls[1],(unsigned long long)p->process_native[i].calls[2]);
        fprintf(f,",\"nativeRtlCompareMemoryCalls\":%llu,\"nativeRtlCompareMemoryBytes\":%llu,"
            "\"nativeRtlCompareMemoryUlongCalls\":%llu,\"nativeRtlCompareMemoryUlongBytes\":%llu",
            (unsigned long long)p->process_native[i].calls[3],(unsigned long long)p->process_native[i].bytes[3],
            (unsigned long long)p->process_native[i].calls[4],(unsigned long long)p->process_native[i].bytes[4]);
        fprintf(f,",\"faultInstructionBytesPC\":%llu,\"faultInstructionByteCount\":%u,\"faultInstructionBytes\":",
            (unsigned long long)p->process_fault_byte_addresses[i],p->process_fault_byte_counts[i]);
        if(p->process_fault_byte_counts[i]) {
            fputc('"',f);for(uint32_t j=0;j<p->process_fault_byte_counts[i];j++)fprintf(f,"%02x",p->process_fault_bytes[i][j]);fputc('"',f);
        } else fputs("null",f);
        const PCJitFreeFaultContext *fault_context=&child->fault_context;
        fputs(",\"originalFaultContext\":",f);
        if(fault_context->valid) {
            fprintf(f,"{\"source\":%u,\"sequence\":%u,\"threadID\":%u,\"exceptionCode\":%u,"
                "\"accessType\":%u,\"pc\":%llu,\"address\":%llu,\"registers\":[",
                fault_context->source,fault_context->sequence,fault_context->thread_id,fault_context->exception_code,
                fault_context->access_type,(unsigned long long)fault_context->instruction_pointer,
                (unsigned long long)fault_context->fault_address);
            for(unsigned reg=0;reg<17;reg++) {
                uint64_t value=0;memcpy(&value,fault_context->amd64_context+0x78+8*reg,8);
                fprintf(f,"%s%llu",reg ? "," : "",(unsigned long long)value);
            }
            uint32_t flags=0,mxcsr=0;memcpy(&flags,fault_context->amd64_context+0x44,4);
            memcpy(&mxcsr,fault_context->amd64_context+0x34,4);
            fprintf(f,"],\"flags\":%u,\"mxcsr\":%u,\"instructionBytes\":\"",flags,mxcsr);
            for(unsigned byte=0;byte<fault_context->instruction_byte_count;byte++)fprintf(f,"%02x",fault_context->instruction_bytes[byte]);
            fputs("\",\"registerOrder\":\"RAX,RCX,RDX,RBX,RSP,RBP,RSI,RDI,R8,R9,R10,R11,R12,R13,R14,R15,RIP\"}",f);
        } else fputs("null",f);
        fprintf(f,",\"ntSyscallCalls\":%u,\"unixLibraryCalls\":%u,\"unixUnimplementedCalls\":%u,"
            "\"nativeCallLimit\":%u,\"nativeCallBudgetKind\":%u",
            child->nt_syscall_calls,child->unix_library_calls,child->unix_unimplemented_calls,
            child->native_call_limit,child->native_call_budget_kind);
        fprintf(f,",\"privateMemoryLimitBytes\":%llu,\"peakGuestReservedBytes\":%llu,"
            "\"memoryAllocationFailures\":%u,\"lastAllocationError\":%u,"
            "\"lastFailedAllocationBytes\":%llu,\"reservedBytesAtAllocationFailure\":%llu,"
            "\"lastFailedAllocationBase\":%llu,\"lastFailedAllocationFlags\":%u,\"lastFailedAllocationProtect\":%u",
            (unsigned long long)child->private_memory_limit_bytes,(unsigned long long)child->peak_guest_reserved_bytes,
            child->memory_allocation_failures,child->last_allocation_error,
            (unsigned long long)child->last_failed_allocation_bytes,(unsigned long long)child->reserved_bytes_at_allocation_failure,
            (unsigned long long)child->last_failed_allocation_base,child->last_failed_allocation_flags,child->last_failed_allocation_protect);
        fprintf(f,",\"sharedMappingFailures\":%u,\"lastSharedMappingError\":%u,"
            "\"lastFailedSharedMappingBytes\":%llu,\"sharedReservedBytesAtFailure\":%llu",
            child->shared_mapping_failures,child->last_shared_mapping_error,
            (unsigned long long)child->last_failed_shared_mapping_bytes,
            (unsigned long long)child->shared_reserved_bytes_at_failure);
        fprintf(f,",\"reservationSlotLimit\":%u,\"peakGuestReservationCount\":%u,"
            "\"lastSharedMappingStage\":%u,\"lastSharedReservationCount\":%u,\"sharedReservationSlotFailures\":%u",
            child->reservation_slot_limit,child->peak_guest_reservation_count,child->last_shared_mapping_stage,
            child->last_shared_reservation_count,child->shared_reservation_slot_failures);
        fprintf(f,",\"kernelHandlesCreated\":%u,\"outstandingKernelHandles\":%u,\"threadsCreated\":%u,\"outstandingThreads\":%u",
            child->kernel_handles_created,child->outstanding_kernel_handles,child->threads_created,child->outstanding_threads);
        fprintf(f,",\"threadSlotLimit\":%u,\"threadsExited\":%u",child->thread_slot_limit,child->threads_exited);
        fprintf(f,",\"threadSwitches\":%u,\"threadWaits\":%u",child->thread_context_switches,child->thread_waits);
        fprintf(f,",\"exceptionsDispatched\":%u,\"exceptionsContinued\":%u,\"unhandledExceptions\":%u,\"lastExceptionCode\":%u",
            child->exceptions_dispatched,child->exceptions_continued,child->unhandled_exceptions,child->last_exception_code);
        fprintf(f,",\"shaderObjectCapacity\":%u,\"shaderLiveObjects\":%u,\"shaderPeakObjects\":%u,\"shaderCapacityFailures\":%u,"
            "\"shaderLiveBytes\":%llu,\"shaderPeakBytes\":%llu",
            child->shader_object_capacity,child->shader_live_objects,child->shader_peak_objects,child->shader_capacity_failures,
            (unsigned long long)child->shader_live_bytes,(unsigned long long)child->shader_peak_bytes);
        fprintf(f,",\"fileOpens\":%u,\"fileBytesRead\":%llu,\"outstandingFileHandles\":%u",
            child->file_opens,(unsigned long long)child->file_bytes_read,child->outstanding_file_handles);
        const PCJitFreeMetalStats *graphics=&p->process_metal[i];
        fprintf(f,",\"metalBufferCreates\":%u,\"metalBufferUploads\":%u,\"metalBufferLiveBytes\":%llu,\"metalBufferUploadedBytes\":%llu",
            graphics->buffer_create_calls,graphics->buffer_upload_calls,
            (unsigned long long)graphics->buffer_data_bytes,(unsigned long long)graphics->buffer_uploaded_bytes);
        fprintf(f,",\"metalHandleCapacity\":%u,\"metalLiveHandles\":%u,\"metalPeakHandles\":%u,\"metalHandleCapacityFailures\":%u,\"metalRegistryStorageBytes\":%llu",
            graphics->handle_capacity,graphics->live_handles,graphics->peak_handles,graphics->handle_capacity_failures,
            (unsigned long long)graphics->registry_storage_bytes);
        fprintf(f,",\"metalReferenceLimit\":%u,\"metalReferenceLimitFailures\":%u",
            graphics->reference_limit,graphics->reference_limit_failures);
        fprintf(f,",\"metalWindowSurfacesCreated\":%u,\"metalWindowSurfacesDetached\":%u,\"metalLayerPropertyCalls\":%u",
            graphics->window_surface_create_calls,graphics->window_surface_detach_calls,graphics->layer_property_calls);
        fprintf(f,",\"metalPoolsCreated\":%u,\"metalPoolsDrained\":%u,\"metalDrawableCalls\":%u,\"metalDrawableNilCalls\":%u,\"metalPresentCalls\":%u,\"metalUnpresentedDrawablesDrained\":%u",
            graphics->pools_created,graphics->pools_drained,graphics->drawable_calls,graphics->drawable_nil_calls,
            graphics->present_calls,graphics->unpresented_drawables_drained);
        fprintf(f,",\"metalNativeCalls\":%u,\"metalUnsupportedCalls\":%u,\"metalRejectedHandles\":%u,\"metalRejectedPointers\":%u,"
            "\"metalProviderFailures\":%u,\"metalQueuesCreated\":%u,\"metalLibrariesCreated\":%u,\"metalFunctionsCreated\":%u,"
            "\"metalRenderPipelinesCreated\":%u,\"metalComputePipelinesCreated\":%u",
            graphics->native_calls,graphics->rejected_codes,graphics->rejected_handles,graphics->rejected_pointers,
            graphics->provider_failures,graphics->queue_create_calls,graphics->library_create_calls,graphics->function_create_calls,
            graphics->render_pipeline_create_calls,graphics->compute_pipeline_create_calls);
        fprintf(f,",\"metalRenderEncodersCreated\":%u,\"metalRenderCommandBatches\":%u,"
            "\"metalBlitEncodersCreated\":%u,\"metalBlitCommandBatches\":%u,\"metalCommandBuffersCommitted\":%u",
            graphics->render_encoder_calls,graphics->render_command_batches,
            graphics->blit_encoder_calls,graphics->blit_command_batches,graphics->commit_calls);
        fprintf(f,",\"metalWaitEventsEncoded\":%u",graphics->wait_event_calls);
        fprintf(f,",\"metalLastCommandBufferStatus\":%u,\"metalCommandBufferStatusCalls\":%u",
            graphics->last_command_buffer_status,graphics->status_calls);
#ifdef PC_JF_WINSOCK
        fprintf(f,",\"winsockCalls\":%u,\"nativeWinsockCalls\":%u,\"winsockUnsupportedCalls\":%u",
            p->process_winsock[i].calls,p->process_winsock[i].native_calls,p->process_winsock[i].unsupported_calls);
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
        fprintf(f,",\"openglCalls\":%u,\"nativeOpenGLCalls\":%u,\"openglUnsupportedCalls\":%u",
            p->process_opengl[i].calls,p->process_opengl[i].native_calls,p->process_opengl[i].unsupported_calls);
#endif
#ifdef PC_JF_CRYPT32
        fprintf(f,",\"crypt32Calls\":%u,\"nativeCrypt32Calls\":%u,\"crypt32UnsupportedCalls\":%u",
            p->process_crypt32[i].calls,p->process_crypt32[i].native_calls,p->process_crypt32[i].unsupported_calls);
#endif
#ifdef PC_BLINK_OPCODE_HISTOGRAM
        {   // Top 48 entries: [index, count]; index>=2048 is the single-instruction path.
            uint64_t taken[48]={0};unsigned chosen[48];unsigned n=0;
            for(unsigned k=0;k<PC_BLINK_OPCODE_HISTOGRAM_ENTRIES;k++) {
                uint64_t c=process_opcodes[i][k];if(!c)continue;
                unsigned at;
                if(n<48)at=n++;
                else { if(c<=taken[47])continue;at=47; }
                while(at && taken[at-1]<c) { taken[at]=taken[at-1];chosen[at]=chosen[at-1];at--; }
                taken[at]=c;chosen[at]=k;
            }
            fputs(",\"threadInstructions\":[",f);
            for(uint32_t k=0;k<thread_counts[i];k++)fprintf(f,"%s[%u,%llu]",k ? "," : "",thread_ids[i][k],(unsigned long long)thread_retired[i][k]);
            fputc(']',f);
            fputs(",\"genericOpcodes\":[",f);
            for(unsigned k=0;k<n;k++)fprintf(f,"%s[%u,%llu]",k ? "," : "",chosen[k],(unsigned long long)taken[k]);
            fputc(']',f);
            fputs(",\"ipBuckets\":[",f);   // [RIP>>16, retired 1024-instruction chunks]
            for(unsigned k=0,first=1;k<PC_BLINK_IP_HISTOGRAM_ENTRIES;k++) {
                if(!process_ip_counts[i][k])continue;
                fprintf(f,"%s[%u,%llu]",first ? "" : ",",process_ip_buckets[i][k],(unsigned long long)process_ip_counts[i][k]);first=0;
            }
            fputc(']',f);
        }
#endif
        const PCJitFreeExecutionSnapshot *execution=&p->process_execution[i];
        fprintf(f,",\"backingIdlePublicationsSkipped\":%llu",(unsigned long long)execution->backing_idle_publications_skipped);
        fprintf(f,",\"directBackingPagesMapped\":%llu,\"directBackingPagesDetached\":%llu",
            (unsigned long long)execution->direct_backing_pages_mapped,(unsigned long long)execution->direct_backing_pages_detached);
        fprintf(f,",\"executionCountersAvailable\":%s,\"retiredInstructions\":%llu,\"interpreterRuns\":%llu,"
            "\"backingBoundaries\":%llu,\"backingBytesPublished\":%llu,\"backingMicroseconds\":%llu,\"blockDispatchAttempts\":%llu,\"integerDispatchInstructions\":%llu,"
            "\"aotDispatchInstructions\":%llu,\"aotDispatchBlocks\":%llu,\"frameCopyInstructions\":%llu,\"frameCopyBlocks\":%llu,"
            "\"frameCopyCandidates\":%llu,\"frameCopyFrameAliasRejections\":%llu,\"frameCopyControlAliasInstructions\":%llu,"
            "\"memorySearchInstructions\":%llu,\"memorySearchBlocks\":%llu,\"memorySearchCandidates\":%llu,"
            "\"pauseInstructions\":%llu,\"pauseYields\":%llu,\"budgetExhaustedRuns\":%llu",
            execution->available ? "true" : "false",(unsigned long long)execution->retired_instructions,
            (unsigned long long)execution->run_calls,(unsigned long long)execution->backing_boundary_calls,
            (unsigned long long)execution->backing_bytes_published,(unsigned long long)execution->backing_microseconds,
            (unsigned long long)execution->block_dispatch_attempts,(unsigned long long)execution->integer_dispatch_instructions,
            (unsigned long long)execution->aot_dispatch_instructions,(unsigned long long)execution->aot_dispatch_blocks,
            (unsigned long long)execution->frame_copy_instructions,(unsigned long long)execution->frame_copy_blocks,
            (unsigned long long)execution->frame_copy_candidates,(unsigned long long)execution->frame_copy_frame_alias_rejections,
            (unsigned long long)execution->frame_copy_control_alias_instructions,
            (unsigned long long)execution->memory_search_instructions,(unsigned long long)execution->memory_search_blocks,
            (unsigned long long)execution->memory_search_candidates,
            (unsigned long long)execution->pause_instructions,(unsigned long long)execution->pause_yields,
            (unsigned long long)execution->budget_exhausted_runs);
        fprintf(f,",\"repChunkCalls\":%llu,\"repChunkBytes\":%llu",
            (unsigned long long)execution->rep_chunk_calls,(unsigned long long)execution->rep_chunk_bytes);
        fprintf(f,",\"cpuidLeaf1Calls\":%llu,\"cpuidCacheLineBytes\":%llu",
            (unsigned long long)execution->cpuid_leaf1_calls,(unsigned long long)execution->cpuid_cache_line_bytes);
        fprintf(f,",\"operandPageMisses\":%llu,\"pageCacheInvalidations\":%llu,\"chainedBlocks\":%llu",
            (unsigned long long)execution->operand_page_misses,(unsigned long long)execution->page_cache_invalidations,
            (unsigned long long)execution->chained_blocks);
        fputc('}',f);
    }
    fputc(']',f);
#ifdef PC_BLINK_OPCODE_HISTOGRAM
    {   const PCJitFreeImageRecord *images=NULL;unsigned image_count=pc_jf_image_records(&images);
        fputs(",\"imageMap\":[",f);
        for(unsigned k=0;k<image_count;k++)fprintf(f,"%s[\"%s\",%llu,%llu]",k ? "," : "",images[k].name,
            (unsigned long long)images[k].base,(unsigned long long)images[k].size);
        fputc(']',f);
    }
#endif
    for(unsigned i=0;i<PC_JF_NATIVE_MEMORY_OPERATIONS;i++) {
        static const char *calls[]={"nativeMemcpyCalls","nativeMemmoveCalls","nativeMemsetCalls",
            "nativeRtlCompareMemoryCalls","nativeRtlCompareMemoryUlongCalls"};
        static const char *bytes[]={"nativeMemcpyBytes","nativeMemmoveBytes","nativeMemsetBytes",
            "nativeRtlCompareMemoryBytes","nativeRtlCompareMemoryUlongBytes"};
        json_number(f,calls[i],p->native_stats.calls[i]);json_number(f,bytes[i],p->native_stats.bytes[i]);
    }
    json_number(f,"nativeMemoryFallbacks",p->native_stats.fallbacks);
    json_number(f,"nativeMemoryFailures",p->native_stats.failures);
    json_number(f,"guestExecutionTimeoutMilliseconds",p->timeout_ms);
    json_number(f,"nativeCallLimitPerCategoryPerProcess",PC_JF_GTA_NATIVE_CALL_LIMIT);
    json_number(f,"threadSlotLimitPerProcess",PC_JF_THREAD_LIMIT);
    json_number(f,"extendedDiagnostic",p->timeout_ms>60000);
    struct rusage native_usage;
    if(!getrusage(RUSAGE_SELF,&native_usage)) {
        json_number(f,"nativeAppUserMicroseconds",(uint64_t)native_usage.ru_utime.tv_sec*1000000+(uint64_t)native_usage.ru_utime.tv_usec);
        json_number(f,"nativeAppSystemMicroseconds",(uint64_t)native_usage.ru_stime.tv_sec*1000000+(uint64_t)native_usage.ru_stime.tv_usec);
    json_text(f,"nativeCPUUsageScope","Cumulative whole-app CPU, including UI; compare deltas between runtime snapshots");
    }
#ifdef PC_JF_NATIVE_OBJECT_CACHE
    PCJitFreeNativeObjectCacheStats function_cache,pipeline_cache;
    uint64_t function_us=0,pipeline_us=0;
    pc_jf_metal_ios_cache_stats(&function_cache,&pipeline_cache,&function_us,&pipeline_us);
    json_number(f,"nativeFunctionCacheHits",function_cache.hits);
    json_number(f,"nativeFunctionCacheMisses",function_cache.misses);
    json_number(f,"nativePipelineCacheHits",pipeline_cache.hits);
    json_number(f,"nativePipelineCacheMisses",pipeline_cache.misses);
    json_number(f,"nativeFunctionFactoryMicroseconds",function_us);
    json_number(f,"nativePipelineFactoryMicroseconds",pipeline_us);
#endif
    json_text(f,"deadlineScope","Cooperative guest deadline; an outer supervisor must bound a blocking native call");
    json_text(f,"faultModuleScope","Only initial main and NTDLL identities are available; dynamic modules remain unknown");
    json_text(f,"inputIdentityScope","Read-only source files mapped unchanged; exact file hashes belong in the build/run manifest");
#ifdef PC_JF_QUIET_RUNTIME
    json_number(f,"quietRuntime",1);
    json_text(f,"traceScope","Essential stderr journal; no per-call trace or periodic stack/CPU profiling; native HALLOW permits one bounded stall and one terminal thread snapshot");
#else
    json_number(f,"quietRuntime",0);
    json_text(f,"traceScope","stderr is captured in report.nttrace; compile bridge with PC_JF_NT_TRACE and filesystem with PC_JF_FILE_TRACE");
#endif
    json_number(f,"ntdllPEStatus",p->pe_status[0]);json_number(f,"mainPEStatus",p->pe_status[1]);
    json_number(f,"loaderEntryPC",p->loader_pc);json_number(f,"mainEntryPC",p->main_entry_pc);
    json_key(f,"executionMilliseconds");
    if(p->completed && p->run_ended_us>=p->run_began_us)fprintf(f,"%.3f",(p->run_ended_us-p->run_began_us)/1000.0);else fputs("null",f);
    json_key(f,"totalDiagnosticMilliseconds");uint64_t now=monotonic_us();
    if(now && p->began_us && now>=p->began_us)fprintf(f,"%.3f",(now-p->began_us)/1000.0);else fputs("null",f);
    json_key(f,"adapterStatus");if(p->completed)fprintf(f,"%d",p->result.status);else fputs("null",f);
    json_key(f,"engineError");if(p->completed)fprintf(f,"%d",p->result.engine_error);else fputs("null",f);
    json_text(f,"engineErrorDescription",p->completed ? uc_strerror((uc_err)p->result.engine_error) : NULL);
    const PCJitFreeResult *r=&p->result;
    json_number(f,"nativeCallLimit",r->native_call_limit);json_number(f,"nativeCallBudgetKind",r->native_call_budget_kind);
    json_number(f,"returned",r->returned);json_number(f,"returnValue",r->return_value);
    json_number(f,"faultInstructionPointer",r->fault_instruction_pointer);json_number(f,"faultAddress",r->fault_address);
    json_number(f,"faultAccessType",r->fault_access_type);
    json_number(f,"exceptionsDispatched",r->exceptions_dispatched);json_number(f,"exceptionsContinued",r->exceptions_continued);
    json_number(f,"unhandledExceptions",r->unhandled_exceptions);json_number(f,"lastExceptionCode",r->last_exception_code);
    const char *fault_name=NULL;uint64_t fault_rva=0;const PCJitFreePEImage *fault_image=NULL;
    for(unsigned i=0;i<2;i++)if(p->images[i]) {
        uint64_t base=p->images[i]->metadata.preferred_base;
        if(r->fault_instruction_pointer>=base && r->fault_instruction_pointer-base<p->images[i]->metadata.size) {
            fault_name=i ? strrchr(p->relative_exe,'/') : NULL;
            fault_name=i ? (fault_name ? fault_name+1 : p->relative_exe) : "ntdll.dll";
            fault_rva=r->fault_instruction_pointer-base;fault_image=p->images[i];break;
        }
    }
    json_text(f,"faultModule",fault_name);json_key(f,"faultModuleRVA");
    if(fault_image)fprintf(f,"%llu",(unsigned long long)fault_rva);else fputs("null",f);
    char instruction_bytes[31]={0};unsigned captured=0;
    if(fault_image)for(unsigned i=0;i<15;i++) {
        if(!pc_jf_pe_access(&fault_image->metadata,fault_rva+i,1,5))break;
        snprintf(instruction_bytes+2*i,3,"%02x",fault_image->bytes[fault_rva+i]);captured++;
    }
    json_text(f,"faultInstructionBytes",captured ? instruction_bytes : NULL);
    json_text(f,"faultInstructionBytesSource",captured ? "Initial image backing snapshot after guest run; not a decoded instruction claim" : NULL);
#define RESULT_COUNT(key,field) json_number(f,key,r->field)
    RESULT_COUNT("ntCalls",nt_syscall_calls);RESULT_COUNT("ntUnimplementedCalls",nt_unimplemented_calls);
    RESULT_COUNT("lastNtSyscall",last_nt_syscall);RESULT_COUNT("lastNtStatus",last_nt_status);
    RESULT_COUNT("imagesMapped",image_views_mapped);RESULT_COUNT("mappedModules",mapped_modules);
    RESULT_COUNT("dllAttachCalls",dll_attach_calls);RESULT_COUNT("dllDetachCalls",dll_detach_calls);
    RESULT_COUNT("failedModuleIndex",failed_module);RESULT_COUNT("unixCalls",unix_library_calls);
    RESULT_COUNT("unixUnimplementedCalls",unix_unimplemented_calls);RESULT_COUNT("fileCalls",file_api_calls);
    RESULT_COUNT("fileOpens",file_opens);RESULT_COUNT("fileBytesRead",file_bytes_read);
    RESULT_COUNT("sectionBytesLoaded",section_bytes_loaded);RESULT_COUNT("peakGuestReservedBytes",peak_guest_reserved_bytes);
    RESULT_COUNT("anonymousSectionsCreated",anonymous_sections_created);
    RESULT_COUNT("anonymousViewsMapped",anonymous_views_mapped);RESULT_COUNT("anonymousViewsUnmapped",anonymous_views_unmapped);
    RESULT_COUNT("outstandingAnonymousSectionHandles",outstanding_anonymous_section_handles);
    RESULT_COUNT("outstandingAnonymousSectionViews",outstanding_anonymous_section_views);
    RESULT_COUNT("peakGuestMappedBytes",peak_guest_mapped_bytes);RESULT_COUNT("outstandingFileHandles",outstanding_file_handles);
    RESULT_COUNT("threadsCreated",threads_created);RESULT_COUNT("threadSwitches",thread_context_switches);
    RESULT_COUNT("outstandingThreads",outstanding_threads);RESULT_COUNT("userKernelCalls",user_kernel_calls);
    RESULT_COUNT("userCallbacksCompleted",user_callbacks_completed);
#undef RESULT_COUNT
#define METAL_COUNT(key,field) json_number(f,key,p->metal_stats.field)
    METAL_COUNT("metalNativeCalls",native_calls);METAL_COUNT("metalUnsupportedCalls",rejected_codes);
    METAL_COUNT("metalRejectedHandles",rejected_handles);METAL_COUNT("metalRejectedPointers",rejected_pointers);
    METAL_COUNT("metalProviderFailures",provider_failures);METAL_COUNT("metalReferencesAfterCleanup",native_references);
    METAL_COUNT("metalCleanupFailures",cleanup_failures);METAL_COUNT("metalQueuesCreated",queue_create_calls);
    METAL_COUNT("metalLibrariesCreated",library_create_calls);METAL_COUNT("metalFunctionsCreated",function_create_calls);
    METAL_COUNT("metalComputePipelinesCreated",compute_pipeline_create_calls);
    METAL_COUNT("metalRenderPipelinesCreated",render_pipeline_create_calls);
    METAL_COUNT("metalDepthStencilStatesCreated",depth_stencil_create_calls);
#undef METAL_COUNT
    fputs("\n}\n",f);
    long end=ftell(f);
    return !ferror(f) && end>=0 && !fflush(f) && !ftruncate(fileno(f),(off_t)end);
}

// Preserve actual owned-process progress even if the outer supervisor must
// stop a blocked native call. Entry observation is separate from presentation:
// it never qualifies the GTA loading screen or makes a running report pass.
static void snapshot_session(Probe *p,PCJitFreeSession *session) {
    p->session_state=pc_jf_session_state(session);
    p->process_count=pc_jf_session_process_count(session);
    for(uint32_t i=0;i<p->process_count;i++) {
        PCJitFreeProcess *owner=pc_jf_session_process(session,i+1);size_t chars=0;
        p->process_states[i]=pc_jf_process_state(owner);
        p->process_results[i]=*pc_jf_session_result(session,i+1);
        uint64_t fault=p->process_results[i].fault_instruction_pointer;
        if(fault && (fault!=p->process_fault_byte_addresses[i] || !p->process_fault_byte_counts[i])) {
            p->process_fault_byte_addresses[i]=fault;
            p->process_fault_byte_counts[i]=0;
            for(uint32_t j=0;j<16 && fault<=UINT64_MAX-j;j++) {
                if(pc_jf_process_read(owner,fault+j,p->process_fault_bytes[i]+j,1))break;
                p->process_fault_byte_counts[i]++;
            }
        }
        pc_jf_process_execution_snapshot(owner,&p->process_execution[i]);
        pc_jf_process_metal_stats(owner,&p->process_metal[i]);
#ifdef PC_BLINK_OPCODE_HISTOGRAM
        (void)pc_jf_process_opcode_histogram(owner,process_opcodes[i]);
        (void)pc_jf_process_ip_histogram(owner,process_ip_buckets[i],process_ip_counts[i]);
        thread_counts[i]=0;
        for(uint32_t j=0;j<128;j++) {
            PCJitFreeThreadSnapshot t;
            if(pc_jf_process_thread_snapshot(owner,j,&t))break;
            thread_ids[i][j]=t.thread_id;thread_retired[i][j]=t.retired_instructions;thread_counts[i]=j+1;
        }
#endif
        pc_jf_process_image_name(owner,p->process_names[i],1024,&chars);
        if(i==0 && (!strcmp(p->relative_exe,"present-main.exe") || !strcmp(p->relative_exe,"memory-status.exe"))) {
            for(unsigned j=0;j<AUTHORED_EXPORT_COUNT;j++) {
                const AuthoredExport *field=&authored_exports[j];size_t bytes=field->bytes*field->count;
                uint32_t rva=exported(p->images[1],field->name,1,bytes);
                if(rva && !pc_jf_process_read(owner,p->images[1]->metadata.preferred_base+rva,p->fixture_values[j],bytes))
                    p->fixture_read[j]=1;
            }
        }
        if(p->process_results[i].main_entry_started && !p->process_entry_observed_us[i]) {
            p->process_entry_observed_us[i]=monotonic_us();
            fprintf(stderr,"session mainEntry processID=%u elapsedMs=%.3f\n",i+1,
                (p->process_entry_observed_us[i]-p->began_us)/1000.0);
        }
#if !defined(PC_JF_QUIET_RUNTIME) || defined(PC_JSNOW_NATIVE_MAIN)
#ifdef PC_JF_QUIET_RUNTIME
        // At most one stall and one terminal snapshot, between serialized
        // guest slices. No OS thread suspension or periodic stack sampling.
        uint64_t diagnostic_now=monotonic_us();
        uint32_t presents=p->process_metal[i].present_calls;
        if(!p->process_present_change_us[i] || presents!=p->process_last_present_calls[i]) {
            p->process_last_present_calls[i]=presents;
            p->process_present_change_us[i]=diagnostic_now;
        }
        int terminal=p->process_states[i]>=PC_JF_PROCESS_EXITED && !p->process_terminal_threads_logged[i];
        int stalled=presents && diagnostic_now>=p->process_present_change_us[i] &&
            diagnostic_now-p->process_present_change_us[i]>=30000000 && !p->process_stall_threads_logged[i];
        if(terminal || stalled) {
            if(terminal)p->process_terminal_threads_logged[i]=1;
            else p->process_stall_threads_logged[i]=1;
            fprintf(stderr,"session boundedThreadSnapshot processID=%u reason=%s presentCalls=%u\n",
                i+1,terminal ? "terminal" : "no-new-presentation-30s",presents);
            if(terminal && p->process_results[i].engine_error && fault) {
                uint8_t window[384];uint64_t base=fault>=256 ? fault-256 : fault;
                size_t bytes=sizeof(window);
                if(pc_jf_process_read(owner,base,window,bytes)) {
                    base=fault;bytes=64;
                    if(pc_jf_process_read(owner,base,window,bytes))bytes=0;
                }
                if(bytes) {
                    fprintf(stderr,"[native-execution-code] processID=%u pc=%llx base=%llx error=%d bytes=",
                        i+1,(unsigned long long)fault,(unsigned long long)base,p->process_results[i].engine_error);
                    for(size_t k=0;k<bytes;k++)fprintf(stderr,"%02x",window[k]);
                    fputc('\n',stderr);
                }
            }
#endif
        PCJitFreeThreadSnapshot thread;
        for(uint32_t j=0;j<PC_JF_THREAD_LIMIT;j++) {
            if(pc_jf_process_thread_snapshot(owner,j,&thread))break;
            fprintf(stderr,"session thread processID=%u threadID=%u state=%u waiting=%u exited=%u suspended=%u pc=%llx sp=%llx rcx=%llx rbp=%llx rax=%llx rdx=%llx elapsedMs=%.3f\n",
                i+1,thread.thread_id,thread.process_state,thread.waiting,thread.exited,thread.suspend_count,
                (unsigned long long)thread.instruction_pointer,(unsigned long long)thread.stack_pointer,
                (unsigned long long)thread.repeat_count,(unsigned long long)thread.base_pointer,
                (unsigned long long)thread.accumulator,(unsigned long long)thread.data_register,(monotonic_us()-p->began_us)/1000.0);
            if(!thread.exited) {
                uint64_t now=monotonic_us();
                fprintf(stderr,"session dependency processID=%u threadID=%u entry=%llx ntCalls=%llu lastNt=%x waitCount=%u waitAll=%u delay=%u alert=%u pending=%u alertAddress=%llx remainingUs=%llu objects=",
                    i+1,thread.thread_id,(unsigned long long)thread.entry_point,
                    (unsigned long long)thread.nt_syscall_calls,thread.last_nt_syscall,thread.wait_count,
                    thread.wait_all,thread.delay_only,thread.alert_waiting,thread.alert_pending,
                    (unsigned long long)thread.alert_address,
                    (unsigned long long)(thread.wait_deadline_us==UINT64_MAX ? UINT64_MAX :
                        thread.wait_deadline_us>now ? thread.wait_deadline_us-now : 0));
                for(unsigned k=0;k<thread.wait_count;k++) {
                    const PCJitFreeWaitObjectSnapshot *o=&thread.wait_objects[k];
                    fprintf(stderr,"[%u:%u/%u,open=%u,pid=%u,tid=%u,owner=%u,recursion=%u,abandoned=%u]",o->type,o->value,o->maximum,
                        o->handle_open,o->target_process_id,o->target_thread_id,
                        o->owner_thread_id,o->recursion,o->abandoned);
                }
                // Raw guest stack words are evidence, not an unwound call stack.
                // Bounded checked reads never dereference a guest pointer natively.
                fputs(" stack=",stderr);
                for(unsigned k=0;k<16 && thread.stack_pointer<=UINT64_MAX-8*k;k++) {
                    uint64_t word=0;
                    if(pc_jf_process_read(owner,thread.stack_pointer+8*k,&word,sizeof(word)))break;
                    fprintf(stderr,"%s%llx",k ? "," : "",(unsigned long long)word);
                }
                fputc('\n',stderr);
                // The original executable may unpack code. Inspect only checked
                // bytes from the saved runnable PC, not the on-disk image.
                if(!thread.waiting && !thread.suspend_count) {
                    uint8_t code[384];size_t count=0;
                    uint64_t base=thread.instruction_pointer>=128 ? thread.instruction_pointer-128 : thread.instruction_pointer;
                    if(pc_jf_process_read(owner,base,code,sizeof(code))) {
                        base=thread.instruction_pointer;
                        while(count<128 && base<=UINT64_MAX-count &&
                              !pc_jf_process_read(owner,base+count,code+count,1))count++;
                    } else count=sizeof(code);
                    if(count) {
                        fprintf(stderr,"[native-runnable-code] processID=%u threadID=%u pc=%llx base=%llx bytes=",
                            i+1,thread.thread_id,(unsigned long long)thread.instruction_pointer,(unsigned long long)base);
                        for(size_t k=0;k<count;k++)fprintf(stderr,"%02x",code[k]);
                        fputc('\n',stderr);
                    }
                }
            }
        }
#ifdef PC_JF_QUIET_RUNTIME
        }
#endif
#endif
        pc_jf_process_native_memory_stats(owner,&p->process_native[i]);
#ifdef PC_JF_WINSOCK
        pc_jf_process_winsock_stats(owner,&p->process_winsock[i]);
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
        pc_jf_process_opengl_stats(owner,&p->process_opengl[i]);
#endif
#ifdef PC_JF_CRYPT32
        pc_jf_process_crypt32_stats(owner,&p->process_crypt32[i]);
#endif
    }
}

int main(int argc,char **argv) {
    if(argc<6 || argc>9 || (argc==9 && strcmp(argv[8],"split-roots"))) {
        fprintf(stderr,"usage: %s WINE_ROOT NLS_ROOT GAME_ROOT RELATIVE_EXE REPORT_JSON [DIAGNOSTIC_TIMEOUT_MS_1_TO_180000 [SLICE_INSTRUCTIONS_1_TO_10000000 [split-roots]]]\n",argv[0]);
        return 2;
    }
    Probe p={.phase="setupFailure",.timeout_ms=60000,.slice_instructions=20000,.separate_game_root=argc==9,
        .relative_exe=argv[4],.began_us=monotonic_us()};
    int root=-1,game_fd=-1,nls_fd=-1,metal_fd=-1,saved_stderr=-1;
    FILE *output=NULL,*journal=NULL;PCJitFreeMetalBridge *metal=NULL;
    PCJitFreeSession *session=NULL;PCJitFreeProcess *parent=NULL;
#ifdef PC_JF_WINSOCK
    PCJitFreeWinsockBridge *winsock=NULL;int winsock_fd=-1;
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    PCJitFreeOpenGLLifecycle *opengl=NULL;int opengl_fd=-1;
#endif
#ifdef PC_JF_CRYPT32
    PCJitFreeCrypt32Bridge *crypt32=NULL;int crypt32_fd=-1;
#endif
    char *wine_path=realpath(argv[1],NULL),*nls_path=realpath(argv[2],NULL),*game_path=realpath(argv[3],NULL);
    char *relative=NULL,*guest=NULL,*directory=NULL,*command=NULL,*trace_path=NULL;
    uint16_t *path16=NULL,*directory16=NULL,*command16=NULL;
    uint8_t *schema=NULL;size_t schema_bytes=0;PCJitFreeNlsData nls[7]={0};
    p.wine_root=wine_path ? wine_path : argv[1];p.game_root=game_path ? game_path : argv[3];
    output=open_output(argv[5],wine_path,nls_path,game_path);
    if(!output) { fprintf(stderr,"Cannot create a separate regular report outside the read-only input roots\n");p.code=8;goto cleanup; }
    if(argc>=7) {
        char *end=NULL;errno=0;unsigned long n=strtoul(argv[6],&end,10);
        if(errno || !*argv[6] || *end || n<1 || n>PC_JF_MAX_SESSION_MS) { p.code=2;p.setup_error="INVALID_EXECUTION_DEADLINE";goto cleanup; }
        p.timeout_ms=(uint32_t)n;
    }
    if(argc>=8) {
        char *end=NULL;errno=0;unsigned long n=strtoul(argv[7],&end,10);
        if(errno || !*argv[7] || *end || n<1 || n>PC_JF_PROCESS_MAX_SLICE_INSTRUCTIONS) { p.code=2;p.setup_error="INVALID_SLICE_INSTRUCTION_BUDGET";goto cleanup; }
        p.slice_instructions=(uint32_t)n;
    }
    if(!wine_path || !nls_path || !game_path || !relative_valid(argv[4])) {
        p.code=3;p.setup_error="INVALID_ROOT_OR_RELATIVE_EXECUTABLE";goto cleanup;
    }
    if(!p.separate_game_root && !beneath(wine_path,game_path)) {
        p.code=3;p.setup_error="MULTIPLE_FILESYSTEM_ROOTS_UNSUPPORTED: stage unchanged Wine and game files under one read-only combined root";goto cleanup;
    }
    relative=p.separate_game_root ? strdup(argv[4]) : combined_relative(wine_path,game_path,argv[4]);
    if(!relative) { p.code=3;p.setup_error="COMBINED_GUEST_PATH_TOO_LONG_OR_INVALID";goto cleanup; }
    root=open(wine_path,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(p.separate_game_root)game_fd=open(game_path,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    nls_fd=open(nls_path,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(root<0 || nls_fd<0 || (p.separate_game_root && game_fd<0)) { p.code=3;p.setup_error="READ_ONLY_ROOT_OPEN_FAILED";goto cleanup; }
    size_t length=strlen(argv[5]);
    if(length>SIZE_MAX-9 || !(trace_path=malloc(length+9))) { p.code=9;p.setup_error="TRACE_PATH_ALLOCATION_FAILED";goto cleanup; }
    memcpy(trace_path,argv[5],length);memcpy(trace_path+length,".nttrace",9);
    journal=open_output(trace_path,wine_path,nls_path,game_path);
    saved_stderr=dup(STDERR_FILENO);
    if(!journal || saved_stderr<0 || dup2(fileno(journal),STDERR_FILENO)<0) {
        p.code=9;p.setup_error="NT_TRACE_OPEN_FAILED";goto cleanup;
    }
    setvbuf(stderr,NULL,_IONBF,0);
    fprintf(stderr,"begin unchanged Windows GTA startup diagnostic timeoutMs=%u executable=%s\n",p.timeout_ms,relative);
    p.pe_status[0]=read_image(root,"windows/system32/ntdll.dll",&p.images[0]);
    p.pe_status[1]=read_image(p.separate_game_root ? game_fd : root,relative,&p.images[1]);
    if(p.pe_status[0] || p.pe_status[1] || !p.images[0] || !p.images[1] ||
       !(p.images[0]->metadata.characteristics&0x2000) || (p.images[1]->metadata.characteristics&0x2000)) {
        p.code=4;p.setup_error="AMD64_PE_SNAPSHOT_FAILED_OR_WRONG_IMAGE_KIND";goto cleanup;
    }
    if(!strcmp(argv[4],"present-main.exe")) {
        // Public input exported by our authored fixture only. The DXMT queue
        // path no longer has a lifetime command-buffer cap, so run long enough
        // (about two seconds at 60 Hz) for the compositor to show frames.
        // No game image is changed.
        uint32_t rva=exported(p.images[1],"PresentProcessFrameTarget",2,4),frames=120;
        if(!rva) { p.code=4;p.setup_error="AUTHORED_FRAME_INPUT_MISSING";goto cleanup; }
        memcpy(p.images[1]->bytes+rva,&frames,4);
    }
#ifdef PC_JF_GTA_NATIVE_MEMORY
    p.native_memory=pc_jf_native_memory_create(p.images[0],PC_JF_NATIVE_MEMORY_MAX_BYTES);
    if(!p.native_memory) { p.code=7;p.setup_error="ORIGINAL_NTDLL_NATIVE_MEMORY_IDENTITY_REJECTED";goto cleanup; }
#endif
    if(!read_blob(root,"apiset.bin",&schema,&schema_bytes)) { p.code=4;p.setup_error="APISET_SNAPSHOT_FAILED";goto cleanup; }
    static const char *nls_names[]={"locale.nls","sortdefault.nls","l_intl.nls","c_1252.nls","c_437.nls","c_20127.nls","normnfc.nls"};
    static const unsigned types[]={0,9,10,11,11,11,12},ids[]={0,0,0,1252,437,20127,1};
    for(unsigned i=0;i<7;i++) {
        uint8_t *bytes=NULL;size_t bytes_count=0;
        if(!read_blob(nls_fd,nls_names[i],&bytes,&bytes_count)) { p.code=5;p.setup_error=nls_names[i];goto cleanup; }
        nls[i]=(PCJitFreeNlsData){types[i],ids[i],bytes,bytes_count};
    }
    uint32_t loader=exported(p.images[0],"LdrInitializeThunk",4,1);
    uint32_t user=exported(p.images[0],"RtlUserThreadStart",4,1);
    uint32_t callback=exported(p.images[0],"KiUserCallbackDispatcher",4,1);
    uint32_t exception=exported(p.images[0],"KiUserExceptionDispatcher",4,1);
    uint32_t dispatcher=exported(p.images[0],"__wine_unix_call_dispatcher",2,8);
    if(!loader || !user || !callback || !exception || !dispatcher || (dispatcher&7)) {
        p.code=6;p.setup_error="GENUINE_NTDLL_LOADER_OR_UNIX_DISPATCH_EXPORT_MISSING";goto cleanup;
    }
    PCJitFreeMetalProvider provider=PC_JF_METAL_TEST_PROVIDER();
    metal=pc_jf_metal_create(&provider,PC_JF_METAL_MODULE_TOKEN,PC_JF_METAL_MAX_HANDLES);
    metal_fd=open_relative(root,"windows/system32/winemetal.dll");
    if(!metal || metal_fd<0 || !pc_jf_metal_enable_clear_rendering(metal) ||
       !pc_jf_metal_enable_device_properties(metal) || !pc_jf_metal_enable_dxmt_queues(metal) ||
       !pc_jf_metal_enable_library_loading(metal) || !pc_jf_metal_enable_compute_pipelines(metal) ||
       !pc_jf_metal_enable_depth_stencil_states(metal) || !pc_jf_metal_enable_render_pipelines(metal)) {
        p.code=7;p.setup_error="GENUINE_NATIVE_METAL_PROVIDER_SETUP_FAILED";goto cleanup;
    }
#ifdef PC_JF_GTA_WINDOW_SURFACES
    PCJitFreeMetalSurfaceProvider surface_provider=pc_jf_metal_ios_surface_provider();
    PCJitFreeMetalPresentationProvider presentation_provider=pc_jf_metal_ios_presentation_provider();
    if(!pc_jf_metal_enable_window_surfaces(metal,&surface_provider) ||
       !pc_jf_metal_enable_presentation(metal,&presentation_provider)) {
        p.code=7;p.setup_error="NATIVE_WINDOW_SURFACE_SETUP_FAILED";goto cleanup;
    }
#endif
#ifdef PC_JF_GTA_SAMPLERS
    if(!pc_jf_metal_enable_sampler_states(metal)) {
        p.code=7;p.setup_error="GENUINE_NATIVE_SAMPLER_PROVIDER_SETUP_FAILED";goto cleanup;
    }
#endif
#ifdef PC_JF_GTA_PRODUCER_BUFFERS
    if(!pc_jf_metal_enable_producer_buffers(metal)) {
        p.code=7;p.setup_error="GENUINE_NATIVE_BUFFER_PROVIDER_SETUP_FAILED";goto cleanup;
    }
#endif
#ifdef PC_JF_GTA_SHARED_EVENTS
    if(!pc_jf_metal_enable_shared_events(metal)) {
        p.code=7;p.setup_error="GENUINE_NATIVE_SHARED_EVENT_PROVIDER_SETUP_FAILED";goto cleanup;
    }
#endif
    length=strlen(relative);
    guest=malloc(length+4);directory=malloc(length+4);command=malloc(length+6);
    if(!guest || !directory || !command) { p.code=3;p.setup_error="PROCESS_PATH_ALLOCATION_FAILED";goto cleanup; }
    snprintf(guest,length+4,"%c:\\%s",p.separate_game_root ? 'D' : 'C',relative);
    for(char *s=guest;*s;s++)if(*s=='/')*s='\\';
    strcpy(directory,guest);char *last=strrchr(directory,'\\');
    if(last==directory+2)last[1]=0;else *last=0;
    snprintf(command,length+6,"\"%s\"",guest);p.guest_path=guest;
    size_t path_chars=0,directory_chars=0,command_chars=0;
    path16=utf16(guest,&path_chars);directory16=utf16(directory,&directory_chars);command16=utf16(command,&command_chars);
    if(!path16 || !directory16 || !command16) { p.code=3;p.setup_error="INVALID_UTF8_OR_PROCESS_PATH_LIMIT";goto cleanup; }
    PCJitFreeModule modules[2]={0};
    for(unsigned i=0;i<2;i++) {
        PCJitFreePEMetadata *m=&p.images[i]->metadata;
        modules[i]=(PCJitFreeModule){.image=p.images[i]->bytes,.length=m->size,.base=m->preferred_base,
            .entry_rva=m->entry_rva,.is_dll=!!(m->characteristics&0x2000),.sections=m->sections,.section_count=m->section_count};
    }
    const char *main_name=strrchr(argv[4],'/');const char *names[]={"ntdll.dll",main_name ? main_name+1 : argv[4]};
    static const uint16_t environment[]={'W','I','N','D','I','R','=','C',':','\\','w','i','n','d','o','w','s',0,
        'S','Y','S','T','E','M','R','O','O','T','=','C',':','\\','w','i','n','d','o','w','s',0,0};
    const uint16_t *process_environment=environment;
    size_t process_environment_chars=sizeof(environment)/sizeof(environment[0]);
#ifdef PC_JSNOW_NATIVE_MAIN
    // Use DXMT's original supported uncached path until the native persistent
    // cache APIs exist. Their guest constructors otherwise consume undefined
    // output on an unsupported Unix call. This changes no shader/game bytes or
    // rendering settings. The real compiler and in-memory objects still run.
    static const uint16_t native_environment[]=u"WINDIR=C:\\windows\0SYSTEMROOT=C:\\windows\0"
        u"DXMT_SHADER_CACHE=0\0";
    process_environment=native_environment;
    process_environment_chars=sizeof(native_environment)/sizeof(native_environment[0]);
    // The pinned DXMT contains per-frame diagnostic censuses at ERROR level.
    // Avoid their log-stream/mutex/file work during normal native play. CPU
    // faults, native API failures and resource counters remain independent.
    // A development launch can opt back in using JSNOW_VERBOSE_GRAPHICS=1.
    static const uint16_t quiet_environment[]=u"WINDIR=C:\\windows\0SYSTEMROOT=C:\\windows\0"
        u"DXMT_LOG_LEVEL=none\0DXMT_LOG_PATH=none\0DXMT_SHADER_CACHE=0\0";
    const char *verbose_graphics=getenv("JSNOW_VERBOSE_GRAPHICS");
    if(!verbose_graphics || strcmp(verbose_graphics,"1")) {
        process_environment=quiet_environment;
        process_environment_chars=sizeof(quiet_environment)/sizeof(quiet_environment[0]);
    }
#endif
    p.loader_pc=modules[0].base+loader;p.main_entry_pc=modules[1].base+modules[1].entry_rva;
    PCJitFreeProcessConfig config={.image_path=path16,.command_line=command16,.current_directory=directory16,
        .private_memory_limit_bytes=PC_JF_GTA_PRIVATE_MEMORY_LIMIT_BYTES,
        .image_path_chars=path_chars,.command_line_chars=command_chars,.current_directory_chars=directory_chars,
        .environment=process_environment,.environment_chars=process_environment_chars,
        .module_names=names,.module_name_count=2,.nls=nls,.nls_count=7,.locale_id=0x409,
        .file_access_enabled=1,.file_root_fd=root,.metal_bridge=metal,.metal_dynamic_binding=1,
        .game_file_access_enabled=p.separate_game_root,.game_file_root_fd=game_fd,
        .metal_library_fd=metal_fd,.unix_dispatcher_rva=dispatcher,.execution_timeout_ms=p.timeout_ms,
        .native_call_limit=PC_JF_GTA_NATIVE_CALL_LIMIT,
        .wine_loader_entry=p.loader_pc,.wine_user_thread_entry=modules[0].base+user,
        .wine_main_file_size=p.images[1]->metadata.file_size,.api_set_schema=schema,.api_set_schema_bytes=schema_bytes,
        .wine_callback_entry=modules[0].base+callback,.user_screen_width=1024,.user_screen_height=768,.user_screen_dpi=96,
        .wine_exception_entry=modules[0].base+exception,
        .observe_main_entry=1,.native_memory=p.native_memory,.api_backing_updates=PC_JF_GTA_API_BACKING_UPDATES};
#ifdef PC_JSNOW_NATIVE_MAIN
    config.keyboard=(PCJitFreeKeyboardProvider){NULL,jsnow_native_read_async_key};
#endif
    p.run_began_us=monotonic_us();
#ifdef PC_JF_WINSOCK
    PCJitFreeWinsockProvider winsock_provider=pc_jf_winsock_ios_provider();
    winsock=pc_jf_winsock_create(&winsock_provider);
    winsock_fd=open_relative(root,"windows/system32/ws2_32.dll");
    if(!winsock || winsock_fd<0) { p.code=7;p.setup_error="WINSOCK_PROVIDER_PREPARATION_FAILED";goto cleanup; }
    config.winsock_bridge=winsock;config.winsock_library_fd=winsock_fd;
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    opengl=pc_jf_opengl_create();
    opengl_fd=open_relative(root,"windows/system32/opengl32.dll");
    if(!opengl || opengl_fd<0) { p.code=7;p.setup_error="OPENGL_LIFECYCLE_PREPARATION_FAILED";goto cleanup; }
    config.opengl_bridge=opengl;config.opengl_library_fd=opengl_fd;
#endif
#ifdef PC_JF_CRYPT32
    PCJitFreeCrypt32Provider crypt32_provider=pc_jf_crypt32_ios_provider();
    crypt32=pc_jf_crypt32_create(&crypt32_provider);
    crypt32_fd=open_relative(root,"windows/system32/crypt32.dll");
    if(!crypt32 || crypt32_fd<0) { p.code=7;p.setup_error="CRYPT32_PROVIDER_PREPARATION_FAILED";goto cleanup; }
    config.crypt32_bridge=crypt32;config.crypt32_library_fd=crypt32_fd;
#endif
    if(!p.run_began_us) { p.code=9;p.setup_error="MONOTONIC_CLOCK_FAILED";goto cleanup; }
    p.phase="running";p.attempted=1;
    fprintf(stderr,"target loaderPC=%llx mainEntryPC=%llx; no guest entry/TLS/import bypass\n",
        (unsigned long long)p.loader_pc,(unsigned long long)p.main_entry_pc);
    if(!write_report(output,&p)) { p.code=8;p.setup_error="INITIAL_REPORT_WRITE_FAILED";goto cleanup; }
    if(PC_JF_GTA_SESSION) {
        PCJitFreeClockProvider clock=pc_jit_free_wine_clock_provider();
        uint64_t deadline=p.began_us+(uint64_t)p.timeout_ms*1000;
        PCJitFreeProcessIdentity identity;
        if(pc_jf_session_create(deadline,PC_JF_SESSION_PROCESS_LIMIT,&session) ||
           pc_jf_session_set_wine_child_loader(session,&modules[0],&clock,&config) ||
           pc_jf_process_create(modules,2,1,&clock,&config,&p.result,&parent) ||
           pc_jf_session_adopt(session,&parent,0,&identity) ||
           pc_jf_process_resume(pc_jf_session_process(session,identity.process_id))) {
            p.code=7;p.setup_error="OWNED_SESSION_PREPARATION_FAILED";goto cleanup;
        }
        uint32_t last_count=0;uint64_t next_snapshot=0;
        while(pc_jf_session_state(session)<PC_JF_PROCESS_EXITED) {
#ifdef PC_JSNOW_NATIVE_MAIN
            if(jsnow_native_stop_requested()) {
                snapshot_session(&p,session);
                (void)pc_jf_session_cancel(session);
                p.code=125;p.setup_error="SESSION_CANCELLED";goto cleanup;
            }
#endif
            uint64_t wake=0;uint32_t state=pc_jf_session_step(session,p.slice_instructions,&wake);
            uint32_t count=pc_jf_session_process_count(session);
            if(count!=last_count) {
                fprintf(stderr,"session processCount=%u elapsedMs=%.3f\n",count,(monotonic_us()-p.began_us)/1000.0);
                last_count=count;
            }
            uint64_t observed=monotonic_us();
            if(observed>=next_snapshot || state>=PC_JF_PROCESS_EXITED) {
                snapshot_session(&p,session);
                if(!write_report(output,&p)) {
                    p.code=8;p.setup_error="PROGRESS_REPORT_WRITE_FAILED";goto cleanup;
                }
                next_snapshot=observed+1000000;
            }
            if(state==PC_JF_PROCESS_BLOCKED || state==PC_JF_PROCESS_READY) {
                uint64_t now=monotonic_us(),duration=wake>now ? wake-now : 1;
                if(duration>1000)duration=1000;
                struct timespec pause={0,(long)duration*1000};nanosleep(&pause,NULL);
            }
        }
        snapshot_session(&p,session);
    } else pc_jit_free_wine_run_process(modules,2,1,&config,&p.result);
    p.run_ended_us=monotonic_us();p.completed=1;p.phase="completedDiagnostic";
    fprintf(stderr,"returned adapterStatus=%d engineError=%d faultPC=%llx address=%llx lastNt=%x status=%x\n",
        p.result.status,p.result.engine_error,(unsigned long long)p.result.fault_instruction_pointer,
        (unsigned long long)p.result.fault_address,p.result.last_nt_syscall,p.result.last_nt_status);
cleanup:
#ifdef PC_BLINK_BLOCK_PROFILE
    if(session && p.completed) {
        size_t bytes=strlen(argv[5])+32;char *path=malloc(bytes);
        if(path) {
            snprintf(path,bytes,"%s.cpu-profile.json",argv[5]);
            FILE *profile=open_output(path,p.wine_root,argv[2],p.game_root);
            if(profile) {
                fputs("{\"scope\":\"Sampled original startup CPU blocks; not graphics or timing qualification\",\"processes\":[",profile);
                for(uint32_t i=0;i<p.process_count;i++) {
                    if(i)fputc(',',profile);
                    fprintf(profile,"{\"processID\":%u,\"profile\":",i+1);
                    if(pc_jf_process_write_block_profile(pc_jf_session_process(session,i+1),profile))fputs("null",profile);
                    fputc('}',profile);
                }
                fputs("]}\n",profile);fclose(profile);
            }
            free(path);
        }
    }
#endif
    if(pc_jf_session_destroy(&session) || pc_jf_process_destroy(&parent)) {
        // Keep callback providers and all backing alive if detach/VM teardown
        // fails. The isolated probe exits instead of creating dangling hooks.
        p.code=10;p.setup_error="OWNED_SESSION_CLEANUP_FAILED";
        if(output)write_report(output,&p);
        return p.code;
    }
    pc_jf_native_memory_stats(p.native_memory,&p.native_stats);
#ifdef PC_JF_WINSOCK
    pc_jf_winsock_destroy(winsock);if(winsock_fd>=0)close(winsock_fd);
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    pc_jf_opengl_destroy(opengl);if(opengl_fd>=0)close(opengl_fd);
#endif
#ifdef PC_JF_CRYPT32
    pc_jf_crypt32_destroy(crypt32);if(crypt32_fd>=0)close(crypt32_fd);
#endif
    if(metal)pc_jf_metal_destroy(metal,&p.metal_stats);
    if(p.code)p.phase="setupFailure";
    if(output && !write_report(output,&p))p.code=8;
    if(journal)fprintf(stderr,"end unchanged Windows GTA startup diagnostic harnessCode=%d\n",p.code);
    fflush(stderr);
    if(saved_stderr>=0) { if(dup2(saved_stderr,STDERR_FILENO)<0)p.code=9;close(saved_stderr); }
    if(journal)fclose(journal);
    if(output && fclose(output))p.code=8;
    if(metal_fd>=0)close(metal_fd);
    if(root>=0)close(root);
    if(game_fd>=0)close(game_fd);
    if(nls_fd>=0)close(nls_fd);
    for(unsigned i=0;i<2;i++)pc_jf_pe_destroy(p.images[i]);
    pc_jf_native_memory_destroy(p.native_memory);
    for(unsigned i=0;i<7;i++)free((void *)nls[i].bytes);
    free(schema);free(path16);free(directory16);free(command16);
    free(guest);free(directory);free(command);free(relative);free(trace_path);
    free(wine_path);free(nls_path);free(game_path);
    return p.code;
}

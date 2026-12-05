// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeProcessTestSupport.h"
#include <errno.h>
#ifndef PC_JF_TEST_SLICE_INSTRUCTIONS
#define PC_JF_TEST_SLICE_INSTRUCTIONS 20000
#endif
#ifdef PC_JF_CRYPT32
#include "JitFreeCrypt32Bridge.h"
static int32_t unused_crypt32_provider(void *c,uint32_t code,void *a,size_t n) {
    (void)c;(void)code;(void)a;(void)n;require(0,"non-crypto child must not call native cryptography");return (int32_t)0xc0000002U;
}
static int32_t unused_crypt32_root(void *c,uint32_t index,void *b,uint32_t n,uint32_t *needed) {
    (void)c;(void)index;(void)b;(void)n;(void)needed;return (int32_t)0xc0000002U;
}
#endif
#ifdef PC_JF_WINSOCK
#include "JitFreeWinsockBridge.h"
static int32_t unused_winsock_provider(void *context,uint32_t code,void *arguments,size_t bytes) {
    (void)context;(void)code;(void)arguments;(void)bytes;
    require(0,"non-socket child fixture must not invoke a native Winsock provider");return (int32_t)0xc0000002U;
}
#endif
#ifdef PC_JF_CHILD_PROVIDER_TEST
#include "JitFreeNativeMemoryProbe.h"
static int32_t unused_metal_provider(void *context,uint32_t code,void *arguments,size_t bytes) {
    (void)context;(void)code;(void)arguments;(void)bytes;
    require(0,"non-graphics child fixture must not call a native Metal provider");return (int32_t)0xc0000002U;
}
#endif
#ifndef PC_JF_PHYSICAL_IPHONE
#define PC_JF_PHYSICAL_IPHONE 0
#endif
#ifdef PC_JF_TWO_ROOTS
#define CHILD_DRIVE 'D'
#define PROVIDER_FIXTURE "parent-main.exe"
#else
#define CHILD_DRIVE 'C'
#define PROVIDER_FIXTURE "child-main.exe"
#endif
typedef struct {
    PCJitFreeProcessConfig config;
    PCJitFreeModule ntdll;
    PCJitFreePEImage *child;
    PCJitFreeClockProvider clock;
    PCJitFreeResult *child_result;
    uint64_t deadline;
    unsigned calls,reject;
} ChildFactory;
// A trusted, fixture-only loader of an unchanged actual AMD64 PE. It neither
// runs the child nor returns a fake process. Production supplies its reviewed
// sandbox filesystem/PE loader through the same interface.
static uint32_t create_child(void *context,const PCJitFreeChildRequest *request,uint64_t deadline,
    PCJitFreeResult *result,PCJitFreeProcess **output) {
    ChildFactory *factory=context;*output=NULL;
    require(deadline==factory->deadline && request->parent_process_id==1 && request->create_suspended==1,
        "real NT child request keeps the original absolute session deadline and suspended state");
    static const uint16_t expected[]={CHILD_DRIVE,':','\\','c','h','i','l','d','-','m','a','i','n','.','e','x','e'};
    if(request->image_path_chars!=sizeof(expected)/2 || memcmp(request->image_path,expected,sizeof(expected)))return 0xc0000034U;
    factory->calls++;
    require(request->command_line_chars>request->image_path_chars && request->environment_chars>=2 &&
        !request->environment[request->environment_chars-1] && !request->environment[request->environment_chars-2],
        "command line and double-NUL environment transferred as copied data");
    if(factory->reject)return 0xc0000002U;
    PCJitFreePEMetadata *m=&factory->child->metadata;
    PCJitFreeModule modules[2]={factory->ntdll,{.image=factory->child->bytes,.length=m->size,.base=m->preferred_base,
        .entry_rva=m->entry_rva,.sections=m->sections,.section_count=m->section_count}};
    const char *names[]={"ntdll.dll","child-main.exe"};
    PCJitFreeProcessConfig config=factory->config;
    config.image_path=request->image_path;config.image_path_chars=request->image_path_chars;
    config.command_line=request->command_line;config.command_line_chars=request->command_line_chars;
    config.current_directory=request->current_directory;config.current_directory_chars=request->current_directory_chars;
    config.environment=request->environment;config.environment_chars=request->environment_chars;
    config.module_names=names;config.module_name_count=2;config.wine_main_file_size=m->file_size;
    factory->child_result=result;
    int32_t status=pc_jf_process_create(modules,2,1,&factory->clock,&config,result,output);
    return status ? 0xc0000017U : 0;
}
int main(int argc,char **argv) {
#ifdef PC_JF_TWO_ROOTS
    if(argc!=5)return 2;
    const char *child_root=argv[4];
#else
    if(argc!=4)return 2;
    const char *child_root=argv[1];
#endif
    const char *root=argv[1],*nls_root=argv[2];
    PCJitFreePEImage *images[3]={load_image(root,"windows/system32/ntdll.dll"),load_image(root,"parent-main.exe"),load_image(child_root,"child-main.exe")};
    PCJitFreeModule modules[2]={0};
    for(unsigned i=0;i<2;i++) {
        PCJitFreePEMetadata *m=&images[i]->metadata;
        modules[i]=(PCJitFreeModule){.image=images[i]->bytes,.length=m->size,.base=m->preferred_base,.entry_rva=m->entry_rva,
            .is_dll=!!(m->characteristics&0x2000),.sections=m->sections,.section_count=m->section_count};
    }
    uint64_t stage=modules[1].base+symbol(images[1],"ParentStage"),pid=modules[1].base+symbol(images[1],"ParentChildPID"),
        tid=modules[1].base+symbol(images[1],"ParentChildTID"),code=modules[1].base+symbol(images[1],"ParentExitCode"),
        missing=modules[1].base+symbol(images[1],"ParentMissingRejected"),child_stage=images[2]->metadata.preferred_base+symbol(images[2],"ChildStage");
    static const char *nls_names[]={"locale.nls","sortdefault.nls","l_intl.nls","c_1252.nls","c_437.nls","c_20127.nls","normnfc.nls"};
    const unsigned types[]={0,9,10,11,11,11,12},ids[]={0,0,0,1252,437,20127,1};PCJitFreeNlsData nls[7]={0};
    for(unsigned i=0;i<7;i++) {
        char path[4096];require(snprintf(path,sizeof(path),"%s/%s",nls_root,nls_names[i])<(int)sizeof(path),"bounded NLS path");
        size_t size=0;uint8_t *data=read_file(path,&size);nls[i]=(PCJitFreeNlsData){types[i],ids[i],data,size};
    }
    char schema_path[4096];require(snprintf(schema_path,sizeof(schema_path),"%s/apiset.bin",root)<(int)sizeof(schema_path),"bounded namespace path");
    size_t schema_bytes=0;uint8_t *schema=read_file(schema_path,&schema_bytes);
    uint16_t path[]={'C',':','\\','p','a','r','e','n','t','-','m','a','i','n','.','e','x','e'},directory[]={'C',':','\\'},environment[]={0,0};
    const char *names[]={"ntdll.dll","parent-main.exe"};
    int fd=open(root,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);require(fd>=0,"open local read-only root");
    PCJitFreeProcessConfig config={.image_path=path,.command_line=path,.current_directory=directory,.environment=environment,
        .image_path_chars=sizeof(path)/2,.command_line_chars=sizeof(path)/2,.current_directory_chars=3,.environment_chars=2,
        .module_names=names,.module_name_count=2,.nls=nls,.nls_count=7,.locale_id=0x409,.file_access_enabled=1,.file_root_fd=fd,
        .unix_dispatcher_rva=0x9cb80,.execution_timeout_ms=60000,.private_memory_limit_bytes=128ULL*1024*1024,.native_call_limit=65536,
        .wine_loader_entry=modules[0].base+symbol(images[0],"LdrInitializeThunk"),
        .wine_user_thread_entry=modules[0].base+symbol(images[0],"RtlUserThreadStart"),
        .wine_main_file_size=images[1]->metadata.file_size,.api_set_schema=schema,.api_set_schema_bytes=schema_bytes,.api_backing_updates=1};
    PCJitFreeClockProvider clock={NtQueryPerformanceCounter,NtQuerySystemTime};
    int game_fd=-1,reused_game_fd=-1;
#ifdef PC_JF_TWO_ROOTS
    game_fd=open(child_root,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    require(game_fd>=0 && faccessat(fd,"child-main.exe",F_OK,0)<0 && errno==ENOENT,
        "the actual child exists only in the independent D: root");
    config.game_file_access_enabled=1;config.game_file_root_fd=game_fd;
    int stale=dup(game_fd);require(stale>=0,"create borrowed D: descriptor for rejection test");close(stale);
    PCJitFreeProcessConfig stale_config=config;stale_config.game_file_root_fd=stale;
    PCJitFreeSession *stale_session=NULL;PCJitFreeProcess *stale_process=NULL;PCJitFreeResult stale_result={0};
    require(pc_jf_session_create(pc_jf_process_monotonic_us()+10000000,2,&stale_session)==0,
        "prepare isolated closed-root rejection test");
    require(pc_jf_session_set_wine_child_loader(stale_session,&modules[0],&clock,&stale_config)!=0,
        "a closed D: root cannot be resurrected as the next duplicated C: descriptor");
    require(pc_jf_process_create(modules,2,1,&clock,&stale_config,&stale_result,&stale_process)!=0 && !stale_process,
        "parent preparation also rejects a closed borrowed D: capability");
    require(pc_jf_session_destroy(&stale_session)==0,"failed root preparation preserves session cleanup");
#endif
    unsigned all_steps=0,all_blocked=0,created=0;
    for(unsigned scenario=0;scenario<5;scenario++) {
        PCJitFreeResult parent_result={0};PCJitFreeProcess *parent=NULL;PCJitFreeSession *session=NULL;
        require(pc_jf_process_create(modules,2,1,&clock,&config,&parent_result,&parent)==0 && parent,"prepare genuine parent PE");
        PCJitFreeThreadSnapshot initial_snapshot,again;
        PCJitFreeExecutionSnapshot initial_execution,execution_again;
        require(pc_jf_process_execution_snapshot(parent,&initial_execution)==0 && initial_execution.available &&
            !initial_execution.retired_instructions && !initial_execution.run_calls,
            "prepared process reports genuine zero interpreter execution counters");
        require(pc_jf_process_execution_snapshot(parent,&execution_again)==0 &&
            !memcmp(&initial_execution,&execution_again,sizeof(initial_execution)),
            "repeated execution observations do not run the loader");
        require(pc_jf_process_execution_snapshot(NULL,&execution_again)==PC_JF_INPUT &&
            !memcmp(&initial_execution,&execution_again,sizeof(initial_execution)) &&
            pc_jf_process_execution_snapshot(parent,NULL)==PC_JF_INPUT,
            "invalid execution observation preserves output and process");
        require(pc_jf_process_thread_snapshot(parent,0,&initial_snapshot)==0 && initial_snapshot.thread_id==2 &&
            initial_snapshot.thread_count==1 && initial_snapshot.process_state==PC_JF_PROCESS_READY &&
            initial_snapshot.instruction_pointer==config.wine_loader_entry && !initial_snapshot.waiting && !initial_snapshot.exited,
            "read-only snapshot reports the actual prepared loader without executing it");
        require(pc_jf_process_thread_snapshot(parent,0,&again)==0 && !memcmp(&again,&initial_snapshot,sizeof(again)) &&
            !parent_result.nt_syscall_calls,"repeated snapshots do not execute or mutate original Windows state");
        again=initial_snapshot;
        require(pc_jf_process_thread_snapshot(parent,1,&again)==PC_JF_INPUT && !memcmp(&again,&initial_snapshot,sizeof(again)) &&
            pc_jf_process_thread_snapshot(NULL,0,&again)==PC_JF_INPUT && !memcmp(&again,&initial_snapshot,sizeof(again)) &&
            pc_jf_process_thread_snapshot(parent,0,NULL)==PC_JF_INPUT,"invalid snapshot leaves output and process untouched");
        uint64_t deadline=pc_jf_process_monotonic_us()+10000000;
        require(pc_jf_session_create(deadline,scenario==2 ? 1 : 4,&session)==0,"create one native-owned session");
        ChildFactory factory={.config=config,.ntdll=modules[0],.child=images[2],.clock=clock,.deadline=deadline,.reject=scenario==1};
        if(scenario==4) {
#ifdef PC_JF_WINSOCK
            PCJitFreeWinsockProvider ws_provider={NULL,unused_winsock_provider};
            PCJitFreeWinsockBridge *ws_seed=pc_jf_winsock_create(&ws_provider);
            int ws_library=openat(fd,PROVIDER_FIXTURE,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
            require(ws_seed && ws_library>=0,"private Winsock seed and original file capability");
            config.winsock_bridge=ws_seed;config.winsock_library_fd=ws_library;
#endif
#ifdef PC_JF_CRYPT32
            PCJitFreeCrypt32Provider crypto_provider={NULL,unused_crypt32_provider,unused_crypt32_root};
            PCJitFreeCrypt32Bridge *crypto_seed=pc_jf_crypt32_create(&crypto_provider);
            int crypto_library=openat(fd,PROVIDER_FIXTURE,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
            require(crypto_seed && crypto_library>=0,"private Crypt32 seed and original file capability");
            config.crypt32_bridge=crypto_seed;config.crypt32_library_fd=crypto_library;
#endif
#ifdef PC_JF_CHILD_PROVIDER_TEST
            PCJitFreeNativeMemory *seed=pc_jf_native_memory_create(images[0],PC_JF_NATIVE_MEMORY_MAX_BYTES);
            PCJitFreeMetalProvider metal_provider={NULL,unused_metal_provider,NULL};
            PCJitFreeMetalBridge *metal_seed=pc_jf_metal_create(&metal_provider,PC_JF_METAL_MODULE_TOKEN,16);
            require(seed && metal_seed && pc_jf_metal_enable_dxmt_queues(metal_seed),"validated private native/Metal seeds created");
            // Only binding/ownership is tested here; the ordinary console child
            // never requests this fixture file as a Metal library.
            int library=openat(fd,PROVIDER_FIXTURE,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
            require(library>=0,"owned original PE file capability for dynamic binding");
            config.native_memory=seed;config.metal_bridge=metal_seed;
            config.metal_dynamic_binding=1;config.metal_library_fd=library;
#endif
            require(pc_jf_session_set_wine_child_loader(session,&modules[0],&clock,&config)==0,
                "production read-only sandbox PE child loader owns its original inputs");
#ifdef PC_JF_CHILD_PROVIDER_TEST
            pc_jf_native_memory_destroy(seed);pc_jf_metal_destroy(metal_seed,NULL);close(library);
#endif
#ifdef PC_JF_WINSOCK
            pc_jf_winsock_destroy(ws_seed);close(ws_library);
#endif
#ifdef PC_JF_CRYPT32
            pc_jf_crypt32_destroy(crypto_seed);close(crypto_library);
#endif
        } else require(pc_jf_session_set_child_provider(session,create_child,&factory)==0 &&
            pc_jf_session_set_child_provider(session,create_child,&factory)==PC_JF_INPUT,"child provider cannot be replaced during a live session");
        PCJitFreeProcessIdentity identity;
        require(pc_jf_session_adopt(session,&parent,0,&identity)==0 && identity.process_id==1 && !parent,"session owns initial parent before execution");
        parent=pc_jf_session_process(session,1);require(pc_jf_process_resume(parent)==0,"resume genuine parent normal Wine loader");
        if(scenario==4) {
            // The native factory owns every input before parent execution.
            // It must open the child independently through owned root fds.
            for(unsigned i=0;i<3;i++) { pc_jf_pe_destroy(images[i]);images[i]=NULL; }
            for(unsigned i=0;i<7;i++) { free((void *)nls[i].bytes);nls[i].bytes=NULL; }
            free(schema);schema=NULL;close(fd);fd=-1;
#ifdef PC_JF_TWO_ROOTS
            int original_game_fd=game_fd;close(game_fd);game_fd=-1;
            reused_game_fd=open("/dev/null",O_RDONLY|O_CLOEXEC);
            require(reused_game_fd>=0,"reuse caller descriptors without revoking owned root capabilities");
            if(reused_game_fd!=original_game_fd) {
                require(dup2(reused_game_fd,original_game_fd)==original_game_fd,"force caller D: descriptor reuse");
                close(reused_game_fd);reused_game_fd=original_game_fd;
            }
#endif
            memset(modules,0,sizeof(modules));memset(&config,0,sizeof(config));memset(&clock,0,sizeof(clock));
        }
        unsigned slices=0,saw_suspended=0;
        while(pc_jf_session_state(session)<PC_JF_PROCESS_EXITED && slices<10000) {
            uint64_t wake=0;uint32_t state=pc_jf_session_step(session,PC_JF_TEST_SLICE_INSTRUCTIONS,&wake);slices++;all_steps++;
            if(state==PC_JF_PROCESS_FAILED)fprintf(stderr,"scenario=%u parentStatus=%d engine=%d returned=%u value=%llu pc=%llx address=%llx lastNt=%x lastStatus=%x children=%u factoryCalls=%u\n",
                scenario,parent_result.status,parent_result.engine_error,parent_result.returned,(unsigned long long)parent_result.return_value,
                (unsigned long long)parent_result.fault_instruction_pointer,(unsigned long long)parent_result.fault_address,
                parent_result.last_nt_syscall,parent_result.last_nt_status,pc_jf_session_process_count(session)-1,factory.calls);
            require(state!=PC_JF_PROCESS_FAILED && state!=PC_JF_PROCESS_READY,"original CreateProcess/resume/wait chain progresses without fault");
            if(pc_jf_session_process_count(session)==2 && !saw_suspended) {
                PCJitFreeProcess *child=pc_jf_session_process(session,2);
                factory.child_result=(PCJitFreeResult *)pc_jf_session_result(session,2);
                require(parent_result.private_memory_limit_bytes==128ULL*1024*1024 &&
                    factory.child_result && factory.child_result->private_memory_limit_bytes==parent_result.private_memory_limit_bytes,
                    "genuine child inherits the explicit per-process private data budget");
                require(parent_result.native_call_limit==65536 && factory.child_result->native_call_limit==65536 &&
                    !factory.child_result->native_call_budget_kind,
                    "original Windows child inherits the admitted native call budget before execution");
                require(child && pc_jf_process_state(child)==PC_JF_PROCESS_READY && !factory.child_result->nt_syscall_calls &&
                    !guest_word(child,child_stage),"CREATE_SUSPENDED executes no child DLL/TLS/main instructions before resume");
                PCJitFreeThreadSnapshot child_snapshot;
                require(pc_jf_process_thread_snapshot(child,0,&child_snapshot)==0 && child_snapshot.thread_id==2+PC_JF_THREAD_LIMIT &&
                    child_snapshot.thread_count==1 && child_snapshot.instruction_pointer==initial_snapshot.instruction_pointer &&
                    child_snapshot.process_state==PC_JF_PROCESS_READY,
                    "owned child snapshot reads its distinct suspended original loader context");
                require(child!=parent && guest_word(child,0x72000040)==2 && guest_word(child,0x72000048)==2+PC_JF_THREAD_LIMIT &&
                    guest_word(parent,0x72000040)==1 && guest_word(parent,0x72000048)==2,"child gets a distinct real TEB and engine");
#ifdef PC_JF_CHILD_PROVIDER_TEST
                if(scenario==4) {
                    PCJitFreeMetalStats metal_stats;PCJitFreeNativeMemoryStats native_stats;
                    require(pc_jf_process_metal_stats(child,&metal_stats)==0 && !metal_stats.total_calls && !metal_stats.live_handles &&
                        pc_jf_process_native_memory_stats(child,&native_stats)==0 && !native_stats.failures,
                        "child owns independent providers after every caller seed and fd was released");
                }
#endif
                saw_suspended=1;created++;
#ifdef PC_JF_WINSOCK
                if(scenario==4) {
                    PCJitFreeWinsockStats ws;
                    require(pc_jf_process_winsock_stats(child,&ws)==0 && !ws.calls && !ws.native_calls,
                        "child owns a fresh Winsock bridge after caller seed and descriptor destruction");
                }
#endif
#ifdef PC_JF_CRYPT32
                if(scenario==4) {
                    PCJitFreeCrypt32Stats crypto;
                    require(pc_jf_process_crypt32_stats(child,&crypto)==0 && !crypto.calls && !crypto.native_calls,
                        "child owns a fresh Crypt32 bridge after caller seed and descriptor destruction");
                }
#endif
                if(scenario==3) { require(pc_jf_session_cancel(session)==0,"cancel parent and prepared child together");break; }
            }
            if(state==PC_JF_PROCESS_BLOCKED) { all_blocked++;wait_for_wake(wake,deadline); }
        }
        require(pc_jf_session_deadline_us(session)==deadline,"original child creation cannot reset Play/session deadline");
        if(scenario==0 || scenario==4) {
            fprintf(stderr,"normal parent state=%u status=%d returned=%u value=%llu stage=%u nt=%x status=%x childValue=%llu\n",
                pc_jf_session_state(session),parent_result.status,parent_result.returned,(unsigned long long)parent_result.return_value,
                guest_word(parent,stage),parent_result.last_nt_syscall,parent_result.last_nt_status,
                factory.child_result ? (unsigned long long)factory.child_result->return_value : 0ULL);
            require(pc_jf_session_state(session)==PC_JF_PROCESS_EXITED && parent_result.returned && parent_result.return_value==47 && saw_suspended,
                "real Windows parent creates/resumes/queries/reads/waits/closes child and exits correctly");
            require(factory.child_result && factory.child_result->returned && factory.child_result->return_value==73 &&
                guest_word(pc_jf_session_process(session,2),child_stage)==2,"genuine child entry receives command line and environment and exits with exact result");
            PCJitFreeThreadSnapshot exited_snapshot;
            PCJitFreeExecutionSnapshot child_execution;
            require(pc_jf_process_execution_snapshot(pc_jf_session_process(session,2),&child_execution)==0 &&
                child_execution.available && child_execution.retired_instructions && child_execution.run_calls &&
                child_execution.backing_boundary_calls,
                "exited owned child retains actual interpreter and publication counters");
#ifdef PC_JF_BLOCK_DISPATCH
            require(child_execution.block_dispatch_attempts>0,"owned child really executes decoded-data blocks");
#endif
            require(pc_jf_process_thread_snapshot(pc_jf_session_process(session,2),0,&exited_snapshot)==0 && exited_snapshot.exited &&
                exited_snapshot.process_state==PC_JF_PROCESS_EXITED,
                "actual exited thread remains observable until its owning session is destroyed");
            require(guest_word(parent,stage)==3 && guest_word(parent,pid)==2 && guest_word(parent,tid)==2+PC_JF_THREAD_LIMIT && guest_word(parent,code)==73 &&
                guest_word(parent,missing)==1 && !parent_result.outstanding_kernel_handles,"real handles have target identity/rights/lifetimes and no phantom missing process");
        } else if(scenario<3) {
            require(pc_jf_session_state(session)==PC_JF_PROCESS_EXITED && parent_result.returned && parent_result.return_value==12 &&
                !guest_word(parent,stage) && pc_jf_session_process_count(session)==1,"provider/capacity failure is visible to the real caller and publishes no child");
            require(factory.calls==(scenario==1 ? 1U : 0U),"capacity rejection happens before native child preparation");
        } else {
            require(saw_suspended && pc_jf_session_state(session)==PC_JF_PROCESS_CANCELLED &&
                !parent_result.returned && !factory.child_result->returned && !factory.child_result->nt_syscall_calls,
                "cancel-before-resume retains evidence and executes no child instructions");
        }
        parent=NULL;require(pc_jf_session_destroy(&session)==0 && !session,"session destruction releases parent and every child under host sanitizers");
    }
    for(unsigned i=0;i<3;i++)if(images[i])pc_jf_pe_destroy(images[i]);
    for(unsigned i=0;i<7;i++)free((void *)nls[i].bytes);
    free(schema);if(fd>=0)close(fd);if(game_fd>=0)close(game_fd);if(reused_game_fd>=0)close(reused_game_fd);
    FILE *report=fopen(argv[3],"w");require(report!=NULL,"open isolated child-process evidence");
    fprintf(report,"{\"passed\":true,\"checks\":%u,\"steps\":%u,\"blockedSteps\":%u,\"childProcessesCreated\":%u,"
        "\"childProcessCreationTested\":true,\"originalWineCreateProcessTested\":true,\"createSuspendedVerified\":true,"
        "\"crossProcessHandleRightsVerified\":true,\"commandLineEnvironmentVerified\":true,\"nativeSandboxChildLoaderTested\":true,"
        "\"childLoaderInputOwnershipVerified\":true,\"physicalIPhoneTested\":%s,"
        "\"gtaVTested\":false,\"standaloneGta60SecondsQualified\":false}\n",checks,all_steps,all_blocked,created,
        PC_JF_PHYSICAL_IPHONE ? "true" : "false");
    fclose(report);printf("Original Wine child-process chain passed: %u checks, %u slices.\n",checks,all_steps);return 0;
}

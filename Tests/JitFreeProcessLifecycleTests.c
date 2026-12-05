// SPDX-License-Identifier: GPL-2.0-or-later
// Real original Wine loader through the public durable process API. These
// engines are independent; genuine NtCreateUserProcess is a subsequent gate.
#include "JitFreeProcessLifecycle.h"
#include "JitFreeSession.h"
#include "JitFreePEImage.h"
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
extern int32_t NtQueryPerformanceCounter(int64_t *,int64_t *);
extern int32_t NtQuerySystemTime(int64_t *);
#include "JitFreeProcessTestSupport.h"
int main(int argc,char **argv) {
    if(argc!=4)return 2;
    const char *root=argv[1],*nls_root=argv[2];
    PCJitFreePEImage *images[2]={load_image(root,"windows/system32/ntdll.dll"),load_image(root,"lifecycle-main.exe")};
    PCJitFreeModule modules[2]={0};
    for(unsigned i=0;i<2;i++) {
        PCJitFreePEMetadata *m=&images[i]->metadata;
        modules[i]=(PCJitFreeModule){.image=images[i]->bytes,.length=m->size,.base=m->preferred_base,.entry_rva=m->entry_rva,
            .is_dll=!!(m->characteristics&0x2000),.sections=m->sections,.section_count=m->section_count};
    }
    uint64_t stage=modules[1].base+symbol(images[1],"LifecycleStage"),value=modules[1].base+symbol(images[1],"LifecycleValue");
#ifdef PC_JF_TEST_FAIR_SCHEDULING
    uint64_t polls=modules[1].base+symbol(images[1],"LifecyclePolls");
#endif
    uint64_t pid_word=modules[1].base+symbol(images[1],"LifecyclePID"),tid_word=modules[1].base+symbol(images[1],"LifecycleTID"),
        parent_word=modules[1].base+symbol(images[1],"LifecycleParent"),snapshot_word=modules[1].base+symbol(images[1],"LifecycleSnapshotMask");
    uint64_t loader=modules[0].base+symbol(images[0],"LdrInitializeThunk"),user=modules[0].base+symbol(images[0],"RtlUserThreadStart");
    static const char *nls_names[]={"locale.nls","sortdefault.nls","l_intl.nls","c_1252.nls","c_437.nls","c_20127.nls","normnfc.nls"};
    const unsigned types[]={0,9,10,11,11,11,12},ids[]={0,0,0,1252,437,20127,1};PCJitFreeNlsData nls[7]={0};
    for(unsigned i=0;i<7;i++) {
        char path[4096];require(snprintf(path,sizeof(path),"%s/%s",nls_root,nls_names[i])<(int)sizeof(path),"bounded NLS path");
        size_t size=0;uint8_t *data=read_file(path,&size);nls[i]=(PCJitFreeNlsData){types[i],ids[i],data,size};
    }
    char schema_path[4096];require(snprintf(schema_path,sizeof(schema_path),"%s/apiset.bin",root)<(int)sizeof(schema_path),"bounded namespace path");
    size_t schema_bytes=0;uint8_t *schema=read_file(schema_path,&schema_bytes);
    uint16_t path[]={'C',':','\\','l','i','f','e','c','y','c','l','e','-','m','a','i','n','.','e','x','e'};
    uint16_t directory[]={'C',':','\\'},environment[]={0,0};
    const char *names[]={"ntdll.dll","lifecycle-main.exe"};
    int fd=open(root,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);require(fd>=0,"open local read-only root");
    PCJitFreeProcessConfig config={.image_path=path,.command_line=path,.current_directory=directory,.environment=environment,
        .image_path_chars=sizeof(path)/2,.command_line_chars=sizeof(path)/2,.current_directory_chars=3,.environment_chars=2,
        .module_names=names,.module_name_count=2,.nls=nls,.nls_count=7,.locale_id=0x409,.file_access_enabled=1,.file_root_fd=fd,
        .unix_dispatcher_rva=0x9cb80,.execution_timeout_ms=60000,.wine_loader_entry=loader,.wine_user_thread_entry=user,
        .wine_main_file_size=images[1]->metadata.file_size,.api_set_schema=schema,.api_set_schema_bytes=schema_bytes,
        .api_backing_updates=1};
    PCJitFreeClockProvider clock={NtQueryPerformanceCounter,NtQuerySystemTime};
    // A longer diagnostic still obeys a caller's earlier shared deadline.
    // Reject over-limit configuration before executing original Windows code.
    PCJitFreeProcess *invalid=NULL;PCJitFreeResult invalid_result={0};
    config.execution_timeout_ms=180001;
    require(pc_jf_process_create(modules,2,1,&clock,&config,&invalid_result,&invalid)==PC_JF_INPUT &&
        !invalid && invalid_result.status==PC_JF_INPUT && !invalid_result.nt_syscall_calls,
        "above-maximum diagnostic timeout cannot execute or retain an owner");
    config.execution_timeout_ms=180000;
    config.private_memory_limit_bytes=512ULL*1024*1024+4096;
    require(pc_jf_process_create(modules,2,1,&clock,&config,&invalid_result,&invalid)==PC_JF_INPUT &&
        !invalid && !invalid_result.nt_syscall_calls,"above-maximum private budget rejects before guest work");
    config.private_memory_limit_bytes=4097;
    require(pc_jf_process_create(modules,2,1,&clock,&config,&invalid_result,&invalid)==PC_JF_INPUT &&
        !invalid && !invalid_result.nt_syscall_calls,"unaligned private budget rejects before guest work");
    config.private_memory_limit_bytes=0;
    PCJitFreeResult results[10]={0};PCJitFreeProcess *processes[10]={0};
    for(unsigned i=0;i<10;i++)require(pc_jf_process_create(modules,2,1,&clock,&config,&results[i],&processes[i])==0 && processes[i],"create durable original-loader process without running it");
    uint64_t deadline=pc_jf_process_monotonic_us()+10000000;
    for(unsigned i=0;i<5;i++) {
        uint64_t wake=99;
        require(pc_jf_process_state(processes[i])==PC_JF_PROCESS_READY && pc_jf_process_step(processes[i],1,deadline,&wake)==PC_JF_PROCESS_READY,
            "step cannot execute a not-yet-resumed process");
        require(guest_word(processes[i],stage)==0 && guest_word(processes[i],value)==100 && !results[i].nt_syscall_calls,
            "creation/suspended step executes no DLL initialization or main instructions");
    }
    PCJitFreeSession *session=NULL;
    require(pc_jf_session_create(deadline,2,&session)==0 && session,"one bounded session owns all its engines");
    PCJitFreeProcessIdentity identities[2]={0};
    PCJitFreeProcess *original=processes[5];
    require(pc_jf_session_adopt(session,&processes[5],99,&identities[0])==PC_JF_INPUT && processes[5]==original &&
        !pc_jf_session_process_count(session),"invalid parent rejects without transferring ownership");
    require(pc_jf_session_adopt(session,&processes[5],0,&identities[0])==0 && !processes[5] && identities[0].process_id==1 &&
        identities[0].parent_process_id==0 && identities[0].initial_thread_id==2,"adopt first owner before any guest work");
    require(pc_jf_session_adopt(session,&processes[6],1,&identities[1])==0 && !processes[6] && identities[1].process_id==2 &&
        identities[1].parent_process_id==1 && identities[1].initial_thread_id==2+PC_JF_THREAD_LIMIT,"assign distinct process and thread identities");
    original=processes[7];
    require(pc_jf_session_adopt(session,&processes[7],1,&identities[1])==PC_JF_INPUT && processes[7]==original &&
        pc_jf_session_process_count(session)==2,"session capacity failure retains caller owner and existing entries");
    require(pc_jf_session_step(session,20000,NULL)==PC_JF_PROCESS_READY && !results[5].nt_syscall_calls &&
        !results[6].nt_syscall_calls,"session step cannot resume a suspended owner implicitly");
    PCJitFreeProcess *borrowed=pc_jf_session_process(session,1);
    require(pc_jf_process_destroy(&borrowed)==PC_JF_INPUT && borrowed==pc_jf_session_process(session,1),
        "borrowed engine cannot destroy a session-owned lifetime");
    // Creation owns original input data: poison it, then free images/NLS/schema
    // and close the caller's directory descriptor before any process runs.
    uint32_t poison=0xdeadbeef;memcpy(images[1]->bytes+value-modules[1].base,&poison,4);
    memset(path,0,sizeof(path));memset(directory,0,sizeof(directory));memset(&clock,0,sizeof(clock));
    for(unsigned i=0;i<2;i++)pc_jf_pe_destroy(images[i]);
    for(unsigned i=0;i<7;i++)free((void *)nls[i].bytes);
    free(schema);close(fd);memset(modules,0,sizeof(modules));memset(&config,0,sizeof(config));
    require(pc_jf_process_resume(processes[0])==0,"resume first process");
    require(pc_jf_process_resume(processes[0])==PC_JF_INPUT,"duplicate resume does not restart original loader");
    unsigned steps=0,blocked=0;
    while(guest_word(processes[0],stage)==0 && steps<10000) {
        unsigned calls_at_entry=results[0].nt_syscall_calls;
        uint64_t wake=0;uint32_t state=pc_jf_process_step(processes[0],PC_JF_PROCESS_MAX_SLICE_INSTRUCTIONS,deadline,&wake);steps++;
        require(results[0].nt_syscall_calls-calls_at_entry<=256,
            "one full instruction slice cannot monopolize native gates beyond its call quantum");
        require(state==PC_JF_PROCESS_RUNNABLE || state==PC_JF_PROCESS_BLOCKED,"bounded original loader progress");
        blocked+=state==PC_JF_PROCESS_BLOCKED;
        if(state==PC_JF_PROCESS_BLOCKED)wait_for_wake(wake,deadline);
    }
    require(guest_word(processes[0],stage)==1,"first process reaches genuine Windows entry");
#ifdef PC_JF_TEST_FAIR_SCHEDULING
    require(guest_word(processes[0],polls)>0 && guest_word(processes[0],polls)<4096 && results[0].threads_exited==1,
        "busy original Wine QPC loop permits the worker's DLL initialization and return before exhausting the NT budget");
#endif
    PCJitFreeThreadSnapshot sleeping={0},same={0};
    unsigned calls_before=results[0].nt_syscall_calls;
    require(!pc_jf_process_thread_snapshot(processes[0],0,&sleeping) && sleeping.waiting &&
        sleeping.delay_only && !sleeping.alert_waiting && !sleeping.wait_count &&
        sleeping.wait_deadline_us && sleeping.last_nt_syscall==0x34 &&
        sleeping.nt_syscall_calls<=calls_before && sleeping.nt_syscall_calls>0 && !sleeping.alert_address,
        "original Sleep exposes its real deadline and per-thread call count without inventing a dependency");
    require(!pc_jf_process_thread_snapshot(processes[0],0,&same) && !memcmp(&sleeping,&same,sizeof(same)) &&
        results[0].nt_syscall_calls==calls_before,"repeated wait inspection does not wake or execute the guest");
    for(unsigned i=0;i<PC_JF_THREAD_WAIT_OBJECT_LIMIT;i++) {
        const PCJitFreeWaitObjectSnapshot empty={0};
        require(!memcmp(&sleeping.wait_objects[i],&empty,sizeof(empty)),"delay exposes no stale object target");
    }
    require(guest_word(processes[1],stage)==0 && guest_word(processes[1],value)==100 && !results[1].nt_syscall_calls,
        "same virtual addresses stay private and second suspended process remains untouched");
    require(pc_jf_process_resume(processes[1])==0,"resume independent second process");
    require(pc_jf_process_read(processes[0],0,NULL,4)==PC_JF_INPUT &&
        pc_jf_process_read(processes[0],0x71000000,NULL,0)==PC_JF_OK,"invalid reads reject without changing process state");
    require(pc_jf_process_cancel(processes[2])==0 && pc_jf_process_state(processes[2])==PC_JF_PROCESS_CANCELLED,
        "cancel a prepared process before it runs");
    require(pc_jf_process_step(processes[2],512,deadline,NULL)==PC_JF_PROCESS_CANCELLED && !results[2].nt_syscall_calls,
        "cancelled process never executes");
    require(pc_jf_process_resume(processes[3])==0 && pc_jf_process_step(processes[3],512,1,NULL)==PC_JF_PROCESS_FAILED &&
        results[3].status==PC_JF_BUDGET && !results[3].nt_syscall_calls,"expired shared deadline prevents guest work");
    require(pc_jf_process_resume(processes[4])==0 && pc_jf_process_step(processes[4],0,deadline,NULL)==PC_JF_PROCESS_FAILED &&
        results[4].status==PC_JF_INPUT,"invalid instruction budget fails explicitly");
    require(pc_jf_process_resume(processes[9])==0 &&
        pc_jf_process_step(processes[9],PC_JF_PROCESS_MAX_SLICE_INSTRUCTIONS+1,deadline,NULL)==PC_JF_PROCESS_FAILED &&
        results[9].status==PC_JF_INPUT && !results[9].nt_syscall_calls,"above-maximum slice is rejected before guest work");
    require(pc_jf_process_step(processes[8],20000,1,NULL)==PC_JF_PROCESS_READY && !results[8].nt_syscall_calls &&
        pc_jf_process_resume(processes[8])==0 && pc_jf_process_step(processes[8],20000,0,NULL)==PC_JF_PROCESS_FAILED &&
        results[8].status==PC_JF_BUDGET && !results[8].nt_syscall_calls,
        "deadline supplied while prepared still limits execution after resume without executing early");
    while((pc_jf_process_state(processes[0])<PC_JF_PROCESS_EXITED || pc_jf_process_state(processes[1])<PC_JF_PROCESS_EXITED) && steps<20000) {
        unsigned runnable=0;uint64_t earliest_wake=deadline;
        for(unsigned i=0;i<2;i++)if(pc_jf_process_state(processes[i])<PC_JF_PROCESS_EXITED) {
            uint64_t wake=0;uint32_t state=pc_jf_process_step(processes[i],20000,deadline,&wake);steps++;
            if(state==PC_JF_PROCESS_FAILED)fprintf(stderr,"process=%u status=%d engine=%d pc=%llx address=%llx nt=%x ntstatus=%x steps=%u\n",i,
                results[i].status,results[i].engine_error,(unsigned long long)results[i].fault_instruction_pointer,
                (unsigned long long)results[i].fault_address,results[i].last_nt_syscall,results[i].last_nt_status,steps);
            require(state!=PC_JF_PROCESS_FAILED,"alternating original Windows engines complete without fault");
            blocked+=state==PC_JF_PROCESS_BLOCKED;
            runnable+=state==PC_JF_PROCESS_RUNNABLE;
            if(state==PC_JF_PROCESS_BLOCKED && wake && wake<earliest_wake)earliest_wake=wake;
        }
        // Polling blocked owners is not CPU progress. Yield while both are
        // waiting, without moving the one absolute session deadline.
        if(!runnable)wait_for_wake(earliest_wake,deadline);
    }
    for(unsigned i=0;i<2;i++) {
        fprintf(stderr,"terminal process=%u state=%u status=%d returned=%u value=%llu stage=%u private=%u lastNt=%x lastStatus=%x\n",i,
            pc_jf_process_state(processes[i]),results[i].status,results[i].returned,(unsigned long long)results[i].return_value,
            guest_word(processes[i],stage),guest_word(processes[i],value),results[i].last_nt_syscall,results[i].last_nt_status);
        require(pc_jf_process_state(processes[i])==PC_JF_PROCESS_EXITED && !results[i].status && results[i].returned &&
            results[i].return_value==102,"original Windows process exits with its own exact private result");
        require(guest_word(processes[i],stage)==2 && guest_word(processes[i],value)==102,"checked guest inspection remains valid after exit");
        unsigned before=results[i].nt_syscall_calls;
        require(pc_jf_process_step(processes[i],512,1,NULL)==PC_JF_PROCESS_EXITED && results[i].nt_syscall_calls==before,
            "terminal step cannot restart an exited process");
    }
    require(pc_jf_process_resume(pc_jf_session_process(session,1))==0 &&
        pc_jf_process_resume(pc_jf_session_process(session,2))==0,"resume session-owned original Windows processes");
    unsigned session_steps=0,session_blocked=0;
    while(pc_jf_session_state(session)<PC_JF_PROCESS_EXITED && session_steps<10000) {
        uint64_t wake=0;uint32_t state=pc_jf_session_step(session,20000,&wake);session_steps++;
        require(state!=PC_JF_PROCESS_FAILED && state!=PC_JF_PROCESS_READY,"round-robin original loader progression");
        if(state==PC_JF_PROCESS_BLOCKED) { session_blocked++;wait_for_wake(wake,deadline); }
    }
    require(pc_jf_session_state(session)==PC_JF_PROCESS_EXITED && pc_jf_session_deadline_us(session)==deadline,
        "all independent session owners exit without resetting the launch deadline");
    for(unsigned i=0;i<2;i++) {
        PCJitFreeProcess *owner=pc_jf_session_process(session,i+1);
        require(owner && results[5+i].returned && results[5+i].return_value==100+identities[i].initial_thread_id,
            "each original process uses its own TEB thread identity");
        require(guest_word(owner,pid_word)==identities[i].process_id && guest_word(owner,tid_word)==identities[i].initial_thread_id &&
            guest_word(owner,parent_word)==identities[i].parent_process_id,
            "original Wine current-process query and Toolhelp snapshot agree with session identities");
        uint32_t mask=guest_word(owner,snapshot_word);
        require((mask&(1U<<(i+1))) && (i || mask==6),"real snapshot includes every live session owner with bounded next-entry rows");
    }
    require(pc_jf_session_step(session,0,NULL)==PC_JF_PROCESS_EXITED,"terminal session cannot restart or mutate its deadline");
    require(pc_jf_session_destroy(&session)==0 && !session && pc_jf_session_destroy(&session)==0,"session consumes every owned engine exactly once");
    PCJitFreeSession *cancelled=NULL;
    require(pc_jf_session_create(deadline,1,&cancelled)==0 && pc_jf_session_adopt(cancelled,&processes[7],0,&identities[0])==0,
        "failed adoption leaves a usable process for another session");
    require(pc_jf_session_cancel(cancelled)==0 && pc_jf_session_step(cancelled,20000,NULL)==PC_JF_PROCESS_CANCELLED &&
        !results[7].nt_syscall_calls,"session cancellation runs no suspended guest code");
    require(pc_jf_session_destroy(&cancelled)==0 && !cancelled,"cancelled session releases prepared owners");
    for(unsigned i=0;i<10;i++)require(pc_jf_process_destroy(&processes[i])==0 && !processes[i],"destroy releases durable engine and consumes owner");
    require(pc_jf_process_destroy(&processes[0])==0,"null-owner cleanup is idempotent");
    require(pc_jf_process_state(NULL)==PC_JF_PROCESS_FAILED && pc_jf_process_resume(NULL)==PC_JF_INPUT,"invalid owner API boundaries");
    require(blocked>0,"genuine Windows Sleep returns control rather than blocking other engines");
    FILE *report=fopen(argv[3],"w");require(report!=NULL,"open isolated result file");
    fprintf(report,"{\"passed\":true,\"checks\":%u,\"steps\":%u,\"blockedSteps\":%u,\"independentProcesses\":2,"
        "\"creationRunsNoGuestInstructions\":true,\"inputOwnershipVerified\":true,\"privateAddressSpacesVerified\":true,"
        "\"sessionProcesses\":2,\"sessionSteps\":%u,\"sessionBlockedSteps\":%u,\"sessionIdentityAndSnapshotVerified\":true,"
        "\"childProcessCreationTested\":false,\"physicalIPhoneTested\":false,\"gtaVTested\":false,\"standaloneGta60SecondsQualified\":false}\n",checks,steps,blocked,session_steps,session_blocked);
    fclose(report);printf("Lifecycle passed: %u checks, %u slices, %u blocked slices.\n",checks,steps,blocked);return 0;
}

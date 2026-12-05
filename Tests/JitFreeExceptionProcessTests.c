// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeProcessTestSupport.h"
int main(int argc,char **argv) {
    if(argc!=4)return 2;
    const char *root=argv[1],*nls_root=argv[2];
    PCJitFreePEImage *images[2]={load_image(root,"windows/system32/ntdll.dll"),load_image(root,"exception-main.exe")};
    PCJitFreeModule modules[2]={0};
    for(unsigned i=0;i<2;i++) {
        PCJitFreePEMetadata *m=&images[i]->metadata;
        modules[i]=(PCJitFreeModule){.image=images[i]->bytes,.length=m->size,.base=m->preferred_base,.entry_rva=m->entry_rva,
            .is_dll=!!(m->characteristics&0x2000),.sections=m->sections,.section_count=m->section_count};
    }
    uint32_t mode=symbol(images[1],"ExceptionMode");
    uint64_t stage=modules[1].base+symbol(images[1],"ExceptionStage");
    uint64_t calls=modules[1].base+symbol(images[1],"ExceptionCalls");
    uint64_t metadata=modules[1].base+symbol(images[1],"ExceptionMetadataOK");
    uint64_t unexpected=modules[1].base+symbol(images[1],"ExceptionUnexpectedCode");
    uint64_t unexpected_pc=modules[1].base+symbol(images[1],"ExceptionUnexpectedPC");
    uint64_t loader=modules[0].base+symbol(images[0],"LdrInitializeThunk");
    uint64_t user=modules[0].base+symbol(images[0],"RtlUserThreadStart");
    uint64_t dispatcher=modules[0].base+symbol(images[0],"KiUserExceptionDispatcher");
    static const char *nls_names[]={"locale.nls","sortdefault.nls","l_intl.nls","c_1252.nls","c_437.nls","c_20127.nls","normnfc.nls"};
    const unsigned types[]={0,9,10,11,11,11,12},ids[]={0,0,0,1252,437,20127,1};PCJitFreeNlsData nls[7]={0};
    for(unsigned i=0;i<7;i++) {
        char path[4096];require(snprintf(path,sizeof(path),"%s/%s",nls_root,nls_names[i])<(int)sizeof(path),"bounded NLS path");
        size_t size=0;uint8_t *data=read_file(path,&size);nls[i]=(PCJitFreeNlsData){types[i],ids[i],data,size};
    }
    char schema_path[4096];require(snprintf(schema_path,sizeof(schema_path),"%s/apiset.bin",root)<(int)sizeof(schema_path),"bounded namespace path");
    size_t schema_bytes=0;uint8_t *schema=read_file(schema_path,&schema_bytes);
    uint16_t path[]={'C',':','\\','e','x','c','e','p','t','i','o','n','-','m','a','i','n','.','e','x','e'};
    uint16_t directory[]={'C',':','\\'},environment[]={0,0};
    const char *names[]={"ntdll.dll","exception-main.exe"};
    int fd=open(root,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);require(fd>=0,"open local read-only root");
    PCJitFreeProcessConfig config={.image_path=path,.command_line=path,.current_directory=directory,.environment=environment,
        .image_path_chars=sizeof(path)/2,.command_line_chars=sizeof(path)/2,.current_directory_chars=3,.environment_chars=2,
        .module_names=names,.module_name_count=2,.nls=nls,.nls_count=7,.locale_id=0x409,.file_access_enabled=1,.file_root_fd=fd,
        .unix_dispatcher_rva=0x9cb80,.execution_timeout_ms=30000,.wine_loader_entry=loader,.wine_user_thread_entry=user,
        .wine_exception_entry=dispatcher,.native_call_limit=65536,
        .wine_main_file_size=images[1]->metadata.file_size,.api_set_schema=schema,.api_set_schema_bytes=schema_bytes,.api_backing_updates=1};
    PCJitFreeClockProvider clock={NtQueryPerformanceCounter,NtQuerySystemTime};
    PCJitFreeProcess *invalid=NULL;PCJitFreeResult invalid_result={0};
    config.wine_exception_entry=modules[1].base+images[1]->metadata.entry_rva;
    require(pc_jf_process_create(modules,2,1,&clock,&config,&invalid_result,&invalid)==PC_JF_INPUT && !invalid &&
        !invalid_result.nt_syscall_calls,"dispatcher must reside in original NTDLL executable mapping");
    for(unsigned test=0;test<14;test++) {
        uint32_t input=test==5 ? 1 : test;memcpy(images[1]->bytes+mode,&input,4);
        config.wine_exception_entry=test==5 ? 0 : dispatcher;
        PCJitFreeProcess *process=NULL;PCJitFreeResult result={0};
        require(!pc_jf_process_create(modules,2,1,&clock,&config,&result,&process) && process,"create independent exception process");
        require(!pc_jf_process_resume(process),"resume original Windows loader");
        uint64_t deadline=pc_jf_process_monotonic_us()+30000000;unsigned steps=0;
        while(pc_jf_process_state(process)<PC_JF_PROCESS_EXITED && steps++<30000) {
            uint64_t wake=0;uint32_t state=pc_jf_process_step(process,20000,deadline,&wake);
            if(state==PC_JF_PROCESS_BLOCKED)wait_for_wake(wake,deadline);
        }
        fprintf(stderr,"exception test=%u state=%u status=%d engine=%d return=%llx pc=%llx address=%llx nt=%x ntstatus=%x dispatched=%u continued=%u unhandled=%u calls=%u stage=%u\n",
            test,pc_jf_process_state(process),result.status,result.engine_error,(unsigned long long)result.return_value,
            (unsigned long long)result.fault_instruction_pointer,(unsigned long long)result.fault_address,
            result.last_nt_syscall,result.last_nt_status,result.exceptions_dispatched,result.exceptions_continued,
            result.unhandled_exceptions,guest_word(process,calls),guest_word(process,stage));
        if(guest_word(process,unexpected)) {
            uint64_t pc=0;require(!pc_jf_process_read(process,unexpected_pc,&pc,8),"read nested exception evidence");
            fprintf(stderr,"unexpected exception code=%x pc=%llx\n",guest_word(process,unexpected),(unsigned long long)pc);
        }
        if(result.exceptions_dispatched) {
            const PCJitFreeFaultContext *fault=&result.fault_context;
            require(fault->valid && fault->sequence>=result.exceptions_dispatched && fault->thread_id,
                "bounded original fault context belongs to actual dispatched thread");
            require(fault->exception_code==result.last_exception_code && fault->source>=1 && fault->source<=2,
                "snapshot identifies actual exception and capture point");
            uint64_t captured_pc=0;memcpy(&captured_pc,fault->amd64_context+0xf8,8);
            require(captured_pc==fault->instruction_pointer && fault->instruction_byte_count<=32,
                "instruction bytes retain their exact original Windows context PC");
            if(test==6 || test==7 || test==8)
                require(fault->instruction_byte_count>=2 && fault->instruction_bytes[0]==0x0f && fault->instruction_bytes[1]==0x0b,
                    "actual UD2 bytes captured before Windows handler repairs code");
            if(test==12 || test==13)
                require(fault->instruction_byte_count>=2 && fault->instruction_bytes[0]==0xff &&
                    fault->instruction_bytes[1]==(test==12 ? 0xff : 0x3f),
                    "actual reserved opcode captured before handler repairs its own fixture");
        }
        if(test==11) {
            require(pc_jf_process_state(process)==PC_JF_PROCESS_EXITED && !result.status && result.returned && result.return_value==42 &&
                guest_word(process,stage)==2 && !guest_word(process,calls) && !result.exceptions_dispatched,
                "INT 2Dh print service resumes 3 bytes on without delivering an exception, as pinned Wine");
        } else if(test<3 || test==6 || test==10 || test==12 || test==13) {
            require(pc_jf_process_state(process)==PC_JF_PROCESS_EXITED && !result.status && result.returned && result.return_value==42,
                "original VEH repairs read/write/execute protection and original faulting instruction succeeds");
            require(guest_word(process,stage)==2 && guest_word(process,calls)==1 && guest_word(process,metadata)==1 &&
                result.exceptions_dispatched==1 && result.exceptions_continued==1 && !result.unhandled_exceptions,
                "one real exception dispatch and NtContinue, exact fault metadata verified in Windows handler");
        } else if(test==3 || test==7) {
            uint32_t expected=test==3 ? 0xc0000005U : 0xc000001dU;
            require(guest_word(process,stage)==1 && guest_word(process,calls)==1 && result.exceptions_dispatched==1 &&
                !result.exceptions_continued && ((result.status==PC_JF_GUEST_EXCEPTION && result.unhandled_exceptions==1) ||
                (result.returned && result.return_value==expected)),"unhandled fault terminates and never reports recovery");
            require(result.last_exception_code==expected,"unhandled exception keeps exact architectural exception code");
        } else if(test==4 || test==8) {
            require(result.status==PC_JF_BUDGET && result.exceptions_dispatched==256 && guest_word(process,stage)==1 &&
                guest_word(process,calls)==256,"handler which falsely claims repair cannot cause unlimited fault redispatch");
        } else {
            require(result.status==PC_JF_ENGINE && !result.exceptions_dispatched && !guest_word(process,calls) &&
                guest_word(process,stage)==1,"disabled dispatch retains previous fail-on-first-fault behavior");
        }
        unsigned before=result.nt_syscall_calls;
        require(pc_jf_process_step(process,20000,deadline,NULL)>=PC_JF_PROCESS_EXITED && before==result.nt_syscall_calls,
            "terminal exception process never restarts");
        require(!pc_jf_process_destroy(&process) && !process,"exception process frees private engine and handler memory");
    }
    for(unsigned i=0;i<2;i++)pc_jf_pe_destroy(images[i]);
    for(unsigned i=0;i<7;i++)free((void *)nls[i].bytes);
    free(schema);close(fd);
    FILE *f=fopen(argv[3],"w");require(f!=NULL,"open result");
    fprintf(f,"{\"passed\":true,\"checks\":%u,\"independentProcesses\":14,\"readWriteExecuteRetryVerified\":true,"
        "\"ud2HandlerRepairVerified\":true,\"int2dBreakpointVerified\":true,\"unsupportedInstructionNotMisclassified\":true,"
        "\"reservedGroup5HandlerRepairVerified\":true,"
        "\"unhandledExceptionVerified\":true,\"boundedRepeatedFaultVerified\":true,\"gtaVTested\":false}\n",checks);fclose(f);
    return 0;
}

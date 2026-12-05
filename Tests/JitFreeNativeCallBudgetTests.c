// SPDX-License-Identifier: GPL-2.0-or-later
// Exercise production gates at each configurable admission boundary.
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include <stdio.h>
static unsigned tests,clock_calls;
#define REQUIRE(c) do { if(!(c)) { fprintf(stderr,"call budget failed line %d\n",__LINE__);exit(1); }tests++; } while(0)
static int32_t wall(int64_t *value) { clock_calls++;*value=123456789;return 0; }
static int32_t counter(int64_t *value,int64_t *frequency) {
    clock_calls++;*value=987654321;if(frequency)*frequency=1000000;return 0;
}
static uint64_t word(uc_engine *uc,uint64_t address) {
    uint64_t value=0;REQUIRE(!uc_mem_read(uc,address,&value,8));return value;
}
static void boundary(uc_engine *uc,Process *p,uint32_t limit,unsigned kind) {
    PCJitFreeResult *r=p->result;memset(r,0,sizeof(*r));p->native_call_limit=limit;
    uint32_t effective=native_call_limit(p);REQUIRE(effective==(limit ? limit : 4096));
    uint64_t sp=STACK+1024+(kind==1 ? 0 : 8),output=STACK+4096,target=p->modules[0].base+4096;
    uint64_t at=kind==1 ? SYSCALL_GATE : kind==2 ? UNIX_GATE : GATES+16;
    uint64_t poison=UINT64_C(0xabcdef0102030405);
    if(kind==1)r->nt_syscall_calls=effective-1;
    else if(kind==2) { r->unix_library_calls=(effective-1)/2;r->unix_unimplemented_calls=effective-1-r->unix_library_calls; }
    else { r->counter_calls=(effective-1)/2;r->system_time_calls=effective-1-r->counter_calls; }
    REQUIRE(!uc_mem_write(uc,sp,&target,8) && !uc_mem_write(uc,output,&poison,8));
    write_reg(uc,p,UC_X86_REG_RSP,sp);write_reg(uc,p,UC_X86_REG_RIP,at);
    write_reg(uc,p,UC_X86_REG_RAX,0x5a);write_reg(uc,p,UC_X86_REG_R10,output);
    write_reg(uc,p,UC_X86_REG_RCX,kind==2 ? UINT64_C(0xff123456) : output);
    write_reg(uc,p,UC_X86_REG_RDX,0);write_reg(uc,p,UC_X86_REG_R8,0);write_reg(uc,p,UC_X86_REG_R9,0);
    unsigned clock_before=clock_calls;gate(uc,at,1,p);
    uint64_t ip=0,rsp=0,rax=0;
    REQUIRE(read_reg(uc,p,UC_X86_REG_RIP,&ip) && read_reg(uc,p,UC_X86_REG_RSP,&rsp) && read_reg(uc,p,UC_X86_REG_RAX,&rax));
    REQUIRE(!r->status && !r->native_call_budget_kind && ip==target && rsp==sp+8);
    if(kind==1)REQUIRE(r->nt_syscall_calls==effective && word(uc,output)==123456789 && !rax && clock_calls==clock_before+1);
    else if(kind==2)REQUIRE(r->unix_library_calls+r->unix_unimplemented_calls==effective && rax==0xc0000002U && word(uc,output)==poison && clock_calls==clock_before);
    else REQUIRE(r->counter_calls+r->system_time_calls+r->memory_api_calls==effective && !rax && word(uc,output)==123456789 && clock_calls==clock_before+1);
    // The next call is rejected before provider work, output writes or return.
    PCJitFreeResult before=*r;clock_before=clock_calls;
    REQUIRE(!uc_mem_write(uc,output,&poison,8));
    write_reg(uc,p,UC_X86_REG_RSP,sp);write_reg(uc,p,UC_X86_REG_RIP,at);write_reg(uc,p,UC_X86_REG_RAX,0x5a);
    gate(uc,at,1,p);
    REQUIRE(read_reg(uc,p,UC_X86_REG_RIP,&ip) && read_reg(uc,p,UC_X86_REG_RSP,&rsp) && read_reg(uc,p,UC_X86_REG_RAX,&rax));
    REQUIRE(r->status==PC_JF_BUDGET && r->native_call_budget_kind==kind && ip==at && rsp==sp && rax==0x5a);
    REQUIRE(r->nt_syscall_calls==before.nt_syscall_calls && r->unix_library_calls==before.unix_library_calls &&
        r->unix_unimplemented_calls==before.unix_unimplemented_calls && r->system_time_calls==before.system_time_calls &&
        r->counter_calls==before.counter_calls && r->memory_api_calls==before.memory_api_calls &&
        word(uc,output)==poison && clock_calls==clock_before);
}
int main(void) {
    uc_engine *uc=NULL;REQUIRE(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    uint8_t *image=calloc(1,8192);REQUIRE(image!=NULL);image[4096]=0xc3;
    PCJitFreeSection section={4096,4096,UC_PROT_READ|UC_PROT_EXEC};
    PCJitFreeModule module={.image=image,.base=0x140000000ULL,.length=8192,.entry_rva=4096,.sections=&section,.section_count=1};
    REQUIRE(!uc_mem_map_ptr(uc,module.base,module.length,UC_PROT_ALL,image) && !uc_mem_map(uc,STACK,STACK_BYTES,3));
    PCJitFreeClockProvider provider={counter,wall};PCJitFreeResult result={0};
    Process p={.modules=&module,.count=1,.result=&result,.provider=&provider,.thread_count=1};
    p.threads[0]=(JFThread){.stack=STACK,.stack_bytes=STACK_BYTES,.teb=TEB,.state=JF_RUNNABLE};
    const uint32_t limits[]={0,1,2,4096,65536,1048576,1048577,UINT32_MAX};
    for(unsigned i=0;i<sizeof(limits)/sizeof(*limits);i++)for(unsigned kind=1;kind<=3;kind++)boundary(uc,&p,limits[i],kind);
    REQUIRE(!uc_close(uc));
    const uint16_t path[]={'C',':','\\','t','.','e','x','e'},directory[]={'C',':','\\'},empty[]={0,0};
    const char *names[]={"t.exe"};
    PCJitFreeProcessConfig config={.image_path=path,.image_path_chars=8,.command_line=path,.command_line_chars=8,
        .current_directory=directory,.current_directory_chars=3,.environment=empty,.environment_chars=2,
        .module_names=names,.module_name_count=1,.locale_id=0x409,.native_call_limit=UINT32_MAX,
        .thread_tls_slots=33};
    process_run(&module,1,0,&provider,&config,&result,NULL);
    REQUIRE(result.status==PC_JF_INPUT && !result.nt_syscall_calls && !result.native_call_limit);
    config.thread_tls_slots=0;
    // The same otherwise-valid module/config is accepted at every legal bound.
    for(unsigned i=0;i<sizeof(limits)/sizeof(*limits);i++) {
        config.native_call_limit=limits[i];process_run(&module,1,0,&provider,&config,&result,NULL);
        REQUIRE(!result.status && result.returned && !result.nt_syscall_calls &&
            result.native_call_limit==(limits[i] ? limits[i] : 4096));
    }
    // A long-session call budget cannot extend the independent deadline.
    config.native_call_limit=UINT32_MAX;config.execution_timeout_ms=1;
    image[4096]=0xeb;image[4097]=0xfe; // Authored CPU-only infinite loop.
    process_run(&module,1,0,&provider,&config,&result,NULL);
    REQUIRE(result.status==PC_JF_BUDGET && !result.returned &&
        !result.nt_syscall_calls && !result.native_call_budget_kind);
    free(image);
    printf("{\"passed\":true,\"testCases\":%u,\"categoryBoundaries\":24,\"gtaVTested\":false}\n",tests);
}

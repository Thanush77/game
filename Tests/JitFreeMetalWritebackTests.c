// SPDX-License-Identifier: GPL-2.0-or-later
// Fault and lifetime tests with an instrumented ABI provider. The separate
// WebKitMetalBufferHostTests suite verifies actual GPU copies and their bytes.
#define PC_JF_METAL_GAME_RENDER 1
#include "../RuntimeDeviceProbe/JitFreeMetalBridge.c"
#include <stdio.h>
static unsigned checks;
#define T(x) do {checks++;if(!(x)){fprintf(stderr,"writeback line %d: %s\n",__LINE__,#x);abort();}}while(0)
typedef struct {uint8_t memory[8192],gpu[64];unsigned refs[8],commits,waits,queries,status;uint64_t deny;uint32_t failure;} Fixture;
static int access_mem(void *v,uint64_t a,size_t n,uint32_t mode) {
    Fixture *f=v;return a>=256&&a<=sizeof(f->memory)&&n<=sizeof(f->memory)-a&&
        !((mode&PC_JF_METAL_WRITE)&&f->deny>=a&&f->deny-a<n);
}
static int32_t read_mem(void *v,uint64_t a,void *d,size_t n){if(!access_mem(v,a,n,1))return 9;memcpy(d,((Fixture *)v)->memory+a,n);return 0;}
static int32_t write_mem(void *v,uint64_t a,const void *s,size_t n){if(!access_mem(v,a,n,2))return 9;memcpy(((Fixture *)v)->memory+a,s,n);return 0;}
static int32_t provider(void *v,uint32_t code,void *args,size_t bytes) {
    Fixture *f=v;uint64_t *a=args;T(bytes==pc_jf_metal_argument_bytes(code));T(a[0]>0&&a[0]<8&&f->refs[a[0]]);
    if(code==0){f->refs[a[0]]++;return 0;}
    if(code==1){f->refs[a[0]]--;return 0;}
    if(f->failure)return (int32_t)f->failure;
    if(code==12){f->commits++;return 0;}
    if(code==13){f->waits++;return 0;}
    if(code==14){f->queries++;a[1]=f->status;return 0;}
    T(0);return 1;
}
static uint32_t invoke(PCJitFreeMetalBridge *b,Fixture *f,unsigned code,uint64_t handle) {
    uint64_t args[2]={handle,0xfeed};size_t n=pc_jf_metal_argument_bytes(code);memcpy(f->memory+256,args,n);
    PCJitFreeMetalGuestMemory m={f,access_mem,read_mem,write_mem};uint32_t status;
    T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,code,256,n,&m,&status));return status;
}
static Object *add(PCJitFreeMetalBridge *b,Fixture *f,unsigned index,unsigned native,unsigned kind) {
    Object *o=&b->objects[index];T(initialize_object(b,o,native,kind));o->references=1;o->device_identity=7;
    f->refs[native]=1;b->stats.native_references++;return o;
}
static void run_case(unsigned mode) {
    Fixture f={.status=3};PCJitFreeMetalProvider p={&f,provider,NULL};PCJitFreeMetalBridge *b=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,8);T(b);
    T(pc_jf_metal_enable_command_submission(b));b->copied_buffers=1;b->producer_buffers=1;
    Object *command=add(b,&f,0,1,COMMAND_BUFFER),*buffer=add(b,&f,1,2,BUFFER);
    buffer->buffer_contents=f.gpu;buffer->buffer_length=64;buffer->buffer_guest=4096;b->stats.buffer_data_bytes=64;
    for(unsigned i=0;i<64;i++)f.memory[4096+i]=(uint8_t)(i+1);
    PCJitFreeMetalGuestMemory m={&f,access_mem,read_mem,write_mem};uint32_t s;
    T(!mark_buffer_writeback(b,command,buffer,8,4));T(!mark_buffer_writeback(b,command,buffer,16,4));
    T(command->writeback_count==1&&command->writebacks[0].offset==8&&command->writebacks[0].length==12&&buffer->internal_references==1);
    PCJitFreeMetalWritebackState states[2];size_t count=0;
    T(pc_jf_metal_writeback_states(b,NULL,0,&count)==INSUFFICIENT_RESOURCES&&count==1);
    T(!pc_jf_metal_writeback_states(b,states,2,&count)&&count==1&&!states[0].committed&&states[0].source==4096);
    T(!invoke(b,&f,12,command->handle)&&f.commits==1&&b->writeback_bytes==12);
    T(!memcmp(f.gpu,f.memory+4096,64));memset(f.gpu+8,0x7a,12);
    T(!pc_jf_metal_writeback_states(b,states,2,&count)&&states[0].committed);
    if(mode==0) {
        T(!invoke(b,&f,14,command->handle)&&!command->writeback_published);
        for(unsigned i=0;i<64;i++)T(f.memory[4096+i]==i+1);
        f.status=4;T(!invoke(b,&f,14,command->handle)&&command->writeback_published);
        for(unsigned i=0;i<64;i++)T(f.memory[4096+i]==(i>=8&&i<20?0x7a:i+1));
        f.memory[4104]=0x19;T(!invoke(b,&f,14,command->handle)&&f.memory[4104]==0x19);
        T(!pc_jf_metal_writeback_states(b,states,2,&count)&&!count);
    } else if(mode==1) {
        f.status=4;f.memory[4104]=0x19;T(invoke(b,&f,14,command->handle)==INVALID_PARAMETER&&!command->writeback_published&&f.memory[4104]==0x19);
        f.memory[4104]=9;T(!invoke(b,&f,14,command->handle)&&f.memory[4104]==0x7a);
    } else if(mode==2) {
        f.status=4;f.deny=4104;T(invoke(b,&f,14,command->handle)==ACCESS_VIOLATION&&!command->writeback_published&&f.memory[4104]==9);
        f.deny=0;T(!invoke(b,&f,14,command->handle)&&f.memory[4104]==0x7a);
    } else if(mode==3) {
        T(invoke(b,&f,13,command->handle)==UNSUCCESSFUL&&f.memory[4104]==9&&!command->writeback_published);
        f.status=4;T(!invoke(b,&f,13,command->handle)&&f.memory[4104]==0x7a);
    } else if(mode==4) {
        f.failure=UNSUCCESSFUL;T(invoke(b,&f,13,command->handle)==UNSUCCESSFUL&&f.memory[4104]==9&&!command->writeback_published);
        f.failure=0;f.status=4;T(!invoke(b,&f,13,command->handle)&&f.memory[4104]==0x7a);
    } else if(mode==5) {
        Object *other=add(b,&f,2,3,COMMAND_BUFFER);f.memory[4096]=0x33;
        T(!invoke(b,&f,12,other->handle)&&f.gpu[0]==0x33&&f.gpu[8]==0x7a);
        Object *third=add(b,&f,3,4,COMMAND_BUFFER);f.memory[4104]=0x44;unsigned commits=f.commits;f.memory[4097]=0x55;
        T(invoke(b,&f,12,third->handle)==INVALID_PARAMETER&&f.commits==commits&&f.gpu[1]==2&&f.gpu[8]==0x7a);
        f.memory[4104]=9;f.status=4;T(!invoke(b,&f,13,command->handle));
    } else if(mode==6) {
        Object *other=add(b,&f,2,3,COMMAND_BUFFER);T(!mark_buffer_writeback(b,other,buffer,16,4));
        T(!invoke(b,&f,12,other->handle));f.status=4;
        T(invoke(b,&f,14,command->handle)==NOT_IMPLEMENTED&&f.memory[4104]==9&&!command->writeback_published);
    } else if(mode==7) {
        uint64_t handle=buffer->handle;T(!invoke(b,&f,1,handle)&&!buffer->references&&buffer->internal_references==1&&by_handle(b,handle));
        f.status=4;T(!invoke(b,&f,13,command->handle)&&f.memory[4104]==0x7a);
        T(!invoke(b,&f,1,command->handle)&&!by_handle(b,handle)&&!b->writeback_bytes);
    } else if(mode==8) {
        T(mark_buffer_writeback(b,command,buffer,0,64)==INVALID_PARAMETER&&command->writebacks[0].length==12);
        command->commit_state=0;T(mark_buffer_writeback(b,command,buffer,0,64)==INVALID_PARAMETER&&command->writebacks[0].length==12);
        T(!prepare_writebacks(b,command,&m,&s)&&!s&&b->writeback_bytes==12);
    } else {
        uint64_t args[4]={buffer->handle,8,2048,4};memcpy(f.memory+256,args,32);memset(f.memory+2048,0x11,4);
        T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,107,256,32,&m,&s)&&s==INVALID_PARAMETER);
        T(f.gpu[8]==0x7a&&f.memory[4104]==9);
    }
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(b,&stats);T(!stats.live_handles&&!stats.native_references&&!stats.cleanup_failures);
    for(unsigned i=0;i<8;i++)T(!f.refs[i]);
}
int main(void){for(unsigned i=0;i<10;i++)run_case(i);printf("{\"passed\":true,\"checks\":%u,\"gtaVTested\":false,\"provider\":\"instrumented ABI test double\"}\n",checks);return 0;}

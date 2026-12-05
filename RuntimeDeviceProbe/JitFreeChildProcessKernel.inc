// SPDX-License-Identifier: GPL-2.0-or-later
// Real NtCreateUserProcess: validate/snapshot the caller, prepare a distinct
// engine through a trusted original-PE loader, then publish actual identities.
// No host spawn, fabricated DLL success, game patches or executable memory.
typedef struct { uint64_t address;size_t bytes; } JFChildOutput;
static uint16_t child_u16(const void *data) { uint16_t value;memcpy(&value,data,2);return value; }
static uint32_t child_u32(const void *data) { uint32_t value;memcpy(&value,data,4);return value; }
static uint64_t child_u64(const void *data) { uint64_t value;memcpy(&value,data,8);return value; }
static uint32_t child_text(uc_engine *uc,Process *p,const uint8_t descriptor[16],uint16_t text[1024],uint32_t *chars) {
    unsigned length=child_u16(descriptor),maximum=child_u16(descriptor+2);uint64_t pointer=child_u64(descriptor+8);
    if(!length || (length&1) || (maximum&1) || maximum<length || length>2046)return NT_INVALID_PARAMETER;
    if(!kernel_read(uc,p,pointer,text,length))return NT_ACCESS_VIOLATION;
    *chars=length/2;text[*chars]=0;
    for(unsigned i=0;i<*chars;i++)if(!text[i])return NT_INVALID_PARAMETER;
    return 0;
}
static uint32_t child_output(Process *p,JFChildOutput outputs[16],unsigned *count,uint64_t address,size_t bytes) {
    if(*count>=16)return NT_INVALID_PARAMETER;
    if(!guest_access(p,address,bytes,UC_PROT_WRITE))return NT_ACCESS_VIOLATION;
    for(unsigned i=0;i<*count;i++)if(address<outputs[i].address+outputs[i].bytes && outputs[i].address<address+bytes)
        return NT_INVALID_PARAMETER;
    outputs[(*count)++]=(JFChildOutput){address,bytes};return 0;
}
static uint32_t kernel_create_user_process(uc_engine *uc,Process *p,const uint64_t a[11]) {
    PCJitFreeSession *session=p->session;
    if(!session || !session->child_provider)return NT_NOT_IMPLEMENTED;
    if(session->count>=session->capacity || kernel_available_object(p)>=JF_OBJECT_LIMIT)return NT_NO_MEMORY;
    unsigned available=0;
    for(unsigned i=0;i<JF_OBJECT_LIMIT;i++) {
        if(i>=p->object_count) { available+=JF_OBJECT_LIMIT-i;break; }
        if(!p->objects[i].open && p->objects[i].generation<KERNEL_GENERATION_LIMIT) {
            int waiting=0;
            for(unsigned j=0;j<p->thread_count;j++)if(p->threads[j].state==JF_WAITING)
                for(unsigned k=0;k<p->threads[j].wait_count;k++)waiting|=p->threads[j].wait_objects[k]==i;
            available+=!waiting;
        }
    }
    if(available<2)return NT_NO_MEMORY;
    // Inherited handles, tokens, named/security attributes and other process
    // flags require real implementations; none are silently ignored.
    if(((uint32_t)a[6]&~0x200U) || ((uint32_t)a[7]&~1U) || ((uint32_t)a[2]&~0x001fffffU) ||
       ((uint32_t)a[3]&~0x001fffffU))return NT_NOT_IMPLEMENTED;
    uint32_t status=kernel_attributes(uc,p,a[4]);if(status)return status;
    if((status=kernel_attributes(uc,p,a[5])))return status;
    JFChildOutput outputs[16]={0};unsigned output_count=0;
    if((status=child_output(p,outputs,&output_count,a[0],8)) ||
       (status=child_output(p,outputs,&output_count,a[1],8)) ||
       (status=child_output(p,outputs,&output_count,a[9],88)))return status;
    uint64_t attrs[8][4]={{0}},length=0;size_t count=0;
    if(!a[10] || !kernel_read(uc,p,a[10],&length,8))return NT_ACCESS_VIOLATION;
    if(length<8 || (length-8)%32 || length>sizeof(attrs)+8)return NT_INVALID_PARAMETER;
    count=(size_t)((length-8)/32);
    if(count && !kernel_read(uc,p,a[10]+8,attrs,count*32))return NT_ACCESS_VIOLATION;
    unsigned seen=0;uint16_t image_attribute[1024]={0};size_t image_attribute_chars=0;
    for(size_t i=0;i<count;i++) {
        unsigned bit=0;size_t bytes=0;
        switch(attrs[i][0]) {
        case 0x20005: // IMAGE_NAME input (NT path)
            bit=1;
            if(!attrs[i][1] || attrs[i][1]>2046 || (attrs[i][1]&1) || attrs[i][3])return NT_INVALID_PARAMETER;
            if(!kernel_read(uc,p,attrs[i][2],image_attribute,(size_t)attrs[i][1]))return NT_ACCESS_VIOLATION;
            image_attribute_chars=(size_t)attrs[i][1]/2;
            for(size_t j=0;j<image_attribute_chars;j++)if(!image_attribute[j])return NT_INVALID_PARAMETER;
            break;
        case 0x10003: bit=2;bytes=16;break; // CLIENT_ID
        case 6: bit=4;bytes=64;break; // IMAGE_INFO
        case 0x10004: bit=8;bytes=8;break; // TEB_ADDRESS
        default:return NT_NOT_IMPLEMENTED;
        }
        if(seen&bit)return NT_INVALID_PARAMETER;seen|=bit;
        if(bytes) {
            if(attrs[i][1]!=bytes)return NT_INVALID_PARAMETER;
            if((status=child_output(p,outputs,&output_count,attrs[i][2],bytes)))return status;
            if(attrs[i][3] && (status=child_output(p,outputs,&output_count,attrs[i][3],8)))return status;
        }
    }
    if(!(seen&1))return NT_INVALID_PARAMETER;
    uint8_t params[0x410];
    if(!kernel_read(uc,p,a[8],params,sizeof(params)))return NT_ACCESS_VIOLATION;
    if(child_u32(params)<sizeof(params) || child_u32(params+4)<sizeof(params) || !(child_u32(params+8)&1))return NT_INVALID_PARAMETER;
    PCJitFreeChildRequest *request=calloc(1,sizeof(*request));if(!request)return NT_NO_MEMORY;
    if((status=child_text(uc,p,params+0x60,request->image_path,&request->image_path_chars)) ||
       (status=child_text(uc,p,params+0x70,request->command_line,&request->command_line_chars)) ||
       (status=child_text(uc,p,params+0x38,request->current_directory,&request->current_directory_chars)))goto done;
    size_t prefix=image_attribute_chars>=4 && image_attribute[0]=='\\' && image_attribute[1]=='?' &&
        image_attribute[2]=='?' && image_attribute[3]=='\\' ? 4 : 0;
    if(image_attribute_chars-prefix!=request->image_path_chars) { status=NT_INVALID_PARAMETER;goto done; }
    for(size_t i=0;i<request->image_path_chars;i++) {
        uint16_t left=image_attribute[prefix+i],right=request->image_path[i];
        if(left>='A' && left<='Z')left+=32;if(right>='A' && right<='Z')right+=32;
        if(left!=right) { status=NT_INVALID_PARAMETER;goto done; }
    }
    uint64_t env_bytes=child_u64(params+0x3f0);
    if(env_bytes<4 || env_bytes>sizeof(request->environment) || (env_bytes&1)) { status=NT_NOT_IMPLEMENTED;goto done; }
    if(!kernel_read(uc,p,child_u64(params+0x80),request->environment,(size_t)env_bytes)) { status=NT_ACCESS_VIOLATION;goto done; }
    request->environment_chars=(uint32_t)env_bytes/2;
    if(request->environment[request->environment_chars-1] || request->environment[request->environment_chars-2]) { status=NT_INVALID_PARAMETER;goto done; }
    request->parent_process_id=kernel_pid(p);request->process_access=(uint32_t)a[2];
    request->thread_access=(uint32_t)a[3];request->create_suspended=(uint32_t)a[7]&1;
    uint64_t now=now_us();if(!now || now>=session->deadline) { status=NT_TIMEOUT;goto done; }
    PCJitFreeProcess *child=NULL;
    PCJitFreeResult *result=&session->child_results[session->count];memset(result,0,sizeof(*result));
    status=session->child_provider(session->child_context,request,session->deadline,result,&child);
    if(status || !child || child->state!=PC_JF_PROCESS_READY || child->process.session || child->process.result!=result) {
        if(!status)status=NT_INVALID_PARAMETER;
        if(child && !child->process.session)pc_jf_process_destroy(&child);
        goto done;
    }
    uint8_t image_info[64];
    if(!pc_jf_environment_image_information(child->process.environment,image_info)) { status=NT_INVALID_PARAMETER;pc_jf_process_destroy(&child);goto done; }
    PCJitFreeProcessIdentity identity;
    int32_t adopted=pc_jf_session_adopt(session,&child,kernel_pid(p),&identity);
    if(adopted) { status=adopted==PC_JF_BUDGET ? NT_TIMEOUT : NT_NO_MEMORY;pc_jf_process_destroy(&child);goto done; }
    PCJitFreeProcess *owner=pc_jf_session_process(session,identity.process_id);
    owner->process.threads[0].suspended=request->create_suspended;
    uint64_t process_handle=kernel_new_object(p,JF_OBJECT_PROCESS,0,request->process_access);
    uint64_t thread_handle=kernel_new_object(p,JF_OBJECT_THREAD,0,request->thread_access);
    // Preflight proved two free slots; no guest code runs during the commit.
    if(!process_handle || !thread_handle) { status=NT_NO_MEMORY;pc_jf_process_cancel(owner);goto done; }
    kernel_object(p,process_handle)->target_pid=identity.process_id;
    kernel_object(p,thread_handle)->target_pid=identity.process_id;
    uint8_t create_info[88]={0};uint64_t size=88,peb=0x73000000ULL,initial_params=0x77000000ULL;
    uint32_t success=6;memcpy(create_info,&size,8);memcpy(create_info+8,&success,4);
    memcpy(create_info+40,&initial_params,8);memcpy(create_info+56,&peb,8);
    if(!check(uc,p,uc_mem_write(uc,a[9],create_info,sizeof(create_info)))) { status=NT_ACCESS_VIOLATION;goto done; }
    for(size_t i=0;i<count;i++) {
        uint64_t id[2]={identity.process_id,identity.initial_thread_id},teb=owner->process.threads[0].teb;
        const void *data=attrs[i][0]==0x10003 ? (const void *)id : attrs[i][0]==6 ? (const void *)image_info : (const void *)&teb;
        if(attrs[i][0]==0x20005)continue;
        if(!check(uc,p,uc_mem_write(uc,attrs[i][2],data,(size_t)attrs[i][1]))) { status=NT_ACCESS_VIOLATION;goto done; }
        if(attrs[i][3] && (status=kernel_put(uc,p,attrs[i][3],attrs[i][1],8)))goto done;
    }
    if((status=kernel_put(uc,p,a[0],process_handle,8)) || (status=kernel_put(uc,p,a[1],thread_handle,8)))goto done;
    if(!request->create_suspended)pc_jf_process_resume(owner);
    p->yield_requested=1; // The session, not the parent's native stack, runs it.
    status=0;
done:
    free(request);return status;
}

// SPDX-License-Identifier: GPL-2.0-or-later
// Included by the process bridge. Original PE bytes enter private guest VMs;
// host executable allocation, networking and host child spawning are absent.
typedef struct {
    PCJitFreeProcess template_owner;
    PCJitFreeProcessConfig config;
    PCJitFreeClockProvider clock;
    PCJitFreeNlsData nls[16];
    uint8_t *schema;
    int root,game_root,metal_library_fd;
    PCJitFreeMetalBridge *metal_seed;
#ifdef PC_JF_WINSOCK
    PCJitFreeWinsockBridge *winsock_seed;
    int winsock_library_fd;
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    PCJitFreeOpenGLLifecycle *opengl_seed;
    int opengl_library_fd;
#endif
#ifdef PC_JF_CRYPT32
    PCJitFreeCrypt32Bridge *crypt32_seed;
    int crypt32_library_fd;
#endif
#ifdef PC_JF_NATIVE_MEMORY
    PCJitFreeNativeMemory *native_seed;
#endif
} JFWineChildLoader;
static void wine_child_loader_destroy(void *context) {
    JFWineChildLoader *loader=context;if(!loader)return;
    process_free_modules(&loader->template_owner);
    for(size_t i=0;i<16;i++)free((void *)loader->nls[i].bytes);
    free(loader->schema);if(loader->root>=0)close(loader->root);
    if(loader->game_root>=0)close(loader->game_root);
    if(loader->metal_library_fd>=0)close(loader->metal_library_fd);
    pc_jf_metal_destroy(loader->metal_seed,NULL);
#ifdef PC_JF_WINSOCK
    pc_jf_winsock_destroy(loader->winsock_seed);
    if(loader->winsock_library_fd>=0)close(loader->winsock_library_fd);
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    pc_jf_opengl_destroy(loader->opengl_seed);
    if(loader->opengl_library_fd>=0)close(loader->opengl_library_fd);
#endif
#ifdef PC_JF_CRYPT32
    pc_jf_crypt32_destroy(loader->crypt32_seed);
    if(loader->crypt32_library_fd>=0)close(loader->crypt32_library_fd);
#endif
#ifdef PC_JF_NATIVE_MEMORY
    pc_jf_native_memory_destroy(loader->native_seed);
#endif
    free(loader);
}
static uint32_t wine_child_loader_create(void *context,const PCJitFreeChildRequest *request,uint64_t deadline,
    PCJitFreeResult *result,PCJitFreeProcess **output) {
    JFWineChildLoader *loader=context;*output=NULL;
    if(!request || !now_us() || now_us()>=deadline)return NT_TIMEOUT;
    int fd=-1;uint32_t status=pc_jf_files_open_executable_at_roots(loader->root,loader->game_root,request->image_path,request->image_path_chars,&fd);
    if(status)return status;
    struct stat file;PCJitFreePEImage *image=NULL;
    if(fstat(fd,&file) || file.st_size<=0 || (uint64_t)file.st_size>UINT32_MAX) { close(fd);return NT_INVALID_PARAMETER; }
    status=pc_jf_pe_read(fd,(uint64_t)file.st_size,&image);close(fd);
    if(status)return status;
    PCJitFreePEMetadata *m=&image->metadata;
    if(m->characteristics&0x2000) { pc_jf_pe_destroy(image);return 0xc000007bU; }
    char name[256]={0};size_t first=0;
    for(size_t i=0;i<request->image_path_chars;i++)if(request->image_path[i]=='\\')first=i+1;
    size_t name_chars=request->image_path_chars-first;
    if(!name_chars || name_chars>=sizeof(name)) { pc_jf_pe_destroy(image);return NT_INVALID_PARAMETER; }
    for(size_t i=0;i<name_chars;i++) {
        if(request->image_path[first+i]>127) { pc_jf_pe_destroy(image);return NT_NOT_IMPLEMENTED; }
        name[i]=(char)request->image_path[first+i];
    }
    const char *names[]={"ntdll.dll",name};
    PCJitFreeModule modules[2]={loader->template_owner.owned_modules[0],
        {.image=image->bytes,.length=m->size,.base=m->preferred_base,.entry_rva=m->entry_rva,
         .sections=m->sections,.section_count=m->section_count}};
    PCJitFreeProcessConfig config=loader->config;
    config.image_path=request->image_path;config.image_path_chars=request->image_path_chars;
    config.command_line=request->command_line;config.command_line_chars=request->command_line_chars;
    config.current_directory=request->current_directory;config.current_directory_chars=request->current_directory_chars;
    config.environment=request->environment;config.environment_chars=request->environment_chars;
    config.module_names=names;config.module_name_count=2;config.wine_main_file_size=m->file_size;
    PCJitFreeMetalBridge *metal=NULL;
#ifdef PC_JF_WINSOCK
    PCJitFreeWinsockBridge *winsock=NULL;
    if(loader->winsock_seed) {
        winsock=pc_jf_winsock_create_peer(loader->winsock_seed);
        if(!winsock) { pc_jf_pe_destroy(image);return NT_NO_MEMORY; }
        config.winsock_bridge=winsock;
    }
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    PCJitFreeOpenGLLifecycle *opengl=NULL;
    if(loader->opengl_seed) {
        opengl=pc_jf_opengl_create_peer(loader->opengl_seed);
        if(!opengl) {
#ifdef PC_JF_WINSOCK
            pc_jf_winsock_destroy(winsock);
#endif
            pc_jf_pe_destroy(image);return NT_NO_MEMORY;
        }
        config.opengl_bridge=opengl;
    }
#endif
#ifdef PC_JF_CRYPT32
    PCJitFreeCrypt32Bridge *crypt32=NULL;
    if(loader->crypt32_seed) {
        crypt32=pc_jf_crypt32_create_peer(loader->crypt32_seed);
        if(!crypt32) {
#ifdef PC_JF_WINSOCK
            pc_jf_winsock_destroy(winsock);
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
            pc_jf_opengl_destroy(opengl);
#endif
            pc_jf_pe_destroy(image);return NT_NO_MEMORY;
        }
        config.crypt32_bridge=crypt32;
    }
#endif
    if(loader->metal_seed) {
        metal=pc_jf_metal_create_peer(loader->metal_seed);
        if(!metal) {
#ifdef PC_JF_WINSOCK
            pc_jf_winsock_destroy(winsock);
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
            pc_jf_opengl_destroy(opengl);
#endif
#ifdef PC_JF_CRYPT32
            pc_jf_crypt32_destroy(crypt32);
#endif
            pc_jf_pe_destroy(image);return NT_NO_MEMORY;
        }
        config.metal_bridge=metal;
    }
#ifdef PC_JF_NATIVE_MEMORY
    PCJitFreeNativeMemory *native=NULL;
    if(loader->native_seed) {
        native=pc_jf_native_memory_create_peer(loader->native_seed);
        if(!native) {
#ifdef PC_JF_WINSOCK
            pc_jf_winsock_destroy(winsock);
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
            pc_jf_opengl_destroy(opengl);
#endif
#ifdef PC_JF_CRYPT32
            pc_jf_crypt32_destroy(crypt32);
#endif
            pc_jf_metal_destroy(metal,NULL);pc_jf_pe_destroy(image);return NT_NO_MEMORY;
        }
        config.native_memory=native;
    }
#endif
    int32_t prepared=pc_jf_process_create(modules,2,1,&loader->clock,&config,result,output);
    pc_jf_pe_destroy(image);
    if(!prepared) {
        (*output)->owns_metal=metal!=NULL;
#ifdef PC_JF_WINSOCK
        (*output)->owns_winsock=winsock!=NULL;
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
        (*output)->owns_opengl=opengl!=NULL;
#endif
#ifdef PC_JF_CRYPT32
        (*output)->owns_crypt32=crypt32!=NULL;
#endif
#ifdef PC_JF_NATIVE_MEMORY
        (*output)->owns_helper=native!=NULL;
#endif
    } else {
        pc_jf_metal_destroy(metal,NULL);
#ifdef PC_JF_WINSOCK
        pc_jf_winsock_destroy(winsock);
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
        pc_jf_opengl_destroy(opengl);
#endif
#ifdef PC_JF_CRYPT32
        pc_jf_crypt32_destroy(crypt32);
#endif
#ifdef PC_JF_NATIVE_MEMORY
        pc_jf_native_memory_destroy(native);
#endif
    }
    return prepared ? prepared==PC_JF_BUDGET ? NT_TIMEOUT : prepared==PC_JF_INPUT ? NT_INVALID_PARAMETER : NT_NO_MEMORY : 0;
}
int32_t pc_jf_session_set_wine_child_loader(PCJitFreeSession *session,const PCJitFreeModule *ntdll,
    const PCJitFreeClockProvider *clock,const PCJitFreeProcessConfig *config) {
    if(!session || session->state!=PC_JF_PROCESS_READY || session->child_provider || !ntdll || !clock ||
       !clock->counter || !clock->system_time || !config || !config->wine_loader_entry || !config->wine_user_thread_entry ||
       config->file_access_enabled!=1 || config->file_root_fd<0 || config->game_file_access_enabled>1 ||
       (config->game_file_access_enabled && config->game_file_root_fd<0) ||
       config->nls_count>16 || (config->nls_count && !config->nls) ||
       config->api_set_schema_bytes>1024*1024 || (config->api_set_schema_bytes && !config->api_set_schema) ||
       !ntdll->image || !ntdll->is_dll || ntdll->length<PAGE || ntdll->length>256*1024*1024ULL ||
       !ntdll->sections || !ntdll->section_count || ntdll->section_count>96 || ntdll->api_import_count || ntdll->tls ||
       !module_access(ntdll,config->wine_loader_entry,1,UC_PROT_EXEC) ||
       !module_access(ntdll,config->wine_user_thread_entry,1,UC_PROT_EXEC))return PC_JF_INPUT;
    struct stat capability;
    if(fstat(config->file_root_fd,&capability) || !S_ISDIR(capability.st_mode) ||
       (config->game_file_access_enabled &&
        (fstat(config->game_file_root_fd,&capability) || !S_ISDIR(capability.st_mode))))return PC_JF_INPUT;
#ifndef PC_JF_NATIVE_MEMORY
    if(config->native_memory)return PC_JF_INPUT;
#endif
#ifndef PC_JF_WINSOCK
    if(config->winsock_bridge)return PC_JF_INPUT;
#else
    if(config->winsock_bridge) {
        struct stat library;
        if(!config->unix_dispatcher_rva || (config->unix_dispatcher_rva&7) ||
           !module_access(ntdll,ntdll->base+config->unix_dispatcher_rva,8,UC_PROT_WRITE) ||
           config->winsock_library_fd<0 || fstat(config->winsock_library_fd,&library) ||
           !S_ISREG(library.st_mode) || library.st_size<=0)return PC_JF_INPUT;
    }
#endif
#ifndef PC_JF_OPENGL_LIFECYCLE
    if(config->opengl_bridge)return PC_JF_INPUT;
#else
    if(config->opengl_bridge) {
        struct stat library;
        if(!config->unix_dispatcher_rva || (config->unix_dispatcher_rva&7) ||
           !module_access(ntdll,ntdll->base+config->unix_dispatcher_rva,8,UC_PROT_WRITE) ||
           config->opengl_library_fd<0 || fstat(config->opengl_library_fd,&library) ||
           !S_ISREG(library.st_mode) || library.st_size<=0)return PC_JF_INPUT;
    }
#endif
#ifndef PC_JF_CRYPT32
    if(config->crypt32_bridge)return PC_JF_INPUT;
#else
    if(config->crypt32_bridge) {
        struct stat library;
        if(!config->unix_dispatcher_rva || (config->unix_dispatcher_rva&7) ||
           !module_access(ntdll,ntdll->base+config->unix_dispatcher_rva,8,UC_PROT_WRITE) ||
           config->crypt32_library_fd<0 || fstat(config->crypt32_library_fd,&library) ||
           !S_ISREG(library.st_mode) || library.st_size<=0)return PC_JF_INPUT;
    }
#endif
    if(config->metal_bridge || config->metal_dynamic_binding || config->metal_module_base) {
        struct stat library;
        if(!config->metal_bridge || config->metal_dynamic_binding!=1 || config->metal_module_base ||
           !config->unix_dispatcher_rva || (config->unix_dispatcher_rva&7) ||
           !module_access(ntdll,ntdll->base+config->unix_dispatcher_rva,8,UC_PROT_WRITE) ||
           config->metal_library_fd<0 || fstat(config->metal_library_fd,&library) ||
           !S_ISREG(library.st_mode) || library.st_size<=0)return PC_JF_INPUT;
    }
    for(uint32_t i=0;i<session->count;i++)if(session->processes[i]->state!=PC_JF_PROCESS_READY)return PC_JF_INPUT;
    size_t total=0;
    for(size_t i=0;i<config->nls_count;i++) {
        const PCJitFreeNlsData *nls=&config->nls[i];
        if(!nls->bytes || !nls->length || nls->length>16*1024*1024 || nls->length>32*1024*1024-total)return PC_JF_INPUT;
        total+=nls->length;
    }
    JFWineChildLoader *loader=calloc(1,sizeof(*loader));if(!loader)return PC_JF_ENGINE;
    loader->root=-1;loader->game_root=-1;loader->metal_library_fd=-1;
#ifdef PC_JF_WINSOCK
    loader->winsock_library_fd=-1;
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    loader->opengl_library_fd=-1;
#endif
#ifdef PC_JF_CRYPT32
    loader->crypt32_library_fd=-1;
#endif
    loader->template_owner.process.count=1;loader->config=*config;loader->clock=*clock;
#ifdef PC_JF_WINSOCK
    if(config->winsock_bridge) {
        loader->winsock_seed=pc_jf_winsock_create_peer(config->winsock_bridge);
        loader->winsock_library_fd=fcntl(config->winsock_library_fd,F_DUPFD_CLOEXEC,0);
        if(!loader->winsock_seed || loader->winsock_library_fd<0) { wine_child_loader_destroy(loader);return PC_JF_ENGINE; }
        loader->config.winsock_bridge=loader->winsock_seed;loader->config.winsock_library_fd=loader->winsock_library_fd;
    }
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    if(config->opengl_bridge) {
        loader->opengl_seed=pc_jf_opengl_create_peer(config->opengl_bridge);
        loader->opengl_library_fd=fcntl(config->opengl_library_fd,F_DUPFD_CLOEXEC,0);
        if(!loader->opengl_seed || loader->opengl_library_fd<0) { wine_child_loader_destroy(loader);return PC_JF_ENGINE; }
        loader->config.opengl_bridge=loader->opengl_seed;loader->config.opengl_library_fd=loader->opengl_library_fd;
    }
#endif
#ifdef PC_JF_CRYPT32
    if(config->crypt32_bridge) {
        loader->crypt32_seed=pc_jf_crypt32_create_peer(config->crypt32_bridge);
        loader->crypt32_library_fd=fcntl(config->crypt32_library_fd,F_DUPFD_CLOEXEC,0);
        if(!loader->crypt32_seed || loader->crypt32_library_fd<0) { wine_child_loader_destroy(loader);return PC_JF_ENGINE; }
        loader->config.crypt32_bridge=loader->crypt32_seed;loader->config.crypt32_library_fd=loader->crypt32_library_fd;
    }
#endif
    if(config->metal_bridge) {
        loader->metal_seed=pc_jf_metal_create_peer(config->metal_bridge);
        loader->metal_library_fd=fcntl(config->metal_library_fd,F_DUPFD_CLOEXEC,0);
        if(!loader->metal_seed || loader->metal_library_fd<0) { wine_child_loader_destroy(loader);return PC_JF_ENGINE; }
        loader->config.metal_bridge=loader->metal_seed;loader->config.metal_library_fd=loader->metal_library_fd;
    }
#ifdef PC_JF_NATIVE_MEMORY
    if(config->native_memory) {
        loader->native_seed=pc_jf_native_memory_create_peer(config->native_memory);
        if(!loader->native_seed) { wine_child_loader_destroy(loader);return PC_JF_ENGINE; }
        loader->config.native_memory=loader->native_seed;
    }
#endif
    if(!process_copy_modules(&loader->template_owner,ntdll,1)) { wine_child_loader_destroy(loader);return PC_JF_ENGINE; }
    loader->root=fcntl(config->file_root_fd,F_DUPFD_CLOEXEC,0);
    struct stat root;
    if(loader->root<0 || fstat(loader->root,&root) || !S_ISDIR(root.st_mode)) { wine_child_loader_destroy(loader);return PC_JF_INPUT; }
    loader->config.file_root_fd=loader->root;
    loader->config.game_file_root_fd=-1;
    if(config->game_file_access_enabled) {
        loader->game_root=fcntl(config->game_file_root_fd,F_DUPFD_CLOEXEC,0);
        if(loader->game_root<0 || fstat(loader->game_root,&root) || !S_ISDIR(root.st_mode)) {
            wine_child_loader_destroy(loader);return PC_JF_INPUT;
        }
        loader->config.game_file_root_fd=loader->game_root;
    }
    for(size_t i=0;i<config->nls_count;i++) {
        loader->nls[i]=config->nls[i];loader->nls[i].bytes=malloc(config->nls[i].length);
        if(!loader->nls[i].bytes) { wine_child_loader_destroy(loader);return PC_JF_ENGINE; }
        memcpy((void *)loader->nls[i].bytes,config->nls[i].bytes,config->nls[i].length);
    }
    loader->config.nls=loader->nls;
    if(config->api_set_schema_bytes) {
        loader->schema=malloc(config->api_set_schema_bytes);
        if(!loader->schema) { wine_child_loader_destroy(loader);return PC_JF_ENGINE; }
        memcpy(loader->schema,config->api_set_schema,config->api_set_schema_bytes);
    }
    loader->config.api_set_schema=loader->schema;
    session->child_provider=wine_child_loader_create;session->child_context=loader;
    session->destroy_child_context=wine_child_loader_destroy;return PC_JF_OK;
}

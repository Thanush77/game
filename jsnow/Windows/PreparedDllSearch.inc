/* Included once by PreparedWin32.c. Original bounded filesystem search stage;
 * not dynamic module loading, reference acquisition or host OS search paths. */
enum { JND_APPLICATION=0x200,JND_USER=0x400,JND_SYSTEM32=0x800,JND_DEFAULT=0x1000,
       JND_FLAGS=JND_APPLICATION|JND_USER|JND_SYSTEM32|JND_DEFAULT };
static uint32_t jnd_expanded(uint32_t flags) {
    return (flags&~JND_DEFAULT) | ((flags&JND_DEFAULT) ? JND_APPLICATION|JND_USER|JND_SYSTEM32:0);
}
static int jnd_set_default(JNPreparedWin32 *state,uint32_t flags) {
    if(!state || !jn_prepared_files_sealed(state->files) || state->files->reading)return JN_FILES_UNSUPPORTED;
    if(!flags || (flags&~JND_FLAGS))return 87;
    state->dll_search.flags=flags;return JN_FILES_OK;
}
int jn_prepared_win32_configure_dll_search(JNPreparedWin32 *state,const char *application,const char *system32) {
    if(!state || state->process_id || state->dll_search.configured || !jn_prepared_files_sealed(state->files))return 0;
    char app[JN_FILES_PATH_BYTES],sys[JN_FILES_PATH_BYTES];JNPreparedFileInfo info;
    const char *input[2]={application,system32};char *output[2]={app,sys};
    for(unsigned i=0;i<2;i++) {
        size_t length;if(!jnf_text(input[i],&length) || length<3 || input[i][1]!=':' ||
            (input[i][2]!='\\' && input[i][2]!='/') || jnf_path(input[i],"c:\\",output[i]) ||
            jn_prepared_files_info(state->files,output[i],1,&info) || info.kind!=JN_FILES_DIRECTORY)return 0;
    }
    strcpy(state->dll_search.application,app);strcpy(state->dll_search.system32,sys);
    state->dll_search.configured=1;return 1;
}
static int jnd_name(const char *name) {
    if(!name)return 0;size_t n=0;
    while(n<128 && name[n]) {
        unsigned c=(unsigned char)name[n];
        if(!((c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') || c=='_' || c=='-' || c=='.'))return 0;
        n++;
    }
    if(n<=4 || n==128)return 0;
    return name[n-4]=='.' && (name[n-3]=='d' || name[n-3]=='D') &&
        (name[n-2]=='l' || name[n-2]=='L') && (name[n-1]=='l' || name[n-1]=='L');
}
int jn_prepared_win32_dll_candidate(JNPreparedWin32 *state,const char *name,uint32_t flags,JNPreparedDllCandidate *out) {
    if(!state || !out || !state->dll_search.configured || !jnd_name(name))return JN_FILES_UNSUPPORTED;
    if(!jn_prepared_files_sealed(state->files))return state->files->cancelled ? JN_FILES_CANCELLED:JN_FILES_UNSUPPORTED;
    /* Other LoadLibraryEx modes, including DLL_LOAD_DIR, need their own path
     * and dependency context. Do not reinterpret them as a default search. */
    if(flags&~JND_FLAGS)return JN_FILES_UNSUPPORTED;
    if(!flags)flags=state->dll_search.flags;
    if(!flags)return JN_FILES_UNSUPPORTED; /* No guessed standard/PATH search. */
    flags=jnd_expanded(flags);
    const char *roots[2]={state->dll_search.application,state->dll_search.system32};
    const uint32_t bits[2]={JND_APPLICATION,JND_SYSTEM32};
    for(unsigned i=0;i<2;i++)if(flags&bits[i]) {
        char path[JN_FILES_PATH_BYTES];size_t r=strlen(roots[i]),n=strlen(name);
        if(r+(r>3)+n>=sizeof(path))return JN_FILES_UNSUPPORTED;
        memcpy(path,roots[i],r);if(r>3)path[r++]='\\';memcpy(path+r,name,n+1);
        JNPreparedFileInfo info;int error=jn_prepared_files_info(state->files,path,0,&info);
        if(error==2 || error==3)continue;
        if(error)return error;
        if(info.kind==JN_FILES_LINK) {
            error=jn_prepared_files_info(state->files,path,1,&info);
            if(error)return error==2 || error==3 ? JN_FILES_UNSUPPORTED:error;
        }
        if(info.kind!=JN_FILES_FILE)return JN_FILES_UNSUPPORTED;
        JNPreparedDllCandidate candidate={0};
        if(jnf_path(path,"c:\\",candidate.path))return JN_FILES_UNSUPPORTED;
        candidate.file=info.file;candidate.bytes=info.bytes;*out=candidate;return JN_FILES_OK;
    }
    /* USER_DIRS is a real empty list until Add/SetDllDirectory is implemented.
     * There is no current-directory/PATH/network/host fallback. */
    return 126;
}

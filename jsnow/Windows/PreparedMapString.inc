/* Checked nine-argument x64 Windows adapter. Source is copied before mapping;
 * no guest address reaches the Unicode mapper or a host locale API. */
#ifndef JN_MAP_ALLOC
#define JN_MAP_ALLOC malloc
#else
extern void *JN_MAP_ALLOC(size_t);
#endif
static int jnm_guest(JNPreparedWin32 *state,JNPreparedCPU *cpu,uint64_t locale,uint32_t flags,
    uint64_t source,int32_t length) {
    uint64_t output,capacity_raw,version,reserved,handle;
    if(!stack_argument(cpu,4,&output) || !stack_argument(cpu,5,&capacity_raw) ||
       !stack_argument(cpu,6,&version) || !stack_argument(cpu,7,&reserved) || !stack_argument(cpu,8,&handle))
        return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,cpu->reg[4]);
    int32_t capacity=(int32_t)(uint32_t)capacity_raw;
    if(!source || !length || capacity<0 || reserved)return win32_error_result(cpu,0,87);
    unsigned error=jn_casing_flags(flags);
    if(error)return error==50?jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,flags):win32_error_result(cpu,0,error);
    if(version || handle)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,version?version:handle);
    if(capacity && !output)return win32_error_result(cpu,0,122);
    /* In-place plain upper/lower is documented. Additional in-place modes and
     * partially overlapping guest ranges lack a qualified contract. Stop them
     * rather than guessing either a Windows error or a successful result. */
    if(capacity && source==output && (flags&~UINT32_C(0x300)))
        return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,output);
    unsigned selected;int picked=jnc_locale(state,cpu,locale,&selected);
    if(!picked)return 0;if(picked<0)return win32_error_result(cpu,0,87);
    uint16_t *copy=NULL;size_t units=0;int copied=jnc_string(cpu,source,length,&copy,&units);
    if(copied<=0)return copied<0?win32_error_result(cpu,0,8):0;
    if(length<0)units++; /* jnc_string retained the terminator in this snapshot. */
    size_t required=0;error=jn_casing_transform(selected,flags,copy,units,NULL,0,&required);
    if(error) { free(copy);return error==50?jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,source):win32_error_result(cpu,0,error); }
    if(!capacity) { free(copy);cpu->reg[0]=(uint32_t)required;return 1; }
    if((size_t)capacity<required) { free(copy);return win32_error_result(cpu,0,122); }
    if(source>UINT64_MAX-units*2 || output>UINT64_MAX-required*2) {
        free(copy);return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,source>UINT64_MAX-units*2?source:output);
    }
    if(source!=output && source<output+required*2 && output<source+units*2) {
        free(copy);return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,output);
    }
    void *destination=jn_prepared_memory(cpu,output,required*2,1);
    if(!destination) { free(copy);return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,output); }
    uint16_t *payload=JN_MAP_ALLOC(required*2);
    if(!payload) { free(copy);return win32_error_result(cpu,0,8); }
    size_t written=0;error=jn_casing_transform(selected,flags,copy,units,payload,required,&written);
    free(copy);
    if(error || written!=required) { free(payload);return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,source); }
    memcpy(destination,payload,required*2);free(payload);cpu->reg[0]=(uint32_t)required;return 1;
}

/* Checked guest adapter. The immutable weighted engine is included above;
 * no guest pointer is passed directly to it or to any host locale API. */
int jn_prepared_win32_configure_locales(JNPreparedWin32 *state,const char *user,const char *system) {
    unsigned u,s,du,ds;
    if(!state || state->process_id || !jn_collation_locale(user,&u) || !jn_collation_locale(system,&s) ||
       !jn_date_locale(user,&du) || !jn_date_locale(system,&ds))return 0;
    state->nls.user=u;state->nls.system=s;state->nls.user_locale=du;state->nls.system_locale=ds;
    state->user_locale_name_canonical=jnln_canonical_profile(user,du);
    state->nls.configured=1;return 1;
}
static int jnc_locale(JNPreparedWin32 *state,JNPreparedCPU *cpu,uint64_t address,unsigned *selected) {
    if(!address) {
        if(!state->nls.configured)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
        *selected=state->nls.user;return 1;
    }
    char name[85];size_t i;
    for(i=0;i<85;i++) {
        if(address>UINT64_MAX-2*i)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address);
        const uint8_t *p=jn_prepared_memory(cpu,address+2*i,2,0);uint16_t ch;
        if(!p)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address+2*i);
        memcpy(&ch,p,2);
        if(ch>127)return -1;
        name[i]=(char)ch;if(!ch)break;
    }
    if(i==85)return -1;
    if(!strcmp(name,"!x-sys-default-locale")) {
        if(!state->nls.configured)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,address);
        *selected=state->nls.system;return 1;
    }
    return jn_collation_locale(name,selected)?1:-1;
}
/* 1=copy available,0=explicit guest stop,-1=host allocation failed. A negative
 * Windows INT means terminated input, not an unsigned allocation size. */
static int jnc_string(JNPreparedCPU *cpu,uint64_t address,int32_t length,uint16_t **copy,size_t *count) {
    size_t units=length<0?JN_COLLATION_MAX_UNITS:(uint32_t)length;
    if(units>JN_COLLATION_MAX_UNITS)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,address);
    uint16_t *buffer=malloc((units+1)*sizeof(*buffer));if(!buffer)return -1;
    size_t i;
    for(i=0;i<units+(length<0);i++) {
        if(address>UINT64_MAX-2*i) { free(buffer);return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address); }
        const uint8_t *p=jn_prepared_memory(cpu,address+2*i,2,0);
        if(!p) { free(buffer);return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address+2*i); }
        uint16_t ch;memcpy(&ch,p,2);
        if(length<0 && !ch)break;
        if(i==units) { free(buffer);return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,address); }
        buffer[i]=ch;
    }
    *count=i;buffer[i]=0;*copy=buffer;return 1;
}
static int jnc_compare(JNPreparedWin32 *state,JNPreparedCPU *cpu,uint64_t locale,uint32_t flags,
                       uint64_t first,int32_t length1) {
    uint64_t second,length2,version,reserved,parameter;
    if(!stack_argument(cpu,4,&second) || !stack_argument(cpu,5,&length2) ||
       !stack_argument(cpu,6,&version) || !stack_argument(cpu,7,&reserved) || !stack_argument(cpu,8,&parameter))
        return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,cpu->reg[4]);
    if(reserved || parameter)return win32_error_result(cpu,0,87);
    if(flags&~JN_COLLATION_FLAGS)return win32_error_result(cpu,0,1004);
    /* Version-selected sorting requires a qualified NLSVERSIONINFO model.
     * Do not ignore a valid non-NULL request or claim it was honored. */
    if(version)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,version);
    if(!first || !second)return win32_error_result(cpu,0,87);
    unsigned selected;int locale_result=jnc_locale(state,cpu,locale,&selected);
    if(!locale_result)return 0;if(locale_result<0)return win32_error_result(cpu,0,87);
    uint16_t *a=NULL,*b=NULL;size_t na=0,nb=0;int result=jnc_string(cpu,first,length1,&a,&na);
    if(result<=0)return result<0?win32_error_result(cpu,0,8):0;
    result=jnc_string(cpu,second,(int32_t)(uint32_t)length2,&b,&nb);
    if(result<=0) { free(a);return result<0?win32_error_result(cpu,0,8):0; }
    int comparison=0;unsigned error=jn_collation_compare(selected,flags,a,na,b,nb,&comparison);
    free(a);free(b);
    if(error==50)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,first);
    if(error)return win32_error_result(cpu,0,error);
    cpu->reg[0]=(uint32_t)comparison;return 1;
}

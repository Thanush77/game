/* The owner configures a virtual Windows user, not a host OS locale. Aliases
 * used for comparison/date rows do not necessarily preserve SNAME identity.
 * Record canonical-profile scope at configuration rather than guessing later. */
static int jnln_canonical_profile(const char *name,unsigned row) {
    const uint16_t *canonical=jnli_pool+jnli_records[row].text[0];
    size_t i=0;
    for(;name[i]&&canonical[i];i++) {
        unsigned a=(unsigned char)name[i],b=canonical[i];
        if(a=='_')a='-';if(a>='A'&&a<='Z')a+=32;
        if(b=='_')b='-';
        if(b>='A'&&b<='Z')b+=32;
        if(a!=b)return 0;
    }
    return !name[i]&&!canonical[i];
}
static int jnln_get(JNPreparedWin32 *state,JNPreparedCPU *cpu,uint64_t output,uint64_t capacity_raw) {
    int32_t capacity=(int32_t)(uint32_t)capacity_raw;
    /* The primary API contract establishes positive-sized output, including
     * short/NULL failure. Zero queries and negative lengths are not yet
     * independently established for this API; never borrow another API's rule. */
    if(capacity<=0)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,capacity_raw);
    if(!state->nls.configured||!state->user_locale_name_canonical)
        return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,output);
    if(!output)return win32_error_result(cpu,0,122);
    uint16_t name[85];size_t required=0;
    unsigned error=jn_locale_info(state->nls.user_locale,0x5c,name,85,&required);
    if(error)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,state->nls.user_locale);
    if((size_t)capacity<required)return win32_error_result(cpu,0,122);
    void *p=jn_prepared_memory(cpu,output,required*2,1);
    if(!p)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,output);
    memcpy(p,name,required*2);cpu->reg[0]=(uint32_t)required;return 1;
}

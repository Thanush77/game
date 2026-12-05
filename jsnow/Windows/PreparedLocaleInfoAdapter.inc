/* Four-register adapter. Only immutable baseline preferences are supported.
 * Date configuration does not declare a generic numeric/currency/UI profile. */
static int jnli_guest(JNPreparedWin32 *state,JNPreparedCPU *cpu,uint64_t locale,uint32_t type,
                       uint64_t output,uint64_t capacity_raw) {
    int32_t capacity=(int32_t)(uint32_t)capacity_raw;
    if(capacity<0||(capacity&&!output))return win32_error_result(cpu,0,87);
    unsigned row;int selected=jnd_guest_locale(state,cpu,locale,&row);
    if(!selected)return 0;if(selected<0)return win32_error_result(cpu,0,87);
    if(locale) {
        /* Date aliases share a row but custom-sort names can have distinct
         * SNAME results. Until that selection model is qualified, stop rather
         * than silently discard the alias/sort identity. Case/_ normalizes. */
        char normalized[85];size_t i;
        for(i=0;i<85;i++) {
            const void *p=jn_prepared_memory(cpu,locale+2*i,2,0);uint16_t c;
            if(!p)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,locale+2*i);
            memcpy(&c,p,2);normalized[i]=c=='_'?'-':c>='A'&&c<='Z'?(char)(c+32):(char)c;if(!c)break;
        }
        if(strcmp(normalized,"!x-sys-default-locale")) {
            const uint16_t *canonical=jnli_pool+jnli_records[row].text[0];
            for(i=0;normalized[i]&&canonical[i];i++) {
                uint16_t c=canonical[i];if(c>='A'&&c<='Z')c+=32;
                if((unsigned char)normalized[i]!=c)break;
            }
            if(normalized[i]||canonical[i])return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,locale);
        }
    }
    uint16_t payload[JN_LI_MAX_UNITS];size_t required=0;
    unsigned error=jn_locale_info(row,type,payload,JN_LI_MAX_UNITS,&required);
    if(error)return error==50?jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,type):win32_error_result(cpu,0,error);
    if(capacity) {
        if((size_t)capacity<required)return win32_error_result(cpu,0,122);
        void *p=jn_prepared_memory(cpu,output,required*2,1);
        if(!p)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,output);
        memcpy(p,payload,required*2);
    }
    cpu->reg[0]=(uint32_t)required;return 1;
}

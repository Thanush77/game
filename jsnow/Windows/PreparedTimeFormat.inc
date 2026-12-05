/* Six-argument checked Windows adapter. The time profile is independent of date
 * and general NLS preferences. No host timezone, clock or registry is guessed. */
#ifndef JN_TIME_ALLOC
#define JN_TIME_ALLOC malloc
#else
extern void *JN_TIME_ALLOC(size_t);
#endif
int jn_prepared_win32_configure_time_environment(JNPreparedWin32 *state,JNPreparedLocalTimeSource clock,void *context) {
    if(!state||state->process_id||(!clock&&context))return 0;
    state->time_environment.clock=clock;state->time_environment.context=context;
    state->time_environment.configured=1;return 1;
}
static int jnt_guest_picture(JNPreparedCPU *cpu,uint64_t address,uint16_t **copy,size_t *length) {
    uint16_t *text=JN_TIME_ALLOC((JN_TIME_MAX_PICTURE+1)*2);if(!text)return -1;
    for(size_t i=0;i<=JN_TIME_MAX_PICTURE;i++) {
        if(address>UINT64_MAX-2*i) { free(text);return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address); }
        const void *p=jn_prepared_memory(cpu,address+2*i,2,0);
        if(!p) { free(text);return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address+2*i); }
        uint16_t c;memcpy(&c,p,2);text[i]=c;
        if(!c) { *copy=text;*length=i;return 1; }
    }
    free(text);return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,address);
}
static int jnt_format(JNPreparedWin32 *state,JNPreparedCPU *cpu,uint64_t locale,uint32_t flags,
                       uint64_t supplied,uint64_t picture_address) {
    uint64_t output,capacity_raw;
    if(!stack_argument(cpu,4,&output)||!stack_argument(cpu,5,&capacity_raw))
        return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,cpu->reg[4]);
    int32_t capacity=(int32_t)(uint32_t)capacity_raw;
    if(capacity<0||(capacity&&!output))return win32_error_result(cpu,0,87);
    if((flags&~JN_TIME_FLAGS)||(picture_address&&(flags&UINT32_C(0x80000000))))return win32_error_result(cpu,0,1004);
    unsigned row;int selected=jnd_guest_locale(state,cpu,locale,&row);
    if(!selected)return 0;if(selected<0)return win32_error_result(cpu,0,87);
    if(!state->time_environment.configured&&!(flags&UINT32_C(0x80000000)))
        return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,locale);
    uint16_t fields[8];
    if(supplied) {
        const void *p=jn_prepared_memory(cpu,supplied,sizeof(fields),0);
        if(!p)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,supplied);memcpy(fields,p,sizeof(fields));
    }else {
        memset(fields,0,sizeof(fields));
        if(!state->time_environment.clock||!state->time_environment.clock(state->time_environment.context,fields)||jn_time_valid(fields))
            return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
    }
    uint16_t *picture=NULL;size_t units=0;
    if(picture_address) {
        int copied=jnt_guest_picture(cpu,picture_address,&picture,&units);
        if(copied<=0)return copied<0?win32_error_result(cpu,0,8):0;
    }
    size_t required=0;unsigned error=jn_time_format(row,flags,fields,picture,units,NULL,0,&required);
    if(error) { free(picture);return error==50?jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,picture_address):win32_error_result(cpu,0,error); }
    if(!capacity) { free(picture);cpu->reg[0]=(uint32_t)required;return 1; }
    if((size_t)capacity<required) { free(picture);return win32_error_result(cpu,0,122); }
    uint16_t *buffer=JN_TIME_ALLOC(required*2);if(!buffer) { free(picture);return win32_error_result(cpu,0,8); }
    size_t written=0;error=jn_time_format(row,flags,fields,picture,units,buffer,required,&written);
    if(error||written!=required) { free(picture);free(buffer);return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,picture_address); }
    void *p=jn_prepared_memory(cpu,output,required*2,1);
    if(!p) { free(picture);free(buffer);return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,output); }
    memcpy(p,buffer,required*2);free(picture);free(buffer);cpu->reg[0]=(uint32_t)required;return 1;
}

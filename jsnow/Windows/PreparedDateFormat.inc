/* Checked seven-argument adapter. Guest buffers never reach the native parser.
 * The trusted owner explicitly chooses immutable defaults/no user overrides
 * and supplies the local-date source when NULL SYSTEMTIME is required. */
#ifndef JN_DATE_ALLOC
#define JN_DATE_ALLOC malloc
#else
extern void *JN_DATE_ALLOC(size_t);
#endif
int jn_prepared_win32_configure_date_environment(JNPreparedWin32 *state,JNPreparedLocalDateSource clock,void *context) {
    if(!state || state->process_id || (!clock&&context))return 0;
    state->date.clock=clock;state->date.context=context;state->date.configured=1;return 1;
}
static int jnd_guest_locale(JNPreparedWin32 *state,JNPreparedCPU *cpu,uint64_t address,unsigned *row) {
    if(!address) {
        if(!state->nls.configured)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
        *row=state->nls.user_locale;return 1;
    }
    char name[85];size_t i;
    for(i=0;i<85;i++) {
        if(address>UINT64_MAX-2*i)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address);
        const uint8_t *p=jn_prepared_memory(cpu,address+2*i,2,0);uint16_t c;
        if(!p)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address+2*i);
        memcpy(&c,p,2);if(c>127)return -1;
        name[i]=c=='_'?'-':c>='A'&&c<='Z'?(char)(c+32):(char)c;if(!c)break;
    }
    if(i==85)return -1;
    if(!strcmp(name,"!x-sys-default-locale")) {
        if(!state->nls.configured)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,address);
        *row=state->nls.system_locale;return 1;
    }
    return jn_date_locale(name,row)?1:-1;
}
static int jnd_guest_picture(JNPreparedCPU *cpu,uint64_t address,uint16_t **copy,size_t *length) {
    uint16_t *text=JN_DATE_ALLOC((JN_DATE_MAX_PICTURE+1)*2);if(!text)return -1;
    for(size_t i=0;i<=JN_DATE_MAX_PICTURE;i++) {
        if(address>UINT64_MAX-2*i) { free(text);return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address); }
        const uint8_t *p=jn_prepared_memory(cpu,address+2*i,2,0);
        if(!p) { free(text);return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address+2*i); }
        uint16_t c;memcpy(&c,p,2);text[i]=c;
        if(!c) { *copy=text;*length=i;return 1; }
    }
    free(text);return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,address);
}
static int jnd_format(JNPreparedWin32 *state,JNPreparedCPU *cpu,uint64_t locale,uint32_t flags,
                       uint64_t supplied,uint64_t picture_address) {
    uint64_t output,capacity_raw,calendar;
    if(!stack_argument(cpu,4,&output)||!stack_argument(cpu,5,&capacity_raw)||!stack_argument(cpu,6,&calendar))
        return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,cpu->reg[4]);
    int32_t capacity=(int32_t)(uint32_t)capacity_raw;
    if(calendar||capacity<0||(capacity&&!output))return win32_error_result(cpu,0,87);
    if(flags&~JN_DATE_FLAGS)return win32_error_result(cpu,0,1004);
    unsigned row;int selected=jnd_guest_locale(state,cpu,locale,&row);
    if(!selected)return 0;if(selected<0)return win32_error_result(cpu,0,87);
    if(!state->date.configured&&!(flags&0x80000000U))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,locale);
    uint16_t fields[8]={0};
    if(supplied) {
        const void *p=jn_prepared_memory(cpu,supplied,sizeof(fields),0);
        if(!p)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,supplied);memcpy(fields,p,sizeof(fields));
    }else {
        unsigned day;
        if(!state->date.clock||!state->date.clock(state->date.context,fields)||jn_date_weekday(fields,&day))
            return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
    }
    uint16_t *picture=NULL;size_t units=0;
    if(picture_address) {
        int copied=jnd_guest_picture(cpu,picture_address,&picture,&units);
        if(copied<=0)return copied<0?win32_error_result(cpu,0,8):0;
    }
    size_t required=0;unsigned error=jn_date_format(row,flags,fields,picture,units,NULL,0,&required);
    if(error) { free(picture);return error==50?jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,picture_address):win32_error_result(cpu,0,error); }
    if(!capacity) { free(picture);cpu->reg[0]=(uint32_t)required;return 1; }
    if((size_t)capacity<required) { free(picture);return win32_error_result(cpu,0,122); }
    uint16_t *buffer=JN_DATE_ALLOC(required*2);
    if(!buffer) { free(picture);return win32_error_result(cpu,0,8); }
    size_t written=0;error=jn_date_format(row,flags,fields,picture,units,buffer,required,&written);
    if(error||written!=required) { free(picture);free(buffer);return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,picture_address); }
    void *destination=jn_prepared_memory(cpu,output,required*2,1);
    if(!destination) { free(picture);free(buffer);return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,output); }
    memcpy(destination,buffer,required*2);free(buffer);free(picture);cpu->reg[0]=(uint32_t)required;return 1;
}

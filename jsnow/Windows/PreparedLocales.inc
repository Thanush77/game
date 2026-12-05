/* Original native enumeration of this runtime's supported locale-name set.
 * No Wine execution code, host locale API or fake fixed English-only result.
 * General locale formatting/collation is not implemented by this service. */
#include "PreparedLocaleData.inc"
typedef struct {
    JNPreparedWin32 *owner;
    size_t next;
    uint32_t flags;
    uint64_t parameter,buffer;
} JNLocaleEnumeration;
static int jnl_next(void *opaque,JNPreparedCPU *cpu,uint64_t arguments[4]) {
    JNLocaleEnumeration *cursor=opaque;
    while(cursor->next<JN_LOCALE_COUNT) {
        const JNLocaleRecord *record=jn_locale_records+cursor->next++;
        if(cursor->flags && !(cursor->flags&record->flags))continue;
        uint8_t *buffer=jn_prepared_memory(cpu,cursor->buffer,170,1);if(!buffer)return -1;
        size_t length=strlen(record->name);if(length>=85)return -1;
        memset(buffer,0,170);
        for(size_t i=0;i<length;i++) { uint16_t ch=(unsigned char)record->name[i];memcpy(buffer+2*i,&ch,2); }
        arguments[0]=cursor->buffer;arguments[1]=record->flags;arguments[2]=cursor->parameter;arguments[3]=0;
        return 1;
    }
    return 0;
}
static void jnl_dispose(void *opaque,int complete) {
    (void)complete;JNLocaleEnumeration *cursor=opaque;
    (void)release(cursor->owner,cursor->buffer,ALLOCATION_LOCALE_ENUM);free(cursor);
}
static int jnl_enumerate(JNPreparedWin32 *state,JNPreparedCPU *cpu,uint64_t callback,uint32_t flags,uint64_t parameter,uint64_t reserved) {
    if(!callback || reserved)return win32_error_result(cpu,0,87);
    /* LOCALE_REPLACEMENT is an output classification, not a legal input flag.
     * SUPPLEMENTAL is valid but selects none in the modeled immutable set. */
    if(flags&~UINT32_C(0x37))return win32_error_result(cpu,0,1004);
    if(!jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1))return 0;
    JNLocaleEnumeration *cursor=calloc(1,sizeof(*cursor));if(!cursor)return win32_error_result(cpu,0,8);
    cursor->owner=state;cursor->flags=flags;cursor->parameter=parameter;
    cursor->buffer=allocate(state,170,ALLOCATION_LOCALE_ENUM);
    if(!cursor->buffer) { free(cursor);return win32_error_result(cpu,0,8); }
    JNPreparedBoolEnumerator hooks={cursor,jnl_next,jnl_dispose};
    if(!jn_prepared_enumerate_callbacks(cpu,callback,JN_LOCALE_COUNT,&hooks)) { jnl_dispose(cursor,0);return 0; }
    cpu->reg[0]=1;return 1; /* Also success when the callback ends enumeration. */
}

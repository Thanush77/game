// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeCrypt32Bridge.h"
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
extern int32_t (*const crypt32_unix_call_funcs[7])(void *);
static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static uint32_t users,attach_status;
typedef struct { uint8_t *data;uint32_t bytes; } Certificate;
// Bounded immutable copies of the original enumerator's consumptive global
// list live for the native provider's program lifetime. Guest peers each start
// at index zero. No certificate or validation result is synthesized.
static Certificate roots[256];
static uint32_t root_count,root_bytes;
static int root_complete;
static int32_t root_error;
static int32_t original(void *context,uint32_t code,void *args,size_t bytes) {
    (void)context;const size_t sizes[]={0,0,32,24,32,8,24};
    if(code>=6 || bytes!=sizes[code] || (bytes && !args))return (int32_t)0xc000000dU;
    pthread_mutex_lock(&lock);int32_t status;
    if(code==0) {
        status=users ? (int32_t)attach_status : crypt32_unix_call_funcs[0](NULL);
        if(status>=0) { users++;attach_status=(uint32_t)status; }
    } else if(!users)status=(int32_t)0xc0000135U;
    else if(code==1) { status=--users ? 0 : crypt32_unix_call_funcs[1](NULL); }
    else status=crypt32_unix_call_funcs[code](args);
    pthread_mutex_unlock(&lock);return status;
}
static int32_t original_root(void *context,uint32_t index,void *buffer,uint32_t size,uint32_t *needed) {
    (void)context;
    if(!needed || (size && !buffer))return (int32_t)0xc000000dU;
    pthread_mutex_lock(&lock);int32_t status=(int32_t)0xc0000135U;
    if(!users)goto done;
    while(index>=root_count && !root_complete && !root_error) {
        uint32_t bytes=0;
        struct { uint64_t buffer;uint32_t size,padding;uint64_t needed; } args={0,0,0,(uint64_t)(uintptr_t)&bytes};
        status=crypt32_unix_call_funcs[6](&args);
        if((uint32_t)status==0x8000001aU) { root_complete=1;break; }
        if(status) { root_error=status;break; }
        if(!bytes || bytes>1024*1024 || root_count==256 || bytes>8*1024*1024-root_bytes) {
            root_error=(int32_t)0xc0000017U;break;
        }
        uint8_t *data=calloc(1,bytes);if(!data) { root_error=(int32_t)0xc0000017U;break; }
        uint32_t original_size=bytes;args.buffer=(uint64_t)(uintptr_t)data;args.size=bytes;
        status=crypt32_unix_call_funcs[6](&args);
        if(status || bytes!=original_size) { free(data);root_error=status ? status : (int32_t)0xc0000001U;break; }
        roots[root_count++]=(Certificate){data,bytes};root_bytes+=bytes;
    }
    if(index<root_count) {
        *needed=roots[index].bytes;
        if(buffer && size>=*needed)memcpy(buffer,roots[index].data,*needed);
        status=0;
    } else status=root_error ? root_error : (int32_t)0x8000001aU;
done:
    pthread_mutex_unlock(&lock);return status;
}
PCJitFreeCrypt32Provider pc_jf_crypt32_ios_provider(void) {
    return (PCJitFreeCrypt32Provider){NULL,original,original_root};
}

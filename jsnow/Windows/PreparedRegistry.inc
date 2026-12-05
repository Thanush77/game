/* Included once by PreparedWin32 or the standalone snapshot check, following
 * the existing PreparedFiles implementation arrangement. */
#include "PreparedRegistry.h"
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>

#define JNR_KEYS 64U
#define JNR_VALUES 128U
#define JNR_HANDLES 64U
#define JNR_DATA_BYTES 65536U
#define JNR_KEY_COMPONENT_CHARS 255U
#define JNR_HANDLE_BASE UINT64_C(0x620000000000)
#define JNR_HANDLE_IDENTITIES UINT64_C(0x8000000)
static atomic_uint_fast64_t jnr_next_identity=1;
typedef struct { unsigned root;uint32_t access;char path[JN_REGISTRY_MAX_PATH]; } RegistryKey;
typedef struct { unsigned key;uint32_t type,offset,bytes;char name[JN_REGISTRY_MAX_VALUE_NAME]; } RegistryValue;
typedef struct { uint64_t token;unsigned key;uint32_t access;int active; } RegistryHandle;
struct JNPreparedRegistry {
    unsigned key_count,value_count,data_end;
    int sealed;
    void *owner;
    RegistryKey keys[JNR_KEYS];
    RegistryValue values[JNR_VALUES];
    RegistryHandle handles[JNR_HANDLES];
    uint8_t data[JNR_DATA_BYTES];
};
static int jnr_root_index(unsigned root){
    switch(root){case 0:return 0;case 1:return 1;case 2:return 2;case 3:return 3;case 5:return 4;default:return -1;}
}
uint64_t jn_prepared_registry_root(unsigned root){
    return jnr_root_index(root)<0 ? 0:UINT64_C(0xffffffff80000000)+root;
}
static int jnr_predefined(uint64_t handle){
    const unsigned roots[]={0,1,2,3,5};
    for(unsigned i=0;i<5;i++)if((uint32_t)handle==(uint32_t)jn_prepared_registry_root(roots[i]))return (int)i;
    return -1;
}
/* Fold only admitted ASCII. Unicode requires a separately established Windows
 * casing model; silently applying C locale rules would be incorrect.
 * Key paths admit at most 255 ASCII characters per component, matching
 * Microsoft.Win32.RegistryKey.ValidateKeyName's conservative bound. This does
 * not establish Windows' total-path limit or constrain value-name components. */
static int jnr_name_copy(const char *input,char *output,size_t capacity,int path){
    if(!input || !output || !capacity)return 0;
    unsigned previous=0,component=0;
    for(size_t i=0;i<capacity;i++){
        unsigned c=(unsigned char)input[i];
        if(!c){if(path && previous=='\\')return 0;output[i]=0;return 1;}
        if(c<32 || c>=127 || (path && c=='\\' && (!i || previous=='\\')))return 0;
        if(path){
            if(c=='\\')component=0;
            else if(++component>JNR_KEY_COMPONENT_CHARS)return 0;
        }
        output[i]=(char)(c>='A' && c<='Z' ? c+32:c);previous=c;
    }
    return 0;
}
static int jnr_find_key(const JNPreparedRegistry *state,unsigned root,const char *path){
    for(unsigned i=0;i<state->key_count;i++)if(state->keys[i].root==root && !strcmp(state->keys[i].path,path))return (int)i;
    return -1;
}
JNPreparedRegistry *jn_prepared_registry_create(void){
    JNPreparedRegistry *s=calloc(1,sizeof(*s));if(!s)return NULL;
    const unsigned roots[]={0,1,2,3,5};
    for(unsigned i=0;i<5;i++)s->keys[s->key_count++]=(RegistryKey){.root=roots[i],.access=JN_REGISTRY_KEY_READ};
    return s;
}
void jn_prepared_registry_destroy(JNPreparedRegistry *s){if(s && !s->owner)free(s);}
int jn_prepared_registry_add_key(JNPreparedRegistry *s,unsigned root,const char *path,uint32_t access){
    char key[JN_REGISTRY_MAX_PATH],parent[JN_REGISTRY_MAX_PATH];
    if(!s || s->sealed || jnr_root_index(root)<0 || access&~JN_REGISTRY_KEY_READ ||
       !jnr_name_copy(path,key,sizeof(key),1) || !key[0] || s->key_count==JNR_KEYS || jnr_find_key(s,root,key)>=0)return 0;
    memcpy(parent,key,strlen(key)+1);char *separator=strrchr(parent,'\\');
    if(separator)*separator=0;else parent[0]=0;
    if(jnr_find_key(s,root,parent)<0)return 0;
    RegistryKey value={.root=root,.access=access};memcpy(value.path,key,strlen(key)+1);
    s->keys[s->key_count++]=value;return 1;
}
int jn_prepared_registry_add_value(JNPreparedRegistry *s,unsigned root,const char *path,
                                   const char *name,uint32_t type,const void *bytes,size_t count){
    char key[JN_REGISTRY_MAX_PATH],value[JN_REGISTRY_MAX_VALUE_NAME];
    if(!s || s->sealed || !jnr_name_copy(path,key,sizeof(key),1) ||
       !jnr_name_copy(name,value,sizeof(value),0) || count>JNR_DATA_BYTES-s->data_end ||
       (count && !bytes) || s->value_count==JNR_VALUES)return 0;
    if(type!=0 && type!=1 && type!=2 && type!=3 && type!=4 && type!=7 && type!=11)return 0;
    if((type==4 && count!=4) || (type==11 && count!=8))return 0;
    int index=jnr_find_key(s,root,key);if(index<0)return 0;
    for(unsigned i=0;i<s->value_count;i++)if(s->values[i].key==(unsigned)index && !strcmp(s->values[i].name,value))return 0;
    RegistryValue item={.key=(unsigned)index,.type=type,.offset=s->data_end,.bytes=(uint32_t)count};
    memcpy(item.name,value,strlen(value)+1);
    if(count)memcpy(s->data+s->data_end,bytes,count);
    s->data_end+=(unsigned)count;s->values[s->value_count++]=item;return 1;
}
int jn_prepared_registry_seal(JNPreparedRegistry *s){
    if(!s || s->sealed)return 0;s->sealed=1;return 1;
}
static int jnr_identify(const JNPreparedRegistry *s,uint64_t token,unsigned *key,uint32_t *access){
    int root=jnr_predefined(token);
    if(root>=0){*key=(unsigned)root;*access=s->keys[root].access;return 1;}
    for(unsigned i=0;i<JNR_HANDLES;i++)if(s->handles[i].active && s->handles[i].token==token){
        *key=s->handles[i].key;*access=s->handles[i].access;return 1;
    }
    return 0;
}
static int jnr_unsupported_root(uint64_t token){
    return (uint32_t)token>=UINT32_C(0x80000000) && (uint32_t)token<=UINT32_C(0x80000060) && jnr_predefined(token)<0;
}
static int jnr_make_handle(JNPreparedRegistry *s,unsigned key,uint32_t access,uint64_t *output){
    unsigned slot=JNR_HANDLES;
    for(unsigned i=0;i<JNR_HANDLES;i++)if(!s->handles[i].active){slot=i;break;}
    if(slot==JNR_HANDLES)return JN_REGISTRY_LIMIT;
    uint_fast64_t serial=atomic_load_explicit(&jnr_next_identity,memory_order_relaxed);
    for(;;){
        if(!serial || serial>=JNR_HANDLE_IDENTITIES)return JN_REGISTRY_LIMIT;
        if(atomic_compare_exchange_weak_explicit(&jnr_next_identity,&serial,serial+1,
                memory_order_relaxed,memory_order_relaxed))break;
    }
    uint64_t token=JNR_HANDLE_BASE+(uint64_t)serial*16;
    s->handles[slot]=(RegistryHandle){.token=token,.key=key,.access=access,.active=1};
    *output=token;return JN_REGISTRY_OK;
}
int jn_prepared_registry_open(JNPreparedRegistry *s,uint64_t parent,const char *path,
                              uint32_t options,uint32_t access,uint64_t *output){
    if(!s || !s->sealed || !output)return JN_REGISTRY_UNSUPPORTED;
    if(jnr_unsupported_root(parent))return JN_REGISTRY_UNSUPPORTED;
    if(options || (access&UINT32_C(0x200)) || (access&~UINT32_C(0xf033f)))return JN_REGISTRY_UNSUPPORTED;
    /* This immutable snapshot explicitly denies writes; the 64-bit selector
     * does not grant extra rights or alias a 32-bit view. */
    if(access&UINT32_C(0xd0026)){*output=0;return JN_REGISTRY_ACCESS_DENIED;}
    access&=~UINT32_C(0x100);
    unsigned base;uint32_t ignored;
    if(!jnr_identify(s,parent,&base,&ignored)){*output=0;return JN_REGISTRY_INVALID_HANDLE;}
    char child[JN_REGISTRY_MAX_PATH],full[JN_REGISTRY_MAX_PATH];
    if(!jnr_name_copy(path ? path:"",child,sizeof(child),1))return JN_REGISTRY_UNSUPPORTED;
    if(!child[0] && jnr_predefined(parent)>=0){*output=parent;return JN_REGISTRY_OK;}
    size_t a=strlen(s->keys[base].path),b=strlen(child);
    if(a+b+(a && b ? 1U:0U)>=sizeof(full))return JN_REGISTRY_UNSUPPORTED;
    memcpy(full,s->keys[base].path,a);
    if(a && b)full[a++]='\\';memcpy(full+a,child,b+1);
    int target=jnr_find_key(s,s->keys[base].root,full);
    if(target<0){*output=0;return JN_REGISTRY_NOT_FOUND;}
    if(access&~s->keys[target].access){*output=0;return JN_REGISTRY_ACCESS_DENIED;}
    return jnr_make_handle(s,(unsigned)target,access,output);
}
int jn_prepared_registry_query_w(JNPreparedRegistry *s,uint64_t handle,const char *name,
                                 uint32_t *type,void *data,uint32_t *count){
    if(!s || !s->sealed)return JN_REGISTRY_UNSUPPORTED;
    if(jnr_unsupported_root(handle))return JN_REGISTRY_UNSUPPORTED;
    if(data && !count)return JN_REGISTRY_INVALID_PARAMETER;
    unsigned key;uint32_t access;
    if(!jnr_identify(s,handle,&key,&access))return JN_REGISTRY_INVALID_HANDLE;
    if(!(access&1))return JN_REGISTRY_ACCESS_DENIED;
    char value[JN_REGISTRY_MAX_VALUE_NAME];
    if(!jnr_name_copy(name ? name:"",value,sizeof(value),0))return JN_REGISTRY_UNSUPPORTED;
    const RegistryValue *found=NULL;
    for(unsigned i=0;i<s->value_count;i++)if(s->values[i].key==key && !strcmp(s->values[i].name,value)){
        found=&s->values[i];break;
    }
    if(!found)return JN_REGISTRY_NOT_FOUND;
    uint32_t capacity=count ? *count:0;
    if(type)*type=found->type;
    if(count)*count=found->bytes;
    if(data && capacity<found->bytes)return JN_REGISTRY_MORE_DATA;
    if(data && found->bytes)memcpy(data,s->data+found->offset,found->bytes);
    return JN_REGISTRY_OK;
}
int jn_prepared_registry_close(JNPreparedRegistry *s,uint64_t handle){
    if(!s || !s->sealed || jnr_predefined(handle)>=0 || jnr_unsupported_root(handle))return JN_REGISTRY_UNSUPPORTED;
    for(unsigned i=0;i<JNR_HANDLES;i++)if(s->handles[i].active && s->handles[i].token==handle){
        s->handles[i].active=0;return JN_REGISTRY_OK;
    }
    return JN_REGISTRY_INVALID_HANDLE;
}

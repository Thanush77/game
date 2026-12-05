/* Included once by PreparedWin32.c so existing app/library builders retain the
 * actual implementation without a second linker recipe or separate daemon. */
#include "PreparedFiles.h"
typedef struct {
    char path[JN_FILES_PATH_BYTES],target[JN_FILES_PATH_BYTES];
    unsigned kind,writable,directory_link;uint32_t file;uint64_t bytes;
} JNFileNode;
struct JNPreparedFiles {
    JNFileNode *nodes;size_t count,capacity;
    JNPreparedFileProvider provider;
    void *owner;
    int sealed,cancelled,reading,link_privilege,developer_mode;
};
static int jnf_text(const char *text,size_t *length) {
    if(!text)return 0;
    for(size_t i=0;i<JN_FILES_PATH_BYTES;i++) {
        unsigned ch=(unsigned char)text[i];
        if(!ch) { *length=i;return i!=0; }
        if(ch<32 || ch>126)return 0;
    }
    return 0;
}
static int jnf_reserved(const char *s,size_t n) {
    char base[9];size_t used=0;
    while(used<n && s[used]!='.' && used<sizeof(base)-1) { base[used]=s[used];used++; }
    base[used]=0;
    if(!strcmp(base,"con") || !strcmp(base,"prn") || !strcmp(base,"aux") || !strcmp(base,"nul"))return 1;
    return used==4 && ((!memcmp(base,"com",3)) || (!memcmp(base,"lpt",3))) && base[3]>='1' && base[3]<='9';
}
/* DOS normalization occurs before namespace traversal. Only C: is admitted;
 * drive-relative C:foo, UNC/device names and trailing dot/space are stops. */
static int jnf_path(const char *text,const char *base,char out[JN_FILES_PATH_BYTES]) {
    size_t n;if(!jnf_text(text,&n))return JN_FILES_UNSUPPORTED;
    char input[JN_FILES_PATH_BYTES*2];size_t used=0;
    if(n>=3 && (text[0]=='C' || text[0]=='c') && text[1]==':' && (text[2]=='\\' || text[2]=='/')) {
        memcpy(input,text,n+1);
    } else {
        if(strchr(text,':') || ((text[0]=='\\' || text[0]=='/') && n>1 && (text[1]=='\\' || text[1]=='/')))
            return JN_FILES_UNSUPPORTED;
        if(text[0]=='\\' || text[0]=='/')base="c:\\";
        size_t b=strlen(base);if(b+n+2>sizeof(input))return JN_FILES_UNSUPPORTED;
        memcpy(input,base,b);used=b;
        if(used && input[used-1]!='\\')input[used++]='\\';
        memcpy(input+used,text,n+1);
    }
    out[0]='c';out[1]=':';out[2]='\\';out[3]=0;used=3;
    size_t at=3;
    while(input[at]) {
        while(input[at]=='\\' || input[at]=='/')at++;
        if(!input[at])break;
        size_t begin=at;while(input[at] && input[at]!='\\' && input[at]!='/')at++;
        size_t length=at-begin;
        if(length==1 && input[begin]=='.')continue;
        if(length==2 && input[begin]=='.' && input[begin+1]=='.') {
            if(used==3)return JN_FILES_UNSUPPORTED;
            while(used>3 && out[used-1]!='\\')used--;
            if(used>3)used--;out[used]=0;continue;
        }
        if(input[at-1]=='.' || input[at-1]==' ')return JN_FILES_UNSUPPORTED;
        char part[JN_FILES_PATH_BYTES];if(length>=sizeof(part))return JN_FILES_UNSUPPORTED;
        for(size_t i=0;i<length;i++) {
            unsigned ch=(unsigned char)input[begin+i];
            if(strchr(":<>\"|?*",(int)ch))return JN_FILES_UNSUPPORTED;
            part[i]=(char)(ch>='A' && ch<='Z' ? ch+32:ch);
        }
        part[length]=0;if(jnf_reserved(part,length))return JN_FILES_UNSUPPORTED;
        if(used+(used>3)+length>=JN_FILES_PATH_BYTES)return JN_FILES_UNSUPPORTED;
        if(used>3)out[used++]='\\';
        memcpy(out+used,part,length+1);used+=length;
    }
    return JN_FILES_OK;
}
static int jnf_find(const JNPreparedFiles *fs,const char *path) {
    for(size_t i=0;i<fs->count;i++)if(fs->nodes[i].kind && !strcmp(fs->nodes[i].path,path))return (int)i;
    return -1;
}
static void jnf_parent(char path[JN_FILES_PATH_BYTES]) {
    char *slash=strrchr(path,'\\');
    if(slash==path+2)path[3]=0;else if(slash)*slash=0;
}
static JNFileNode *jnf_slot(JNPreparedFiles *fs) {
    for(size_t i=0;i<fs->count;i++)if(!fs->nodes[i].kind)return fs->nodes+i;
    if(fs->count==JN_FILES_MAX_NODES)return NULL;
    if(fs->count==fs->capacity) {
        size_t capacity=fs->capacity ? fs->capacity*2:16;
        JNFileNode *nodes=realloc(fs->nodes,capacity*sizeof(*nodes));if(!nodes)return NULL;
        fs->nodes=nodes;fs->capacity=capacity;
    }
    JNFileNode *node=fs->nodes+fs->count++;memset(node,0,sizeof(*node));return node;
}
static int jnf_lookup(const JNPreparedFiles *fs,const char *input,int follow,int *output) {
    if(!fs || !fs->sealed || fs->reading)return JN_FILES_UNSUPPORTED;
    if(fs->cancelled)return JN_FILES_CANCELLED;
    char path[JN_FILES_PATH_BYTES];int error=jnf_path(input,"c:\\",path);if(error)return error;
    unsigned hops=0,expected=0;
restart:
    if(!strcmp(path,"c:\\")) {
        if(expected && expected!=JN_FILES_DIRECTORY)return JN_FILES_UNSUPPORTED;
        *output=0;return JN_FILES_OK;
    }
    for(size_t at=3;;) {
        while(path[at] && path[at]!='\\')at++;
        int last=path[at]==0;char prefix[JN_FILES_PATH_BYTES];memcpy(prefix,path,at);prefix[at]=0;
        int index=jnf_find(fs,prefix);if(index<0)return last ? 2:3;
        const JNFileNode *node=fs->nodes+index;
        if(node->kind==JN_FILES_LINK && (!last || follow)) {
            if(!last && !node->directory_link)return 3;
            if(++hops>32)return JN_FILES_UNSUPPORTED;
            if(last) {
                unsigned kind=node->directory_link ? JN_FILES_DIRECTORY:JN_FILES_FILE;
                if(expected && expected!=kind)return JN_FILES_UNSUPPORTED;
                expected=kind;
            }
            char base[JN_FILES_PATH_BYTES],target[JN_FILES_PATH_BYTES],combined[JN_FILES_PATH_BYTES*2];
            strcpy(base,node->path);jnf_parent(base);
            error=jnf_path(node->target,base,target);if(error)return error;
            size_t t=strlen(target),suffix=strlen(path+at);
            if(t+suffix>=JN_FILES_PATH_BYTES)return JN_FILES_UNSUPPORTED;
            memcpy(combined,target,t);memcpy(combined+t,path+at,suffix+1);
            error=jnf_path(combined,"c:\\",path);if(error)return error;
            goto restart;
        }
        if(last) {
            if(expected && node->kind!=expected)return JN_FILES_UNSUPPORTED;
            *output=index;return JN_FILES_OK;
        }
        if(node->kind!=JN_FILES_DIRECTORY)return 3;
        at++;
    }
}
JNPreparedFiles *jn_prepared_files_create(const JNPreparedFileProvider *provider,int privilege,int developer) {
    if((privilege!=0 && privilege!=1) || (developer!=0 && developer!=1))return NULL;
    JNPreparedFiles *fs=calloc(1,sizeof(*fs));if(!fs)return NULL;
    if(provider)fs->provider=*provider;
    fs->link_privilege=privilege;fs->developer_mode=developer;
    JNFileNode *root=jnf_slot(fs);if(!root) { free(fs);return NULL; }
    strcpy(root->path,"c:\\");root->kind=JN_FILES_DIRECTORY;root->writable=1;return fs;
}
void jn_prepared_files_destroy(JNPreparedFiles *fs) { if(fs && !fs->owner) { free(fs->nodes);free(fs); } }
static int jnf_catalog(JNPreparedFiles *fs,const char *absolute,unsigned kind,int writable,uint32_t file,uint64_t bytes) {
    if(!fs || fs->sealed || fs->cancelled || fs->reading || !absolute ||
       strlen(absolute)<3 || absolute[1]!=':')return JN_FILES_UNSUPPORTED;
    char path[JN_FILES_PATH_BYTES];int error=jnf_path(absolute,"c:\\",path);if(error)return error;
    if(jnf_find(fs,path)>=0)return 183;
    char parent[JN_FILES_PATH_BYTES];strcpy(parent,path);jnf_parent(parent);
    int index=jnf_find(fs,parent);if(index<0 || fs->nodes[index].kind!=JN_FILES_DIRECTORY)return 3;
    if(kind==JN_FILES_FILE)for(size_t i=0;i<fs->count;i++)
        if(fs->nodes[i].kind==JN_FILES_FILE && fs->nodes[i].file==file)return JN_FILES_UNSUPPORTED;
    JNFileNode *node=jnf_slot(fs);if(!node)return 8;
    memset(node,0,sizeof(*node));strcpy(node->path,path);node->kind=kind;
    node->writable=(unsigned)writable;node->file=file;node->bytes=bytes;return JN_FILES_OK;
}
int jn_prepared_files_directory(JNPreparedFiles *fs,const char *path,int writable) {
    if(writable!=0 && writable!=1)return JN_FILES_UNSUPPORTED;
    return jnf_catalog(fs,path,JN_FILES_DIRECTORY,writable,0,0);
}
int jn_prepared_files_file(JNPreparedFiles *fs,const char *path,uint32_t file,uint64_t bytes) {
    return jnf_catalog(fs,path,JN_FILES_FILE,0,file,bytes);
}
int jn_prepared_files_seal(JNPreparedFiles *fs) {
    if(!fs || fs->reading || fs->cancelled || fs->sealed)return JN_FILES_UNSUPPORTED;
    fs->sealed=1;return JN_FILES_OK;
}
int jn_prepared_files_sealed(const JNPreparedFiles *fs) { return fs && fs->sealed && !fs->cancelled; }
int jn_prepared_files_link(JNPreparedFiles *fs,const char *name,const char *target,uint32_t flags) {
    if(!fs || !fs->sealed || fs->reading)return JN_FILES_UNSUPPORTED;
    if(fs->cancelled)return JN_FILES_CANCELLED;
    if(flags&~3U)return 87;
    if((flags&2) && !fs->developer_mode)return JN_FILES_UNSUPPORTED;
    char path[JN_FILES_PATH_BYTES],base[JN_FILES_PATH_BYTES],validated[JN_FILES_PATH_BYTES];
    int error=jnf_path(name,"c:\\",path);if(error)return error;
    if(!strcmp(path,"c:\\"))return 183;
    strcpy(base,path);jnf_parent(base);
    error=jnf_path(target,base,validated);if(error)return error;
    if(!fs->link_privilege && !(fs->developer_mode && (flags&2)))return 1314;
    int parent;error=jnf_lookup(fs,base,1,&parent);if(error)return error==2 ? 3:error;
    if(fs->nodes[parent].kind!=JN_FILES_DIRECTORY)return 3;
    if(!fs->nodes[parent].writable)return 5;
    error=jnf_path(target,fs->nodes[parent].path,validated);if(error)return error;
    /* Resolve parent aliases, so an alias cannot bypass the target directory's
     * permissions or create a different shadow entry under an alternate name. */
    const char *leaf=strrchr(path,'\\')+1;char actual[JN_FILES_PATH_BYTES];
    size_t p=strlen(fs->nodes[parent].path),n=strlen(leaf);
    if(p+(p>3)+n>=sizeof(actual))return JN_FILES_UNSUPPORTED;
    strcpy(actual,fs->nodes[parent].path);if(p>3)actual[p++]='\\';memcpy(actual+p,leaf,n+1);
    if(jnf_find(fs,actual)>=0)return 183;
    size_t length;if(!jnf_text(target,&length))return JN_FILES_UNSUPPORTED;
    JNFileNode *node=jnf_slot(fs);if(!node)return 8;
    memset(node,0,sizeof(*node));strcpy(node->path,actual);memcpy(node->target,target,length+1);
    node->kind=JN_FILES_LINK;node->directory_link=flags&1;return JN_FILES_OK;
}
int jn_prepared_files_info(const JNPreparedFiles *fs,const char *path,int follow,JNPreparedFileInfo *out) {
    if(!out || (follow!=0 && follow!=1))return JN_FILES_UNSUPPORTED;
    int index,error=jnf_lookup(fs,path,follow,&index);if(error)return error;
    const JNFileNode *n=fs->nodes+index;
    *out=(JNPreparedFileInfo){n->kind,n->writable,n->directory_link,n->file,n->bytes};return JN_FILES_OK;
}
int jn_prepared_files_target(const JNPreparedFiles *fs,const char *path,char out[JN_FILES_PATH_BYTES]) {
    if(!out)return JN_FILES_UNSUPPORTED;
    int index,error=jnf_lookup(fs,path,0,&index);if(error)return error;
    if(fs->nodes[index].kind!=JN_FILES_LINK)return JN_FILES_UNSUPPORTED;
    strcpy(out,fs->nodes[index].target);return JN_FILES_OK;
}
int jn_prepared_files_remove_link(JNPreparedFiles *fs,const char *path,int directory) {
    if(directory!=0 && directory!=1)return JN_FILES_UNSUPPORTED;
    int index,error=jnf_lookup(fs,path,0,&index);if(error)return error;
    JNFileNode *node=fs->nodes+index;
    if(node->kind!=JN_FILES_LINK || node->directory_link!=(unsigned)directory)return JN_FILES_UNSUPPORTED;
    node->kind=0;return JN_FILES_OK;
}
int jn_prepared_files_read(JNPreparedFiles *fs,const char *path,uint64_t offset,void *out,size_t bytes,size_t *read) {
    if(!read || bytes>JN_FILES_MAX_READ || (bytes && !out))return JN_FILES_UNSUPPORTED;
    int index,error=jnf_lookup(fs,path,1,&index);if(error)return error;
    const JNFileNode *node=fs->nodes+index;if(node->kind!=JN_FILES_FILE)return JN_FILES_UNSUPPORTED;
    if(offset>node->bytes)return JN_FILES_UNSUPPORTED;
    size_t count=node->bytes-offset<bytes ? (size_t)(node->bytes-offset):bytes;
    if(!count) { *read=0;return JN_FILES_OK; }
    if(!fs->provider.read)return JN_FILES_UNAVAILABLE;
    void *buffer=malloc(count);if(!buffer)return 8;
    fs->reading=1;int ok=fs->provider.read(fs->provider.context,node->file,offset,buffer,count);fs->reading=0;
    if(fs->cancelled)error=JN_FILES_CANCELLED;
    else if(ok!=1)error=JN_FILES_UNAVAILABLE;
    else { memcpy(out,buffer,count);*read=count;error=JN_FILES_OK; }
    free(buffer);return error;
}
void jn_prepared_files_cancel(JNPreparedFiles *fs) { if(fs)fs->cancelled=1; }
size_t jn_prepared_files_count(const JNPreparedFiles *fs) {
    size_t count=0;if(fs)for(size_t i=0;i<fs->count;i++)count+=fs->nodes[i].kind!=0;return count;
}

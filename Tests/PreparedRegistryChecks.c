/* Independently authored virtual-registry contracts; no game, host registry,
 * DRM data or fabricated Windows API success is involved in these fixtures. */
#include "PreparedRegistry.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static unsigned checks;
#define CHECK(condition) do { checks++;assert(condition); } while(0)
static const uint64_t SENTINEL=UINT64_C(0x123456789abcdef0);
static void unchanged_error(JNPreparedRegistry *r,uint64_t parent,const char *path,
                            unsigned options,unsigned access,int expected){
    uint64_t result=SENTINEL;
    CHECK(jn_prepared_registry_open(r,parent,path,options,access,&result)==expected);
    CHECK(result==(expected<0 ? SENTINEL:0));
}
static void basic(void){
    JNPreparedRegistry *r=jn_prepared_registry_create();CHECK(r!=NULL);
    uint64_t root=jn_prepared_registry_root(JN_REGISTRY_LOCAL_MACHINE),handle=SENTINEL;
    CHECK(root==UINT64_C(0xffffffff80000002));CHECK(jn_prepared_registry_root(4)==0);
    unchanged_error(r,root,"Software",0,JN_REGISTRY_KEY_READ,JN_REGISTRY_UNSUPPORTED);
    CHECK(!jn_prepared_registry_add_key(r,2,"Software\\HALLOW",JN_REGISTRY_KEY_READ));
    CHECK(jn_prepared_registry_add_key(r,2,"Software",JN_REGISTRY_KEY_READ));
    CHECK(jn_prepared_registry_add_key(r,2,"Software\\HALLOW",JN_REGISTRY_KEY_READ));
    CHECK(!jn_prepared_registry_add_key(r,2,"SOFTWARE\\hallow",JN_REGISTRY_KEY_READ));
    CHECK(!jn_prepared_registry_add_key(r,2,"Software\\\\Bad",JN_REGISTRY_KEY_READ));
    CHECK(!jn_prepared_registry_add_key(r,2,"\\Bad",JN_REGISTRY_KEY_READ));
    CHECK(!jn_prepared_registry_add_key(r,2,"Software\\Bad\\",JN_REGISTRY_KEY_READ));
    CHECK(!jn_prepared_registry_add_key(r,2,"Write",2));
    CHECK(jn_prepared_registry_add_key(r,1,"Slash/Name",JN_REGISTRY_KEY_READ));
    const unsigned char binary[]={0,255,3,128,0};const uint16_t text[]={0x41,0xe9};
    const uint32_t dword=0x1234abcd;const uint64_t qword=UINT64_C(0xfedcba9876543210);
    CHECK(jn_prepared_registry_add_value(r,2,"Software\\HALLOW","DWORD",4,&dword,4));
    CHECK(jn_prepared_registry_add_value(r,2,"Software\\HALLOW","QWORD",11,&qword,8));
    CHECK(jn_prepared_registry_add_value(r,2,"Software\\HALLOW","Text",1,text,sizeof(text)));
    CHECK(jn_prepared_registry_add_value(r,2,"Software\\HALLOW","",3,binary,sizeof(binary)));
    CHECK(jn_prepared_registry_add_value(r,2,"Software\\HALLOW","Empty",3,NULL,0));
    CHECK(jn_prepared_registry_add_value(r,2,"Software\\HALLOW","Value\\Slash/Name",3,binary,sizeof(binary)));
    CHECK(!jn_prepared_registry_add_value(r,2,"Software\\HALLOW","dword",4,&dword,4));
    CHECK(!jn_prepared_registry_add_value(r,2,"Missing","x",3,binary,sizeof(binary)));
    CHECK(!jn_prepared_registry_add_value(r,2,"Software\\HALLOW","BadWord",4,&dword,3));
    CHECK(!jn_prepared_registry_add_value(r,2,"Software\\HALLOW","BadQuad",11,&qword,7));
    CHECK(!jn_prepared_registry_add_value(r,2,"Software\\HALLOW","BadType",99,binary,sizeof(binary)));
    CHECK(!jn_prepared_registry_add_value(r,2,"Software\\HALLOW","BadData",3,NULL,1));
    CHECK(jn_prepared_registry_seal(r));CHECK(!jn_prepared_registry_seal(r));
    CHECK(!jn_prepared_registry_add_key(r,2,"Late",JN_REGISTRY_KEY_READ));
    CHECK(!jn_prepared_registry_add_value(r,2,"Software\\HALLOW","Late",3,binary,sizeof(binary)));
    unchanged_error(r,root,"Missing",0,JN_REGISTRY_KEY_READ,JN_REGISTRY_NOT_FOUND);
    unchanged_error(r,root,"software\\HALLOW",8,JN_REGISTRY_KEY_READ,JN_REGISTRY_UNSUPPORTED);
    unchanged_error(r,root,"software\\HALLOW",0,JN_REGISTRY_KEY_READ|0x200,JN_REGISTRY_UNSUPPORTED);
    unchanged_error(r,root,"software\\HALLOW",0,0x02000000,JN_REGISTRY_UNSUPPORTED);
    unchanged_error(r,root,"software\\HALLOW",0,2,JN_REGISTRY_ACCESS_DENIED);
    unchanged_error(r,0,"software\\HALLOW",0,JN_REGISTRY_KEY_READ,JN_REGISTRY_INVALID_HANDLE);

    unchanged_error(r,UINT64_C(0xffffffff80000004),"x",0,JN_REGISTRY_KEY_READ,JN_REGISTRY_UNSUPPORTED);
    unchanged_error(r,root,"\xc3\xa9",0,JN_REGISTRY_KEY_READ,JN_REGISTRY_UNSUPPORTED);
    char overlong[JN_REGISTRY_MAX_PATH];memset(overlong,'x',sizeof(overlong));
    unchanged_error(r,root,overlong,0,JN_REGISTRY_KEY_READ,JN_REGISTRY_UNSUPPORTED);
    CHECK(jn_prepared_registry_open(r,root,NULL,0,JN_REGISTRY_KEY_READ,&handle)==0 && handle==root);
    CHECK(jn_prepared_registry_open(r,root,"sOfTwArE\\HaLlOw",0,JN_REGISTRY_KEY_READ,&handle)==0);
    CHECK(handle!=root && handle!=SENTINEL);
    uint64_t aliased=0;
    CHECK(jn_prepared_registry_open(r,UINT64_C(0xdeadbeef80000002),"software\\HALLOW",0,1,&aliased)==0);
    CHECK(jn_prepared_registry_close(r,aliased)==0);
    CHECK(jn_prepared_registry_open(r,UINT64_C(0x80000002),"",0,1,&aliased)==0 && aliased==UINT64_C(0x80000002));
    unsigned char out[16];uint32_t type=99,size=99;
    memset(out,0x7b,sizeof(out));size=4;
    CHECK(jn_prepared_registry_query_w(r,handle,"dWoRd",&type,out,&size)==0);
    CHECK(type==4 && size==4 && !memcmp(out,&dword,4));
    for(unsigned i=4;i<sizeof(out);i++)CHECK(out[i]==0x7b);
    memset(out,0x7b,sizeof(out));type=99;size=3;
    CHECK(jn_prepared_registry_query_w(r,handle,"DWORD",&type,out,&size)==JN_REGISTRY_MORE_DATA);
    CHECK(type==4 && size==4);for(unsigned i=0;i<sizeof(out);i++)CHECK(out[i]==0x7b);
    size=0;type=99;CHECK(jn_prepared_registry_query_w(r,handle,"QWORD",&type,NULL,&size)==0);
    CHECK(type==11 && size==8);
    CHECK(jn_prepared_registry_query_w(r,handle,"QWORD",NULL,NULL,NULL)==0);
    CHECK(jn_prepared_registry_query_w(r,handle,"QWORD",NULL,out,NULL)==JN_REGISTRY_INVALID_PARAMETER);
    size=sizeof(out);CHECK(jn_prepared_registry_query_w(r,handle,"QWORD",NULL,out,&size)==0);
    CHECK(size==8 && !memcmp(out,&qword,8));
    memset(out,0x7b,sizeof(out));size=sizeof(out);
    CHECK(jn_prepared_registry_query_w(r,handle,"TEXT",&type,out,&size)==0);
    CHECK(type==1 && size==sizeof(text) && !memcmp(out,text,sizeof(text)));
    CHECK(out[sizeof(text)]==0x7b); /* No invented NUL terminator. */
    size=sizeof(out);CHECK(jn_prepared_registry_query_w(r,handle,NULL,&type,out,&size)==0);
    CHECK(type==3 && size==sizeof(binary) && !memcmp(out,binary,sizeof(binary)));
    size=sizeof(out);CHECK(jn_prepared_registry_query_w(r,handle,"value\\SLASH/name",NULL,out,&size)==0);
    CHECK(size==sizeof(binary) && !memcmp(out,binary,sizeof(binary)));
    size=123;type=99;CHECK(jn_prepared_registry_query_w(r,handle,"Empty",&type,NULL,&size)==0);
    CHECK(type==3 && size==0);
    size=123;type=99;CHECK(jn_prepared_registry_query_w(r,handle,"Missing",&type,NULL,&size)==JN_REGISTRY_NOT_FOUND);
    CHECK(type==99 && size==123);
    uint64_t duplicate=SENTINEL;
    CHECK(jn_prepared_registry_open(r,handle,"",0,1,&duplicate)==0 && duplicate!=handle);
    CHECK(jn_prepared_registry_close(r,handle)==0);
    CHECK(jn_prepared_registry_close(r,handle)==JN_REGISTRY_INVALID_HANDLE);
    CHECK(jn_prepared_registry_query_w(r,handle,"DWORD",NULL,NULL,NULL)==JN_REGISTRY_INVALID_HANDLE);
    size=4;CHECK(jn_prepared_registry_query_w(r,duplicate,"DWORD",NULL,out,&size)==0);
    CHECK(jn_prepared_registry_close(r,duplicate)==0);
    CHECK(jn_prepared_registry_open(r,root,"Software\\HALLOW",0,8,&handle)==0);
    CHECK(jn_prepared_registry_query_w(r,handle,"DWORD",NULL,NULL,NULL)==JN_REGISTRY_ACCESS_DENIED);
    CHECK(jn_prepared_registry_close(r,handle)==0);
    CHECK(jn_prepared_registry_close(r,root)==JN_REGISTRY_UNSUPPORTED);
    CHECK(jn_prepared_registry_open(r,root,"Software\\HALLOW",0,JN_REGISTRY_KEY_READ|0x100,&handle)==0);
    JNPreparedRegistry *other=jn_prepared_registry_create();CHECK(other && jn_prepared_registry_seal(other));
    unchanged_error(other,handle,"",0,1,JN_REGISTRY_INVALID_HANDLE);
    CHECK(jn_prepared_registry_close(other,handle)==JN_REGISTRY_INVALID_HANDLE);
    jn_prepared_registry_destroy(other);jn_prepared_registry_destroy(r);
}
static void empty_and_limits(void){
    JNPreparedRegistry *r=jn_prepared_registry_create();CHECK(r && jn_prepared_registry_seal(r));
    uint64_t root=jn_prepared_registry_root(2);
    unchanged_error(r,root,"SOFTWARE\\Anything",0,JN_REGISTRY_KEY_READ,JN_REGISTRY_NOT_FOUND);
    uint32_t type=77,size=99;
    CHECK(jn_prepared_registry_query_w(r,root,"Anything",&type,NULL,&size)==JN_REGISTRY_NOT_FOUND);
    CHECK(type==77 && size==99);jn_prepared_registry_destroy(r);
    r=jn_prepared_registry_create();CHECK(r!=NULL);
    char key[32];
    for(unsigned i=0;i<59;i++){
        snprintf(key,sizeof(key),"K%u",i);CHECK(jn_prepared_registry_add_key(r,2,key,JN_REGISTRY_KEY_READ));
    }
    CHECK(!jn_prepared_registry_add_key(r,2,"OneMore",JN_REGISTRY_KEY_READ));
    CHECK(jn_prepared_registry_seal(r));
    unchanged_error(r,root,"OneMore",0,1,JN_REGISTRY_NOT_FOUND);
    uint64_t handles[64];
    for(unsigned i=0;i<64;i++)CHECK(jn_prepared_registry_open(r,root,"K0",0,1,&handles[i])==0);
    unchanged_error(r,root,"K0",0,1,JN_REGISTRY_LIMIT);
    CHECK(jn_prepared_registry_close(r,handles[0])==0);
    uint64_t newer=0;CHECK(jn_prepared_registry_open(r,root,"K0",0,1,&newer)==0 && newer!=handles[0]);
    CHECK(jn_prepared_registry_query_w(r,handles[0],NULL,NULL,NULL,NULL)==JN_REGISTRY_INVALID_HANDLE);
    jn_prepared_registry_destroy(r);
    r=jn_prepared_registry_create();CHECK(r!=NULL);
    const unsigned char byte=0x5a;
    for(unsigned i=0;i<128;i++){
        snprintf(key,sizeof(key),"V%u",i);CHECK(jn_prepared_registry_add_value(r,2,"",key,3,&byte,1));
    }
    CHECK(!jn_prepared_registry_add_value(r,2,"","Extra",3,&byte,1));
    CHECK(jn_prepared_registry_seal(r));
    CHECK(jn_prepared_registry_query_w(r,root,"Extra",NULL,NULL,NULL)==JN_REGISTRY_NOT_FOUND);
    jn_prepared_registry_destroy(r);
    static unsigned char block[65536];memset(block,0x53,sizeof(block));
    r=jn_prepared_registry_create();CHECK(r!=NULL);
    CHECK(jn_prepared_registry_add_value(r,2,"","Full",3,block,sizeof(block)));
    CHECK(!jn_prepared_registry_add_value(r,2,"","Extra",3,&byte,1));
    CHECK(jn_prepared_registry_seal(r));size=0;
    CHECK(jn_prepared_registry_query_w(r,root,"Full",NULL,NULL,&size)==0 && size==sizeof(block));
    CHECK(jn_prepared_registry_query_w(r,root,"Extra",NULL,NULL,NULL)==JN_REGISTRY_NOT_FOUND);
    jn_prepared_registry_destroy(r);
}
static void key_component_boundaries(void){
    JNPreparedRegistry *r=jn_prepared_registry_create();CHECK(r!=NULL);
    char admitted[256],rejected[257],nested_admitted[JN_REGISTRY_MAX_PATH],nested_rejected[JN_REGISTRY_MAX_PATH];
    memset(admitted,'x',sizeof(admitted)-1);admitted[sizeof(admitted)-1]=0;
    memset(rejected,'x',sizeof(rejected)-1);rejected[sizeof(rejected)-1]=0;
    snprintf(nested_admitted,sizeof(nested_admitted),"Parent\\%s",admitted);
    snprintf(nested_rejected,sizeof(nested_rejected),"Parent\\%s",rejected);
    /* This is the admitted component boundary, not a Windows total-path test. */
    CHECK(jn_prepared_registry_add_key(r,2,admitted,JN_REGISTRY_KEY_READ));
    CHECK(!jn_prepared_registry_add_key(r,2,rejected,JN_REGISTRY_KEY_READ));
    CHECK(jn_prepared_registry_add_key(r,2,"Parent",JN_REGISTRY_KEY_READ));
    CHECK(jn_prepared_registry_add_key(r,2,nested_admitted,JN_REGISTRY_KEY_READ));
    CHECK(!jn_prepared_registry_add_key(r,2,nested_rejected,JN_REGISTRY_KEY_READ));
    /* Backslashes in a value name remain data, including at either end. */
    char value_name[JN_REGISTRY_MAX_VALUE_NAME];
    memset(value_name,'\\',sizeof(value_name)-1);value_name[sizeof(value_name)-1]=0;
    const unsigned char byte=0x5a;unsigned char out=0;
    CHECK(jn_prepared_registry_add_value(r,2,"",value_name,3,&byte,1));
    CHECK(jn_prepared_registry_seal(r));
    uint64_t root=jn_prepared_registry_root(2),handle=SENTINEL,parent=SENTINEL;
    CHECK(jn_prepared_registry_open(r,root,admitted,0,1,&handle)==JN_REGISTRY_OK);
    CHECK(jn_prepared_registry_close(r,handle)==JN_REGISTRY_OK);
    CHECK(jn_prepared_registry_open(r,root,nested_admitted,0,1,&handle)==JN_REGISTRY_OK);
    CHECK(jn_prepared_registry_close(r,handle)==JN_REGISTRY_OK);
    CHECK(jn_prepared_registry_open(r,root,"Parent",0,1,&parent)==JN_REGISTRY_OK);
    CHECK(jn_prepared_registry_open(r,parent,admitted,0,1,&handle)==JN_REGISTRY_OK);
    CHECK(jn_prepared_registry_close(r,handle)==JN_REGISTRY_OK);
    unchanged_error(r,root,rejected,0,1,JN_REGISTRY_UNSUPPORTED);
    unchanged_error(r,root,nested_rejected,0,1,JN_REGISTRY_UNSUPPORTED);
    unchanged_error(r,parent,rejected,0,1,JN_REGISTRY_UNSUPPORTED);
    CHECK(jn_prepared_registry_close(r,parent)==JN_REGISTRY_OK);
    uint32_t size=1,type=0;
    CHECK(jn_prepared_registry_query_w(r,root,value_name,&type,&out,&size)==JN_REGISTRY_OK);
    CHECK(type==3 && size==1 && out==byte);
    jn_prepared_registry_destroy(r);
}
int main(void){
    basic();empty_and_limits();key_component_boundaries();
    printf("{\"checks\":%u,\"virtualSnapshotOnly\":true,\"win32BridgeInstalled\":false,\"gameplay\":false}\n",checks);
}

#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <assert.h>
#include "../jsnow/Windows/PreparedFiles.inc"
typedef struct { unsigned calls;int fail,cancel;JNPreparedFiles *fs; } Provider;
static int read_part(void *opaque,uint32_t file,uint64_t offset,void *output,size_t bytes) {
    Provider *p=opaque;p->calls++;
    assert(file==7 && offset<=96 && bytes<=96-offset);
    JNPreparedFileInfo info;assert(jn_prepared_files_info(p->fs,"c:\\game\\asset.bin",1,&info)==JN_FILES_UNSUPPORTED);
    for(size_t i=0;i<bytes;i++)((uint8_t *)output)[i]=(uint8_t)(offset+i)^0x6d;
    if(p->cancel)jn_prepared_files_cancel(p->fs);
    return p->fail ? 0:1;
}
static void actual_read(JNPreparedFiles *fs,const char *path,uint64_t offset,size_t bytes) {
    uint8_t output[100];memset(output,0xa5,sizeof(output));size_t got=999;
    assert(bytes<=sizeof(output) && !jn_prepared_files_read(fs,path,offset,output,bytes,&got));
    size_t expected=offset>=96 ? 0:(96-offset<bytes ? (size_t)(96-offset):bytes);
    assert(got==expected);
    for(size_t i=0;i<expected;i++)assert(output[i]==((uint8_t)(offset+i)^0x6d));
    for(size_t i=expected;i<sizeof(output);i++)assert(output[i]==0xa5);
}
int main(void) {
    Provider p={0};JNPreparedFileProvider provider={&p,read_part};
    JNPreparedFiles *fs=jn_prepared_files_create(&provider,1,0);assert(fs);p.fs=fs;
    JNPreparedFileInfo info={0};
    assert(jn_prepared_files_info(fs,"c:\\",1,&info)==JN_FILES_UNSUPPORTED);
    assert(!jn_prepared_files_directory(fs,"C:\\Game",0));
    assert(!jn_prepared_files_directory(fs,"C:\\Saves",1));
    assert(!jn_prepared_files_directory(fs,"C:\\Saves\\Deep",1));
    assert(!jn_prepared_files_file(fs,"C:\\Game\\asset.bin",7,96));
    assert(!jn_prepared_files_file(fs,"C:\\Game\\empty.bin",8,0));
    assert(jn_prepared_files_directory(fs,"c:\\gAmE",1)==183);
    assert(jn_prepared_files_file(fs,"c:\\game\\other",7,96)==JN_FILES_UNSUPPORTED);
    assert(jn_prepared_files_directory(fs,"c:\\missing\\nested",1)==3);
    const char *unsupported[]={"D:\\file","c:relative","\\\\server\\share","c:\\CON.txt","c:\\game\\tail.",
        "c:\\game\\tail ","c:\\game\\bad:name","c:\\game\\a?b","c:\\..\\escape","c:\\game\\\xc3\xa9"};
    for(size_t i=0;i<sizeof(unsupported)/sizeof(*unsupported);i++)
        assert(jn_prepared_files_directory(fs,unsupported[i],1)==JN_FILES_UNSUPPORTED);
    char long_path[520];memset(long_path,'a',sizeof(long_path));memcpy(long_path,"c:\\",3);long_path[519]=0;
    assert(jn_prepared_files_directory(fs,long_path,1)==JN_FILES_UNSUPPORTED);
    assert(!jn_prepared_files_seal(fs));assert(jn_prepared_files_sealed(fs));
    assert(jn_prepared_files_directory(fs,"c:\\late",1)==JN_FILES_UNSUPPORTED);
    size_t count=jn_prepared_files_count(fs);
    assert(!jn_prepared_files_link(fs,"C:\\Saves\\alias","C:\\Game\\asset.bin",0));
    assert(jn_prepared_files_count(fs)==count+1);
    assert(!jn_prepared_files_info(fs,"c:\\saves\\alias",0,&info) && info.kind==JN_FILES_LINK);
    assert(!jn_prepared_files_info(fs,"c:\\SAVES\\ALIAS",1,&info) && info.kind==JN_FILES_FILE && info.file==7 && info.bytes==96);
    char target[260];assert(!jn_prepared_files_target(fs,"c:\\saves\\alias",target));assert(!strcmp(target,"C:\\Game\\asset.bin"));
    actual_read(fs,"C:\\Saves\\ALIAS",17,32);actual_read(fs,"c:\\saves\\alias",93,32);
    actual_read(fs,"c:\\saves\\alias",96,32);
    assert(!jn_prepared_files_link(fs,"c:\\saves\\relative","..\\Game\\asset.bin",0));
    actual_read(fs,"c:\\saves\\relative",0,96);
    assert(!jn_prepared_files_link(fs,"c:\\saves\\directory","..\\Game",1));
    actual_read(fs,"c:\\saves\\directory\\asset.bin",4,20);
    assert(!jn_prepared_files_link(fs,"c:\\saves\\deepAlias","c:\\saves\\deep",1));
    assert(!jn_prepared_files_link(fs,"c:\\saves\\deepAlias\\child","..\\..\\game\\asset.bin",0));
    actual_read(fs,"c:\\saves\\deep\\child",2,7);
    assert(jn_prepared_files_link(fs,"c:\\saves\\directory\\forbidden","missing",0)==5);
    assert(jn_prepared_files_link(fs,"c:\\game\\forbidden","missing",0)==5);
    assert(jn_prepared_files_link(fs,"c:\\missing\\link","missing",0)==3);
    assert(jn_prepared_files_link(fs,"c:\\saves\\ALIAS","missing",0)==183);
    assert(jn_prepared_files_link(fs,"c:\\saves\\badFlag","missing",4)==87);
    assert(jn_prepared_files_link(fs,"c:\\saves\\unknownMode","missing",2)==JN_FILES_UNSUPPORTED);
    assert(!jn_prepared_files_link(fs,"c:\\saves\\dangling","missing",0));
    assert(!jn_prepared_files_info(fs,"c:\\saves\\dangling",0,&info));
    assert(jn_prepared_files_info(fs,"c:\\saves\\dangling",1,&info)==2);
    assert(!jn_prepared_files_link(fs,"c:\\saves\\loopA","loopB",0));
    assert(!jn_prepared_files_link(fs,"c:\\saves\\loopB","loopA",0));
    assert(jn_prepared_files_info(fs,"c:\\saves\\loopA",1,&info)==JN_FILES_UNSUPPORTED);
    assert(!jn_prepared_files_link(fs,"c:\\saves\\wrongType","c:\\game\\asset.bin",1));
    assert(jn_prepared_files_info(fs,"c:\\saves\\wrongType",1,&info)==JN_FILES_UNSUPPORTED);
    assert(!jn_prepared_files_link(fs,"c:\\saves\\wrongRoot","c:\\",0));
    assert(jn_prepared_files_info(fs,"c:\\saves\\wrongRoot",1,&info)==JN_FILES_UNSUPPORTED);
    assert(jn_prepared_files_remove_link(fs,"c:\\saves\\alias",1)==JN_FILES_UNSUPPORTED);
    assert(!jn_prepared_files_remove_link(fs,"c:\\saves\\alias",0));
    assert(jn_prepared_files_info(fs,"c:\\saves\\alias",0,&info)==2);
    actual_read(fs,"c:\\game\\asset.bin",0,10);
    assert(jn_prepared_files_remove_link(fs,"c:\\game\\asset.bin",0)==JN_FILES_UNSUPPORTED);
    unsigned calls=p.calls;uint8_t out[16];memset(out,0xa5,sizeof(out));size_t got=555;
    assert(!jn_prepared_files_read(fs,"c:\\game\\empty.bin",0,out,sizeof(out),&got) && !got && p.calls==calls);
    p.fail=1;got=555;assert(jn_prepared_files_read(fs,"c:\\game\\asset.bin",0,out,sizeof(out),&got)==JN_FILES_UNAVAILABLE);
    assert(got==555);for(unsigned i=0;i<16;i++)assert(out[i]==0xa5);
    p.fail=0;p.cancel=1;assert(jn_prepared_files_read(fs,"c:\\game\\asset.bin",0,out,sizeof(out),&got)==JN_FILES_CANCELLED);
    assert(got==555);for(unsigned i=0;i<16;i++)assert(out[i]==0xa5);
    assert(jn_prepared_files_link(fs,"c:\\saves\\cancelled","missing",0)==JN_FILES_CANCELLED);
    jn_prepared_files_destroy(fs);
    for(int developer=0;developer<2;developer++) {
        fs=jn_prepared_files_create(NULL,0,developer);assert(fs);assert(!jn_prepared_files_seal(fs));
        assert(jn_prepared_files_link(fs,"c:\\denied","target",0)==1314);
        assert(jn_prepared_files_link(fs,"c:\\allowed","target",2)==(developer ? 0:JN_FILES_UNSUPPORTED));
        jn_prepared_files_destroy(fs);
    }
    fs=jn_prepared_files_create(NULL,1,0);assert(fs);
    for(unsigned i=1;i<JN_FILES_MAX_NODES;i++) {
        char name[32];snprintf(name,sizeof(name),"c:\\dir%u",i);assert(!jn_prepared_files_directory(fs,name,0));
    }
    assert(jn_prepared_files_directory(fs,"c:\\full",0)==8);assert(jn_prepared_files_count(fs)==JN_FILES_MAX_NODES);
    jn_prepared_files_destroy(fs);
    printf("{\"realCatalogAndLinks\":true,\"absoluteRelativeDirectoryAndAliasReads\":true,\"readonlyAndCollisionEnforced\":true,\"danglingLoopTypeAndPathStops\":true,\"providerFailureCancellationAtomic\":true,\"boundedCatalogAndProcessPolicy\":true,\"hostFilesWritten\":false,\"liveTelegram\":false,\"gameExecuted\":false}\n");
}

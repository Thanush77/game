/* Admit real cached catalog metadata, without fetching a byte of game content. */
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <assert.h>
#include "../jsnow/Windows/PreparedFiles.inc"
typedef struct { char path[260];uint32_t index;uint64_t bytes; } OwnedFile;
static uint64_t number(FILE *f,unsigned bytes) {
    uint64_t n=0;for(unsigned i=0;i<bytes;i++) { int b=fgetc(f);assert(b!=EOF);n|=(uint64_t)(uint8_t)b<<(i*8); }return n;
}
static void path(FILE *f,char out[260]) {
    size_t n=(size_t)number(f,2);assert(n && n<260 && fread(out,1,n,f)==n);out[n]=0;
    assert(strlen(out)==n);
}
int main(int argc,char **argv) {
    assert(argc==2);FILE *input=fopen(argv[1],"rb");assert(input);
    char magic[8];assert(fread(magic,1,8,input)==8 && !memcmp(magic,"JNFM1\0\0\0",8));
    unsigned directories=(unsigned)number(input,4),files=(unsigned)number(input,4);
    assert(files && files<=2048 && directories<=2048 && 1+files+directories<=2048);
    JNPreparedFiles *fs=jn_prepared_files_create(NULL,1,0);assert(fs);
    for(unsigned i=0;i<directories;i++) {
        char name[260];path(input,name);
        assert(!jn_prepared_files_directory(fs,name,!strcmp(name,"c:\\saves")));
    }
    OwnedFile *expected=calloc(files,sizeof(*expected));assert(expected);
    int executable=-1;
    for(unsigned i=0;i<files;i++) {
        expected[i].index=(uint32_t)number(input,4);expected[i].bytes=number(input,8);path(input,expected[i].path);
        assert(!jn_prepared_files_file(fs,expected[i].path,expected[i].index,expected[i].bytes));
        char canonical[260];assert(!jnf_path(expected[i].path,"c:\\",canonical));
        if(!strcmp(canonical,"c:\\game\\gta5.exe")) { assert(executable<0);executable=(int)i; }
    }
    assert(fgetc(input)==EOF && !ferror(input) && !fclose(input) && executable>=0);
    assert(!jn_prepared_files_seal(fs));JNPreparedFileInfo info;
    for(unsigned i=0;i<files;i++) {
        assert(!jn_prepared_files_info(fs,expected[i].path,1,&info));
        assert(info.kind==JN_FILES_FILE && info.file==expected[i].index && info.bytes==expected[i].bytes && !info.writable);
    }
    assert(!jn_prepared_files_link(fs,"c:\\saves\\startup-input","c:\\game\\GTA5.exe",0));
    assert(!jn_prepared_files_info(fs,"c:\\saves\\startup-input",1,&info));
    assert(info.file==expected[executable].index && info.bytes==expected[executable].bytes);
    size_t got=777;uint8_t bytes[8];memset(bytes,0xa5,sizeof(bytes));
    assert(jn_prepared_files_read(fs,"c:\\saves\\startup-input",0,bytes,8,&got)==JN_FILES_UNAVAILABLE);
    assert(got==777);for(unsigned i=0;i<8;i++)assert(bytes[i]==0xa5);
    assert(!jn_prepared_files_remove_link(fs,"c:\\saves\\startup-input",0));
    assert(jn_prepared_files_count(fs)==1+files+directories);
    printf("{\"filesMounted\":%u,\"nodesMounted\":%u,\"executableDeclaredBytes\":%llu,\"allFileIndexesAndSizesMatch\":true,\"realAliasResolvesToCatalogExecutable\":true,\"noProviderFailsExplicitly\":true,\"gamePayloadBytesFetched\":0,\"liveTelegram\":false,\"gameExecuted\":false}\n",
        files,1+files+directories,(unsigned long long)expected[executable].bytes);
    free(expected);jn_prepared_files_destroy(fs);
}

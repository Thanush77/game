#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
extern const JNPreparedImageProgram jn_loader_leaf_program,jn_loader_upper_program;
static uint64_t read_value(JNPreparedSession *s,uint64_t address,unsigned index) {
    uint64_t value;uint8_t *p=jn_prepared_memory(&s->cpu,address+index*8,8,0);assert(p);memcpy(&value,p,8);return value;
}
static void write_value(JNPreparedSession *s,uint64_t address,unsigned index,uint64_t value) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address+index*8,8,1);assert(p);memcpy(p,&value,8);
}
static JNPreparedSession *setup(JNPreparedWin32 **win,int initialize) {
    *win=jn_prepared_win32_create();assert(*win);JNPreparedBackend backend=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);
    assert(!jn_prepared_image_map(s,&jn_loader_upper_program,jn_loader_upper_program.original,jn_loader_upper_program.original_bytes));
    assert(!jn_prepared_image_map(s,&jn_loader_leaf_program,jn_loader_leaf_program.original,jn_loader_leaf_program.original_bytes));
    write_value(s,LEAF_RECORD,2,ROOT_LOG);write_value(s,UPPER_RECORD,2,ROOT_LOG);
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,*win));
    if(initialize)assert(!jn_prepared_images_initialize(s));return s;
}
int main(void) {
    JNPreparedWin32 *win;JNPreparedSession *s=setup(&win,0);uint64_t address=0xfeed;
    assert(jn_prepared_loaded_module(&s->cpu,"loader-leaf.dll",&address)==JN_PREPARED_LOOKUP_REJECTED && address==0xfeed);
    assert(!jn_prepared_images_initialize(s));
    assert(jn_prepared_loaded_module(&s->cpu,"LOADER-LEAF.DLL",&address)==JN_PREPARED_LOOKUP_FOUND && address==jn_loader_leaf_program.base);
    address=0xfeed;assert(jn_prepared_loaded_module(&s->cpu,"../loader-leaf.dll",&address)==JN_PREPARED_LOOKUP_REJECTED && address==0xfeed);
    assert(jn_prepared_loaded_module(&s->cpu,"absent.dll",&address)==JN_PREPARED_LOOKUP_MISSING && address==0xfeed);
    assert(jn_prepared_loaded_symbol(&s->cpu,0x12340000,"LoaderLeaf",0,&address)==JN_PREPARED_LOOKUP_REJECTED && address==0xfeed);
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_leaf_program.base,NULL,0,&address)==JN_PREPARED_LOOKUP_REJECTED && address==0xfeed);
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_leaf_program.base,"LoaderLeaf",0,&address)==JN_PREPARED_LOOKUP_FOUND && address==LEAF_COMPUTE);
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_leaf_program.base,"LoaderRecord",0,&address)==JN_PREPARED_LOOKUP_FOUND && address==LEAF_RECORD);
    address=0xfeed;
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_leaf_program.base,"Forwarded",0,&address)==JN_PREPARED_LOOKUP_REJECTED && address==0xfeed);
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_leaf_program.base,NULL,6,&address)==JN_PREPARED_LOOKUP_REJECTED && address==0xfeed);
    /* A mutated live export region must not resolve through stale metadata. */
    uint32_t nt,rva;memcpy(&nt,jn_loader_leaf_program.original+0x3c,4);
    memcpy(&rva,jn_loader_leaf_program.original+nt+24+112,4);uint64_t table=jn_loader_leaf_program.base+rva;uint32_t old;
    assert(!jn_prepared_protect_memory(&s->cpu,table,1,4,&old));
    uint8_t *byte=jn_prepared_memory(&s->cpu,table,1,1);assert(byte);uint8_t saved=*byte;*byte^=1;address=0xfeed;
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_leaf_program.base,"LoaderLeaf",0,&address)==JN_PREPARED_LOOKUP_REJECTED && address==0xfeed);
    *byte=saved;uint32_t ignored;assert(!jn_prepared_protect_memory(&s->cpu,table,1,old,&ignored));
    uint64_t header=jn_loader_leaf_program.base+nt+24+112;
    assert(!jn_prepared_protect_memory(&s->cpu,header,1,4,&old));
    byte=jn_prepared_memory(&s->cpu,header,1,1);assert(byte);saved=*byte;*byte^=1;
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_leaf_program.base,"LoaderLeaf",0,&address)==JN_PREPARED_LOOKUP_REJECTED && address==0xfeed);
    *byte=saved;assert(!jn_prepared_protect_memory(&s->cpu,header,1,old,&ignored));
    JNPreparedWin32 *foreign_win;JNPreparedSession *foreign=setup(&foreign_win,1);
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    s=foreign;win=foreign_win;JNPreparedResult r;int status;
    do { status=jn_prepared_session_step(s,32,&r); }while(status==JN_PREPARED_BUDGET);
    if(status)fprintf(stderr,"namespace status=%d ip=%llx target=%llx\n",status,(unsigned long long)s->cpu.ip,(unsigned long long)r.stop_target);
    assert(!status && r.exited && !r.exit_code && !r.interpreter_instructions);
    assert(read_value(s,ROOT_RECORD,0)==1 && read_value(s,ROOT_RECORD,1)==7 && read_value(s,ROOT_RECORD,2)==25);
    assert(read_value(s,ROOT_RECORD,4)==LEAF_RECORD && read_value(s,ROOT_RECORD,6)==1 && read_value(s,ROOT_RECORD,7)==1 && read_value(s,ROOT_RECORD,8)==1);
    assert(!read_value(s,LEAF_RECORD,7) && !read_value(s,UPPER_RECORD,7));
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    puts("{\"realGuestLoadedModuleAndExportLookups\":true,\"realIndirectCallAndDataExport\":true,\"namedAndOrdinalCodeLookup\":true,"
         "\"completeAuxiliaryMetadataAbsenceErrors\":true,\"mutatedUninitializedAndInvalidLookupRejected\":true,\"gameplay\":false}");return 0;
}

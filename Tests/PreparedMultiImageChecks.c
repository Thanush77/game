/* Private checks of actual core and owned SDK EXE/DLLs. No original game edits. */
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
extern const JNPreparedImageProgram jn_leaf_program,jn_upper_program;
static uint64_t read_value(JNPreparedSession *s,uint64_t address,unsigned index) {
    uint64_t value;uint8_t *p=jn_prepared_memory(&s->cpu,address+index*8,8,0);assert(p);memcpy(&value,p,8);return value;
}
static void write_value(JNPreparedSession *s,uint64_t address,unsigned index,uint64_t value) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address+index*8,8,1);assert(p);memcpy(p,&value,8);
}
static JNPreparedSession *make(JNPreparedWin32 **win) {
    *win=jn_prepared_win32_create();assert(*win);JNPreparedBackend backend=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);return s;
}
static int reject(void *owner,const char *module,const char *name,uint64_t *result) {
    (void)owner;(void)module;(void)name;(void)result;return JN_PREPARED_UNSUPPORTED;
}
static void unchanged_link_rejection(JNPreparedSession *s,JNPreparedImportResolver resolver,void *owner) {
    uint8_t *old=malloc(jn_prepared_image_size);assert(old);memcpy(old,s->context.image,jn_prepared_image_size);
    uint8_t *copies[3]={0};
    for(unsigned i=0;i<3;i++)if(s->context.process->libraries[i].program) {
        JNPreparedMappedImage *m=s->context.process->libraries+i;
        copies[i]=malloc(library_bytes(m->program));assert(copies[i]);memcpy(copies[i],m->image,library_bytes(m->program));
    }
    assert(jn_prepared_images_link(s,resolver,owner)==JN_PREPARED_UNSUPPORTED);
    assert(!s->context.process->bindings && !memcmp(old,s->context.image,jn_prepared_image_size));free(old);
    for(unsigned i=0;i<3;i++)if(copies[i]) {
        JNPreparedMappedImage *m=s->context.process->libraries+i;
        assert(!m->bindings && !memcmp(copies[i],m->image,library_bytes(m->program)));free(copies[i]);
        for(size_t p=0;p<library_bytes(m->program)/PAGE_BYTES;p++)assert(!m->dirty[p]);
    }
}
static void map(JNPreparedSession *s,const JNPreparedImageProgram *p) {
    assert(!jn_prepared_image_map(s,p,p->original,p->original_bytes));
}
static void until(JNPreparedSession *s,int exited) {
    for(unsigned i=0;i<1000;i++) {
        JNPreparedResult r;int status=jn_prepared_session_step(s,32,&r);
        if(status && status!=JN_PREPARED_BUDGET)fprintf(stderr,"slice status=%d ip=%llx target=%llx rsp=%llx native=%llu apis=%llu image=%u\n",
            status,(unsigned long long)s->cpu.ip,(unsigned long long)r.stop_target,(unsigned long long)s->cpu.reg[4],
            (unsigned long long)r.native_instructions,(unsigned long long)r.api_calls,s->context.executing_image);
        assert(!status || status==JN_PREPARED_BUDGET);assert(!r.interpreter_instructions);
        if(exited ? r.exited:read_value(s,ROOT_RECORD,3))return;
    }
    assert(0);
}
static void guard_case(unsigned mode) {
    JNPreparedWin32 *win;JNPreparedSession *s=make(&win);map(s,&jn_leaf_program);map(s,&jn_upper_program);
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,win));until(s,0);
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(win,&services));
    JNPreparedCallback entry={UPPER_COMPUTE,{ROOT_RECORD,9,ROOT_CALLBACK,0}};int status;
    JNPreparedSession *w=jn_prepared_worker_create_with_services(s,&entry,&services,&status);assert(w && !status);
    if(mode<=1) {
        uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,LEAF_COMPUTE,1,4,&old));
        if(mode) {
            uint8_t *p=jn_prepared_memory(&s->cpu,LEAF_COMPUTE,1,1);assert(p);*p^=1;
            uint32_t ignored;assert(!jn_prepared_protect_memory(&s->cpu,LEAF_COMPUTE,1,old,&ignored));
        }
    }else {
        assert(!return_site(&w->cpu,UPPER_COMPUTE));write_value(w,w->cpu.reg[4],0,UPPER_COMPUTE);
    }
    JNPreparedResult r;
    do { status=jn_prepared_session_step(w,32,&r); }while(status==JN_PREPARED_BUDGET);
    assert(status==(mode==0 ? JN_PREPARED_ACCESS:mode==1 ? JN_PREPARED_CODE_CHANGED:JN_PREPARED_ABI));
    assert(!r.worker_returned);assert(!jn_prepared_session_release(w));
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
}
static void export_rejections(void) {
    /* Owned immutable descriptor probes for numeric ordinals; these are not
     * claims that the auxiliary small-image parser admits SDK ordinal imports. */
    for(unsigned kind=0;kind<8;kind++) {
        JNPreparedWin32 *win;JNPreparedSession *s=make(&win);map(s,&jn_leaf_program);
        JNPreparedImageProgram upper=jn_upper_program;
        JNPreparedImport *imports=malloc(upper.import_count*sizeof(*imports));assert(imports);
        memcpy(imports,upper.imports,upper.import_count*sizeof(*imports));unsigned changed=0;
        for(size_t i=0;i<upper.import_count;i++)if(module_name_equal(imports[i].library,"leaf.dll")) {
            static const char *names[]={"Forwarded","LeafRecord","Missing","#2","#65536","#x","#","leafcompute"};
            imports[i].name=names[kind];changed++;
        }
        assert(changed==1);upper.imports=imports;map(s,&upper);
        if(kind==3) {
            assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,win));
            for(size_t i=0;i<upper.import_count;i++)if(module_name_equal(imports[i].library,"leaf.dll"))
                assert(read_value(s,upper.base+imports[i].rva,0)==LEAF_COMPUTE);
        }else unchanged_link_rejection(s,jn_prepared_win32_resolve_import,win);
        assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);free(imports);
    }
}
int main(void) {
    JNPreparedWin32 *win;JNPreparedSession *s=make(&win);map(s,&jn_upper_program);
    JNPreparedResult r;assert(jn_prepared_session_step(s,32,&r)==JN_PREPARED_UNSUPPORTED && !r.native_instructions);
    unchanged_link_rejection(s,jn_prepared_win32_resolve_import,win); /* leaf absent */
    map(s,&jn_leaf_program);unchanged_link_rejection(s,reject,NULL);
    assert(jn_prepared_image_map(s,&jn_leaf_program,jn_leaf_program.original,jn_leaf_program.original_bytes)==JN_PREPARED_INPUT);
    JNPreparedImageProgram bad=jn_leaf_program;bad.has_static_tls=1;
    assert(jn_prepared_image_map(s,&bad,bad.original,bad.original_bytes)==JN_PREPARED_INPUT);
    bad=jn_leaf_program;bad.base=jn_prepared_base;bad.module="overlap.dll";
    assert(jn_prepared_image_map(s,&bad,bad.original,bad.original_bytes)==JN_PREPARED_INPUT);
    bad=jn_leaf_program;bad.base=0x1b0000000ULL;bad.module="wrong-base.dll";
    assert(jn_prepared_image_map(s,&bad,bad.original,bad.original_bytes)==JN_PREPARED_INPUT);
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,win));
    assert(jn_prepared_images_link(s,jn_prepared_win32_resolve_import,win)==JN_PREPARED_UNSUPPORTED);
    until(s,0);assert(read_value(s,ROOT_RECORD,0)==7 && read_value(s,ROOT_RECORD,1)==1 && read_value(s,ROOT_RECORD,2)==25);
    uint32_t pid=s->context.process_id,tid=s->context.thread_id;
    assert(read_value(s,LEAF_RECORD,1)==tid && read_value(s,UPPER_RECORD,1)==tid);
    assert(read_value(s,LEAF_RECORD,2)==pid && read_value(s,LEAF_RECORD,3)==tid && read_value(s,UPPER_RECORD,3)==tid);
    JNPreparedMemoryRegion region;
    assert(jn_prepared_query_memory(&s->cpu,LEAF_COMPUTE,&region) && region.allocation==jn_leaf_program.base && region.type==0x1000000);
    JNPreparedWin32 *foreign_win;JNPreparedSession *foreign=make(&foreign_win);
    assert(!jn_prepared_memory(&foreign->cpu,LEAF_RECORD,8,0));map(foreign,&jn_leaf_program);
    assert(!read_value(foreign,LEAF_RECORD,0));write_value(foreign,LEAF_RECORD,0,88);
    assert(read_value(s,LEAF_RECORD,0)==1);assert(!jn_prepared_session_release(foreign));jn_prepared_win32_destroy(foreign_win);
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(win,&services));
    JNPreparedCallback entry={UPPER_COMPUTE,{ROOT_RECORD,9,ROOT_CALLBACK,0}};int status;
    JNPreparedSession *w=jn_prepared_worker_create_with_services(s,&entry,&services,&status);assert(w && !status);
    do { status=jn_prepared_session_step(w,32,&r); }while(status==JN_PREPARED_BUDGET);
    assert(!status && r.worker_returned && !r.exited && w->cpu.reg[0]==29 && !r.interpreter_instructions);
    assert(read_value(s,ROOT_RECORD,0)==16 && read_value(s,ROOT_RECORD,1)==2);
    assert(read_value(s,LEAF_RECORD,2)==pid && read_value(s,LEAF_RECORD,3)==w->context.thread_id);
    assert(jn_prepared_image_map(s,&jn_leaf_program,jn_leaf_program.original,jn_leaf_program.original_bytes)==JN_PREPARED_UNSUPPORTED);
    assert(!jn_prepared_session_release(w));
    entry.target=UPPER_TAIL;entry.arguments[1]=2;
    w=jn_prepared_worker_create_with_services(s,&entry,&services,&status);assert(w && !status);
    do { status=jn_prepared_session_step(w,32,&r); }while(status==JN_PREPARED_BUDGET);
    assert(!status && r.worker_returned && w->cpu.reg[0]==5);
    assert(read_value(s,ROOT_RECORD,0)==18 && read_value(s,ROOT_RECORD,1)==3);
    assert(!jn_prepared_session_release(w));write_value(s,ROOT_RECORD,4,1);until(s,1);
    assert(!s->result.exit_code && read_value(s,LEAF_RECORD,4)==1 && read_value(s,UPPER_RECORD,4)==1);
    assert(!read_value(s,LEAF_RECORD,0) && !read_value(s,UPPER_RECORD,0));
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    for(unsigned mode=0;mode<3;mode++)guard_case(mode);
    export_rejections();
    puts("{\"realExeAndTwoDLLs\":true,\"crossImageImportsCallsReturnsAndCallback\":true,\"sameCallerGuestThread\":true,"
         "\"serializedWorkerCrossImage\":true,\"linkFailureAtomic\":true,\"separateProcessImages\":true,"
         "\"nxChangedCodeAndInvalidReturnRejected\":true,\"importTailReturned\":true,\"unsupportedExportsRejected\":true,"
         "\"automaticWindowsLoader\":false,\"gameplay\":false}");return 0;
}

#include <stdlib.h>
#if JN_RELOCATED_LIBRARIES
static unsigned fail_allocation,allocation_number;
static void *relocation_test_malloc(size_t n) {
    if(fail_allocation && ++allocation_number==fail_allocation)return NULL;return malloc(n);
}
static void *relocation_test_calloc(size_t n,size_t m) {
    if(fail_allocation && ++allocation_number==fail_allocation)return NULL;return calloc(n,m);
}
#define malloc relocation_test_malloc
#define calloc relocation_test_calloc
#endif
#include "../jsnow/Windows/PreparedPE.c"
#if JN_RELOCATED_LIBRARIES
#undef malloc
#undef calloc
#endif
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
extern const JNPreparedImageProgram jn_loader_leaf_program,jn_loader_upper_program;
#if JN_RELOCATED_LIBRARIES
extern const JNPreparedRelocatedImageProgram jn_loader_leaf_relocated_program,jn_loader_upper_relocated_program;
static size_t relocation_fixture_disk(const JNPreparedImageProgram *p,uint32_t rva,size_t bytes) {
    uint32_t nt=relocation_u32(p->original+0x3c);const uint8_t *optional=p->original+nt+24;
    unsigned count=relocation_u16(p->original+nt+6),extent=relocation_u16(p->original+nt+20);
    if(region(rva,bytes,0,relocation_u32(optional+60)))return rva;
    for(unsigned i=0;i<count;i++) {
        const uint8_t *section=optional+extent+i*40;
        uint32_t first=relocation_u32(section+12),size=relocation_u32(section+16);
        if(region(rva,bytes,first,size))return relocation_u32(section+20)+(rva-first);
    }
    assert(!"Owned relocation fixture requires initialized file bytes");return 0;
}
static void relocation_rejects_atomically(JNPreparedSession *s,const JNPreparedRelocatedImageProgram *p,int expected) {
    JNPreparedSession before=*s;JNPreparedProcess process=*s->context.process;
    assert(jn_prepared_relocated_image_map(s,p,p->program->original,p->program->original_bytes)==expected);
    assert(!memcmp(&before,s,sizeof(before)) && !memcmp(&process,s->context.process,sizeof(process)));
}
static void relocation_rejection_checks(void) {
    JNPreparedWin32 *win=jn_prepared_win32_create();assert(win);
    JNPreparedBackend backend=jn_prepared_win32_backend(win);int status;
    JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);
    const JNPreparedImageProgram *original=&jn_loader_leaf_program;
    const JNPreparedRelocatedImageProgram *baseline=&jn_loader_leaf_relocated_program;
    JNPreparedRelocatedImageProgram changed=*baseline;JNPreparedImageProgram program=*original;changed.program=&program;
    assert(jn_prepared_image_map(s,original,original->original,original->original_bytes)==JN_PREPARED_INPUT);
    changed.version=0;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);changed.version=1;
    program.version=2;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);program.version=3;
    changed.preferred_base+=4096;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);changed.preferred_base=baseline->preferred_base;
    changed.record_count=0;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);changed.record_count=baseline->record_count;
    JNPreparedDataRelocation *records=malloc((baseline->record_count+1)*sizeof(*records));assert(records);
    memcpy(records,baseline->records,baseline->record_count*sizeof(*records));changed.records=records;
    records[0].before^=1;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);records[0]=baseline->records[0];
    records[0].after^=1;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);records[0]=baseline->records[0];
    records[baseline->record_count]=records[0];changed.record_count++;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);changed.record_count--;
    if(baseline->record_count>1) {
        records[1]=records[0];relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);records[1]=baseline->records[1];
        changed.record_count--;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);changed.record_count++;
    }
    records[0].rva=(uint32_t)(program.entry-program.base);relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);records[0]=baseline->records[0];
    uint8_t *image=malloc(original->image_bytes);assert(image);
    memcpy(image,original->image,original->image_bytes);program.image=image;
    image[records[0].rva]^=1;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);image[records[0].rva]^=1;
    image[0]^=1;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);program.image=original->image;
    memcpy(image,baseline->preferred_image,original->image_bytes);changed.preferred_image=image;
    image[0]^=1;relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);changed.preferred_image=baseline->preferred_image;
    /* Coherent raw/preferred/post-image mutation: an additional DIR64 at an
     * IAT null slot. Reject the metadata alias, not just a stale image hash. */
    uint8_t *raw=malloc(original->original_bytes),*preferred=malloc(original->image_bytes),*post=malloc(original->image_bytes);
    assert(raw && preferred && post);memcpy(raw,original->original,original->original_bytes);
    memcpy(preferred,baseline->preferred_image,original->image_bytes);memcpy(post,original->image,original->image_bytes);
    uint32_t nt=relocation_u32(raw+0x3c),optional=nt+24;
    uint32_t descriptor=relocation_u32(raw+optional+120),lookup=relocation_u32(preferred+descriptor),iat=relocation_u32(preferred+descriptor+16);
    assert(lookup && lookup!=iat);unsigned length=0;
    while(relocation_u64(preferred+lookup+length*8)) { assert(length<255);length++; }
    uint32_t terminator=iat+length*8,table=relocation_u32(raw+optional+112+5*8),extent=relocation_u32(raw+optional+116+5*8);
    uint64_t before_pointer=baseline->preferred_base+(program.entry-program.base),after_pointer=program.entry;
    memcpy(raw+relocation_fixture_disk(original,terminator,8),&before_pointer,8);
    memcpy(preferred+terminator,&before_pointer,8);memcpy(post+terminator,&after_pointer,8);
    uint8_t block[12]={0};uint32_t page=terminator&~4095U,block_bytes=12;
    uint16_t entry=(uint16_t)(0xa000U|(terminator&4095));
    memcpy(block,&page,4);memcpy(block+4,&block_bytes,4);memcpy(block+8,&entry,2);
    memcpy(raw+relocation_fixture_disk(original,table+extent,12),block,12);
    memcpy(preferred+table+extent,block,12);memcpy(post+table+extent,block,12);extent+=12;
    memcpy(raw+optional+116+5*8,&extent,4);memcpy(preferred+optional+116+5*8,&extent,4);memcpy(post+optional+116+5*8,&extent,4);
    size_t at=0;while(at<baseline->record_count && records[at].rva<terminator)at++;
    memmove(records+at+1,records+at,(baseline->record_count-at)*sizeof(*records));
    records[at]=(JNPreparedDataRelocation){terminator,before_pointer,after_pointer};
    program.original=raw;program.image=post;changed.preferred_image=preferred;changed.record_count++;
    relocation_rejects_atomically(s,&changed,JN_PREPARED_INPUT);
    program=*original;changed=*baseline;changed.program=&program;changed.records=records;
    memcpy(records,baseline->records,baseline->record_count*sizeof(*records));
    free(raw);free(preferred);free(post);
    /* Every private staging/mapping allocation must fail without publishing a
     * partial library, changing TLS/counters or mutating the session. */
    for(unsigned i=1;i<=4;i++) {
        fail_allocation=i;allocation_number=0;
        relocation_rejects_atomically(s,&changed,JN_PREPARED_MEMORY);fail_allocation=0;
    }
    assert(!jn_prepared_relocated_image_map(s,baseline,original->original,original->original_bytes));
    relocation_rejects_atomically(s,baseline,JN_PREPARED_INPUT); /* occupied name/base */
    assert(jn_prepared_instruction_guard(&s->cpu,original->entry,1));
    uint32_t protection;assert(!jn_prepared_protect_memory(&s->cpu,original->entry,1,4,&protection));
    uint8_t *byte=jn_prepared_memory(&s->cpu,original->entry,1,1);assert(byte);*byte^=1;
    uint32_t ignored;assert(!jn_prepared_protect_memory(&s->cpu,original->entry,1,protection,&ignored));
    assert(!jn_prepared_instruction_guard(&s->cpu,original->entry,1) && s->result.status==JN_PREPARED_CODE_CHANGED);
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    free(image);free(records);
}
#endif
static uint64_t read_value(JNPreparedSession *s,uint64_t address,unsigned index) {
    uint64_t value;uint8_t *p=jn_prepared_memory(&s->cpu,address+index*8,8,0);assert(p);memcpy(&value,p,8);return value;
}
static void write_value(JNPreparedSession *s,uint64_t address,unsigned index,uint64_t value) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address+index*8,8,1);assert(p);memcpy(p,&value,8);
}
static JNPreparedSession *setup(JNPreparedWin32 **win,int initialize) {
    *win=jn_prepared_win32_create();assert(*win);JNPreparedBackend backend=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);
#if JN_RELOCATED_LIBRARIES
    assert(!jn_prepared_relocated_image_map(s,&jn_loader_upper_relocated_program,jn_loader_upper_program.original,jn_loader_upper_program.original_bytes));
    assert(!jn_prepared_relocated_image_map(s,&jn_loader_leaf_relocated_program,jn_loader_leaf_program.original,jn_loader_leaf_program.original_bytes));
#else
    assert(!jn_prepared_image_map(s,&jn_loader_upper_program,jn_loader_upper_program.original,jn_loader_upper_program.original_bytes));
    assert(!jn_prepared_image_map(s,&jn_loader_leaf_program,jn_loader_leaf_program.original,jn_loader_leaf_program.original_bytes));
#endif
    write_value(s,LEAF_RECORD,2,ROOT_LOG);write_value(s,UPPER_RECORD,2,ROOT_LOG);
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,*win));
    if(initialize)assert(!jn_prepared_images_initialize(s));return s;
}
int main(void) {
#if JN_RELOCATED_LIBRARIES
    relocation_rejection_checks();
#endif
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
#if JN_SELECTED_EXPORT_ROOTS
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_leaf_program.base,"LoaderUnselected",0,&address)==JN_PREPARED_LOOKUP_REJECTED && address==0xfeed);
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_leaf_program.base,NULL,13,&address)==JN_PREPARED_LOOKUP_REJECTED && address==0xfeed);
#endif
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
#if JN_SELECTED_EXPORT_ROOTS
    uint64_t counter_addresses[2];
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_leaf_program.base,"LoaderRipCounter",0,&counter_addresses[0])==JN_PREPARED_LOOKUP_FOUND);
    assert(jn_prepared_loaded_symbol(&s->cpu,jn_loader_upper_program.base,"LoaderRipCounter",0,&counter_addresses[1])==JN_PREPARED_LOOKUP_FOUND);
#endif
    do { status=jn_prepared_session_step(s,32,&r); }while(status==JN_PREPARED_BUDGET);
    if(status || !r.exited || r.exit_code)fprintf(stderr,"namespace status=%d exit=%u exited=%u ip=%llx target=%llx\n",status,r.exit_code,r.exited,(unsigned long long)s->cpu.ip,(unsigned long long)r.stop_target);
    assert(!status && r.exited && !r.exit_code && !r.interpreter_instructions);
    assert(read_value(s,ROOT_RECORD,0)==1 && read_value(s,ROOT_RECORD,1)==7 && read_value(s,ROOT_RECORD,2)==25);
    assert(read_value(s,ROOT_RECORD,4)==LEAF_RECORD && read_value(s,ROOT_RECORD,6)==1 && read_value(s,ROOT_RECORD,7)==1 && read_value(s,ROOT_RECORD,8)==1);
    assert(!read_value(s,LEAF_RECORD,7) && !read_value(s,UPPER_RECORD,7));
#if JN_SELECTED_EXPORT_ROOTS
    uint32_t counter;
    uint8_t *counter_bytes=jn_prepared_memory(&s->cpu,counter_addresses[0],4,0);assert(counter_bytes);memcpy(&counter,counter_bytes,4);assert(counter==1);
    counter_bytes=jn_prepared_memory(&s->cpu,counter_addresses[1],4,0);assert(counter_bytes);memcpy(&counter,counter_bytes,4);assert(counter==1);
#endif
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    puts("{"
#if JN_SELECTED_EXPORT_ROOTS
         "\"unselectedOriginalCodeExportsRejected\":true,\"ripAtomicInBothActualLoadedLibraries\":true,"
#endif
#if JN_RELOCATED_LIBRARIES
         "\"offlineDataRelocationsAndAtomicRejects\":true,\"relocatedCodeChangeGuardRetained\":true,"
#endif
         "\"realGuestLoadedModuleAndExportLookups\":true,\"realIndirectCallAndDataExport\":true,\"namedAndOrdinalCodeLookup\":true,"
         "\"completeAuxiliaryMetadataAbsenceErrors\":true,\"mutatedUninitializedAndInvalidLookupRejected\":true,\"gameplay\":false}");return 0;
}

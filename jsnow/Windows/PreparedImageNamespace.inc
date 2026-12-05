/* Included by PreparedPE.c. Queries run under the existing process execution
 * lease (from a backend invocation or a trusted caller between slices). This
 * is a borrowed loaded-image namespace, not LoadLibrary or a new reference. */
int jn_prepared_loaded_module(JNPreparedCPU *cpu,const char *name,uint64_t *output) {
    if(!cpu || !output || !module_name_valid(name))return JN_PREPARED_LOOKUP_REJECTED;
    JNPreparedProcess *p=cpu->context->process;
    if(!p->loader_enabled || p->loader_failed || p->exited)return JN_PREPARED_LOOKUP_REJECTED;
    for(unsigned i=0;i<3;i++) {
        const JNPreparedImageProgram *image=p->libraries[i].program;
        if(image && module_name_equal(name,image->module)) { *output=image->base;return JN_PREPARED_LOOKUP_FOUND; }
    }
    return JN_PREPARED_LOOKUP_MISSING;
}
static int loaded_metadata_equal(JNPreparedCPU *cpu,const JNPreparedImageProgram *p,uint32_t rva,size_t bytes) {
    if(rva>p->image_bytes || bytes>p->image_bytes-rva)return 0;
    uint8_t *live=jn_prepared_memory(cpu,p->base+rva,bytes,0);
    return live && !memcmp(live,p->image+rva,bytes);
}
static int loaded_export_string_equal(JNPreparedCPU *cpu,const JNPreparedImageProgram *p,uint32_t rva) {
    for(unsigned i=0;i<512;i++) {
        if(rva>=p->image_bytes || i>=p->image_bytes-rva)return 0;
        if(!p->image[rva+i])return i && loaded_metadata_equal(cpu,p,rva,i+1);
    }
    return 0;
}
static int loaded_exports_unchanged(JNPreparedCPU *cpu,const JNPreparedImageProgram *p) {
    uint32_t nt;memcpy(&nt,p->original+0x3c,4);
    /* Header extents were checked at mapping. Read immutable metadata to locate
     * the complete export region; never follow a guest-edited table pointer. */
    uint32_t rva,bytes;memcpy(&rva,p->original+nt+24+112,4);memcpy(&bytes,p->original+nt+24+116,4);
    if(!rva || bytes<40 || !loaded_metadata_equal(cpu,p,0,nt+264) || !loaded_metadata_equal(cpu,p,rva,bytes))return 0;
    uint32_t module,count,names,addresses,pointers,ordinals;
    const uint8_t *directory=p->image+rva;
    memcpy(&module,directory+12,4);memcpy(&count,directory+20,4);memcpy(&names,directory+24,4);
    memcpy(&addresses,directory+28,4);memcpy(&pointers,directory+32,4);memcpy(&ordinals,directory+36,4);
    if(!count || count>4096 || names>4096 || !loaded_export_string_equal(cpu,p,module) ||
       !loaded_metadata_equal(cpu,p,addresses,count*4) ||
       (names && (!loaded_metadata_equal(cpu,p,pointers,names*4) || !loaded_metadata_equal(cpu,p,ordinals,names*2))))return 0;
    for(uint32_t i=0;i<names;i++) {
        uint32_t label;memcpy(&label,p->image+pointers+i*4,4);
        if(!loaded_export_string_equal(cpu,p,label))return 0;
    }
    return 1;
}
int jn_prepared_loaded_symbol(JNPreparedCPU *cpu,uint64_t base,const char *name,unsigned ordinal,uint64_t *output) {
    if(!cpu || !output || (name ? ordinal!=0:!ordinal || ordinal>65535))return JN_PREPARED_LOOKUP_REJECTED;
    if(name) {
        size_t count=0;while(count<128 && name[count])count++;
        if(!count || count==128)return JN_PREPARED_LOOKUP_REJECTED;
    }
    JNPreparedProcess *process=cpu->context->process;
    if(!process->loader_enabled || process->loader_failed || process->exited)return JN_PREPARED_LOOKUP_REJECTED;
    for(unsigned i=0;i<3;i++) {
        const JNPreparedImageProgram *p=process->libraries[i].program;
        if(!p || p->base!=base)continue;
        if(!loaded_exports_unchanged(cpu,p))return JN_PREPARED_LOOKUP_REJECTED;
        for(size_t n=0;n<p->export_count;n++) {
            const JNPreparedExport *e=p->exports+n;
            if(name ? !e->name || strcmp(name,e->name):ordinal!=e->ordinal)continue;
            if(e->kind==JN_PREPARED_EXPORT_CODE) {
                if(!code_target(cpu,p->base+e->rva))return JN_PREPARED_LOOKUP_REJECTED;
            }else if(e->kind!=JN_PREPARED_EXPORT_DATA)return JN_PREPARED_LOOKUP_REJECTED;
            *output=p->base+e->rva;return JN_PREPARED_LOOKUP_FOUND;
        }
        return JN_PREPARED_LOOKUP_MISSING;
    }
    return JN_PREPARED_LOOKUP_REJECTED; /* A foreign/invalid HMODULE is not absence. */
}

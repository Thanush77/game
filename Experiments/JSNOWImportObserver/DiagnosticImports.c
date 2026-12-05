#include "DiagnosticImports.h"
#include <string.h>

static int text_copy(char *out,size_t capacity,const char *input,int fold) {
    if(!input)return 0;
    size_t n=0;
    for(;n<capacity;n++) {
        unsigned char c=(unsigned char)input[n];
        if(!c) { out[n]=0;return n!=0; }
        if(c<33 || c>126)return 0;
        out[n]=(char)(fold && c>='A' && c<='Z' ? c+32:c);
    }
    return 0;
}
static int diagnostic_module(const char *name) {
    static const char *const allowed[]={"kernel32.dll","ntdll.dll","user32.dll","gdi32.dll",
        "winmm.dll","ole32.dll","advapi32.dll","version.dll","psapi.dll","shell32.dll"};
    for(size_t i=0;i<sizeof(allowed)/sizeof(allowed[0]);i++)if(!strcmp(name,allowed[i]))return 1;
    return 0;
}
static int binding_at(const JNDiagnosticImports *s,uint64_t target) {
    for(unsigned i=0;i<s->binding_count;i++)if(s->bindings[i].target==target)return (int)i;
    return -1;
}
int jn_diagnostic_imports_initialize(JNDiagnosticImports *s,const JNPreparedBackend *inner,JNPreparedImportResolver resolver,void *owner) {
    if(!s || !inner || !inner->invoke || !inner->accepts || !resolver ||
       inner->accepts(inner->context,JN_DIAGNOSTIC_IMPORT_BASE) ||
       inner->accepts(inner->context,JN_DIAGNOSTIC_IMPORT_BASE+JN_DIAGNOSTIC_IMPORT_LIMIT*16))return 0;
    memset(s,0,sizeof(*s));s->inner=*inner;s->resolver=resolver;s->resolver_owner=owner;return 1;
}
int jn_diagnostic_imports_resolve(void *opaque,const char *library,const char *name,uint64_t *output) {
    JNDiagnosticImports *s=opaque;JNDiagnosticImport next={0};
    if(!s || !output || !s->resolver || !text_copy(next.library,sizeof(next.library),library,1) ||
       !text_copy(next.name,sizeof(next.name),name,0))return JN_PREPARED_INPUT;
    for(unsigned i=0;i<s->binding_count;i++) {
        const JNDiagnosticImport *b=s->bindings+i;
        if(!strcmp(b->library,next.library) && !strcmp(b->name,next.name)) { *output=b->target;return JN_PREPARED_OK; }
    }
    if(s->binding_count==JN_DIAGNOSTIC_IMPORT_LIMIT)return JN_PREPARED_MEMORY;
    uint64_t target=0;int result=s->resolver(s->resolver_owner,next.library,next.name,&target);
    if(result==JN_PREPARED_OK) {
        if(!target || !s->inner.accepts(s->inner.context,target))return JN_PREPARED_INPUT;
        next.target=target;next.supported=1;
    }else {
        if(result!=JN_PREPARED_UNSUPPORTED || !diagnostic_module(next.library))return result;
        next.target=JN_DIAGNOSTIC_IMPORT_BASE+(uint64_t)s->binding_count*16;
        if(s->inner.accepts(s->inner.context,next.target))return JN_PREPARED_INPUT;
    }
    s->bindings[s->binding_count++]=next;*output=next.target;return JN_PREPARED_OK;
}
static uint8_t *memory(void *opaque,uint64_t address,size_t bytes,int write) {
    JNDiagnosticImports *s=opaque;
    return s->inner.memory ? s->inner.memory(s->inner.context,address,bytes,write):NULL;
}
static int accepts(void *opaque,uint64_t target) {
    JNDiagnosticImports *s=opaque;
    return binding_at(s,target)>=0 || s->inner.accepts(s->inner.context,target);
}
static int invoke(void *opaque,JNPreparedCPU *cpu,uint64_t target) {
    JNDiagnosticImports *s=opaque;if(!cpu || !cpu->context)return 0;
    int at=binding_at(s,target);
    if(at<0 && !s->inner.accepts(s->inner.context,target))return 0;
    if(s->call_count==JN_DIAGNOSTIC_TRACE_LIMIT) { s->trace_overflow=1;return jn_prepared_stop(cpu,JN_PREPARED_MEMORY,target); }
    JNDiagnosticImportCall *call=s->calls+s->call_count++;
    call->binding=(unsigned)at;call->ip=cpu->ip;call->target=target;call->flags_before=cpu->flags;
    memcpy(call->registers_before,cpu->reg,sizeof(call->registers_before));
    if(at>=0 && !strcmp(s->bindings[at].name,"GetProcAddress") && cpu->reg[2]>65535) {
        for(size_t n=0;n<sizeof(call->argument_name);n++) {
            if(cpu->reg[2]>UINT64_MAX-n)break;
            const uint8_t *p=jn_prepared_memory(cpu,cpu->reg[2]+n,1,0);if(!p)break;
            if(!*p) { call->argument_name[n]=0;call->argument_name_captured=n!=0;break; }
            if(*p<33 || *p>126)break;
            call->argument_name[n]=(char)*p;
        }
    }
    if(at<0)s->unbound_native_calls++;
    if(at<0 || s->bindings[at].supported)call->handled=!!s->inner.invoke(s->inner.context,cpu,target);
    else { s->unsupported_calls++;(void)jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,target); }
    call->rax_after=cpu->reg[0];call->flags_after=cpu->flags;return (int)call->handled;
}
JNPreparedBackend jn_diagnostic_imports_backend(JNDiagnosticImports *s) {
    return (JNPreparedBackend){s,memory,accepts,invoke};
}
static void string_json(FILE *out,const char *s) {
    fputc('"',out);
    for(;*s;s++) { if(*s=='"' || *s=='\\')fputc('\\',out);fputc(*s,out); }
    fputc('"',out);
}
void jn_diagnostic_imports_json(const JNDiagnosticImports *s,FILE *out) {
    fprintf(out,"{\"diagnosticOnly\":true,\"bindingCount\":%u,\"unsupportedCalls\":%u,\"unboundNativeCalls\":%u,\"traceOverflow\":%s,\"bindings\":[",s->binding_count,s->unsupported_calls,s->unbound_native_calls,s->trace_overflow ? "true":"false");
    for(unsigned i=0;i<s->binding_count;i++) {
        const JNDiagnosticImport *b=s->bindings+i;if(i)fputc(',',out);
        fputs("{\"library\":",out);string_json(out,b->library);fputs(",\"name\":",out);string_json(out,b->name);
        fprintf(out,",\"target\":\"0x%llx\",\"implemented\":%s}",(unsigned long long)b->target,b->supported ? "true":"false");
    }
    fputs("],\"calls\":[",out);
    for(unsigned i=0;i<s->call_count;i++) {
        const JNDiagnosticImportCall *c=s->calls+i;if(i)fputc(',',out);
        fprintf(out,"{\"binding\":%u,\"ip\":\"0x%llx\",\"target\":\"0x%llx\",\"handled\":%s,\"flagsBefore\":%u,\"flagsAfter\":%u,\"raxAfter\":\"0x%llx\",\"registersBefore\":[",
            c->binding,(unsigned long long)c->ip,(unsigned long long)c->target,c->handled ? "true":"false",c->flags_before,c->flags_after,(unsigned long long)c->rax_after);
        for(unsigned n=0;n<16;n++)fprintf(out,"%s\"0x%llx\"",n ? ",":"",(unsigned long long)c->registers_before[n]);
        fputs("],\"argumentNameCaptured\":",out);fputs(c->argument_name_captured ? "true":"false",out);
        if(c->argument_name_captured) { fputs(",\"argumentName\":",out);string_json(out,c->argument_name); }
        fputc('}',out);
    }
    fputs("]}",out);
}

#include "PreparedStartupObserverExpanded.h"
#include "PreparedAddressSpace.h"
#include <stdio.h>
#include <string.h>

/* Mac diagnostic boundary only: generated units opt into this budget wrapper.
 * It stops BEFORE a requested original instruction; it never supplies a result
 * or changes original state. Runtime and iOS object budget guards stay intact. */
static uint64_t stop_address;
static int target_reached;
void jn_startup_observer_stop_at(uint64_t address) { stop_address=address;target_reached=0; }
int jn_startup_observer_target_reached(void) { return target_reached; }
int jn_startup_observed_budget(JNPreparedCPU *cpu,unsigned count) {
    if(stop_address && cpu->ip==stop_address) {
        target_reached=1;return jn_prepared_stop(cpu,JN_PREPARED_BUDGET,0);
    }
    return jn_prepared_budget(cpu,count);
}

/* Diagnostic-only wrapper. Reads obey guest access checks. Normal observation
 * preserves backend behavior; the explicit named-module admission barrier stops
 * before invoking that service and marks it withheld, never as handled. */
static void window(JNPreparedCPU *cpu,uint64_t address,unsigned bytes,JNStartupWindow *out) {
    memset(out,0,sizeof(*out));out->address=address;out->bytes=bytes;
    if(!cpu || !bytes || bytes>sizeof(out->data))return;
    const uint8_t *source=jn_prepared_memory(cpu,address,bytes,0);
    if(source) { memcpy(out->data,source,bytes);out->readable=1; }
}
static unsigned last_error(JNPreparedCPU *cpu,uint32_t *value) {
    const uint8_t *source=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,0);
    if(!source)return 0;memcpy(value,source,4);return 1;
}
static void input_string(JNPreparedCPU *cpu,uint64_t address,unsigned unit,JNStartupString *out) {
    memset(out,0,sizeof(*out));out->address=address;out->unit_bytes=unit;
    if(!address) { out->is_null=1;return; }
    /* GetProcAddress accepts MAKEINTRESOURCE ordinals, not small pointers. */
    if(unit==1 && address<=65535) { out->is_ordinal=1;return; }
    while(out->bytes<sizeof(out->data)) {
        if(address>UINT64_MAX-out->bytes || address+out->bytes>UINT64_MAX-(unit-1)) {
            out->inaccessible=1;return;
        }
        const uint8_t *cell=jn_prepared_memory(cpu,address+out->bytes,unit,0);
        if(!cell) { out->inaccessible=1;return; }
        memcpy(out->data+out->bytes,cell,unit);out->bytes+=unit;
        if(!cell[0] && (unit==1 || !cell[1])) { out->terminated=1;return; }
    }
    out->truncated=1;
}
static uint8_t *memory(void *opaque,uint64_t address,size_t bytes,int write) {
    JNStartupObserver *observer=opaque;
    return observer->backend.memory ? observer->backend.memory(observer->backend.context,address,bytes,write):NULL;
}
static int accepts(void *opaque,uint64_t target) {
    JNStartupObserver *observer=opaque;
    return observer->backend.accepts && observer->backend.accepts(observer->backend.context,target);
}
static const char *call_name(const JNStartupAPICall *call) {
    return call->entry ? call->entry->name:call->resolved_name;
}
static int captured_ascii_name(const JNStartupString *input) {
    if(input->unit_bytes!=1 || !input->terminated || input->inaccessible || input->truncated ||
       input->is_null || input->is_ordinal || input->bytes<2 || input->bytes>sizeof(input->data) ||
       input->data[input->bytes-1])return 0;
    for(unsigned i=0;i<input->bytes-1;i++)if(!input->data[i] || input->data[i]>=128)return 0;
    return 1;
}
static void correlate_native(const JNStartupObserver *observer,uint64_t target,JNStartupAPICall *call) {
    if(!target || call->entry)return;
    const JNStartupAPICall *found=NULL;unsigned found_index=0;
    for(unsigned i=0;i<observer->count;i++) {
        const JNStartupAPICall *lookup=observer->calls+i;
        if(strcmp(call_name(lookup),"GetProcAddress") || !lookup->handled || lookup->rax_after!=target)continue;
        /* A later invalid/ordinal/alias result for the same address must not
         * inherit a convenient earlier name. Keep the dispatch itself intact. */
        if(!captured_ascii_name(&lookup->input_string) || (found &&
           (lookup->arguments[0]!=found->arguments[0] || lookup->input_string.bytes!=found->input_string.bytes ||
            memcmp(lookup->input_string.data,found->input_string.data,lookup->input_string.bytes)))) {
            call->resolved_ambiguous=1;return;
        }
        if(!found) { found=lookup;found_index=i; }
    }
    if(found) {
        memcpy(call->resolved_name,found->input_string.data,found->input_string.bytes);
        call->resolved_module=found->arguments[0];call->resolved_lookup_call=found_index+1;
    }
}
static void stack_slot(JNPreparedCPU *cpu,unsigned offset,JNStartupStackSlot *out) {
    if(cpu->reg[4]>UINT64_MAX-offset) { out->overflow=1;return; }
    out->address=cpu->reg[4]+offset;
    const uint8_t *source=jn_prepared_memory(cpu,out->address,8,0);
    if(source) { memcpy(&out->value,source,8);out->readable=1; }
}
static int invoke(void *opaque,JNPreparedCPU *cpu,uint64_t target) {
    JNStartupObserver *observer=opaque;observer->cpu=cpu;
    const JNPreparedImport *entry=NULL;
    for(size_t index=0;index<jn_prepared_import_count;index++)
        if(target==UINT64_C(0x7fff00000000)+jn_prepared_imports[index].function)entry=jn_prepared_imports+index;
    JNStartupAPICall identity={0};identity.entry=entry;
    correlate_native(observer,target,&identity);
    unsigned withhold=observer->stop_before_named_module &&
        !strcmp(call_name(&identity),"GetModuleHandleW") && cpu->reg[1];
    if(observer->count>=JN_STARTUP_API_LIMIT) {
        observer->truncated=1;
        /* Trace exhaustion must never disable the explicitly selected barrier. */
        if(withhold)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,target);
        return observer->backend.invoke(observer->backend.context,cpu,target);
    }
    JNStartupAPICall *call=observer->calls+observer->count++;
    *call=identity;call->ip=cpu->ip;call->target=target;call->stack_pointer=cpu->reg[4];
    call->arguments[0]=cpu->reg[1];call->arguments[1]=cpu->reg[2];call->arguments[2]=cpu->reg[8];call->arguments[3]=cpu->reg[9];
    /* The core has pushed the return address before backend invocation.
     * Slots RSP+40/+48 follow the Win64 homes. They are raw candidate slots,
     * not a claim that this particular function has five or six arguments. */
    stack_slot(cpu,40,&call->stack_slots[0]);stack_slot(cpu,48,&call->stack_slots[1]);
    call->rax_before=cpu->reg[0];call->error_before_readable=last_error(cpu,&call->error_before);
    uint64_t output=0;unsigned bytes=0;
    if(*call_name(call)) {
        const char *name=call_name(call);
        if(!strcmp(name,"GetModuleHandleW"))input_string(cpu,call->arguments[0],2,&call->input_string);
        if(!strcmp(name,"GetProcAddress"))input_string(cpu,call->arguments[1],1,&call->input_string);
        if(!strcmp(name,"GetSystemInfo")) { output=call->arguments[0];bytes=48; }
        if(!strcmp(name,"VirtualQuery")) { output=call->arguments[1];bytes=48; }
        if(!strcmp(name,"VirtualProtect")) { output=call->arguments[3];bytes=4; }
        if(!strcmp(name,"InitializeCriticalSection") || !strcmp(name,"InitializeCriticalSectionEx") ||
           !strcmp(name,"InitializeCriticalSectionAndSpinCount")) { output=call->arguments[0];bytes=40; }
        if(!strcmp(name,"GetSystemTimeAsFileTime") || !strcmp(name,"QueryPerformanceCounter") || !strcmp(name,"QueryPerformanceFrequency")) {
            output=call->arguments[0];bytes=8;
        }
    }
    window(cpu,output,bytes,&call->before);
    if(withhold) {
        call->invocation_withheld=1;call->rax_after=cpu->reg[0];
        call->error_after_readable=last_error(cpu,&call->error_after);
        return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,target);
    }
    call->handled=observer->backend.invoke(observer->backend.context,cpu,target);
    call->rax_after=cpu->reg[0];call->error_after_readable=last_error(cpu,&call->error_after);
    window(cpu,output,bytes,&call->after);return call->handled;
}
JNPreparedBackend jn_startup_observer_backend(JNStartupObserver *observer,JNPreparedBackend backend) {
    memset(observer,0,sizeof(*observer));observer->backend=backend;
    return (JNPreparedBackend){observer,memory,accepts,invoke};
}
void jn_startup_observer_memory(JNStartupObserver *observer,const JNPreparedGuestSnapshot *guest,JNStartupMemory *out) {
    memset(out,0,sizeof(*out));out->flags=guest->flags;
    uint64_t reference=guest->reg[5],bottom=JN_PREPARED_STACK_BASE,top=bottom+JN_PREPARED_STACK_BYTES;
    if(reference<bottom || reference>=top)reference=guest->reg[4];
    if(reference>=bottom && reference<top) {
        uint64_t start=reference-bottom<64 ? bottom:reference-64;
        unsigned bytes=top-start<JN_STARTUP_WINDOW_BYTES ? (unsigned)(top-start):JN_STARTUP_WINDOW_BYTES;
        window(observer->cpu,start,bytes,&out->stack);
    }
    uint64_t addresses[8]={guest->reg[0],guest->reg[2],0,0,0,0,0,0};
    const unsigned offsets[6]={0x20,0x28,0x50,0x60,0x68,0x78};
    if(guest->reg[5]>=bottom && guest->reg[5]<top-0x80 && observer->cpu) {
        for(size_t index=0;index<6;index++) {
            const uint8_t *cell=jn_prepared_memory(observer->cpu,guest->reg[5]+offsets[index],8,0);
            if(cell)memcpy(addresses+index+2,cell,8);
        }
    }
    /* Optional diagnostic watch replaces only the last generic image probe. */
    if(observer->watch_address)addresses[7]=observer->watch_address;
    for(size_t index=0;index<8;index++) {
        uint64_t address=addresses[index];
        if(address>=jn_prepared_base && address-jn_prepared_base<jn_prepared_image_size) {
            uint64_t remaining=jn_prepared_image_size-(address-jn_prepared_base);
            window(observer->cpu,address,remaining<32 ? (unsigned)remaining:32,out->probes+index);
        }
    }
}
static void string(const char *value) {
    putchar('"');
    for(const unsigned char *p=(const unsigned char *)value;*p;p++) {
        if(*p=='"' || *p=='\\')printf("\\%c",*p);
        else if(*p<32 || *p>=127)printf("\\u%04x",*p);else putchar(*p);
    }
    putchar('"');
}
static void print_window(const JNStartupWindow *value) {
    printf("{\"address\":\"0x%llx\",\"bytes\":%u,\"readable\":%s,\"hex\":\"",(unsigned long long)value->address,value->bytes,value->readable ? "true":"false");
    if(value->readable)for(unsigned index=0;index<value->bytes;index++)printf("%02x",value->data[index]);
    printf("\"}");
}
static void print_input_string(const JNStartupString *value) {
    printf(",\"inputString\":{\"address\":\"0x%llx\",\"unitBytes\":%u,\"bytes\":%u,\"terminated\":%s,\"inaccessible\":%s,\"truncated\":%s,\"nullPointer\":%s,\"ordinal\":%s,\"hex\":\"",
        (unsigned long long)value->address,value->unit_bytes,value->bytes,
        value->terminated ? "true":"false",value->inaccessible ? "true":"false",value->truncated ? "true":"false",
        value->is_null ? "true":"false",value->is_ordinal ? "true":"false");
    for(unsigned index=0;index<value->bytes;index++)printf("%02x",value->data[index]);
    printf("\"}");
}
void jn_startup_observer_print_memory(const JNStartupMemory *value) {
    printf(",\"flags\":%u,\"stackMemory\":",value->flags);print_window(&value->stack);
    printf(",\"imageProbes\":[");
    for(size_t index=0;index<8;index++) { if(index)putchar(',');print_window(value->probes+index); }
    putchar(']');
}
void jn_startup_observer_print_calls(const JNStartupObserver *observer) {
    printf(",\"apiTraceTruncated\":%s,\"apiTrace\":[",observer->truncated ? "true":"false");
    for(unsigned index=0;index<observer->count;index++) {
        const JNStartupAPICall *call=observer->calls+index;if(index)putchar(',');
        printf("{\"call\":%u,\"ip\":\"0x%llx\",\"library\":",index+1,(unsigned long long)call->ip);
        string(call->entry ? call->entry->library:"");printf(",\"function\":");string(call_name(call));
        printf(",\"target\":\"0x%llx\",\"nameSource\":",(unsigned long long)call->target);
        string(call->entry ? "import":call->resolved_lookup_call ? "observedGetProcAddress":call->resolved_ambiguous ? "ambiguousLookup":"unobserved");
        printf(",\"nativeLookupCall\":%u,\"nativeModule\":\"0x%llx\",\"stackPointer\":\"0x%llx\",\"stackArgumentSlots\":[",
            call->resolved_lookup_call,(unsigned long long)call->resolved_module,(unsigned long long)call->stack_pointer);
        for(unsigned slot=0;slot<2;slot++) {
            const JNStartupStackSlot *value=call->stack_slots+slot;
            printf("%s{\"position\":%u,\"address\":\"0x%llx\",\"readable\":%s,\"overflow\":%s,\"value\":",
                slot ? ",":"",slot+5,(unsigned long long)value->address,value->readable ? "true":"false",value->overflow ? "true":"false");
            if(value->readable)printf("\"0x%llx\"",(unsigned long long)value->value);else printf("null");
            putchar('}');
        }
        putchar(']');
        printf(",\"arguments\":[");for(unsigned arg=0;arg<4;arg++)printf("%s\"0x%llx\"",arg ? ",":"",(unsigned long long)call->arguments[arg]);
        printf("],\"handled\":%d,\"raxBefore\":\"0x%llx\",\"raxAfter\":\"0x%llx\",\"lastErrorBefore\":%u,\"lastErrorAfter\":%u,\"lastErrorBeforeReadable\":%s,\"lastErrorAfterReadable\":%s,\"outputBefore\":",
            call->handled,(unsigned long long)call->rax_before,(unsigned long long)call->rax_after,call->error_before,call->error_after,
            call->error_before_readable ? "true":"false",call->error_after_readable ? "true":"false");
        print_window(&call->before);printf(",\"outputAfter\":");print_window(&call->after);
        if(call->input_string.unit_bytes)print_input_string(&call->input_string);
        if(call->invocation_withheld)printf(",\"invocationWithheld\":true");
        putchar('}');
    }
    putchar(']');
}

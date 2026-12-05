/* V2 owned-fixture seam, included ONLY in a freshly staged copy, after
 * private core types/functions. There is no terminal-status reset here. */
#include <time.h>
#include <limits.h>

typedef struct {
    JNPreparedMacPreparationInstruction instruction;
    unsigned owner,root;
} JNMacPreparationEntry;
struct JNPreparedMacPreparationState {
    JNMacPreparationEntry *entries;
    size_t count;
    uint64_t *returns;
    size_t return_count;
    unsigned modules,paused,dispatching_base,expired,anchor_hit,handoff;
    uint64_t handoffs;
    uint64_t handoff_ip,generation;
    uint64_t pause_ip,last_ns,started_ns,native_deadline_ns,process_deadline_ns;
    uint64_t maximum_native_instructions,anchor_address,anchor_units,post_anchor_allowance;
};
static int mac_preparation_now(uint64_t *value) {
#ifdef JN_PREPARED_MAC_PREPARATION_NOW_NS
    return JN_PREPARED_MAC_PREPARATION_NOW_NS(value);
#else
    struct timespec now;
    if(clock_gettime(CLOCK_MONOTONIC,&now) || now.tv_sec<0 || now.tv_nsec<0 ||
       now.tv_nsec>=1000000000 || (uint64_t)now.tv_sec>UINT64_MAX/1000000000)return 0;
    uint64_t seconds=(uint64_t)now.tv_sec*1000000000;
    if((uint64_t)now.tv_nsec>UINT64_MAX-seconds)return 0;
    *value=seconds+(uint64_t)now.tv_nsec;return 1;
#endif
}
static int mac_preparation_binding(unsigned version,unsigned bytes,const char *runtime,
                                   const char *input,const char *fixture) {
    return version==JN_MAC_PREPARATION_ABI && bytes==sizeof(JNPreparedCPU) &&
        runtime && input && fixture && !strcmp(runtime,JN_MAC_PREPARATION_RUNTIME_BINDING) &&
        !strcmp(input,jn_prepared_input_sha256) && !strcmp(fixture,JN_MAC_PREPARATION_FIXTURE_SHA256);
}
static int mac_preparation_single(JNPreparedSession *session) {
    JNPreparedProcess *process=session->context.process;
    if(session->context.worker || session->context.library_owner || session->context.slot ||
       process->exited || process->loader_enabled || process->bindings ||
       atomic_load_explicit(&session->context.cancelled,memory_order_acquire))return 0;
    for(unsigned n=1;n<PROCESS_THREADS;n++)if(process->threads[n])return 0;
    for(unsigned n=0;n<3;n++)if(process->libraries[n].program)return 0;
    return 1;
}
static int mac_preparation_entry_compare(const void *left,const void *right) {
    uint64_t a=((const JNMacPreparationEntry *)left)->instruction.address;
    uint64_t b=((const JNMacPreparationEntry *)right)->instruction.address;
    return a<b ? -1:a>b;
}
static int mac_preparation_return_compare(const void *left,const void *right) {
    uint64_t a=*(const uint64_t *)left,b=*(const uint64_t *)right;
    return a<b ? -1:a>b;
}
static JNMacPreparationEntry *mac_preparation_find(JNPreparedMacPreparationState *state,uint64_t ip) {
    size_t low=0,high=state->count;
    while(low<high) { size_t middle=low+(high-low)/2;
        if(state->entries[middle].instruction.address<ip)low=middle+1;else high=middle; }
    return low<state->count && state->entries[low].instruction.address==ip ? state->entries+low:NULL;
}
static int mac_preparation_bounds(JNPreparedMacPreparationState *state,const JNPreparedCPU *cpu) {
    uint64_t now;
    if(state->expired || !mac_preparation_now(&now) || now<state->last_ns ||
       now>=state->native_deadline_ns || now>=state->process_deadline_ns ||
       cpu->context->result->native_instructions>=state->maximum_native_instructions ||
       (state->anchor_hit && cpu->context->result->native_instructions-state->anchor_units>=state->post_anchor_allowance)) {
        state->expired=1;return 0;
    }
    state->last_ns=now;return 1;
}
static int mac_preparation_instruction(const JNPreparedMacPreparationInstruction *instruction,int root) {
    if(!instruction->length || instruction->length>15 ||
       !region(instruction->address,instruction->length,jn_prepared_base,jn_prepared_image_size) ||
       (instruction->flags&~(JN_MAC_PREPARATION_UNSUPPORTED|JN_MAC_PREPARATION_DIRECT_CALL)))return 0;
    int executable_section=0;
    for(size_t n=0;n<jn_prepared_section_count;n++) {
        const JNPreparedSection *section=jn_prepared_sections+n;
        if((section->permissions&4) && region(instruction->address,instruction->length,
            jn_prepared_base+section->rva,section->size))executable_section=1;
    }
    if(!executable_section)return 0;
    if(root) { if(instruction->effect)return 0; }
    else if(instruction->flags&JN_MAC_PREPARATION_UNSUPPORTED) { if(instruction->effect)return 0; }
    else if(!instruction->effect)return 0;
    if(instruction->flags&JN_MAC_PREPARATION_DIRECT_CALL)
        if(instruction->flags&JN_MAC_PREPARATION_UNSUPPORTED || instruction->length!=5 || instruction->expected[0]!=0xe8)return 0;
    return 1;
}
int jn_prepared_mac_preparation_configure_owned(JNPreparedSession *session,const JNPreparedMacPreparationConfig *config) {
    if(!session || !config)return JN_PREPARED_INPUT;
    JNPreparedProcess *process=session->context.process;
    if(atomic_exchange_explicit(&process->executing,true,memory_order_acq_rel))return JN_PREPARED_BUSY;
    int status=JN_PREPARED_INPUT;JNPreparedMacPreparationState *state=NULL;
    if(!mac_preparation_single(session) || process->mac_preparation || session->result.status ||
       session->result.native_instructions || session->result.api_calls ||
       !mac_preparation_binding(config->version,config->cpu_bytes,config->runtime_binding,
                                config->input_sha256,config->fixture_source_sha256) ||
       !config->root || config->root_count!=jn_prepared_code_target_count || !config->root_count ||
       config->root_count>JN_MAC_PREPARATION_INSTRUCTIONS || jn_prepared_return_site_count>JN_MAC_PREPARATION_INSTRUCTIONS ||
       !config->maximum_native_instructions || config->maximum_native_instructions>UINT64_C(18000000000) ||
       !config->post_anchor_allowance || config->post_anchor_allowance>4000000 ||
       config->native_deadline_ns<=config->started_ns || config->process_deadline_ns<=config->started_ns ||
       config->native_deadline_ns-config->started_ns>UINT64_C(1485000000000) ||
       config->process_deadline_ns-config->started_ns>UINT64_C(1500000000000) ||
       config->process_deadline_ns<config->native_deadline_ns)goto done;
    uint64_t now;
    if(!mac_preparation_now(&now) || now<config->started_ns || now>=config->native_deadline_ns ||
       now>=config->process_deadline_ns)goto done;
    state=calloc(1,sizeof(*state));if(!state) { status=JN_PREPARED_MEMORY;goto done; }
    state->entries=calloc(config->root_count,sizeof(*state->entries));
    state->returns=calloc(jn_prepared_return_site_count+1,sizeof(*state->returns));
    if(!state->entries || !state->returns) { status=JN_PREPARED_MEMORY;goto done; }
    state->count=config->root_count;state->return_count=jn_prepared_return_site_count;
    for(size_t n=0;n<state->count;n++) {
        const JNPreparedMacPreparationInstruction *instruction=config->root+n;
        if(!mac_preparation_instruction(instruction,1) || instruction->address!=jn_prepared_code_targets[n] ||
           (n && config->root[n-1].address+config->root[n-1].length>instruction->address))goto done;
        state->entries[n]=(JNMacPreparationEntry){*instruction,0,1};
    }
    memcpy(state->returns,jn_prepared_return_sites,state->return_count*sizeof(*state->returns));
    qsort(state->returns,state->return_count,sizeof(*state->returns),mac_preparation_return_compare);
    /* Return validation is not code admission. The generated root may retain
     * a CALL continuation with no prepared body. Preserve that token and the
     * ordinary later CONTROL stop instead of inventing a target instruction. */
    for(size_t n=0;n<state->return_count;n++)
        if(!region(state->returns[n],1,jn_prepared_base,jn_prepared_image_size) ||
           (n && state->returns[n-1]==state->returns[n]))goto done;
    if(config->anchor_address && !mac_preparation_find(state,config->anchor_address))goto done;
    state->started_ns=config->started_ns;state->last_ns=now;
    state->native_deadline_ns=config->native_deadline_ns;state->process_deadline_ns=config->process_deadline_ns;
    state->maximum_native_instructions=config->maximum_native_instructions;
    state->anchor_address=config->anchor_address;state->post_anchor_allowance=config->post_anchor_allowance;
    process->mac_preparation=state;state=NULL;status=JN_PREPARED_OK;
done:
    jn_prepared_mac_preparation_dispose(state);
    atomic_store_explicit(&process->executing,false,memory_order_release);return status;
}
void jn_prepared_mac_preparation_dispose(JNPreparedMacPreparationState *state) {
    if(state) { free(state->entries);free(state->returns);free(state); }
}
int jn_prepared_mac_preparation_contains(JNPreparedCPU *cpu,uint64_t target,int returns) {
    JNPreparedMacPreparationState *state=cpu->context->process->mac_preparation;
    if(!state)return 0;
    return returns ? jn_prepared_targets_contain(state->returns,state->return_count,target,1):mac_preparation_find(state,target)!=NULL;
}
int jn_prepared_mac_preparation_transfer(JNPreparedCPU *cpu) {
    JNPreparedMacPreparationState *state=cpu->context->process->mac_preparation;
    JNMacPreparationEntry *entry=state ? mac_preparation_find(state,cpu->ip):NULL;
    return state && state->dispatching_base && entry && (entry->owner || !entry->root);
}
int jn_prepared_mac_preparation_paused(JNPreparedSession *session,uint64_t *ip) {
    if(!session || !ip)return 0;
    JNPreparedProcess *process=session->context.process;
    if(atomic_exchange_explicit(&process->executing,true,memory_order_acq_rel))return 0;
    JNPreparedMacPreparationState *state=process->mac_preparation;
    int paused=state && state->paused && !state->expired &&
        !atomic_load_explicit(&session->context.cancelled,memory_order_acquire) &&
        session->result.status==JN_PREPARED_BUDGET && state->pause_ip==session->cpu.ip;
    if(paused)*ip=state->pause_ip;
    atomic_store_explicit(&process->executing,false,memory_order_release);return paused;
}
int jn_prepared_mac_preparation_budget(JNPreparedCPU *cpu,unsigned count) {
    /* The core owns exit/cancellation precedence, even at a declared pause.
     * A zero-cost check does not consume the remaining instruction quota. */
    if(!jn_prepared_budget(cpu,0))return 0;
    JNPreparedMacPreparationState *state=cpu->context->process->mac_preparation;
    if(state) {
        if(!mac_preparation_bounds(state,cpu))return jn_prepared_stop(cpu,JN_PREPARED_BUDGET,0);
        if(!state->anchor_hit && state->anchor_address && cpu->ip==state->anchor_address) {
            state->anchor_hit=1;state->anchor_units=cpu->context->result->native_instructions;
        }
        uint64_t units=cpu->context->result->native_instructions;
        if(count>state->maximum_native_instructions-units ||
           (state->anchor_hit && count>state->post_anchor_allowance-(units-state->anchor_units))) {
            state->expired=1;return jn_prepared_stop(cpu,JN_PREPARED_BUDGET,0);
        }
        JNMacPreparationEntry *entry=mac_preparation_find(state,cpu->ip);
        if(entry && entry->instruction.flags&JN_MAC_PREPARATION_UNSUPPORTED) {
            state->paused=1;state->pause_ip=cpu->ip;
            return jn_prepared_stop(cpu,JN_PREPARED_BUDGET,0);
        }
        if(entry && state->dispatching_base && entry->owner) {
            /* A generated local goto reached a body already owned by a module.
             * This is a typed dispatcher handoff, not a rebake request, quota
             * stop or terminal-state reset. Nothing has executed/accounted. */
            state->handoff=1;state->handoff_ip=cpu->ip;return 0;
        }
    }
    return jn_prepared_budget(cpu,count);
}
int jn_prepared_mac_preparation_execute(JNPreparedCPU *cpu) {
    JNPreparedMacPreparationState *state=cpu->context->process->mac_preparation;
    if(!state)return jn_prepared_execute(cpu);
    for(;;) {
        if(jn_prepared_has_exited(cpu))return 1;
        if(!jn_prepared_budget(cpu,0))return 0;
        if(!mac_preparation_bounds(state,cpu))return jn_prepared_stop(cpu,JN_PREPARED_BUDGET,0);
        JNMacPreparationEntry *entry=mac_preparation_find(state,cpu->ip);
        if(entry && entry->instruction.flags&JN_MAC_PREPARATION_UNSUPPORTED) {
            state->paused=1;state->pause_ip=cpu->ip;
            return jn_prepared_stop(cpu,JN_PREPARED_BUDGET,0);
        }
        state->paused=0;
        if(entry && entry->owner) {
            if(!jn_prepared_mac_preparation_budget(cpu,1) ||
               !jn_prepared_instruction_guard_expected(cpu,entry->instruction.address,
                   entry->instruction.length,entry->instruction.expected))return 0;
            uint64_t units=cpu->context->result->native_instructions,remaining=cpu->context->remaining;
            int accepted=entry->instruction.effect(cpu);
            if(cpu->context->result->status)return 0;
            if(accepted!=1 || cpu->context->result->native_instructions!=units || cpu->context->remaining!=remaining)
                return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,cpu->ip);
            if(!jn_prepared_has_exited(cpu) && !mac_preparation_find(state,cpu->ip))
                return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,cpu->ip);
            if(!jn_prepared_account(cpu,1))return 0;
            continue;
        }
        state->handoff=0;state->handoff_ip=0;state->dispatching_base=1;
        int result=jn_prepared_execute(cpu);state->dispatching_base=0;
        if(state->handoff) {
            uint64_t handoff_ip=state->handoff_ip;
            state->handoff=0;state->handoff_ip=0;
            if(result || cpu->context->result->status || handoff_ip!=cpu->ip)
                return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,cpu->ip);
            entry=mac_preparation_find(state,cpu->ip);
            if(!entry || !entry->owner || entry->instruction.flags&JN_MAC_PREPARATION_UNSUPPORTED)
                return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,cpu->ip);
            state->handoffs++;continue;
        }
        if(result!=2 || cpu->context->result->status)return result;
        entry=mac_preparation_find(state,cpu->ip);
        if(!entry || (!entry->owner && entry->root))return result;
    }
}
static int mac_preparation_install(JNPreparedSession *session,const JNPreparedMacPreparationModule *module,int baseline) {
    if(!session || !module)return JN_PREPARED_INPUT;
    JNPreparedProcess *process=session->context.process;
    if(atomic_exchange_explicit(&process->executing,true,memory_order_acq_rel))return JN_PREPARED_BUSY;
    int status=JN_PREPARED_INPUT;JNMacPreparationEntry *entries=NULL;uint64_t *returns=NULL;
    JNPreparedMacPreparationState *state=process->mac_preparation;
    if(!state || !mac_preparation_single(session) ||
       (baseline ? session->result.status!=JN_PREPARED_OK || session->result.native_instructions || session->result.api_calls :
                   !state->paused || state->pause_ip!=session->cpu.ip || session->result.status!=JN_PREPARED_BUDGET) ||
       !mac_preparation_binding(module->version,module->cpu_bytes,module->runtime_binding,
                                module->input_sha256,module->fixture_source_sha256) ||
       !module->instructions || !module->instruction_count ||
       module->instruction_count>JN_MAC_PREPARATION_MODULE_INSTRUCTIONS ||
       state->modules==JN_MAC_PREPARATION_MODULES || state->generation==UINT64_MAX ||
       module->instruction_count>JN_MAC_PREPARATION_INSTRUCTIONS-state->count ||
       module->return_count>module->instruction_count || (module->return_count && !module->return_sites))goto done;
    if(!mac_preparation_bounds(state,&session->cpu)) { status=JN_PREPARED_BUDGET;goto done; }
    const uint64_t generation=state->generation,pause_ip=state->pause_ip,entry_ip=session->cpu.ip;
    JNPreparedContext *const context=&session->context;
    const JNPreparedBackend *const backend=context->backend;
    const uint64_t native_units=session->result.native_instructions,api_calls=session->result.api_calls;
    const uint64_t remaining=context->remaining;
    size_t count=state->count,return_count=state->return_count;
    entries=calloc(count+module->instruction_count,sizeof(*entries));
    returns=calloc(return_count+module->return_count+1,sizeof(*returns));
    if(!entries || !returns) { status=JN_PREPARED_MEMORY;goto done; }
    memcpy(entries,state->entries,count*sizeof(*entries));
    memcpy(returns,state->returns,return_count*sizeof(*returns));
    unsigned replaces_pause=0;
    for(size_t n=0;n<module->instruction_count;n++) {
        const JNPreparedMacPreparationInstruction *instruction=module->instructions+n;
        if(!mac_preparation_instruction(instruction,0) ||
           (n && module->instructions[n-1].address+module->instructions[n-1].length>instruction->address))goto done;
        /* Admission is read-only; execution still repeats byte/execute checks.
         * This direct page/image read avoids guard callbacks and stop mutation. */
        size_t offset=(size_t)(instruction->address-jn_prepared_base);
        size_t first=offset/PAGE_BYTES,last=(offset+instruction->length-1)/PAGE_BYTES;
        if(memcmp(session->context.image+offset,instruction->expected,instruction->length))goto done;
        for(size_t page=first;page<=last;page++) {
            unsigned protection=session->context.image_pages[page];
            if(protection!=0x10 && protection!=0x20 && protection!=0x40)goto done;
        }
        JNMacPreparationEntry *old=mac_preparation_find(state,instruction->address);
        if(old) {
            if(!(old->instruction.flags&JN_MAC_PREPARATION_UNSUPPORTED) ||
               instruction->flags&JN_MAC_PREPARATION_UNSUPPORTED ||
               old->instruction.length!=instruction->length ||
               memcmp(old->instruction.expected,instruction->expected,instruction->length))goto done;
            size_t index=(size_t)(old-state->entries);
            entries[index]=(JNMacPreparationEntry){*instruction,state->modules+1,old->root};
            if(instruction->address==state->pause_ip)replaces_pause=1;
        } else entries[count++]=(JNMacPreparationEntry){*instruction,state->modules+1,0};
    }
    if(!baseline && !replaces_pause)goto done;
    qsort(entries,count,sizeof(*entries),mac_preparation_entry_compare);
    for(size_t n=1;n<count;n++)if(entries[n-1].instruction.address+entries[n-1].instruction.length>entries[n].instruction.address)goto done;
    JNPreparedMacPreparationState proposed=*state;proposed.entries=entries;proposed.count=count;
    for(size_t n=0;n<module->return_count;n++) {
        uint64_t target=module->return_sites[n];unsigned call=0;
        if((n && target<=module->return_sites[n-1]) || !mac_preparation_find(&proposed,target))goto done;
        for(size_t k=0;k<module->instruction_count;k++) {
            const JNPreparedMacPreparationInstruction *instruction=module->instructions+k;
            if((instruction->flags&JN_MAC_PREPARATION_DIRECT_CALL) && instruction->address+instruction->length==target)call=1;
        }
        if(!call)goto done;
        returns[return_count++]=target;
    }
    qsort(returns,return_count,sizeof(*returns),mac_preparation_return_compare);
    size_t unique=0;
    for(size_t n=0;n<return_count;n++)if(!unique || returns[n]!=returns[unique-1])returns[unique++]=returns[n];
    for(size_t n=0;n<module->instruction_count;n++) {
        const JNPreparedMacPreparationInstruction *instruction=module->instructions+n;
        if(!(instruction->flags&JN_MAC_PREPARATION_DIRECT_CALL))continue;
        int32_t displacement;memcpy(&displacement,instruction->expected+1,4);
        uint64_t next=instruction->address+instruction->length;
        uint64_t target=next+(uint64_t)(int64_t)displacement;
        if(!mac_preparation_find(&proposed,target) ||
           !jn_prepared_targets_contain(returns,unique,next,1))goto done;
    }
    /* Test-only barrier can advance the controlled clock or cancel during
     * verification. It runs no guest effects and is absent in ordinary stages. */
#ifdef JN_PREPARED_MAC_PREPARATION_BEFORE_COMMIT
    JN_PREPARED_MAC_PREPARATION_BEFORE_COMMIT(session);
#endif
    /* Recheck after all work and immediately before the single catalog commit.
     * Cancellation may arrive while holding the execution lease. Do not clear
     * terminal status or change guest/backend state in this admission API. */
    if(atomic_load_explicit(&context->cancelled,memory_order_acquire)) {
        status=JN_PREPARED_CANCELLED;goto done;
    }
    if(process!=session->context.process || process->mac_preparation!=state ||
       &session->context!=context || context->backend!=backend || state->generation!=generation ||
       state->pause_ip!=pause_ip || session->cpu.ip!=entry_ip ||
       session->result.native_instructions!=native_units || session->result.api_calls!=api_calls ||
       context->remaining!=remaining || !mac_preparation_single(session) ||
       (baseline ? session->result.status!=JN_PREPARED_OK || native_units || api_calls :
                   !state->paused || session->result.status!=JN_PREPARED_BUDGET))goto done;
    if(!mac_preparation_bounds(state,&session->cpu)) { status=JN_PREPARED_BUDGET;goto done; }
    /* Linearization point for cancellation, after the final clock/identity
     * checks. A concurrent cancellation after this read is ordered after this
     * catalog-only admission and is still observed before any guest effect. */
    if(atomic_load_explicit(&context->cancelled,memory_order_acquire)) {
        status=JN_PREPARED_CANCELLED;goto done;
    }
    /* Only ownership changes at commit. Descriptors are deep copied; accepted
     * static effect functions remain resident for the whole owned session. */
    free(state->entries);free(state->returns);state->entries=entries;state->count=count;
    state->returns=returns;state->return_count=unique;state->modules++;state->generation++;
    entries=NULL;returns=NULL;status=JN_PREPARED_OK;
done:
    free(entries);free(returns);
    atomic_store_explicit(&process->executing,false,memory_order_release);return status;
}
int jn_prepared_mac_preparation_install_static_owned(JNPreparedSession *session,const JNPreparedMacPreparationModule *module) {
    return mac_preparation_install(session,module,0);
}
int jn_prepared_mac_preparation_install_static_baseline_owned(JNPreparedSession *session,const JNPreparedMacPreparationModule *module) {
    return mac_preparation_install(session,module,1);
}

int jn_prepared_mac_preparation_catalog_owned(JNPreparedSession *session,
        JNPreparedMacPreparationInstruction *instructions,size_t capacity,size_t *count,
        uint64_t *returns,size_t return_capacity,size_t *return_count,unsigned *generation) {
    if(!session || !count || !return_count || !generation)return 0;
    JNPreparedProcess *process=session->context.process;
    if(atomic_exchange_explicit(&process->executing,true,memory_order_acq_rel))return 0;
    JNPreparedMacPreparationState *state=process->mac_preparation;int ok=0;
    if(state && capacity>=state->count && return_capacity>=state->return_count &&
       (!state->count || instructions) && (!state->return_count || returns) && state->generation<=UINT_MAX) {
        for(size_t n=0;n<state->count;n++)instructions[n]=state->entries[n].instruction;
        memcpy(returns,state->returns,state->return_count*sizeof(*returns));
        *count=state->count;*return_count=state->return_count;*generation=(unsigned)state->generation;ok=1;
    }
    atomic_store_explicit(&process->executing,false,memory_order_release);return ok;
}

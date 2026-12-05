/* Read-only terminal observation of the actually declined conversion request.
 * No function invocation, guest write, new prepared instruction or API stub.
 * Included only by the Mac research harness, never the app/runtime.
 */
static int jn_gta_reverse_input_observe(JNStartupObserver *observer,const char *path) {
    if(!observer || !observer->cpu || !observer->count || !path)return 0;
    const JNStartupAPICall *call=observer->calls+observer->count-1;
    if(!call->entry || strcmp(call->entry->name,"WideCharToMultiByte") || call->handled ||
       call->arguments[0]!=1252 || call->arguments[1] || call->arguments[3]!=256)return 0;
    JNPreparedCPU *cpu=observer->cpu;
    uint8_t before[sizeof(*cpu)];memcpy(before,cpu,sizeof(before));
    uint64_t address=call->arguments[2];
    const uint8_t *input=jn_prepared_memory(cpu,address,512,0);
    if(!input || call->stack_pointer>UINT64_MAX-72)return 0;
    uint8_t snapshot[512];memcpy(snapshot,input,sizeof(snapshot));
    uint64_t optional[2]={0};
    for(unsigned i=0;i<2;i++) {
        const uint8_t *cell=jn_prepared_memory(cpu,call->stack_pointer+56+8*i,8,0);
        if(!cell)return 0;
        for(unsigned j=0;j<8;j++)optional[i]|=(uint64_t)cell[j]<<(8*j);
    }
    if(memcmp(before,cpu,sizeof(before)) || memcmp(snapshot,input,sizeof(snapshot)))return 0;
    FILE *output=fopen(path,"wx");if(!output)return 0;
    fprintf(output,"{\"call\":%u,\"ip\":\"0x%llx\",\"source\":\"0x%llx\",\"words\":256,\"readable\":true,\"cpuAndInputUnchanged\":true,\"hex\":\"",
        observer->count,(unsigned long long)call->ip,(unsigned long long)address);
    for(unsigned i=0;i<sizeof(snapshot);i++)fprintf(output,"%02x",snapshot[i]);
    fprintf(output,"\",\"defaultCharacterPointer\":\"0x%llx\",\"usedDefaultPointer\":\"0x%llx\",\"optionalStackSlots\":[\"0x%llx\",\"0x%llx\"]}\n",
        (unsigned long long)optional[0],(unsigned long long)optional[1],
        (unsigned long long)(call->stack_pointer+56),(unsigned long long)(call->stack_pointer+64));
    return fclose(output)==0;
}

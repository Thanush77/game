/* Read-only diagnostics for literal saved-cookie locations in the reached
 * original text-initialization frames. These reads never alter guest state. */
static void jn_gta_text_observe(JNPreparedCPU *cpu) {
    const uint64_t addresses[]={UINT64_C(0x141e7d680),UINT64_C(0x7000feb8),UINT64_C(0x7000fe60)};
    printf(",\"textCookieWitnessesAtStop\":[");
    for(unsigned i=0;i<3;i++) {
        const uint8_t *bytes=cpu ? jn_prepared_memory(cpu,addresses[i],8,0):NULL;
        printf("%s{\"address\":\"0x%llx\",\"bytes\":8,\"readable\":%s,\"hex\":\"",i ? ",":"",(unsigned long long)addresses[i],bytes ? "true":"false");
        if(bytes)for(unsigned j=0;j<8;j++)printf("%02x",bytes[j]);
        printf("\"}");
    }
    printf("]");
}

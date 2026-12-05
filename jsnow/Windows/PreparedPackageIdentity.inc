/* Original bounded application-identity query. The trusted owner must declare
 * an unpackaged virtual Windows process explicitly, before any API call.
 * This is not inferred from the host app's bundle, an absent remote file or a
 * game name. Packaged identities and unqualified argument modes remain stops. */
int jn_prepared_win32_configure_unpacked_process(JNPreparedWin32 *state) {
    if(!state || state->process_id)return 0;
    state->unpacked_process_configured=1;return 1;
}
static int jnpi_query(JNPreparedWin32 *state,JNPreparedCPU *cpu,uint64_t length,uint64_t buffer) {
    if(!state->unpacked_process_configured)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,length);
    const void *input=length?jn_prepared_memory(cpu,length,4,0):NULL;
    if(!input || !jn_prepared_memory(cpu,length,4,1))return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,length);
    uint32_t bytes;memcpy(&bytes,input,4);
    /* Implement the documented no-identity size-query path only. Output or
     * nonzero-length modes need independent argument/validation evidence.
     * Nothing is written, and the status is returned directly, not LastError. */
    if(bytes || buffer)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,buffer?buffer:length);
    cpu->reg[0]=15700;return 1; /* APPMODEL_ERROR_NO_PACKAGE: an error, not success. */
}

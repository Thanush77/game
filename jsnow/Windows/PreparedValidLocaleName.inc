/* This virtual Windows environment supports the immutable NLS name index
 * already used by its date services, including neutral and alias names.
 * This is membership, not a BCP47 syntax guess or a host-OS locale query.
 * The pack/provenance/licences remain those of PreparedDateData.inc.
 * LastError is deliberately left unchanged; the public API specifies only
 * BOOL, not a LastError contract. No configurable supplemental pack exists. */
static int jnvl_valid(JNPreparedCPU *cpu,uint64_t address) {
    if(!address) { cpu->reg[0]=0;return 1; }
    char name[85];
    for(size_t i=0;i<sizeof(name);i++) {
        if(address>UINT64_MAX-2*i)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address);
        const void *p=jn_prepared_memory(cpu,address+2*i,2,0);uint16_t ch;
        if(!p)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address+2*i);
        memcpy(&ch,p,2);
        if(ch>127) { cpu->reg[0]=0;return 1; }
        name[i]=(char)ch;
        if(!ch) {
            unsigned row;
            cpu->reg[0]=(uint32_t)jn_date_locale(name,&row);return 1;
        }
    }
    /* LOCALE_NAME_MAX_LENGTH includes NUL. No accepted name can continue
     * beyond these 85 readable WCHARs; never scan arbitrary guest memory. */
    cpu->reg[0]=0;return 1;
}

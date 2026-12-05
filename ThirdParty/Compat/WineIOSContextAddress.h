#ifndef PC_WINE_IOS_CONTEXT_ADDRESS_H
#define PC_WINE_IOS_CONTEXT_ADDRESS_H

#include <stdint.h>

extern uint64_t ios_jit_reverse_translate(uint64_t address, uint64_t *module_base);
extern void *ios_jit_translate_addr_for_owner(void *address, void *owner_peb);

/* Windows sees image addresses, while this host executes native image copies.
 * The image registry deliberately excludes FEX-generated instruction blocks. */
static inline uint64_t pc_wine_original_context_address(uint64_t address)
{
    uint64_t original = ios_jit_reverse_translate(address, 0);
    return original ? original : address;
}

/* Pure x64 instruction pointers must stay in guest space. Only native ARM/EC
 * code returns through an executable image copy, selected for its own process. */
static inline uint64_t pc_wine_restored_context_address(uint64_t address,
                                                       int native_code,
                                                       void *owner_peb)
{
    if (!native_code) return address;
    return (uint64_t)(uintptr_t)ios_jit_translate_addr_for_owner(
        (void *)(uintptr_t)address, owner_peb);
}

#endif

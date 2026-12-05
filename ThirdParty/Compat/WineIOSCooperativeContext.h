#ifndef PC_WINE_IOS_COOPERATIVE_CONTEXT_H
#define PC_WINE_IOS_COOPERATIVE_CONTEXT_H
#include <stdint.h>

/* Shared by the in-process server and native NTDLL. A request belongs to
 * a TEB until that thread reaches FEX's existing suspension safe point. */
int pc_wine_context_publish(uintptr_t teb);
int pc_wine_context_claim(uintptr_t teb);
void pc_wine_context_cancel(uintptr_t teb);
int pc_wine_cooperative_context_enabled(void);
#endif

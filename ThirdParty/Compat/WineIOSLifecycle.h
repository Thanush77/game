/* SPDX-License-Identifier: LGPL-2.1-or-later */
#ifndef PCG_WINE_IOS_LIFECYCLE_H
#define PCG_WINE_IOS_LIFECYCLE_H

typedef void (*PCWineEntrypoint)(int argc, char **argv);
typedef struct {
    int entered;
    int returnedNormally;
    int exitCode;
} PCWineInvocation;

/* Synchronous; call from the dedicated Wine/server worker thread. The caller
 * owns argv and must keep it alive until this function returns. This catches
 * the pinned Wine exit shim's longjmp; it does not swallow crashes/signals. */
int pc_wine_invoke(PCWineEntrypoint entry, int argc, char **argv, PCWineInvocation *result);

#endif

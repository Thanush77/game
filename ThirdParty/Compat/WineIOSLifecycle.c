/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Original in-process Wine lifecycle storage and diagnostic bridge.
 * The four TLS definitions match the pinned wine_ios_exit.h contract.
 */
#include "WineIOSLifecycle.h"
#include <errno.h>
#include <pthread.h>
#include <setjmp.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

_Thread_local jmp_buf wine_ios_exit_jmpbuf;
_Thread_local volatile int wine_ios_exit_code;
_Thread_local pthread_t wine_ios_main_thread;
_Thread_local int wine_ios_exit_initialized;

/* Existing pinned wineserver event-loop contract. Server startup resets this;
 * callers must join the server before attempting another session. */
volatile int g_wineserver_should_stop;
const char wine_build[] = "Wine 11.4 / PCGameRuntime experimental iOS / 723d1bf51327";

#ifndef PCG_WINE_UIKIT_PHASE_LOGGER
void winios_phase(const char *name)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now))
        fprintf(stderr, "[Wine phase] %s (clock unavailable)\n", name ? name : "(null)");
    else
        fprintf(stderr, "[Wine phase %lld.%03ld] %s\n", (long long)now.tv_sec,
                now.tv_nsec / 1000000L, name ? name : "(null)");
}
#endif

__attribute__((noreturn, format(printf, 1, 2)))
void fatal_error(const char *format, ...)
{
    va_list args;
    va_start(args, format);
    flockfile(stderr);
    fputs("[Wine fatal] ", stderr);
    vfprintf(stderr, format, args);
    funlockfile(stderr);
    va_end(args);
    if (wine_ios_exit_initialized && pthread_equal(pthread_self(), wine_ios_main_thread)) {
        wine_ios_exit_code = EXIT_FAILURE;
        longjmp(wine_ios_exit_jmpbuf, 1);
    }
    pthread_exit((void *)(intptr_t)EXIT_FAILURE);
}

int pc_wine_invoke(PCWineEntrypoint entry, int argc, char **argv, PCWineInvocation *result)
{
    if (!entry || !result || !argv || argc < 1 || argc > 4096 || !argv[0]) return EINVAL;
    if (wine_ios_exit_initialized) return EALREADY;
    memset(result, 0, sizeof(*result));
    wine_ios_main_thread = pthread_self();
    wine_ios_exit_code = 0;
    wine_ios_exit_initialized = 1;
    if (setjmp(wine_ios_exit_jmpbuf) == 0) {
        result->entered = 1;
        entry(argc, argv);
        result->returnedNormally = 1;
    }
    result->exitCode = wine_ios_exit_code;
    wine_ios_exit_initialized = 0;
    return 0;
}

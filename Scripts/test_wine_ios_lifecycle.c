/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Exercises the actual pinned exit shim and original lifecycle bridge.
 * No Wine executable/API execution is claimed by this host unit test.
 */
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../ThirdParty/Compat/WineIOSLifecycle.h"
#define WINE_IOS 1
#include "../ThirdParty/downloads/madeira/build/ntdll-unix/shims/wine_ios_exit.h"

extern void fatal_error(const char *, ...) __attribute__((noreturn, format(printf, 1, 2)));
static void return_entry(int argc, char **argv) { assert(argc == 1 && argv[0]); }
static void exit_entry(int argc, char **argv)
{
    PCWineInvocation nested = {0};
    assert(pc_wine_invoke(return_entry, argc, argv, &nested) == EALREADY);
    assert(!nested.entered);
    exit(atoi(argv[0]));
}
static void fatal_entry(int argc, char **argv)
{
    (void)argc; (void)argv;
    fatal_error("expected lifecycle test error %d\n", 7);
}
static void *worker(void *value)
{
    char text[24];
    int expected = (int)(intptr_t)value;
    snprintf(text, sizeof(text), "%d", expected);
    char *args[] = {text, NULL};
    for (int i = 0; i < 10; ++i) {
        PCWineInvocation result;
        assert(pc_wine_invoke(exit_entry, 1, args, &result) == 0);
        assert(result.entered && !result.returnedNormally && result.exitCode == expected);
        assert(!wine_ios_exit_initialized);
        assert(pc_wine_invoke(return_entry, 1, args, &result) == 0);
        assert(result.entered && result.returnedNormally && result.exitCode == 0);
    }
    return NULL;
}
int main(void)
{
    char *args[] = {"fixture", NULL};
    PCWineInvocation result = {11,22,33}, original = result;
    assert(pc_wine_invoke(NULL, 1, args, &result) == EINVAL);
    assert(pc_wine_invoke(return_entry, 0, args, &result) == EINVAL);
    assert(pc_wine_invoke(return_entry, 1, NULL, &result) == EINVAL);
    assert(pc_wine_invoke(return_entry, 1, args, NULL) == EINVAL);
    assert(memcmp(&result, &original, sizeof(result)) == 0);
    pthread_t threads[8];
    for (int i = 0; i < 8; ++i) assert(!pthread_create(&threads[i], NULL, worker, (void *)(intptr_t)(40 + i)));
    for (int i = 0; i < 8; ++i) assert(!pthread_join(threads[i], NULL));
    assert(pc_wine_invoke(fatal_entry, 1, args, &result) == 0);
    assert(result.entered && !result.returnedNormally && result.exitCode == EXIT_FAILURE);
    puts("PASS: eight independent TLS threads, 80 trapped exits, 80 normal returns, nesting rejection and fatal-error propagation");
    return 0;
}

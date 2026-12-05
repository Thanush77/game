#!/usr/bin/env python3
"""Test the actual bounded cross-thread context-request registry under sanitizers."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
tests = r'''
#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>
#include "WineIOSCooperativeContext.h"
static atomic_uint completed[2];
static void *consume(void *argument) {
    uintptr_t id = (uintptr_t)argument;
    for (unsigned n = 1; n <= 20000; ++n) {
        while (!pc_wine_context_claim(0x1000 + id)) sched_yield();
        atomic_store_explicit(&completed[id], n, memory_order_release);
    }
    return NULL;
}
int main(void) {
    assert(!pc_wine_context_publish(0) && !pc_wine_context_claim(0));
    for (uintptr_t i = 1; i <= 256; ++i) assert(pc_wine_context_publish(i));
    assert(pc_wine_context_publish(1)); /* no second slot for duplicate */
    assert(!pc_wine_context_publish(257));
    pc_wine_context_cancel(1);
    assert(!pc_wine_context_claim(1) && pc_wine_context_publish(257));
    for (uintptr_t i = 2; i <= 257; ++i) {
        assert(pc_wine_context_claim(i));
        assert(!pc_wine_context_claim(i));
    }
    pthread_t workers[2];
    for (uintptr_t i = 0; i < 2; ++i)
        assert(!pthread_create(&workers[i], NULL, consume, (void *)i));
    for (unsigned n = 1; n <= 20000; ++n) {
        for (uintptr_t i = 0; i < 2; ++i) assert(pc_wine_context_publish(0x1000 + i));
        for (unsigned i = 0; i < 2; ++i)
            while (atomic_load_explicit(&completed[i], memory_order_acquire) != n) sched_yield();
    }
    for (unsigned i = 0; i < 2; ++i) assert(!pthread_join(workers[i], NULL));
    for (uintptr_t i = 1; i <= 256; ++i) assert(pc_wine_context_publish(i));
    for (uintptr_t i = 1; i <= 256; ++i) pc_wine_context_cancel(i);
    puts("Context registry: capacity, duplicate, cancellation, reuse and 40000 cross-thread handoffs passed");
}
'''
with tempfile.TemporaryDirectory(prefix='wine-context-host-') as temporary:
    cfile = Path(temporary) / 'test.c'
    binary = Path(temporary) / 'test'
    cfile.write_text(tests)
    subprocess.run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-pthread',
                    '-I', str(ROOT / 'ThirdParty/Compat'), str(cfile),
                    str(ROOT / 'ThirdParty/Compat/WineIOSCooperativeContext.c'),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=60)

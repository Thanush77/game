#!/usr/bin/env python3
"""Regress the observed same-size DLL address reuse using the actual bridge helper."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / 'ThirdParty/downloads/madeira/build/ntdll-unix/virtual_ios.c').read_text()
start = source.index('struct ios_jit_mapping {')
end = source.index('\nstatic int ios_jit_mapping_count = 0;', start)
declarations = '#define IOS_JIT_MAX_MAPPINGS 512\n' + source[start:end] + '\nstatic int ios_jit_mapping_count;\n'
start = source.index('static void ios_jit_retire_image_view(')
end = source.index('\n/***********************************************************************', start)
helper = source[start:end]
harness = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
'''
cases = r'''
static void *lookup(uintptr_t address) {
    for (int i = 0; i < ios_jit_mapping_count; ++i) {
        uintptr_t base = (uintptr_t)ios_jit_mappings[i].pe_base;
        if (base && address >= base && address - base < ios_jit_mappings[i].size)
            return (char *)ios_jit_mappings[i].jit_base + (address - base);
    }
    return NULL;
}
int main(void) {
    const uintptr_t reused = 0x71fd1d0000, old_copy = 0x14b1a8000;
    ios_jit_mapping_count = 5;
    ios_jit_mappings[0] = (struct ios_jit_mapping){.pe_base=(void *)reused,
        .jit_base=(void *)old_copy, .size=0x90000};
    /* Another owner may share a backing (ntdll); every copy must retire. */
    ios_jit_mappings[1] = ios_jit_mappings[0];
    ios_jit_mappings[1].owner_peb = (void *)1;
    ios_jit_mappings[2] = (struct ios_jit_mapping){.pe_base=(void *)(reused-0x90000), .size=0x90000};
    ios_jit_mappings[3] = (struct ios_jit_mapping){.pe_base=(void *)(reused+0x90000), .size=0x90000};
    ios_jit_mappings[4] = (struct ios_jit_mapping){.pe_base=(void *)0x10000, .size=0};
    assert(lookup(reused+0x3521c) == (void *)(old_copy+0x3521c));
    ios_jit_retire_image_view((void *)reused, 0);
    assert(lookup(reused+0x3521c));
    ios_jit_retire_image_view((void *)reused, 0x90000);
    assert(!lookup(reused+0x3521c));
    assert(!ios_jit_mappings[0].pe_base && !ios_jit_mappings[1].pe_base);
    assert(ios_jit_mappings[0].jit_base == (void *)old_copy);
    assert(ios_jit_mappings[2].size == 0x90000 && ios_jit_mappings[3].size == 0x90000);
    /* A DLL of identical size at the same VA must route to its new copy. */
    ios_jit_mappings[0] = (struct ios_jit_mapping){.pe_base=(void *)reused,
        .jit_base=(void *)0x150000000, .size=0x90000};
    assert(lookup(reused+0x3521c) == (void *)(0x150000000+0x3521c));
    /* A partial backing removal also invalidates the full image translation. */
    ios_jit_retire_image_view((void *)(reused+0x1000), 0x1000);
    assert(!lookup(reused+0x3521c));
    /* Retiring ranges near uintptr_t's limit must not wrap into low addresses. */
    ios_jit_retire_image_view((void *)(UINTPTR_MAX-0x3fff), 0x4000);
    assert(ios_jit_mappings[2].size == 0x90000 && ios_jit_mappings[3].size == 0x90000);
    puts("Image retirement regression passed: same-size VA reuse, owners, adjacent images, partial unmap, retained pool, overflow");
}
'''
with tempfile.TemporaryDirectory(prefix='wine-image-retirement-') as tmp:
    cfile, executable = Path(tmp) / 'test.c', Path(tmp) / 'test'
    cfile.write_text(harness + declarations + helper + cases)
    subprocess.run(['xcrun', 'clang', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', str(cfile), '-o', str(executable)], check=True)
    subprocess.run([str(executable)], check=True, timeout=10)

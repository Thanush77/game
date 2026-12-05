#!/usr/bin/env python3
"""Exercise context address round trips with the actual image registry helpers."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / 'ThirdParty/downloads/madeira/build/ntdll-unix/virtual_ios.c').read_text()
start = source.index('struct ios_jit_mapping {')
end = source.index('\nstatic int ios_jit_mapping_count = 0;', start)
declarations = '#define IOS_JIT_MAX_MAPPINGS 512\n' + source[start:end] + '\nstatic int ios_jit_mapping_count;\n'


def function(signature):
    start = source.index(signature)
    opening = source.index('{', start)
    depth = 1
    cursor = opening + 1
    while depth:
        depth += (source[cursor] == '{') - (source[cursor] == '}')
        cursor += 1
    return source[start:cursor] + '\n'


helpers = function('uint64_t ios_jit_reverse_translate(')
helpers += function('void *ios_jit_translate_addr_for_owner(')
start = source.index('static void ios_jit_retire_image_view(')
end = source.index('\n/***********************************************************************', start)
helpers += source[start:end]
harness = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#include "WineIOSContextAddress.h"
'''
cases = r'''
int main(void) {
    uintptr_t image = 0x71f6fa0000, shared = 0x120000000, child = 0x121000000;
    void *owner = (void *)0x7100000000;
    ios_jit_mapping_count = 2;
    ios_jit_mappings[0] = (struct ios_jit_mapping){.pe_base=(void *)image,
        .jit_base=(void *)shared, .size=0xb0000};
    ios_jit_mappings[1] = (struct ios_jit_mapping){.pe_base=(void *)image,
        .jit_base=(void *)child, .size=0xb0000, .owner_peb=owner};
    for (uintptr_t offset = 0; offset < 0xb0000; offset += 0x1000) {
        assert(pc_wine_original_context_address(shared+offset) == image+offset);
        assert(pc_wine_original_context_address(child+offset) == image+offset);
        assert(pc_wine_restored_context_address(image+offset, 1, owner) == child+offset);
        assert(pc_wine_restored_context_address(image+offset, 1, NULL) == shared+offset);
        /* A registered x64 image still remains in guest space for emulation. */
        assert(pc_wine_restored_context_address(image+offset, 0, owner) == image+offset);
    }
    assert(pc_wine_original_context_address(shared-1) == shared-1);
    assert(pc_wine_original_context_address(shared+0xb0000) == shared+0xb0000);
    /* FEX emission and native system libraries are not image-copy addresses. */
    assert(pc_wine_original_context_address(0x130a216e4) == 0x130a216e4);
    assert(pc_wine_original_context_address(0x254df3c50) == 0x254df3c50);
    assert(pc_wine_restored_context_address(0x130a216e4, 1, owner) == 0x130a216e4);
    assert(pc_wine_restored_context_address(0, 1, owner) == 0);
    ios_jit_retire_image_view((void *)image, 0xb0000);
    assert(pc_wine_original_context_address(child+0x5638) == child+0x5638);
    assert(pc_wine_restored_context_address(image+0x5638, 1, owner) == image+0x5638);
    puts("Context image addresses passed: Windows PCs, process-owned restore, guest/JIT preservation, retired images");
}
'''
with tempfile.TemporaryDirectory(prefix='wine-context-addresses-') as temporary:
    cfile, executable = Path(temporary) / 'test.c', Path(temporary) / 'test'
    cfile.write_text(harness + declarations + helpers + cases)
    subprocess.run(['xcrun', 'clang', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-I', str(ROOT / 'ThirdParty/Compat'),
                    str(cfile), '-o', str(executable)], check=True)
    subprocess.run([str(executable)], check=True, timeout=10)

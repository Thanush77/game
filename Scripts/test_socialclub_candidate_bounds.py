#!/usr/bin/env python3
"""Exercise the actual provided/patched string validator with ASan/UBSan."""
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/launcher-compatibility-review/repack-sdk/full/src/socialclub.cpp'
PATCHED = ROOT / 'Reports/local/socialclub-compat-test/src/socialclub.cpp'


def function(path, name):
    source = path.read_text()
    first = source.index('static inline bool ValidateMachineHash(')
    last = source.index('\nchar* FindMachineHashInProcessMemory()', first)
    return source[first:last].replace('ValidateMachineHash', name)


def main():
    program = r'''
#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <cassert>
static bool base64_valid[256];
alignas(8) static char storage[128];
static size_t readable;
using DWORD = uint32_t;
using SIZE_T = size_t;
constexpr DWORD PAGE_NOACCESS=1, PAGE_READONLY=2, PAGE_READWRITE=4, PAGE_WRITECOPY=8;
constexpr DWORD PAGE_EXECUTE=16, PAGE_EXECUTE_READ=32, PAGE_EXECUTE_READWRITE=64, PAGE_EXECUTE_WRITECOPY=128;
constexpr DWORD PAGE_GUARD=256, MEM_COMMIT=0x1000, MEM_RESERVE=0x2000;
struct MEMORY_BASIC_INFORMATION { void *BaseAddress; SIZE_T RegionSize; DWORD State, Protect; };
static DWORD protection=PAGE_READWRITE, state=MEM_COMMIT;
static unsigned read_calls;
static bool fail_read, short_read, split_regions;
static void *GetCurrentProcess() { return nullptr; }
static SIZE_T VirtualQuery(const void *p, MEMORY_BASIC_INFORMATION *info, SIZE_T size) {
    const uintptr_t address=(uintptr_t)p, start=(uintptr_t)storage;
    if (address<start || address-start>=readable || size!=sizeof(*info)) return 0;
    size_t offset=(size_t)(address-start);
    size_t base=split_regions && offset>=32 ? 32 : 0;
    size_t end=split_regions && offset<32 && readable>32 ? 32 : readable;
    *info={storage+base,end-base,state,protection};
    return sizeof(*info);
}
static bool ReadProcessMemory(void *,const void *source,void *destination,SIZE_T bytes,SIZE_T *copied) {
    ++read_calls;
    assert(!(protection&PAGE_GUARD)); // Guard rejection must happen without touching it.
    assert(source==storage && bytes<=readable);
    if (fail_read) { *copied=0; return false; }
    *copied=short_read ? bytes-1 : bytes;
    memcpy(destination,source,*copied);
    return true;
}
static bool IsBadReadPtr(const char *p, size_t n) {
    return p != storage || n > readable;
}
'''
    patched = PATCHED.read_text()
    helper = patched[patched.index('static bool PCGReadableProtection('):patched.index('static inline bool ValidateMachineHash(')]
    program += helper + function(BASE, 'old_validator') + function(PATCHED, 'new_validator')
    program += r'''
static void set(const char *s, size_t bytes = sizeof(storage)) {
    memset(storage, 0, sizeof(storage));
    strcpy(storage, s);
    readable = bytes;
}
int main() {
    for (unsigned i = 'A'; i <= 'Z'; ++i) base64_valid[i] = true;
    for (unsigned i = 'a'; i <= 'z'; ++i) base64_valid[i] = true;
    for (unsigned i = '0'; i <= '9'; ++i) base64_valid[i] = true;
    base64_valid[(unsigned char)'+'] = base64_valid[(unsigned char)'/'] = base64_valid[(unsigned char)'='] = true;
    set("AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=");
    assert(strlen(storage) == 44 && old_validator(storage,40,48) && new_validator(storage,40,48));
    set("AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8gISIj", 49);
    assert(strlen(storage) == 48 && new_validator(storage,40,48));
    set("AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8gISIjAAAA");
    assert(strlen(storage) > 48 && old_validator(storage,40,48)); // Reproduce the actual defect.
    assert(!new_validator(storage,40,48));
    readable = 48;
    assert(!new_validator(storage,40,48)); // Can't establish termination safely.
    set("AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=");
    assert(!new_validator(storage+1,40,48));
    assert(!new_validator(nullptr,40,48));
    set("A short string"); assert(!new_validator(storage,40,48));
    set("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"); assert(!new_validator(storage,40,48));
    set("AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8!"); assert(!new_validator(storage,40,48));
    set("AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=");
    unsigned before=read_calls;
    protection=PAGE_READWRITE|PAGE_GUARD; assert(!new_validator(storage,40,48));
    assert(read_calls==before);
    protection=PAGE_NOACCESS; assert(!new_validator(storage,40,48)); assert(read_calls==before);
    protection=PAGE_EXECUTE; assert(!new_validator(storage,40,48)); assert(read_calls==before);
    protection=PAGE_READWRITE; state=MEM_RESERVE; assert(!new_validator(storage,40,48)); assert(read_calls==before);
    state=MEM_COMMIT; fail_read=true; assert(!new_validator(storage,40,48)); fail_read=false;
    short_read=true; assert(!new_validator(storage,40,48)); short_read=false;
    split_regions=true;
    alignas(8) char snapshot[49]={};
    assert(new_validator(storage,40,48,snapshot)); assert(!strcmp(snapshot,storage));
    storage[0]='Z'; assert(snapshot[0]=='A'); // Owned snapshot survives source changes.
    assert(!PCGReadCurrentMemory((void *)(UINTPTR_MAX-4),snapshot,49));
    puts("PASS: original prefix bug reproduced; guard/no-access/reserved rejection, read failures, split regions and owned snapshot verified");
}
'''
    with tempfile.TemporaryDirectory(prefix='pcg-candidate-bounds-') as tmp:
        source, binary = Path(tmp) / 'test.cpp', Path(tmp) / 'test'
        source.write_text(program)
        subprocess.run(['xcrun', 'clang++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                        '-O1', '-g', '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                        str(source), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)
    out = ROOT / 'Reports/local/socialclub-compat-test/candidate-bounds-test.json'
    out.write_text(json.dumps({'status': 'HOST_PASS', 'sanitizers': ['address', 'undefined'],
        'originalBugReproduced': True, 'deviceTested': False, 'activationFixed': False,
        'guardPagesRejectedWithoutRead': True, 'partialReadRejected': True,
        'crossRegionReadVerified': True, 'ownedSnapshotVerified': True,
        'scope': 'Actual validator and bounded-read helper; simulated Windows APIs, not gameplay'}, indent=2) + '\n')


if __name__ == '__main__':
    main()

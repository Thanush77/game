#!/usr/bin/env python3
"""Prepare a separate, untested compatibility build from the user's ZIP SDK.

Never changes an installed game, downloads a game, or accesses the phone.
The provided source and its data remain in the user's local report folder.
"""
import difflib
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT / 'Reports/local/launcher-compatibility-review/repack-sdk/full'
OUT = ROOT / 'Reports/local/socialclub-compat-test'


def digest(path):
    return hashlib.file_digest(path.open('rb'), 'sha256').hexdigest()


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise RuntimeError('Provided source no longer matches the reviewed patch boundary: ' + before[:80])
    return source.replace(before, after, 1)


def main():
    expected = {'src/socialclub.cpp': '68636d4374d89e11d301448379977c4c7a7bcaf3370cc66ce649591edd5ce49d',
                'src/encrypt.cpp': 'd5f3d2bd2560192286038e88fb8ac76058433695049d89009a0fd1ceb6ae3a41',
                'src/tinyxml2.cpp': 'c517ff8d0a10a471138eb0c86bc3ffbbbf59b116f1654d2c7190eecfd86be6ff',
                'MinHook/lib/libMinHook.a': '55a3deb050cc5174f1421f625562653e0ca7c558d81103383a39e13d05529ffb'}
    for name, sha in expected.items():
        if digest(SDK / name) != sha:
            raise RuntimeError('Provided SDK file differs from the reviewed archive: ' + name)
    sources = OUT / 'src'
    sources.mkdir(parents=True, exist_ok=True)
    for source in (SDK / 'src').iterdir():
        if source.is_file():
            shutil.copy2(source, sources / source.name)
    original = (SDK / 'src/socialclub.cpp').read_text()
    source = original
    trace = r'''
#include <cstdarg>
extern "C" IMAGE_DOS_HEADER __ImageBase;
// Bounded diagnostics, retaining the caller's Windows last-error value.
static void PCGTrace(const char *format, ...)
{
    DWORD saved = GetLastError();
    static LONG count;
    if (InterlockedIncrement(&count) <= 96) {
        char path[MAX_PATH] = {};
        DWORD path_length = GetModuleFileNameA((HMODULE)&__ImageBase, path, MAX_PATH);
        if (!path_length || path_length >= MAX_PATH) { SetLastError(saved); return; }
        char *name = strrchr(path, '\\');
        name = name ? name + 1 : path;
        const char *log = "pcg-socialclub-diagnostic.log";
        if (size_t(name - path) + strlen(log) < sizeof(path)) {
            strcpy(name, log);
            FILE *file = fopen(path, "ab");
            if (file) {
                fprintf(file, "%llu %lu ", GetTickCount64(), (unsigned long)GetCurrentThreadId());
                va_list args;
                va_start(args, format);
                vfprintf(file, format, args);
                va_end(args);
                fputc('\n', file);
                fclose(file);
            }
        }
    }
    SetLastError(saved);
}
'''
    source = replace_once(source, '#include <time.h>\n', '#include <time.h>\n' + trace)
    source = replace_once(source, 'IsBadReadPtr(potential_hash, max_len)',
                          'IsBadReadPtr(potential_hash, max_len + 1)')
    readable = r'''
// Query protections without touching guard pages, then copy through the OS.
static bool PCGReadableProtection(DWORD protection)
{
    if (protection & (PAGE_GUARD | PAGE_NOACCESS)) return false;
    switch (protection & 0xff) {
        case PAGE_READONLY: case PAGE_READWRITE: case PAGE_WRITECOPY:
        case PAGE_EXECUTE_READ: case PAGE_EXECUTE_READWRITE: case PAGE_EXECUTE_WRITECOPY:
            return true;
        default: return false;
    }
}

static bool PCGReadCurrentMemory(const void *source, void *destination, SIZE_T bytes)
{
    uintptr_t cursor = (uintptr_t)source;
    if (!bytes || cursor > UINTPTR_MAX - bytes) return false;
    const uintptr_t end = cursor + bytes;
    while (cursor < end) {
        MEMORY_BASIC_INFORMATION info = {};
        if (VirtualQuery((const void *)cursor, &info, sizeof(info)) != sizeof(info) ||
            info.State != MEM_COMMIT || !PCGReadableProtection(info.Protect)) return false;
        const uintptr_t base = (uintptr_t)info.BaseAddress;
        if (base > cursor || info.RegionSize > UINTPTR_MAX - base) return false;
        const uintptr_t next = base + info.RegionSize;
        if (next <= cursor) return false;
        cursor = next < end ? next : end;
    }
    SIZE_T copied = 0;
    return ReadProcessMemory(GetCurrentProcess(), source, destination, bytes, &copied) && copied == bytes;
}

'''
    source = replace_once(source, 'static inline bool ValidateMachineHash(', readable + 'static inline bool ValidateMachineHash(')
    source = replace_once(source, '    const size_t max_len)\n', '    const size_t max_len, char *snapshot = nullptr)\n')
    source = replace_once(source, '    if (IsBadReadPtr(potential_hash, max_len + 1))\n        return false;\n',
                          '    alignas(8) char candidate[49] = {};\n'
                          '    if (max_len >= sizeof(candidate) || !PCGReadCurrentMemory(potential_hash, candidate, max_len + 1))\n'
                          '        return false;\n'
                          '    potential_hash = candidate;\n')
    source = replace_once(source, '    if (len < min_len || len > max_len)\n',
                          '    // A prefix of a longer string is not a complete candidate.\n'
                          '    if (len == max_len && potential_hash[len] != \'\\0\')\n'
                          '        return false;\n\n'
                          '    if (len < min_len || len > max_len)\n')
    source = replace_once(source, '                        return potential_hash;\n',
                          '                        PCGTrace("candidate found regions=%d length=%u", regions_scanned, (unsigned)strlen(potential_hash));\n'
                          '                        return potential_hash;\n')
    source = replace_once(source, '        address = (uint8_t*)mbi.BaseAddress + mbi.RegionSize;\n',
                          '        uint8_t *next = (uint8_t*)mbi.BaseAddress + mbi.RegionSize;\n'
                          '        if ((uintptr_t)next <= (uintptr_t)address) { PCGTrace("memory walk did not advance"); break; }\n'
                          '        address = next;\n')
    source = replace_once(source, '    return NULL;\n}\n\n\nBOOL WINAPI Hooked_CreateProcessA',
                          '    PCGTrace("candidate absent regions=%d lastError=%lu", regions_scanned, (unsigned long)GetLastError());\n'
                          '    return NULL;\n}\n\n\nBOOL WINAPI Hooked_CreateProcessA')
    source = replace_once(source, '    if (char_types < 3)\n        return false;\n\n    return true;\n',
                          '    if (char_types < 3)\n        return false;\n\n'
                          '    if (snapshot) memcpy(snapshot, candidate, len + 1);\n'
                          '    return true;\n')
    first = source.index('char* FindMachineHashInProcessMemory()')
    last = source.index('\nBOOL WINAPI Hooked_CreateProcessA', first)
    scanner = r'''char* FindMachineHashInProcessMemory()
{
    static SRWLOCK lock = SRWLOCK_INIT;
    struct LockGuard {
        SRWLOCK *lock;
        LockGuard(SRWLOCK *value) : lock(value) { AcquireSRWLockExclusive(lock); }
        ~LockGuard() { ReleaseSRWLockExclusive(lock); }
    } guard(&lock);
    alignas(8) static char snapshot[49] = {};
    if (snapshot[0]) return snapshot;
    alignas(8) unsigned char chunk[65536];
    uintptr_t address = 0;
    unsigned regions = 0;
    const ULONGLONG started = GetTickCount64();
    PCGTrace("guard-aware memory scan started");
    MEMORY_BASIC_INFORMATION info = {};
    while (VirtualQuery((const void *)address, &info, sizeof(info)) == sizeof(info)) {
        const uintptr_t base = (uintptr_t)info.BaseAddress;
        if (info.RegionSize > UINTPTR_MAX - base) break;
        const uintptr_t next = base + info.RegionSize;
        if (next <= address) break;
        if (info.State == MEM_COMMIT && PCGReadableProtection(info.Protect)) {
            ++regions;
            if ((regions & (regions - 1)) == 0)
                PCGTrace("scan regions=%u elapsed=%llu", regions, GetTickCount64() - started);
            for (uintptr_t cursor = base; cursor < next;) {
                SIZE_T count = (SIZE_T)(next - cursor);
                if (count > sizeof(chunk)) count = sizeof(chunk);
                if (PCGReadCurrentMemory((const void *)cursor, chunk, count)) {
                    for (SIZE_T offset = 0; offset + sizeof(char *) <= count; offset += sizeof(char *)) {
                        char *pointer = nullptr;
                        memcpy(&pointer, chunk + offset, sizeof(pointer));
                        if (ValidateMachineHash(pointer, 40, 48, snapshot)) {
                            PCGTrace("candidate found regions=%u length=%u elapsed=%llu source=%p slot=%p protection=%lx type=%lx", regions,
                                     (unsigned)strlen(snapshot), GetTickCount64() - started, pointer,
                                     (const void *)(cursor + offset), (unsigned long)info.Protect, (unsigned long)info.Type);
                            return snapshot;
                        }
                    }
                }
                cursor += count;
            }
        }
        address = next;
        if (regions > 10000) break;
    }
    PCGTrace("candidate absent regions=%u elapsed=%llu lastError=%lu", regions,
             GetTickCount64() - started, (unsigned long)GetLastError());
    return NULL;
}

'''
    source = source[:first] + scanner + source[last:]
    source = replace_once(source, '    if (wcsstr(lpFileName, L"cfg.dat"))\n    {\n',
                          '    if (wcsstr(lpFileName, L"cfg.dat"))\n    {\n'
                          '        PCGTrace("configuration request access=%lu disposition=%lu", (unsigned long)dwDesiredAccess, (unsigned long)dwCreationDisposition);\n')
    source = replace_once(source, '            Botan::secure_vector<uint8_t> encrypted = encrypt_sign(machine_hash, ROS_DUMMY_ACCOUNT_ID);',
                          '            const ULONGLONG crypto_started = GetTickCount64();\n'
                          '            PCGTrace("configuration crypto started");\n'
                          '            Botan::secure_vector<uint8_t> encrypted = encrypt_sign(machine_hash, ROS_DUMMY_ACCOUNT_ID);\n'
                          '            PCGTrace("configuration crypto finished elapsed=%llu", GetTickCount64() - crypto_started);')
    source = replace_once(source, '            if (hFile != INVALID_HANDLE_VALUE)\n            {\n                DWORD written;\n',
                          '            if (hFile == INVALID_HANDLE_VALUE) PCGTrace("configuration create failed error=%lu", (unsigned long)GetLastError());\n'
                          '            if (hFile != INVALID_HANDLE_VALUE)\n            {\n                DWORD written = 0;\n')
    source = replace_once(source, '                CloseHandle(hFile);\n            }\n        }\n    }\n',
                          '                PCGTrace("configuration write ok=%d bytes=%lu expected=%u error=%lu", (int)write_ok, (unsigned long)written, (unsigned)encrypted.size(), (unsigned long)(write_ok ? ERROR_SUCCESS : GetLastError()));\n'
                          '                CloseHandle(hFile);\n            }\n        }\n    }\n')
    source = replace_once(source, '                WriteFile(hFile, encrypted.data(), static_cast<DWORD>(encrypted.size()),',
                          '                BOOL write_ok = WriteFile(hFile, encrypted.data(), static_cast<DWORD>(encrypted.size()),')
    source = replace_once(source,
                          '    return Real_CreateFileW(lpFileName, dwDesiredAccess, dwShareMode, \n'
                          '                           lpSecurityAttributes, dwCreationDisposition, \n'
                          '                           dwFlagsAndAttributes, hTemplateFile);',
                          '    HANDLE result = Real_CreateFileW(lpFileName, dwDesiredAccess, dwShareMode,\n'
                          '                                    lpSecurityAttributes, dwCreationDisposition,\n'
                          '                                    dwFlagsAndAttributes, hTemplateFile);\n'
                          '    if (wcsstr(lpFileName, L"cfg.dat"))\n'
                          '        PCGTrace("configuration forwarded handle=%p error=%lu", result,\n'
                          '                 (unsigned long)(result == INVALID_HANDLE_VALUE ? GetLastError() : ERROR_SUCCESS));\n'
                          '    return result;')
    source = replace_once(source, '        this->delegate = dele;\n',
                          '        this->delegate = dele;\n'
                          '        PCGTrace("SDK initialized delegate=%p", dele);\n')
    source = replace_once(source, '        if (call_sign_in)\n        {\n',
                          '        static LONG update_calls;\n'
                          '        if (InterlockedIncrement(&update_calls) <= 4)\n'
                          '            PCGTrace("SDK update signedIn=%d pending=%d delegate=%p", (int)signed_in, (int)call_sign_in, this->delegate);\n'
                          '        if (call_sign_in)\n        {\n'
                          '            PCGTrace("SDK existing sign-in callbacks started");\n')
    source = replace_once(source, '            signed_in = true;\n            call_sign_in = false;\n',
                          '            signed_in = true;\n            call_sign_in = false;\n'
                          '            PCGTrace("SDK existing sign-in callbacks completed");\n')
    source = replace_once(source, '        memcpy(pk_pos, public_key_ber, sizeof(public_key_ber));\n',
                          '        DWORD previous = 0, ignored = 0;\n'
                          '        if (VirtualProtect(pk_pos, sizeof(public_key_ber), PAGE_READWRITE, &previous)) {\n'
                          '            memcpy(pk_pos, public_key_ber, sizeof(public_key_ber));\n'
                          '            BOOL restored = VirtualProtect(pk_pos, sizeof(public_key_ber), previous, &ignored);\n'
                          '            PCGTrace("existing key update completed restored=%d", (int)restored);\n'
                          '        } else PCGTrace("existing key page write permission failed error=%lu", (unsigned long)GetLastError());\n')
    source = replace_once(source, '    MH_CreateHook((LPVOID)CreateFileW, (LPVOID)Hooked_CreateFileW, (LPVOID*)&Real_CreateFileW);',
                          '    if (!pk_pos) PCGTrace("existing key pattern absent");\n'
                          '    MH_STATUS file_status = MH_CreateHook((LPVOID)CreateFileW, (LPVOID)Hooked_CreateFileW, (LPVOID*)&Real_CreateFileW);\n'
                          '    PCGTrace("CreateFileW hook=%d", (int)file_status);')
    source = replace_once(source, '    MH_CreateHook((LPVOID)CreateProcessA, (LPVOID)Hooked_CreateProcessA, (LPVOID*)&Real_CreateProcessA);',
                          '    MH_STATUS process_status = MH_CreateHook((LPVOID)CreateProcessA, (LPVOID)Hooked_CreateProcessA, (LPVOID*)&Real_CreateProcessA);\n'
                          '    PCGTrace("CreateProcessA hook=%d", (int)process_status);')
    source = replace_once(source, '    MH_EnableHook((LPVOID)CreateProcessA);',
                          '    PCGTrace("CreateProcessA enable=%d", (int)MH_EnableHook((LPVOID)CreateProcessA));')
    source = replace_once(source, '    MH_EnableHook((LPVOID)CreateFileW);',
                          '    PCGTrace("CreateFileW enable=%d", (int)MH_EnableHook((LPVOID)CreateFileW));')
    (sources / 'socialclub.cpp').write_text(source)
    (OUT / 'changes.patch').write_text(''.join(difflib.unified_diff(original.splitlines(True), source.splitlines(True),
                                        fromfile='original/socialclub.cpp', tofile='test/socialclub.cpp')))
    (OUT / 'manifest.json').write_text(json.dumps({'status': 'SOURCE_PREPARED_NOT_BUILT',
        'originalSDKHashes': expected, 'patchedSourceSHA256': digest(sources / 'socialclub.cpp'),
        'changes': ['Reject nonterminated string prefixes', 'Skip guard pages and read bounded OS-mediated memory snapshots',
                    'Keep the accepted candidate in owned storage under a scan lock', 'Check existing key-page write permission',
                    'Bounded timestamped hook, SDK callback, crypto duration and configuration I/O diagnostics'],
        'originalGameModified': False, 'deviceTested': False, 'gameplayVerified': False}, indent=2) + '\n')
    print('Separate test sources prepared. Original game unchanged; DLL not built or device-tested.')


if __name__ == '__main__':
    main()

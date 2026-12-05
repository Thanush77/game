/* Original compatibility workload. Hooks only this process's own code and
 * Windows APIs, using unmodified upstream MinHook. No game or license data. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include "MinHook.h"

typedef HANDLE (WINAPI *CreateFileFn)(LPCWSTR, DWORD, DWORD,
    LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
typedef BOOL (WINAPI *CreateProcessFn)(LPCSTR, LPSTR, LPSECURITY_ATTRIBUTES,
    LPSECURITY_ATTRIBUTES, BOOL, DWORD, LPVOID, LPCSTR, LPSTARTUPINFOA,
    LPPROCESS_INFORMATION);
static CreateFileFn original_file;
static CreateProcessFn original_process;
static int file_calls, process_calls;
static int (*original_own)(int);

__attribute__((noinline,optnone)) static int own_target(int value)
{
    int answer = value * 7;
    answer += 11;
    return answer;
}

static int own_detour(int value) { return original_own(value) + 1000; }

static HANDLE WINAPI file_detour(LPCWSTR path, DWORD access, DWORD sharing,
    LPSECURITY_ATTRIBUTES security, DWORD disposition, DWORD flags, HANDLE template_file)
{
    ++file_calls;
    return original_file(path, access, sharing, security, disposition, flags, template_file);
}

static BOOL WINAPI process_detour(LPCSTR app, LPSTR command,
    LPSECURITY_ATTRIBUTES process_security, LPSECURITY_ATTRIBUTES thread_security,
    BOOL inherit, DWORD flags, LPVOID environment, LPCSTR directory,
    LPSTARTUPINFOA startup, LPPROCESS_INFORMATION info)
{
    ++process_calls;
    return original_process(app, command, process_security, thread_security,
        inherit, flags, environment, directory, startup, info);
}

static void record(const char *name, void *target, MH_STATUS created,
                   MH_STATUS enabled, int verified)
{
    char bytes[33] = "";
    if (target) {
        const unsigned char *p = target;
        for (int i = 0; i < 16; ++i) snprintf(bytes + 2*i, 3, "%02x", p[i]);
    }
    printf("{\"stage\":\"api-hook\",\"name\":\"%s\",\"target\":\"%p\","
           "\"targetBytes\":\"%s\",\"createStatus\":%d,\"createStatusName\":\"%s\","
           "\"enableStatus\":%d,\"verified\":%s}\n", name, target, bytes,
           created, MH_StatusToString(created), enabled, verified ? "true" : "false");
    fflush(stdout);
}

int main(void)
{
    MH_STATUS initialized = MH_Initialize();
    if (initialized != MH_OK) {
        printf("{\"workload\":\"api-hooks\",\"initialized\":false,\"status\":%d,\"passed\":false}\n", initialized);
        return 80;
    }
    int own_ok = 0, file_ok = 0, process_ok = 0;
    MH_STATUS created = MH_CreateHook((void *)own_target, (void *)own_detour,
                                     (void **)&original_own);
    MH_STATUS enabled = MH_ERROR_NOT_CREATED;
    if (created == MH_OK) enabled = MH_EnableHook((void *)own_target);
    if (enabled == MH_OK) {
        int (*volatile call)(int) = own_target;
        own_ok = 1;
        for (int i = 0; i < 8; ++i) own_ok &= call(i) == i*7 + 1011;
        MH_DisableHook((void *)own_target);
        own_ok &= call(5) == 46;
    }
    record("own-x64-function", (void *)own_target, created, enabled, own_ok);
    if (created == MH_OK) MH_RemoveHook((void *)own_target);

    HMODULE kernel = GetModuleHandleW(L"kernel32.dll");
    CreateFileFn call_file = (CreateFileFn)GetProcAddress(kernel, "CreateFileW");
    created = MH_CreateHook((void *)call_file, (void *)file_detour, (void **)&original_file);
    enabled = created == MH_OK ? MH_EnableHook((void *)call_file) : MH_ERROR_NOT_CREATED;
    if (enabled == MH_OK) {
        const WCHAR *path = L"C:\\pcg\\pcg-api-hooks.tmp";
        DWORD expected = 0x71a5b3c9, actual = 0, bytes = 0;
        HANDLE f = call_file(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        int written = f != INVALID_HANDLE_VALUE && WriteFile(f, &expected, sizeof expected, &bytes, NULL)
            && bytes == sizeof expected;
        if (f != INVALID_HANDLE_VALUE) CloseHandle(f);
        f = call_file(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
        int read = f != INVALID_HANDLE_VALUE && ReadFile(f, &actual, sizeof actual, &bytes, NULL)
            && bytes == sizeof actual;
        if (f != INVALID_HANDLE_VALUE) CloseHandle(f);
        file_ok = written && read && actual == expected && file_calls == 2;
        MH_DisableHook((void *)call_file);
        file_ok &= DeleteFileW(path) != 0;
    }
    record("CreateFileW", (void *)call_file, created, enabled, file_ok);
    if (created == MH_OK) MH_RemoveHook((void *)call_file);

    CreateProcessFn call_process = (CreateProcessFn)GetProcAddress(kernel, "CreateProcessA");
    created = MH_CreateHook((void *)call_process, (void *)process_detour, (void **)&original_process);
    enabled = created == MH_OK ? MH_EnableHook((void *)call_process) : MH_ERROR_NOT_CREATED;
    if (enabled == MH_OK) {
        STARTUPINFOA startup = {0};
        PROCESS_INFORMATION info = {0};
        startup.cb = sizeof startup;
        SetLastError(0);
        BOOL launched = call_process("C:\\pcg\\pcg-intentionally-absent.exe", NULL,
            NULL, NULL, FALSE, 0, NULL, NULL, &startup, &info);
        DWORD error = GetLastError();
        process_ok = !launched && error == ERROR_FILE_NOT_FOUND && process_calls == 1;
        if (launched) { CloseHandle(info.hThread); CloseHandle(info.hProcess); }
        MH_DisableHook((void *)call_process);
    }
    record("CreateProcessA", (void *)call_process, created, enabled, process_ok);
    if (created == MH_OK) MH_RemoveHook((void *)call_process);
    MH_STATUS cleanup = MH_Uninitialize();
    int passed = own_ok && file_ok && process_ok && cleanup == MH_OK;
    printf("{\"workload\":\"api-hooks\",\"ownHookVerified\":%s,\"fileHookVerified\":%s,"
           "\"processHookVerified\":%s,\"cleanupStatus\":%d,\"passed\":%s}\n",
           own_ok ? "true" : "false", file_ok ? "true" : "false",
           process_ok ? "true" : "false", cleanup, passed ? "true" : "false");
    return passed ? 0 : 81;
}

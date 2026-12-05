// Original ARM64 Windows session bootstrap. Start Wine's real services,
// validate WMI in an x64 child, then launch the selected game unchanged.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <string.h>

static FILE *log_file;
static void record(const char *stage, DWORD value) {
    fprintf(log_file, "{\"stage\":\"%s\",\"value\":%lu,\"tick\":%llu}\n",
            stage, (unsigned long)value, GetTickCount64());
    fflush(log_file);
}

static bool start_services() {
    HANDLE event = CreateEventW(NULL, TRUE, FALSE, L"__wine_SvcctlStarted");
    if (!event) { record("service-event-failed", GetLastError()); return false; }
    if (WaitForSingleObject(event, 0) == WAIT_OBJECT_0) {
        CloseHandle(event); record("services-already-ready", 0); return true;
    }
    STARTUPINFOW si = {}; si.cb = sizeof(si);
    PROCESS_INFORMATION pi = {};
    if (!CreateProcessW(L"C:\\windows\\system32\\services.exe", NULL, NULL, NULL,
                        TRUE, DETACHED_PROCESS, NULL, NULL, &si, &pi)) {
        record("services-create-failed", GetLastError()); CloseHandle(event); return false;
    }
    CloseHandle(pi.hThread);
    record("services-started", pi.dwProcessId);
    HANDLE waits[] = {event, pi.hProcess};
    DWORD wait = WaitForMultipleObjects(2, waits, FALSE, 60000);
    if (wait == WAIT_OBJECT_0) record("services-ready", 0);
    else if (wait == WAIT_OBJECT_0 + 1) {
        DWORD exit = 0; GetExitCodeProcess(pi.hProcess, &exit); record("services-exited", exit);
    } else record("services-wait-failed", wait == WAIT_FAILED ? GetLastError() : wait);
    CloseHandle(event); CloseHandle(pi.hProcess);
    return wait == WAIT_OBJECT_0;
}

static void check_game_folder_writes() {
    wchar_t directory[128], path[160];
    swprintf(directory, 128, L"D:\\.pcg-fs-%lu-%llu", GetCurrentProcessId(), GetTickCount64());
    if (!CreateDirectoryW(directory, NULL)) {
        record("game-folder-mkdir-failed", GetLastError()); return;
    }
    swprintf(path, 160, L"%ls\\check.dat", directory);
    HANDLE file = CreateFileW(path, GENERIC_READ | GENERIC_WRITE, 0, NULL,
                              CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) record("game-folder-create-failed", GetLastError());
    else {
        const char payload[] = "PCGameRuntime Windows filesystem check";
        char observed[sizeof(payload)] = {};
        DWORD written = 0, read = 0;
        bool ok = WriteFile(file, payload, sizeof(payload), &written, NULL) && written == sizeof(payload);
        LARGE_INTEGER zero = {};
        ok = ok && SetFilePointerEx(file, zero, NULL, FILE_BEGIN) &&
             ReadFile(file, observed, sizeof(observed), &read, NULL) && read == sizeof(payload) &&
             !memcmp(payload, observed, sizeof(payload));
        record(ok ? "game-folder-write-read-verified" : "game-folder-write-read-failed", ok ? 0 : GetLastError());
        CloseHandle(file);
        if (!DeleteFileW(path)) record("game-folder-cleanup-failed", GetLastError());
    }
    if (!RemoveDirectoryW(directory)) record("game-folder-rmdir-failed", GetLastError());
}

static DWORD probe() {
    SECURITY_ATTRIBUTES sa = {sizeof(sa), NULL, TRUE};
    HANDLE output = CreateFileW(L"C:\\pcg\\services-wmi.jsonl", GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (output == INVALID_HANDLE_VALUE) { record("probe-output-failed", GetLastError()); return 70; }
    STARTUPINFOW si = {}; si.cb = sizeof(si); si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdOutput = si.hStdError = output; si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    PROCESS_INFORMATION pi = {};
    wchar_t command[] = L"C:\\pcg\\services-wmi.exe --register-wmi --start-rpcss";
    if (!CreateProcessW(NULL, command, NULL, NULL, TRUE, 0, NULL, NULL, &si, &pi)) {
        record("probe-create-failed", GetLastError()); CloseHandle(output); return 70;
    }
    CloseHandle(pi.hThread); CloseHandle(output);
    record("probe-started", pi.dwProcessId);
    DWORD wait = WaitForSingleObject(pi.hProcess, 100000), code = 70;
    if (wait == WAIT_OBJECT_0 && GetExitCodeProcess(pi.hProcess, &code)) record("probe-exited", code);
    else {
        record("probe-wait-failed", wait == WAIT_FAILED ? GetLastError() : wait);
        // This is our own bounded diagnostic, never the game.
        TerminateProcess(pi.hProcess, 124); code = 124;
    }
    CloseHandle(pi.hProcess);
    return code;
}

int main() {
    log_file = fopen("C:\\pcg\\runtime-bootstrap.jsonl", "w");
    if (!log_file) return 70;
    record("bootstrap-started", GetCurrentProcessId());
    char target[512] = {};
    FILE *config = fopen("C:\\pcg\\launch-target.txt", "r");
    if (!config || !fgets(target, sizeof(target), config)) {
        if (config) fclose(config);
        record("target-read-failed", 0); fclose(log_file); return 64;
    }
    fclose(config); target[strcspn(target, "\r\n")] = 0;
    if (!start_services()) { fclose(log_file); return 1; }
    // The WMI probe is a diagnostic only; the game starts right after services.
    if (!strcmp(target, "--probe-only")) {
        DWORD result = probe();
        record("bootstrap-finished", result); fclose(log_file); return (int)result;
    }
    wchar_t path[512] = {};
    if (!MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, target, -1, path, 512)) {
        record("target-invalid", GetLastError()); fclose(log_file); return 64;
    }
    check_game_folder_writes();
    STARTUPINFOW si = {}; si.cb = sizeof(si);
    PROCESS_INFORMATION pi = {};
    if (!CreateProcessW(path, NULL, NULL, NULL, TRUE, 0, NULL, L"D:\\", &si, &pi)) {
        record("game-create-failed", GetLastError()); fclose(log_file); return 1;
    }
    record("game-started", pi.dwProcessId);
    CloseHandle(pi.hThread); CloseHandle(pi.hProcess); fclose(log_file);
    return 0;
}

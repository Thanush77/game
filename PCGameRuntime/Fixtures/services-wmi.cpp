// Original Windows compatibility diagnostic. Does not load or modify a game.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wbemidl.h>
#include <stdio.h>
#include <string.h>

static void stage(const char *name) {
    printf("{\"stage\":\"%s\"}\n", name);
    fflush(stdout);
}
static void string_json(const wchar_t *value) {
    char text[4096] = {};
    if (!value || !WideCharToMultiByte(CP_UTF8, 0, value, -1, text, sizeof(text), NULL, NULL)) {
        fputs("null", stdout);
        return;
    }
    putchar('"');
    for (const unsigned char *p = (const unsigned char *)text; *p; ++p) {
        if (*p == '"' || *p == '\\') printf("\\%c", *p);
        else if (*p < 32) printf("\\u%04x", *p);
        else putchar(*p);
    }
    putchar('"');
}
static DWORD WINAPI deadline_thread(void *event) {
    if (WaitForSingleObject((HANDLE)event, 90000) == WAIT_TIMEOUT) {
        fputs("{\"workload\":\"services-wmi\",\"status\":\"TIMEOUT\",\"passed\":false}\n", stdout);
        fflush(stdout);
        TerminateProcess(GetCurrentProcess(), 124);
    }
    return 0;
}
static bool query(IWbemServices *services, const wchar_t *wql, const wchar_t *property,
                  const char *name) {
    stage(name);
    BSTR language = SysAllocString(L"WQL"), statement = SysAllocString(wql);
    IEnumWbemClassObject *rows = NULL;
    HRESULT hr = language && statement
        ? services->ExecQuery(language, statement, WBEM_FLAG_FORWARD_ONLY | WBEM_FLAG_RETURN_IMMEDIATELY,
                              NULL, &rows) : E_OUTOFMEMORY;
    SysFreeString(language); SysFreeString(statement);
    ULONG count = 0;
    bool value_ok = false;
    printf("{\"query\":\"%s\",\"execHRESULT\":\"0x%08lx\"", name, (unsigned long)hr);
    if (SUCCEEDED(hr) && rows) {
        IWbemClassObject *object = NULL;
        hr = rows->Next(5000, 1, &object, &count);
        printf(",\"nextHRESULT\":\"0x%08lx\",\"rows\":%lu", (unsigned long)hr, (unsigned long)count);
        if (SUCCEEDED(hr) && count == 1 && object) {
            VARIANT value, text;
            VariantInit(&value); VariantInit(&text);
            hr = object->Get(property, 0, &value, NULL, NULL);
            printf(",\"getHRESULT\":\"0x%08lx\",\"type\":%u,\"value\":", (unsigned long)hr, value.vt);
            if (SUCCEEDED(hr) && value.vt != VT_EMPTY && value.vt != VT_NULL &&
                SUCCEEDED(VariantChangeType(&text, &value, 0, VT_BSTR)) && text.bstrVal && *text.bstrVal) {
                string_json(text.bstrVal);
                value_ok = true;
            } else fputs("null", stdout);
            VariantClear(&text); VariantClear(&value);
            object->Release();
        }
        rows->Release();
    }
    printf(",\"passed\":%s}\n", value_ok ? "true" : "false");
    fflush(stdout);
    return value_ok;
}

int main(int argc, char **argv) {
    bool start_rpcss = false, wmi_only = false, register_wmi = false;
    for (int i = 1; i < argc; ++i) {
        if (!strcmp(argv[i], "--start-rpcss")) start_rpcss = true;
        else if (!strcmp(argv[i], "--wmi-only")) wmi_only = true;
        else if (!strcmp(argv[i], "--register-wmi")) register_wmi = true;
        else return 64;
    }
    HANDLE done = CreateEventW(NULL, TRUE, FALSE, NULL);
    HANDLE watchdog = done ? CreateThread(NULL, 0, deadline_thread, done, 0, NULL) : NULL;
    if (!done || !watchdog) return 70;
    stage("clock");
    ULONGLONG before = GetTickCount64();
    Sleep(150);
    ULONGLONG elapsed = GetTickCount64() - before;
    bool clock_ok = elapsed >= 100 && elapsed < 10000;
    printf("{\"clockElapsedMs\":%llu,\"passed\":%s}\n", elapsed, clock_ok ? "true" : "false");

    stage("message-wait-timeout");
    before = GetTickCount64();
    DWORD message_result = MsgWaitForMultipleObjectsEx(0, NULL, 30, 0, 0);
    elapsed = GetTickCount64() - before;
    bool message_wait_ok = message_result == WAIT_TIMEOUT && elapsed >= 20 && elapsed < 5000;
    printf("{\"messageWaitResult\":%lu,\"elapsedMs\":%llu,\"passed\":%s}\n",
           (unsigned long)message_result, elapsed, message_wait_ok ? "true" : "false");
    fflush(stdout);

    bool scm_ok = false, rpc_ok = false;
    if (!wmi_only) {
    stage("service-control-manager");
    BOOL pipe = WaitNamedPipeW(L"\\\\.\\pipe\\svcctl", 1000);
    DWORD pipe_error = pipe ? 0 : GetLastError();
    SC_HANDLE manager = OpenSCManagerW(NULL, NULL, SC_MANAGER_CONNECT);
    DWORD manager_error = manager ? 0 : GetLastError();
    printf("{\"svcctlPipeAvailable\":%s,\"pipeError\":%lu,\"scmConnected\":%s,\"scmError\":%lu}\n",
           pipe ? "true" : "false", (unsigned long)pipe_error,
           manager ? "true" : "false", (unsigned long)manager_error);
    scm_ok = manager != NULL;
    if (manager) {
        stage("rpcss");
        SC_HANDLE service = OpenServiceW(manager, L"RpcSs", SERVICE_QUERY_STATUS | (start_rpcss ? SERVICE_START : 0));
        DWORD error = service ? 0 : GetLastError();
        DWORD start_error = 0;
        if (service && start_rpcss && !StartServiceW(service, 0, NULL)) start_error = GetLastError();
        SERVICE_STATUS_PROCESS status = {};
        DWORD bytes = 0;
        if (service) {
            for (int attempt = 0; attempt < (start_rpcss ? 30 : 1); ++attempt) {
                if (!QueryServiceStatusEx(service, SC_STATUS_PROCESS_INFO, (BYTE *)&status, sizeof(status), &bytes)) {
                    error = GetLastError(); break;
                }
                if (status.dwCurrentState != SERVICE_START_PENDING) break;
                Sleep(1000);
            }
            rpc_ok = !error && status.dwCurrentState == SERVICE_RUNNING;
            CloseServiceHandle(service);
        }
        printf("{\"service\":\"RpcSs\",\"error\":%lu,\"startRequested\":%s,\"startError\":%lu,\"state\":%lu,\"running\":%s}\n",
               (unsigned long)error, start_rpcss ? "true" : "false", (unsigned long)start_error,
               (unsigned long)status.dwCurrentState, rpc_ok ? "true" : "false");
        CloseServiceHandle(manager);
    }
    }

    stage("com-export-resolution");
    HMODULE ole32 = GetModuleHandleW(L"ole32.dll");
    HMODULE combase = GetModuleHandleW(L"combase.dll");
    FARPROC forwarded = ole32 ? GetProcAddress(ole32, "CoRegisterInitializeSpy") : NULL;
    FARPROC implementation = combase ? GetProcAddress(combase, "CoRegisterInitializeSpy") : NULL;
    printf("{\"ole32RegisterSpy\":\"%p\",\"combaseRegisterSpy\":\"%p\"}\n",
           (void *)forwarded, (void *)implementation);
    fflush(stdout);
    // A real implementation rejects NULL without registering any callback.
    // This distinguishes export/forwarder failure from WMI activation failure.
    stage("com-register-spy-invalid-argument");
    typedef HRESULT (WINAPI *RegisterSpy)(IInitializeSpy *, ULARGE_INTEGER *);
    ULARGE_INTEGER cookie = {};
    HRESULT spy_result = forwarded ? ((RegisterSpy)(void *)forwarded)(NULL, &cookie) : E_NOINTERFACE;
    bool com_exports_ok = spy_result == E_INVALIDARG;
    printf("{\"registerSpyHRESULT\":\"0x%08lx\",\"expectedHRESULT\":\"0x80070057\",\"passed\":%s}\n",
           (unsigned long)spy_result, com_exports_ok ? "true" : "false");
    fflush(stdout);

    stage("wmi-registration");
    bool registration_ok = true;
    if (register_wmi) {
        stage("wmi-module-load");
        HMODULE module = LoadLibraryW(L"wbemprox.dll");
        DWORD error = module ? 0 : GetLastError();
        printf("{\"wmiModuleLoaded\":%s,\"loadError\":%lu}\n",
               module ? "true" : "false", (unsigned long)error);
        fflush(stdout);
        typedef HRESULT (WINAPI *RegisterServer)(void);
        RegisterServer register_server = module
            ? (RegisterServer)(void *)GetProcAddress(module, "DllRegisterServer") : NULL;
        stage("wmi-register-server");
        HRESULT hr = register_server ? register_server() : HRESULT_FROM_WIN32(error ? error : ERROR_PROC_NOT_FOUND);
        registration_ok = SUCCEEDED(hr);
        printf("{\"registrationHRESULT\":\"0x%08lx\",\"loadError\":%lu}\n", (unsigned long)hr, (unsigned long)error);
        if (module) FreeLibrary(module);
    }
    wchar_t server[1024] = {};
    DWORD server_bytes = sizeof(server);
    LSTATUS registration = RegGetValueW(HKEY_CLASSES_ROOT,
        L"CLSID\\{4590F811-1D3A-11D0-891F-00AA004B2E24}\\InprocServer32", NULL,
        RRF_RT_REG_SZ | RRF_RT_REG_EXPAND_SZ, NULL, server, &server_bytes);
    printf("{\"wmiRegistrationError\":%ld,\"server\":", (long)registration);
    string_json(registration == ERROR_SUCCESS ? server : NULL);
    fputs("}\n", stdout);

    stage("wmi-com-activation");
    HRESULT initialized = CoInitializeEx(NULL, COINIT_MULTITHREADED);
    IWbemLocator *locator = NULL;
    IWbemServices *services = NULL;
    HRESULT activation = FAILED(initialized) ? initialized :
        CoCreateInstance(CLSID_WbemLocator, NULL, CLSCTX_INPROC_SERVER, IID_IWbemLocator, (void **)&locator);
    printf("{\"comHRESULT\":\"0x%08lx\",\"activationHRESULT\":\"0x%08lx\"}\n",
           (unsigned long)initialized, (unsigned long)activation);
    bool cpu = false, memory = false, gpu = false;
    if (SUCCEEDED(activation) && locator) {
        stage("wmi-connect");
        BSTR resource = SysAllocString(L"ROOT\\CIMV2");
        HRESULT hr = resource ? locator->ConnectServer(resource, NULL, NULL, NULL,
            WBEM_FLAG_CONNECT_USE_MAX_WAIT, NULL, NULL, &services) : E_OUTOFMEMORY;
        SysFreeString(resource);
        printf("{\"connectHRESULT\":\"0x%08lx\"}\n", (unsigned long)hr);
        if (SUCCEEDED(hr) && services) {
            cpu = query(services, L"SELECT Name FROM Win32_Processor", L"Name", "processor");
            memory = query(services, L"SELECT TotalPhysicalMemory FROM Win32_ComputerSystem", L"TotalPhysicalMemory", "memory");
            gpu = query(services, L"SELECT Caption FROM Win32_VideoController", L"Caption", "video-controller");
            services->Release();
        }
        locator->Release();
    }
    if (SUCCEEDED(initialized)) CoUninitialize();
    bool passed = clock_ok && message_wait_ok && com_exports_ok && registration_ok && registration == ERROR_SUCCESS &&
                  (wmi_only || (scm_ok && rpc_ok)) && cpu && memory && gpu;
    printf("{\"workload\":\"services-wmi\",\"scope\":\"%s\",\"clock\":%s,\"scm\":%s,\"rpcss\":%s,\"processor\":%s,\"memory\":%s,\"gpu\":%s,\"passed\":%s}\n",
        wmi_only ? "wmi-only" : "services-and-wmi",
        clock_ok ? "true" : "false", wmi_only ? "null" : scm_ok ? "true" : "false", wmi_only ? "null" : rpc_ok ? "true" : "false",
        cpu ? "true" : "false", memory ? "true" : "false", gpu ? "true" : "false", passed ? "true" : "false");
    fflush(stdout);
    SetEvent(done); WaitForSingleObject(watchdog, INFINITE);
    CloseHandle(watchdog); CloseHandle(done);
    return passed ? 0 : 1;
}

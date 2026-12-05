/* SPDX-License-Identifier: GPL-2.0-or-later
 * Ordinary Win64 window workload. Original Wine owns loading and callbacks.
 * Exported data preserves the last completed stage even when execution faults.
 */
#include "windef.h"
#include "winbase.h"
#include "wingdi.h"
#include "winuser.h"
#include "winternl.h"

_Static_assert(sizeof(void *) == 8 && sizeof(DWORD) == 4 && sizeof(LONG) == 4,
               "The fixture requires the Windows AMD64 data model");
_Static_assert(sizeof(WPARAM) == 8 && sizeof(LPARAM) == 8 && sizeof(LRESULT) == 8,
               "Window callback arguments and return values must retain all 64 bits");

__declspec(dllexport) volatile DWORD WindowProcessStage, WindowProcessChecks;
__declspec(dllexport) volatile DWORD WindowProcessError, WindowProcessErrorStage;
__declspec(dllexport) volatile DWORD WindowProcessCallbackCount, WindowProcessCallbackMask;
__declspec(dllexport) volatile DWORD WindowProcessCallbackErrors, WindowProcessMessages;
__declspec(dllexport) volatile LONG WindowProcessScreenWidth, WindowProcessScreenHeight;
__declspec(dllexport) volatile LONG WindowProcessClientWidth, WindowProcessClientHeight;
__declspec(dllexport) volatile ULONGLONG WindowProcessHwnd;
__declspec(dllexport) volatile ULONGLONG WindowProcessReusedHwnd, WindowProcessMessageResult;
__declspec(dllexport) volatile DWORD WindowProcessNCCreateVetoCount, WindowProcessCreateVetoCount;
__declspec(dllexport) volatile DWORD WindowProcessVetoDestroyCount, WindowProcessVetoNCDestroyCount;
__declspec(dllexport) volatile DWORD WindowProcessSelfDestroyCount, WindowProcessStaleHandleChecks;
__declspec(dllexport) volatile DWORD WindowProcessPointerChecks, WindowProcessAtomicChecks;
__declspec(dllexport) volatile DWORD WindowProcessConformanceChecks, WindowProcessConformanceStage;
__declspec(dllexport) volatile DWORD WindowProcessLifecycleCallbackCount, WindowProcessLifecycleCallbackMask;
__declspec(dllexport) volatile DWORD WindowProcessQueueChecks, WindowProcessConformanceMessages;
__declspec(dllexport) volatile DWORD WindowProcessGdiStage, WindowProcessGdiError;
__declspec(dllexport) volatile DWORD WindowProcessGdiPatBltResult, WindowProcessGdiReleaseResult;
__declspec(dllexport) volatile ULONGLONG WindowProcessGdiDC;

static const WCHAR window_class[] = L"OriginalWineWindowProcess";
static const WCHAR lifecycle_class[] = L"OriginalWineWindowConformance";
static const WCHAR window_title[] = L"Original Wine interpreted window";
enum { WINDOW_NORMAL, WINDOW_VETO_NCCREATE, WINDOW_VETO_CREATE, WINDOW_DESTROY_SELF };
struct window_context
{
    DWORD mode, nccreate, create, destroy, ncdestroy;
    HWND hwnd;
};
static struct window_context contexts[4] = {
    { WINDOW_NORMAL, 0, 0, 0, 0, NULL },
    { WINDOW_VETO_NCCREATE, 0, 0, 0, 0, NULL },
    { WINDOW_VETO_CREATE, 0, 0, 0, 0, NULL },
    { WINDOW_DESTROY_SELF, 0, 0, 0, 0, NULL }
};
static WNDCLASSW window_definition;
#define WINDOW_MESSAGE (WM_APP + 0x41)
#define WINDOW_MESSAGE_WPARAM ((WPARAM)0xfedcba9876541234ULL)
#define WINDOW_MESSAGE_LPARAM ((LPARAM)0x8765432100005678ULL)
#define WINDOW_MESSAGE_RESULT ((LRESULT)0xf123456789ab2345ULL)

struct client_menu_names { void *nameA, *nameW, *nameUS; };
_Static_assert(sizeof(WNDCLASSEXW) == 80 && sizeof(CREATESTRUCTW) == 80 && sizeof(MSG) == 48,
               "The lifecycle fixture requires pinned Win64 USER structure layouts");
_Static_assert(sizeof(UNICODE_STRING) == 16 && sizeof(struct client_menu_names) == 24,
               "The direct original-win32u calls require pinned Win64 layouts");
typedef ATOM (WINAPI *class_info_proc)(HINSTANCE, UNICODE_STRING *, WNDCLASSEXW *,
                                     struct client_menu_names *, BOOL);
typedef LRESULT (WINAPI *message_call_proc)(HWND, UINT, WPARAM, LPARAM, void *, DWORD, BOOL);

static void fill_bytes(void *memory, SIZE_T count, unsigned char value)
{
    volatile unsigned char *bytes = memory;
    SIZE_T i;
    for (i = 0; i < count; i++) bytes[i] = value;
}

static BOOL bytes_equal(const void *memory, SIZE_T count, unsigned char value)
{
    const volatile unsigned char *bytes = memory;
    SIZE_T i;
    for (i = 0; i < count; i++) if (bytes[i] != value) return FALSE;
    return TRUE;
}

static BOOL string_equal(const WCHAR *actual, const WCHAR *expected)
{
    unsigned i;
    if (!actual) return FALSE;
    for (i = 0; i < 128; i++)
    {
        if (actual[i] != expected[i]) return FALSE;
        if (!expected[i]) return TRUE;
    }
    return FALSE;
}

static HWND create_window(HINSTANCE instance, struct window_context *context)
{
    return CreateWindowExW(0, window_definition.lpszClassName, window_title, WS_OVERLAPPEDWINDOW,
                           32, 32, 320, 180, NULL, NULL, instance, context);
}

static DWORD fail(DWORD fallback)
{
    DWORD error = GetLastError();
    WindowProcessError = error ? error : fallback;
    WindowProcessErrorStage = WindowProcessConformanceStage ? 100 + WindowProcessConformanceStage : WindowProcessStage;
    return WindowProcessStage;
}

static LRESULT window_proc_common(HWND hwnd, UINT message, WPARAM wparam, LPARAM lparam, BOOL primary)
{
    struct window_context *context = NULL;
    volatile DWORD *mask = primary ? &WindowProcessCallbackMask : &WindowProcessLifecycleCallbackMask;
    unsigned i;
    if (primary) WindowProcessCallbackCount++;
    else WindowProcessLifecycleCallbackCount++;
    for (i = 0; i < 4; i++) if (contexts[i].hwnd == hwnd) context = &contexts[i];
    switch (message)
    {
    case WM_NCCREATE:
    {
        const CREATESTRUCTW *create = (const CREATESTRUCTW *)lparam;
        *mask |= 1;
        context = NULL;
        if (create) for (i = 0; i < 4; i++)
            if (create->lpCreateParams == &contexts[i]) context = &contexts[i];
        if (!context || create->hInstance != window_definition.hInstance || create->hwndParent ||
            create->hMenu || create->x != 32 || create->y != 32 || create->cx != 320 ||
            create->cy != 180 || create->style != WS_OVERLAPPEDWINDOW || create->dwExStyle ||
            !string_equal(create->lpszName, window_title) ||
            !string_equal(create->lpszClass, window_definition.lpszClassName))
        {
            WindowProcessCallbackErrors++;
            return FALSE;
        }
        context->hwnd = hwnd;
        context->nccreate++;
        if (context->mode == WINDOW_VETO_NCCREATE)
        {
            WindowProcessNCCreateVetoCount++;
            return FALSE;
        }
        if (context->mode == WINDOW_DESTROY_SELF)
        {
            if (!DestroyWindow(hwnd)) WindowProcessCallbackErrors++;
            WindowProcessSelfDestroyCount++;
            return TRUE;
        }
        break;
    }
    case WM_CREATE:
        *mask |= 2;
        if (!context || !lparam || ((const CREATESTRUCTW *)lparam)->lpCreateParams != context)
        {
            WindowProcessCallbackErrors++;
            return -1;
        }
        context->create++;
        if (context->mode == WINDOW_VETO_CREATE)
        {
            WindowProcessCreateVetoCount++;
            return -1;
        }
        if (context->mode == WINDOW_VETO_NCCREATE || context->mode == WINDOW_DESTROY_SELF)
            WindowProcessCallbackErrors++;
        return 0;
    case WINDOW_MESSAGE:
        *mask |= 4;
        if (wparam != WINDOW_MESSAGE_WPARAM || lparam != WINDOW_MESSAGE_LPARAM)
        {
            WindowProcessCallbackErrors++;
            return 0;
        }
        return WINDOW_MESSAGE_RESULT;
    case WM_DESTROY:
        *mask |= 8;
        if (!context) WindowProcessCallbackErrors++;
        else
        {
            context->destroy++;
            if (context->mode == WINDOW_VETO_NCCREATE || context->mode == WINDOW_VETO_CREATE)
                WindowProcessVetoDestroyCount++;
        }
        return 0;
    case WM_NCDESTROY:
        *mask |= 16;
        if (!context) WindowProcessCallbackErrors++;
        else
        {
            context->ncdestroy++;
            if (context->mode == WINDOW_VETO_NCCREATE || context->mode == WINDOW_VETO_CREATE)
                WindowProcessVetoNCDestroyCount++;
        }
        break;
    }
    return DefWindowProcW(hwnd, message, wparam, lparam);
}

static LRESULT CALLBACK window_proc(HWND hwnd, UINT message, WPARAM wparam, LPARAM lparam)
{
    return window_proc_common(hwnd, message, wparam, lparam, TRUE);
}

static LRESULT CALLBACK lifecycle_proc(HWND hwnd, UINT message, WPARAM wparam, LPARAM lparam)
{
    return window_proc_common(hwnd, message, wparam, lparam, FALSE);
}

DWORD WINAPI WindowProcessMain(void *peb)
{
    HWND hwnd;
    HINSTANCE instance;
    RECT client;
    MSG message;
    DWORD dispatched = 0;
    ATOM first_atom;
    HMODULE win32u;
    class_info_proc class_info;
    message_call_proc message_call;
    HWND stale, replacement;
    unsigned char *guard;
    DWORD old_protection;
    WNDCLASSEXW definition;
    UNICODE_STRING class_name;
    struct client_menu_names menu_names;

    WindowProcessStage = 1;
    SetLastError(0);
    if (peb != NtCurrentTeb()->Peb || !(instance = GetModuleHandleW(NULL)))
        return fail(ERROR_INVALID_DATA);
    WindowProcessChecks |= 1;

    WindowProcessStage = 2;
    SetLastError(0);
    WindowProcessScreenWidth = GetSystemMetrics(SM_CXSCREEN);
    WindowProcessScreenHeight = GetSystemMetrics(SM_CYSCREEN);
    if (WindowProcessScreenWidth <= 0 || WindowProcessScreenWidth > 16384 ||
        WindowProcessScreenHeight <= 0 || WindowProcessScreenHeight > 16384)
        return fail(ERROR_INVALID_DATA);
    WindowProcessChecks |= 2;

    WindowProcessStage = 3;
    window_definition.lpfnWndProc = window_proc;
    window_definition.hInstance = instance;
    window_definition.lpszClassName = window_class;
    SetLastError(0);
    if (!(first_atom = RegisterClassW(&window_definition))) return fail(ERROR_INVALID_DATA);
    WindowProcessChecks |= 4;

    WindowProcessStage = 4;
    SetLastError(0);
    hwnd = create_window(instance, &contexts[WINDOW_NORMAL]);
    WindowProcessHwnd = (ULONGLONG)(ULONG_PTR)hwnd;
    if (!hwnd || (WindowProcessCallbackMask & 3) != 3 || WindowProcessCallbackErrors)
        return fail(ERROR_INVALID_DATA);
    WindowProcessChecks |= 8;

    WindowProcessStage = 5;
    SetLastError(0);
    WindowProcessMessageResult = (ULONGLONG)SendMessageW(hwnd, WINDOW_MESSAGE,
                                                      WINDOW_MESSAGE_WPARAM, WINDOW_MESSAGE_LPARAM);
    if ((LRESULT)WindowProcessMessageResult != WINDOW_MESSAGE_RESULT ||
        !(WindowProcessCallbackMask & 4) || WindowProcessCallbackErrors)
        return fail(ERROR_INVALID_DATA);
    WindowProcessChecks |= 16;

    WindowProcessStage = 6;
    SetLastError(0);
    if (!GetClientRect(hwnd, &client)) return fail(ERROR_INVALID_DATA);
    WindowProcessClientWidth = client.right - client.left;
    WindowProcessClientHeight = client.bottom - client.top;
    if (WindowProcessClientWidth <= 0 || WindowProcessClientHeight <= 0)
        return fail(ERROR_INVALID_DATA);
    WindowProcessChecks |= 32;

    WindowProcessStage = 7;
    /* ShowWindow returns previous visibility; zero is valid here. */
    ShowWindow(hwnd, SW_SHOWNORMAL);
    SetLastError(0);
    if (!UpdateWindow(hwnd)) return fail(ERROR_INVALID_DATA);
    while (dispatched < 32 && PeekMessageW(&message, NULL, 0, 0, PM_REMOVE))
    {
        TranslateMessage(&message);
        DispatchMessageW(&message);
        WindowProcessMessages = ++dispatched;
    }
    if (WindowProcessCallbackErrors) return fail(ERROR_INVALID_DATA);
    WindowProcessChecks |= 64;

    WindowProcessStage = 8;
    SetLastError(0);
    if (!DestroyWindow(hwnd) || (WindowProcessCallbackMask & 24) != 24 || WindowProcessCallbackErrors)
        return fail(ERROR_INVALID_DATA);
    WindowProcessChecks |= 128;

    WindowProcessStage = 9;
    SetLastError(0);
    if (!UnregisterClassW(window_class, instance)) return fail(ERROR_INVALID_DATA);
    WindowProcessChecks |= 256;

    WindowProcessStage = 10;
    WindowProcessConformanceStage = 1;
    window_definition.lpfnWndProc = lifecycle_proc;
    window_definition.lpszClassName = lifecycle_class;
    SetLastError(0);
    if (!RegisterClassW(&window_definition)) return fail(ERROR_INVALID_DATA);
    /* A new registration is live; the old atom must no longer resolve. */
    fill_bytes(&definition, sizeof(definition), 0xa5);
    SetLastError(0);
    if (GetClassInfoExW(instance, (const WCHAR *)(ULONG_PTR)first_atom, &definition))
        return fail(ERROR_INVALID_DATA);
    WindowProcessConformanceChecks |= 1;

    WindowProcessConformanceStage = 2;
    SetLastError(0);
    if (create_window(instance, &contexts[WINDOW_VETO_NCCREATE]) ||
        contexts[WINDOW_VETO_NCCREATE].nccreate != 1 || contexts[WINDOW_VETO_NCCREATE].create ||
        contexts[WINDOW_VETO_NCCREATE].destroy || contexts[WINDOW_VETO_NCCREATE].ncdestroy != 1 ||
        IsWindow(contexts[WINDOW_VETO_NCCREATE].hwnd) || WindowProcessCallbackErrors)
        return fail(ERROR_INVALID_DATA);
    WindowProcessConformanceChecks |= 2;

    WindowProcessConformanceStage = 3;
    SetLastError(0);
    if (create_window(instance, &contexts[WINDOW_VETO_CREATE]) ||
        contexts[WINDOW_VETO_CREATE].nccreate != 1 || contexts[WINDOW_VETO_CREATE].create != 1 ||
        contexts[WINDOW_VETO_CREATE].destroy || contexts[WINDOW_VETO_CREATE].ncdestroy != 1 ||
        IsWindow(contexts[WINDOW_VETO_CREATE].hwnd) || WindowProcessCallbackErrors)
        return fail(ERROR_INVALID_DATA);
    WindowProcessConformanceChecks |= 4;

    WindowProcessConformanceStage = 4;
    SetLastError(0);
    if (create_window(instance, &contexts[WINDOW_DESTROY_SELF]) ||
        contexts[WINDOW_DESTROY_SELF].nccreate != 1 || contexts[WINDOW_DESTROY_SELF].create ||
        contexts[WINDOW_DESTROY_SELF].destroy != 1 || contexts[WINDOW_DESTROY_SELF].ncdestroy != 1 ||
        IsWindow(contexts[WINDOW_DESTROY_SELF].hwnd) || WindowProcessCallbackErrors)
        return fail(ERROR_INVALID_DATA);
    WindowProcessConformanceChecks |= 8;

    WindowProcessConformanceStage = 5;
    SetLastError(0);
    if (!(stale = create_window(instance, &contexts[WINDOW_NORMAL])) || !DestroyWindow(stale) ||
        !(replacement = create_window(instance, &contexts[WINDOW_NORMAL])) || replacement == stale)
        return fail(ERROR_INVALID_DATA);
    WindowProcessReusedHwnd = (ULONGLONG)(ULONG_PTR)replacement;
    if (IsWindow(stale) || !IsWindow(replacement)) return fail(ERROR_INVALID_DATA);
    WindowProcessStaleHandleChecks++;
    fill_bytes(&client, sizeof(client), 0xa5);
    SetLastError(0);
    if (GetClientRect(stale, &client) || GetLastError() != ERROR_INVALID_WINDOW_HANDLE ||
        !bytes_equal(&client, sizeof(client), 0xa5)) return fail(ERROR_INVALID_DATA);
    WindowProcessStaleHandleChecks++;
    SetLastError(0);
    if (DestroyWindow(stale) || GetLastError() != ERROR_INVALID_WINDOW_HANDLE || !IsWindow(replacement))
        return fail(ERROR_INVALID_DATA);
    WindowProcessStaleHandleChecks++;
    WindowProcessConformanceChecks |= 16;

    WindowProcessConformanceStage = 6;
    win32u = GetModuleHandleW(L"win32u.dll");
    class_info = (class_info_proc)GetProcAddress(win32u, "NtUserGetClassInfoEx");
    message_call = (message_call_proc)GetProcAddress(win32u, "NtUserMessageCall");
    if (!class_info || !message_call) return fail(ERROR_PROC_NOT_FOUND);
    SetLastError(0);
    if (message_call(replacement, WINDOW_MESSAGE, WINDOW_MESSAGE_WPARAM, WINDOW_MESSAGE_LPARAM,
                     NULL, 0x02b1, FALSE) != WINDOW_MESSAGE_RESULT || WindowProcessCallbackErrors)
        return fail(ERROR_INVALID_DATA);
    WindowProcessConformanceChecks |= 32;

    WindowProcessConformanceStage = 7;
    guard = VirtualAlloc(NULL, 8192, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    if (!guard || !VirtualProtect(guard + 4096, 4096, PAGE_READONLY, &old_protection))
        return fail(ERROR_INVALID_DATA);
    fill_bytes(guard + 4096 - 8, 8, 0xa5);
    SetLastError(0);
    if (GetClientRect(replacement, (RECT *)(guard + 4096 - 8)) || GetLastError() != ERROR_NOACCESS ||
        !bytes_equal(guard + 4096 - 8, 8, 0xa5)) return fail(ERROR_INVALID_DATA);
    WindowProcessPointerChecks++;
    SetLastError(0);
    if (GetWindowRect(replacement, (RECT *)(ULONG_PTR)1) || GetLastError() != ERROR_NOACCESS)
        return fail(ERROR_INVALID_DATA);
    WindowProcessPointerChecks++;
    WindowProcessConformanceChecks |= 64;

    WindowProcessConformanceStage = 8;
    class_name.Length = sizeof(lifecycle_class) - sizeof(WCHAR);
    class_name.MaximumLength = sizeof(lifecycle_class);
    class_name.Buffer = (WCHAR *)lifecycle_class;
    fill_bytes(&definition, sizeof(definition), 0xa5);
    fill_bytes(guard + 4096 - 8, 8, 0xa5);
    SetLastError(0);
    if (class_info(instance, &class_name, &definition,
                   (struct client_menu_names *)(guard + 4096 - 8), FALSE) ||
        GetLastError() != ERROR_NOACCESS || !bytes_equal(&definition, sizeof(definition), 0xa5) ||
        !bytes_equal(guard + 4096 - 8, 8, 0xa5)) return fail(ERROR_INVALID_DATA);
    WindowProcessAtomicChecks++;
    fill_bytes(&menu_names, sizeof(menu_names), 0xa5);
    SetLastError(0);
    if (class_info(instance, &class_name, (WNDCLASSEXW *)(guard + 4096 - 8), &menu_names, FALSE) ||
        GetLastError() != ERROR_NOACCESS || !bytes_equal(&menu_names, sizeof(menu_names), 0xa5) ||
        !bytes_equal(guard + 4096 - 8, 8, 0xa5)) return fail(ERROR_INVALID_DATA);
    WindowProcessAtomicChecks++;
    WindowProcessConformanceChecks |= 128;

    WindowProcessConformanceStage = 9;
    {
        DWORD before = WindowProcessLifecycleCallbackCount;
        SetLastError(0);
        if (message_call(replacement, WINDOW_MESSAGE, WINDOW_MESSAGE_WPARAM, WINDOW_MESSAGE_LPARAM,
                         guard + 4096 - 8, 0x02b1, FALSE) || GetLastError() != ERROR_NOACCESS ||
            !bytes_equal(guard + 4096 - 8, 8, 0xa5) || WindowProcessLifecycleCallbackCount != before)
            return fail(ERROR_INVALID_DATA);
        WindowProcessAtomicChecks++;
    }
    WindowProcessConformanceChecks |= 256;

    WindowProcessConformanceStage = 10;
    SetLastError(0);
    if (!PostMessageW(replacement, WINDOW_MESSAGE, WINDOW_MESSAGE_WPARAM, WINDOW_MESSAGE_LPARAM))
        return fail(ERROR_INVALID_DATA);
    fill_bytes(&message, sizeof(message), 0xa5);
    if (PeekMessageW(&message, replacement, WINDOW_MESSAGE + 1, WINDOW_MESSAGE + 1, PM_REMOVE) ||
        !bytes_equal(&message, sizeof(message), 0xa5)) return fail(ERROR_INVALID_DATA);
    WindowProcessQueueChecks++;
    if (!PeekMessageW(&message, replacement, WINDOW_MESSAGE, WINDOW_MESSAGE, PM_NOREMOVE) ||
        message.hwnd != replacement || message.message != WINDOW_MESSAGE ||
        message.wParam != WINDOW_MESSAGE_WPARAM || message.lParam != WINDOW_MESSAGE_LPARAM)
        return fail(ERROR_INVALID_DATA);
    WindowProcessQueueChecks++;
    if (!PeekMessageW(&message, replacement, WINDOW_MESSAGE, WINDOW_MESSAGE, PM_NOREMOVE))
        return fail(ERROR_INVALID_DATA);
    WindowProcessQueueChecks++;
    SetLastError(0);
    if (PeekMessageW((MSG *)(guard + 4096 - 8), replacement, WINDOW_MESSAGE, WINDOW_MESSAGE, PM_REMOVE) ||
        GetLastError() != ERROR_NOACCESS || !bytes_equal(guard + 4096 - 8, 8, 0xa5))
        return fail(ERROR_INVALID_DATA);
    WindowProcessQueueChecks++;
    WindowProcessAtomicChecks++;
    if (!PeekMessageW(&message, replacement, WINDOW_MESSAGE, WINDOW_MESSAGE, PM_REMOVE) ||
        message.wParam != WINDOW_MESSAGE_WPARAM || message.lParam != WINDOW_MESSAGE_LPARAM)
        return fail(ERROR_INVALID_DATA);
    WindowProcessQueueChecks++;
    TranslateMessage(&message);
    if (DispatchMessageW(&message) != WINDOW_MESSAGE_RESULT || WindowProcessCallbackErrors)
        return fail(ERROR_INVALID_DATA);
    WindowProcessConformanceMessages++;
    fill_bytes(&message, sizeof(message), 0xa5);
    if (PeekMessageW(&message, replacement, WINDOW_MESSAGE, WINDOW_MESSAGE, PM_REMOVE) ||
        !bytes_equal(&message, sizeof(message), 0xa5)) return fail(ERROR_INVALID_DATA);
    WindowProcessQueueChecks++;
    WindowProcessConformanceChecks |= 512;

    WindowProcessConformanceStage = 11;
    SetLastError(0);
    if (!VirtualFree(guard, 0, MEM_RELEASE) || !DestroyWindow(replacement) ||
        !UnregisterClassW(lifecycle_class, instance) || WindowProcessCallbackErrors)
        return fail(ERROR_INVALID_DATA);
    WindowProcessConformanceChecks |= 1024;
    WindowProcessConformanceStage = 12;
    return 0;
}

/* Separate diagnostic executable: these are real GDI calls. A headless USER
 * lifecycle pass cannot qualify painting or display by their return values. */
DWORD WINAPI WindowProcessGdiMain(void *peb)
{
    HINSTANCE instance;
    HWND hwnd;
    HDC dc;
    WindowProcessGdiStage = 1;
    if (peb != NtCurrentTeb()->Peb || !(instance = GetModuleHandleW(NULL))) return 1;
    window_definition.lpfnWndProc = window_proc;
    window_definition.hInstance = instance;
    window_definition.lpszClassName = window_class;
    if (!RegisterClassW(&window_definition)) return 1;
    WindowProcessGdiStage = 2;
    if (!(hwnd = create_window(instance, &contexts[WINDOW_NORMAL]))) return 2;
    WindowProcessGdiStage = 3;
    SetLastError(0);
    dc = GetDC(hwnd);
    WindowProcessGdiDC = (ULONGLONG)(ULONG_PTR)dc;
    WindowProcessGdiError = GetLastError();
    if (!dc) return 3;
    WindowProcessGdiStage = 4;
    SetLastError(0);
    WindowProcessGdiPatBltResult = PatBlt(dc, 0, 0, 16, 16, BLACKNESS);
    WindowProcessGdiError = GetLastError();
    WindowProcessGdiStage = 5;
    WindowProcessGdiReleaseResult = ReleaseDC(hwnd, dc);
    DestroyWindow(hwnd);
    UnregisterClassW(window_class, instance);
    WindowProcessGdiStage = 6;
    /* No displayed pixel witness exists in this diagnostic. */
    return ERROR_CALL_NOT_IMPLEMENTED;
}

// Original Windows GUI/GDI conformance workload. No game assets.
// Build with a legitimate Windows SDK or MinGW-w64; see Docs/TEST-LADDER.md.
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <stdio.h>

static unsigned frames;
static BOOL failed;
static ULONGLONG started;
static LRESULT CALLBACK window_proc(HWND window, UINT message, WPARAM wp, LPARAM lp) {
    switch (message) {
    case WM_CREATE:
        started = GetTickCount64();
        if (!SetTimer(window, 1, 16, NULL)) { failed = TRUE; DestroyWindow(window); }
        return 0;
    case WM_TIMER:
        if (!InvalidateRect(window, NULL, FALSE)) { failed = TRUE; DestroyWindow(window); }
        return 0;
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(window, &ps);
        RECT background; GetClientRect(window, &background);
        HBRUSH black = CreateSolidBrush(RGB(0, 0, 0));
        HBRUSH green = CreateSolidBrush(RGB(0, 255, 0));
        RECT square = {20 + (LONG)(frames % 100), 20, 60 + (LONG)(frames % 100), 60};
        if (!dc || !black || !green || !FillRect(dc, &background, black) || !FillRect(dc, &square, green)) failed = TRUE;
        DeleteObject(black); DeleteObject(green);
        EndPaint(window, &ps);
        ++frames;
        if (failed || frames >= 120) DestroyWindow(window);
        return 0;
    }
    case WM_DESTROY:
        KillTimer(window, 1); PostQuitMessage(failed || frames < 120 ? 1 : 0); return 0;
    default: return DefWindowProcW(window, message, wp, lp);
    }
}
int main(void) {
    HINSTANCE instance = GetModuleHandleW(NULL);
    WNDCLASSW wc = {0}; wc.lpfnWndProc = window_proc; wc.hInstance = instance; wc.lpszClassName = L"PCRuntimeConformance";
    if (!RegisterClassW(&wc)) { fprintf(stderr, "RegisterClassW error=%lu\n", GetLastError()); return 2; }
    HWND window = CreateWindowExW(0, wc.lpszClassName, L"Windows local graphics conformance", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
        CW_USEDEFAULT, CW_USEDEFAULT, 320, 240, NULL, NULL, instance, NULL);
    if (!window) { fprintf(stderr, "CreateWindowExW error=%lu\n", GetLastError()); return 3; }
    MSG msg; BOOL result;
    while ((result = GetMessageW(&msg, NULL, 0, 0)) > 0) { TranslateMessage(&msg); DispatchMessageW(&msg); }
    if (result < 0) { fprintf(stderr, "GetMessageW error=%lu\n", GetLastError()); return 4; }
    printf("{\"workload\":\"window-gdi\",\"paintCount\":%u,\"elapsedMilliseconds\":%llu,\"exitCode\":%llu}\n",
           frames, GetTickCount64() - started, (unsigned long long)msg.wParam);
    // A screenshot/observation is also required; a successful API result alone is insufficient.
    return (int)msg.wParam;
}

// SPDX-License-Identifier: MIT
// An original, ordinary Win64 executable. It imports real Windows APIs and
// has no emulator-specific import or knowledge of the native host.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#define WIDTH 160
#define HEIGHT 90
static unsigned pixels[WIDTH * HEIGHT];
static int paddle = 66, ball_x = 40, ball_y = 30, dx = 2, dy = 1;
static int left_down, right_down;
static unsigned frame_count, handled_keys;
static LRESULT CALLBACK window_proc(HWND window, UINT message, WPARAM key, LPARAM data) {
    if (message == WM_NCCREATE) return TRUE;
    if (message == WM_KEYDOWN || message == WM_KEYUP) {
        if (key == VK_LEFT) left_down = message == WM_KEYDOWN;
        if (key == VK_RIGHT) right_down = message == WM_KEYDOWN;
        ++handled_keys;
        if (key == VK_ESCAPE && message == WM_KEYDOWN) PostQuitMessage(0);
        return 0;
    }
    if (message == WM_DESTROY) { PostQuitMessage(0); return 0; }
    return DefWindowProcW(window, message, key, data);
}
// This genuine pointer relocation is also exercised at multiple image bases.
static WNDPROC volatile registered_proc = window_proc;
static void rectangle(int x, int y, int w, int h, unsigned color) {
    for (int j = y; j < y+h; ++j)
        for (int i = x; i < x+w; ++i)
            if (i >= 0 && j >= 0 && i < WIDTH && j < HEIGHT) pixels[j*WIDTH+i] = color;
}
static void draw_frame(void) {
    for (unsigned i=0; i<WIDTH*HEIGHT; ++i) pixels[i] = 0xff101b2b;
    rectangle(0, 0, WIDTH, 3, 0xff7cd4de);
    rectangle(0, 0, 3, HEIGHT, 0xff7cd4de);
    rectangle(WIDTH-3, 0, 3, HEIGHT, 0xff7cd4de);
    rectangle(paddle, HEIGHT-10, 28, 4, 0xff65eeac);
    rectangle(ball_x, ball_y, 4, 4, 0xffffdb6e);
    rectangle(6, 6, (int)(frame_count % 70)+1, 2, 0xff61b4ff);
    rectangle(6, 11, (int)(handled_keys % 70)+1, 2, 0xffec82ba);
}
void WINAPI windows_game_entry(void) {
    LARGE_INTEGER frequency, before, after;
    DWORD written = 0;
    const char started[] = "INDEPENDENT_WINDOWS_GAME_STARTED\n";
    if (!QueryPerformanceFrequency(&frequency) || frequency.QuadPart <= 0 ||
        !QueryPerformanceCounter(&before)) ExitProcess(10);
    HANDLE output = GetStdHandle(STD_OUTPUT_HANDLE);
    if (!WriteFile(output, started, sizeof(started)-1, &written, 0) ||
        written != sizeof(started)-1) ExitProcess(11);
    WNDCLASSEXW cls = {0};
    cls.cbSize = sizeof(cls);
    cls.hInstance = GetModuleHandleW(0);
    cls.lpfnWndProc = registered_proc;
    cls.lpszClassName = L"IndependentWindowsGame";
    if (!RegisterClassExW(&cls)) ExitProcess(12);
    HWND window = CreateWindowExW(0, cls.lpszClassName, L"Independent Windows Game",
        WS_POPUP, 0, 0, WIDTH, HEIGHT, 0, 0, cls.hInstance, 0);
    if (!window) ExitProcess(13);
    ShowWindow(window, SW_SHOW);
    if (!UpdateWindow(window)) ExitProcess(14);
    RECT rect;
    if (!GetClientRect(window, &rect) || rect.right != WIDTH || rect.bottom != HEIGHT)
        ExitProcess(15);
    HDC dc = GetDC(window);
    BITMAPINFO bitmap = {0};
    bitmap.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bitmap.bmiHeader.biWidth = WIDTH;
    bitmap.bmiHeader.biHeight = -HEIGHT;
    bitmap.bmiHeader.biPlanes = 1;
    bitmap.bmiHeader.biBitCount = 32;
    bitmap.bmiHeader.biCompression = BI_RGB;
    // The finite duration keeps automated qualification bounded. Input and
    // gameplay are real; no API knows the desired frame or exit result.
    ULONGLONG until = GetTickCount64() + 3000;
    for (;;) {
        MSG msg;
        while (PeekMessageW(&msg, 0, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) goto finished;
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
        if (left_down && paddle > 4) paddle -= 3;
        if (right_down && paddle < WIDTH-32) paddle += 3;
        ball_x += dx; ball_y += dy;
        if (ball_x < 4 || ball_x > WIDTH-8) dx = -dx;
        if (ball_y < 4 || ball_y > HEIGHT-16) dy = -dy;
        draw_frame();
        if (SetDIBitsToDevice(dc, 0, 0, WIDTH, HEIGHT, 0, 0, 0, HEIGHT,
                pixels, &bitmap, DIB_RGB_COLORS) != HEIGHT) ExitProcess(16);
        ++frame_count;
        if (GetTickCount64() >= until) break;
        Sleep(16);
    }
finished:
    if (!ReleaseDC(window, dc)) ExitProcess(17);
    if (!QueryPerformanceCounter(&after) || after.QuadPart < before.QuadPart) ExitProcess(18);
    const char done[] = "INDEPENDENT_WINDOWS_GAME_FINISHED\n";
    if (!WriteFile(output, done, sizeof(done)-1, &written, 0)) ExitProcess(19);
    ExitProcess(0);
}

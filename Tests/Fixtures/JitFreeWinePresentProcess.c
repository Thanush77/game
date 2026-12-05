/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Ordinary Win64 window + Direct3D 11 presentation workload. Not a game.
 * Opens a 640x480 window, creates a flip-model swap chain on it, draws three
 * independent paths every frame and presents with vsync:
 *   clear   - ClearRenderTargetView only (top band, y 0..119)
 *   colour  - vertex buffer + input layout + VS + dynamic constant buffer + PS
 *             (left half, y 120..479)
 *   texture - same geometry + immutable 4x4 texture + SRV + point sampler + PS
 *             (right half, y 120..479)
 * Frames 0 and last are read back before Present and probed at fixed pixels
 * with exact colours, so a stale frame or a dropped constant-buffer update
 * fails. A failure in the colour or texture path is recorded and skipped, so
 * clear+Present is still exercised whenever device, swap chain and RTV exist.
 * After the frames, an ID3D11Fence + Win32 event exercises DXMT's shared-event
 * listener thread (the only D3D11 path through it): value already reached,
 * signalled then registered, and registered then signalled. Device release
 * then destroys the listener and joins its thread; PresentProcessCleanupStep
 * shows where a hang stopped.
 * Exported data keeps the last completed stage even if execution faults.
 *
 * Shader bytecode is copied unchanged from Wine dlls/d3d11/tests/d3d11.c
 * (LGPL-2.1-or-later); the HLSL source sits beside each array.
 */
#define COBJMACROS
#include "windows.h"
#include "d3d11_4.h"
#include "dxgi.h"

_Static_assert(sizeof(void *) == 8, "The fixture requires the Windows AMD64 data model");

enum { WIDTH = 640, HEIGHT = 480, BAND = 120, PROBES = 6, FENCE_CASES = 3, FENCE_TIMEOUT_MS = 5000 };

enum stage
{
    STAGE_CLASS = 1, STAGE_WINDOW, STAGE_DXGI, STAGE_D3D11, STAGE_FACTORY, STAGE_ADAPTER,
    STAGE_DEVICE, STAGE_SWAPCHAIN, STAGE_RTV, STAGE_STAGING, STAGE_GEOMETRY, STAGE_COLOUR,
    STAGE_TEXTURE, STAGE_RASTERIZER, STAGE_FIRST_FRAME_ENCODED, STAGE_FIRST_READBACK,
    STAGE_FIRST_PRESENT, STAGE_ALL_PRESENTED, STAGE_LAST_READBACK, STAGE_FENCE_CREATED,
    STAGE_FENCE_EVENTS, STAGE_CLEANUP
};

/* Written before each step of teardown, so a hang (e.g. joining the listener
 * thread inside the final device release) is attributable. */
enum cleanup_step
{
    CLEANUP_STARTED = 1, CLEANUP_CHILDREN_RELEASED, CLEANUP_SWAPCHAIN_RELEASED,
    CLEANUP_DEVICE_RELEASE_CALLED, CLEANUP_DEVICE_RELEASED, CLEANUP_WINDOW_DESTROYED, CLEANUP_LIBRARIES_FREED
};

/* Bit n is set when stage n completed as intended (bit 0 unused). */
#define CHECK_BIT(stage) (1u << (stage))
#define REQUIRED_CHECKS (((1u << (STAGE_CLEANUP + 1)) - 1) & ~1u)

__declspec(dllexport) volatile DWORD PresentProcessStage, PresentProcessChecks;
__declspec(dllexport) volatile DWORD PresentProcessFailedStage, PresentProcessError;
__declspec(dllexport) volatile HRESULT PresentProcessHRESULT;
__declspec(dllexport) volatile HRESULT PresentProcessGeometryHRESULT, PresentProcessColourHRESULT;
__declspec(dllexport) volatile HRESULT PresentProcessTextureHRESULT, PresentProcessReadbackHRESULT;
__declspec(dllexport) volatile HRESULT PresentProcessFirstPresentHRESULT, PresentProcessLastNonOkPresentHRESULT;
__declspec(dllexport) volatile DWORD PresentProcessAdapterFallback, PresentProcessFeatureLevel;
__declspec(dllexport) volatile DWORD PresentProcessAdapterVendor, PresentProcessAdapterDevice;
__declspec(dllexport) volatile ULONGLONG PresentProcessAdapterVideoMemory, PresentProcessHwnd;
__declspec(dllexport) volatile LONG PresentProcessClientWidth, PresentProcessClientHeight;
/* The host may raise or lower this before the entry point runs. */
__declspec(dllexport) volatile DWORD PresentProcessFrameTarget = 120;
__declspec(dllexport) volatile DWORD PresentProcessFramesPresented, PresentProcessPresentFailures;
__declspec(dllexport) volatile DWORD PresentProcessColourMapFailures, PresentProcessMessages;
__declspec(dllexport) volatile DWORD PresentProcessPixels[2][PROBES], PresentProcessPixelMismatch[2];
__declspec(dllexport) volatile ULONGLONG PresentProcessStartupMicroseconds, PresentProcessLoopMicroseconds;
__declspec(dllexport) volatile DWORD PresentProcessMinPresentMicroseconds, PresentProcessMaxPresentMicroseconds;
__declspec(dllexport) volatile ULONG PresentProcessDeviceReferencesLeft;
/* Fence cases: 0 value already reached, 1 signalled then registered,
 * 2 registered then signalled. Wait results are WaitForSingleObject codes. */
__declspec(dllexport) volatile HRESULT PresentProcessFenceHRESULT;
#define WAIT_NOT_RUN 0xfffffffeu /* WAIT_OBJECT_0 is 0, so zero cannot mean "not run" */
__declspec(dllexport) volatile DWORD PresentProcessFenceWait[FENCE_CASES] = {WAIT_NOT_RUN, WAIT_NOT_RUN, WAIT_NOT_RUN};
__declspec(dllexport) volatile DWORD PresentProcessFenceEarlyWait = WAIT_NOT_RUN;
__declspec(dllexport) volatile ULONGLONG PresentProcessFenceWaitMicroseconds[FENCE_CASES];
__declspec(dllexport) volatile ULONGLONG PresentProcessFenceCompletedValue;
__declspec(dllexport) volatile DWORD PresentProcessCleanupStep;

/* -nostdlib: the compiler may still emit these for struct initialisation.
 * Volatile stores stop it from turning the loops back into calls. */
void *memset(void *dst, int value, SIZE_T count)
{
    volatile unsigned char *bytes = dst;
    while (count--) *bytes++ = (unsigned char)value;
    return dst;
}

void *memcpy(void *dst, const void *src, SIZE_T count)
{
    volatile unsigned char *out = dst;
    const unsigned char *in = src;
    while (count--) *out++ = *in++;
    return dst;
}

static const GUID iid_factory1 = {0x770aae78,0xf26f,0x4dba,{0xa8,0x29,0x25,0x3c,0x83,0xd1,0xb3,0x87}};
static const GUID iid_texture2d = {0x6f15aaf2,0xd208,0x4e89,{0x9a,0xb4,0x48,0x95,0x35,0xd3,0x4f,0x9c}};
static const GUID iid_device5 = {0x8ffde202,0xa0e7,0x45df,{0x9e,0x01,0xe8,0x37,0x80,0x1b,0x5e,0xa0}};
static const GUID iid_context4 = {0x917600da,0xf58c,0x4c33,{0x98,0xd8,0x3e,0x15,0xb3,0x90,0xfa,0x24}};
static const GUID iid_fence = {0xaffde9d1,0x1df7,0x4bb7,{0x8a,0x34,0x0f,0x46,0x25,0x1d,0xab,0x80}};

typedef HRESULT (WINAPI *factory_proc)(REFIID, void **);
typedef HRESULT (WINAPI *device_proc)(IDXGIAdapter *, D3D_DRIVER_TYPE, HMODULE, UINT,
    const D3D_FEATURE_LEVEL *, UINT, UINT, ID3D11Device **, D3D_FEATURE_LEVEL *, ID3D11DeviceContext **);

static const DWORD vs_code[] =
{
#if 0
    float4 main(float4 position : POSITION) : SV_POSITION
    {
        return position;
    }
#endif
    0x43425844, 0x4fb19b86, 0x955fa240, 0x1a630688, 0x24eb9db4, 0x00000001, 0x000001e0, 0x00000006,
    0x00000038, 0x00000084, 0x000000d0, 0x00000134, 0x00000178, 0x000001ac, 0x53414e58, 0x00000044,
    0x00000044, 0xfffe0200, 0x00000020, 0x00000024, 0x00240000, 0x00240000, 0x00240000, 0x00240000,
    0x00240000, 0xfffe0200, 0x0200001f, 0x80000005, 0x900f0000, 0x02000001, 0xc00f0000, 0x80e40000,
    0x0000ffff, 0x50414e58, 0x00000044, 0x00000044, 0xfffe0200, 0x00000020, 0x00000024, 0x00240000,
    0x00240000, 0x00240000, 0x00240000, 0x00240000, 0xfffe0200, 0x0200001f, 0x80000005, 0x900f0000,
    0x02000001, 0xc00f0000, 0x80e40000, 0x0000ffff, 0x396e6f41, 0x0000005c, 0x0000005c, 0xfffe0200,
    0x00000034, 0x00000028, 0x00240000, 0x00240000, 0x00240000, 0x00240000, 0x00240001, 0x00000000,
    0xfffe0200, 0x0200001f, 0x80000005, 0x900f0000, 0x04000004, 0xc0030000, 0x90ff0000, 0xa0e40000,
    0x90e40000, 0x02000001, 0xc00c0000, 0x90e40000, 0x0000ffff, 0x52444853, 0x0000003c, 0x00010040,
    0x0000000f, 0x0300005f, 0x001010f2, 0x00000000, 0x04000067, 0x001020f2, 0x00000000, 0x00000001,
    0x05000036, 0x001020f2, 0x00000000, 0x00101e46, 0x00000000, 0x0100003e, 0x4e475349, 0x0000002c,
    0x00000001, 0x00000008, 0x00000020, 0x00000000, 0x00000000, 0x00000003, 0x00000000, 0x00000f0f,
    0x49534f50, 0x4e4f4954, 0xababab00, 0x4e47534f, 0x0000002c, 0x00000001, 0x00000008, 0x00000020,
    0x00000000, 0x00000001, 0x00000003, 0x00000000, 0x0000000f, 0x505f5653, 0x5449534f, 0x004e4f49,
};

static const DWORD ps_colour_code[] =
{
#if 0
    float4 color;

    float4 main() : SV_TARGET
    {
        return color;
    }
#endif
    0x43425844, 0xe7ffb369, 0x72bb84ee, 0x6f684dcd, 0xd367d788, 0x00000001, 0x00000158, 0x00000005,
    0x00000034, 0x00000080, 0x000000cc, 0x00000114, 0x00000124, 0x53414e58, 0x00000044, 0x00000044,
    0xffff0200, 0x00000014, 0x00000030, 0x00240001, 0x00300000, 0x00300000, 0x00240000, 0x00300000,
    0x00000000, 0x00000001, 0x00000000, 0xffff0200, 0x02000001, 0x800f0800, 0xa0e40000, 0x0000ffff,
    0x396e6f41, 0x00000044, 0x00000044, 0xffff0200, 0x00000014, 0x00000030, 0x00240001, 0x00300000,
    0x00300000, 0x00240000, 0x00300000, 0x00000000, 0x00000001, 0x00000000, 0xffff0200, 0x02000001,
    0x800f0800, 0xa0e40000, 0x0000ffff, 0x52444853, 0x00000040, 0x00000040, 0x00000010, 0x04000059,
    0x00208e46, 0x00000000, 0x00000001, 0x03000065, 0x001020f2, 0x00000000, 0x06000036, 0x001020f2,
    0x00000000, 0x00208e46, 0x00000000, 0x00000000, 0x0100003e, 0x4e475349, 0x00000008, 0x00000000,
    0x00000008, 0x4e47534f, 0x0000002c, 0x00000001, 0x00000008, 0x00000020, 0x00000000, 0x00000000,
    0x00000003, 0x00000000, 0x0000000f, 0x545f5653, 0x45475241, 0xabab0054,
};

static const DWORD ps_texture_code[] =
{
#if 0
    Texture2D t;
    SamplerState s;

    float4 main(float4 position : SV_POSITION) : SV_Target
    {
        float2 p;

        p.x = position.x / 640.0f;
        p.y = position.y / 480.0f;
        return t.Sample(s, p);
    }
#endif
    0x43425844, 0x1ce9b612, 0xc8176faa, 0xd37844af, 0xdb515605, 0x00000001, 0x00000134, 0x00000003,
    0x0000002c, 0x00000060, 0x00000094, 0x4e475349, 0x0000002c, 0x00000001, 0x00000008, 0x00000020,
    0x00000000, 0x00000001, 0x00000003, 0x00000000, 0x0000030f, 0x505f5653, 0x5449534f, 0x004e4f49,
    0x4e47534f, 0x0000002c, 0x00000001, 0x00000008, 0x00000020, 0x00000000, 0x00000000, 0x00000003,
    0x00000000, 0x0000000f, 0x545f5653, 0x65677261, 0xabab0074, 0x52444853, 0x00000098, 0x00000040,
    0x00000026, 0x0300005a, 0x00106000, 0x00000000, 0x04001858, 0x00107000, 0x00000000, 0x00005555,
    0x04002064, 0x00101032, 0x00000000, 0x00000001, 0x03000065, 0x001020f2, 0x00000000, 0x02000068,
    0x00000001, 0x0a000038, 0x00100032, 0x00000000, 0x00101046, 0x00000000, 0x00004002, 0x3acccccd,
    0x3b088889, 0x00000000, 0x00000000, 0x09000045, 0x001020f2, 0x00000000, 0x00100046, 0x00000000,
    0x00107e46, 0x00000000, 0x00106000, 0x00000000, 0x0100003e,
};

/* R8G8B8A8_UNORM texels; each DWORD reads back as R | G<<8 | B<<16 | A<<24. */
static const DWORD texture_data[] =
{
    0xffffffff, 0xff000000, 0xffffffff, 0xff000000,
    0xff00ff00, 0xff0000ff, 0xff00ffff, 0x00000000,
    0xffffff00, 0xffff0000, 0xffff00ff, 0x00000000,
    0xff000000, 0xff7f7f7f, 0xffffffff, 0x00000000,
};

static const float quad[4][3] = {{-1.0f, -1.0f, 0.0f}, {-1.0f, 1.0f, 0.0f}, {1.0f, -1.0f, 0.0f}, {1.0f, 1.0f, 0.0f}};

/* Probe 0 is the clear band, 1 the colour quad, 2..5 texels (col, row) of the
 * texture quad: (2,1) yellow, (2,2) magenta, (2,3) white, (3,1) transparent. */
static const int probe_xy[PROBES][2] = {{320, 60}, {160, 300}, {400, 200}, {400, 300}, {400, 420}, {600, 140}};
static const float first_clear[4] = {0.0f, 0.0f, 1.0f, 1.0f}, first_colour[4] = {0.0f, 1.0f, 0.0f, 1.0f};
static const float last_clear[4] = {0.0f, 1.0f, 1.0f, 1.0f}, last_colour[4] = {1.0f, 0.0f, 0.0f, 1.0f};
static const DWORD expected_pixels[2][PROBES] =
{
    {0xffff0000, 0xff00ff00, 0xff00ffff, 0xffff00ff, 0xffffffff, 0x00000000},
    {0xffffff00, 0xff0000ff, 0xff00ffff, 0xffff00ff, 0xffffffff, 0x00000000},
};

static LARGE_INTEGER frequency, origin;

static ULONGLONG elapsed_microseconds(void)
{
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    return (ULONGLONG)(now.QuadPart - origin.QuadPart) * 1000000u / (ULONGLONG)frequency.QuadPart;
}

static void reached(enum stage stage)
{
    PresentProcessStage = stage;
    PresentProcessChecks |= CHECK_BIT(stage);
}

/* Records only the first failure; later failures keep their own HRESULTs. */
static void failed(enum stage stage, HRESULT hr)
{
    if (PresentProcessFailedStage) return;
    PresentProcessFailedStage = stage;
    PresentProcessHRESULT = hr;
    PresentProcessError = GetLastError();
}

static LRESULT CALLBACK window_proc(HWND hwnd, UINT message, WPARAM wparam, LPARAM lparam)
{
    return DefWindowProcW(hwnd, message, wparam, lparam);
}

static void pump_messages(void)
{
    MSG message;
    while (PeekMessageW(&message, NULL, 0, 0, PM_REMOVE))
    {
        TranslateMessage(&message);
        DispatchMessageW(&message);
        PresentProcessMessages++;
    }
}

static void set_colour(float out[4], const float in[4])
{
    unsigned int i;
    for (i = 0; i < 4; i++) out[i] = in[i];
}

/* Returns the mismatch mask (bit per probe), or ~0u if readback failed. */
static DWORD read_back(ID3D11DeviceContext *context, ID3D11Texture2D *staging, ID3D11Texture2D *back_buffer, unsigned int slot)
{
    D3D11_MAPPED_SUBRESOURCE mapped;
    DWORD mismatch = 0;
    unsigned int i;
    HRESULT hr;

    /* Flip-model back buffers are undefined after Present, so read first. */
    ID3D11DeviceContext_CopyResource(context, (ID3D11Resource *)staging, (ID3D11Resource *)back_buffer);
    hr = ID3D11DeviceContext_Map(context, (ID3D11Resource *)staging, 0, D3D11_MAP_READ, 0, &mapped);
    if (FAILED(hr))
    {
        PresentProcessReadbackHRESULT = hr;
        return ~0u;
    }
    for (i = 0; i < PROBES; i++)
    {
        const BYTE *row = (const BYTE *)mapped.pData + (SIZE_T)probe_xy[i][1] * mapped.RowPitch;
        DWORD pixel = *(const DWORD *)(row + (SIZE_T)probe_xy[i][0] * 4);
        PresentProcessPixels[slot][i] = pixel;
        if (pixel != expected_pixels[slot][i]) mismatch |= 1u << i;
    }
    ID3D11DeviceContext_Unmap(context, (ID3D11Resource *)staging, 0);
    return mismatch;
}

static DWORD timed_wait(HANDLE event, unsigned int index)
{
    ULONGLONG before = elapsed_microseconds();
    DWORD result = WaitForSingleObject(event, FENCE_TIMEOUT_MS);
    PresentProcessFenceWaitMicroseconds[index] = elapsed_microseconds() - before;
    PresentProcessFenceWait[index] = result;
    return result;
}

/* ID3D11Fence::SetEventOnCompletion is MTLSharedEvent_setWin32EventAtValue:
 * the NT event is set from DXMT's listener thread. One event per case, so a
 * late notification from a failed case cannot satisfy a later one. */
static void test_fence(ID3D11Device *device, ID3D11DeviceContext *context)
{
    ID3D11Device5 *device5 = NULL;
    ID3D11DeviceContext4 *context4 = NULL;
    ID3D11Fence *fence = NULL;
    HANDLE events[FENCE_CASES] = {NULL, NULL, NULL};
    BOOL ok = TRUE;
    unsigned int i;
    HRESULT hr;

    hr = ID3D11Device_QueryInterface(device, &iid_device5, (void **)&device5);
    if (SUCCEEDED(hr)) hr = ID3D11DeviceContext_QueryInterface(context, &iid_context4, (void **)&context4);
    if (SUCCEEDED(hr)) hr = ID3D11Device5_CreateFence(device5, 0, D3D11_FENCE_FLAG_NONE, &iid_fence, (void **)&fence);
    for (i = 0; SUCCEEDED(hr) && i < FENCE_CASES; i++)
        if (!(events[i] = CreateEventW(NULL, FALSE, FALSE, NULL))) hr = HRESULT_FROM_WIN32(GetLastError());
    PresentProcessFenceHRESULT = hr;
    if (FAILED(hr)) { failed(STAGE_FENCE_CREATED, hr); goto out; }
    reached(STAGE_FENCE_CREATED);

    /* 0: the fence already holds 0, so the listener must fire at once. */
    hr = ID3D11Fence_SetEventOnCompletion(fence, 0, events[0]);
    ok = SUCCEEDED(hr) && timed_wait(events[0], 0) == WAIT_OBJECT_0;

    /* 1: GPU signal first, then register. */
    if (SUCCEEDED(hr)) hr = ID3D11DeviceContext4_Signal(context4, fence, 1);
    ID3D11DeviceContext_Flush(context);
    if (SUCCEEDED(hr)) hr = ID3D11Fence_SetEventOnCompletion(fence, 1, events[1]);
    ok = SUCCEEDED(hr) && timed_wait(events[1], 1) == WAIT_OBJECT_0 && ok;

    /* 2: register first; nothing may set the event before the GPU reaches 2. */
    if (SUCCEEDED(hr)) hr = ID3D11Fence_SetEventOnCompletion(fence, 2, events[2]);
    PresentProcessFenceEarlyWait = WaitForSingleObject(events[2], 0);
    if (SUCCEEDED(hr)) hr = ID3D11DeviceContext4_Signal(context4, fence, 2);
    ID3D11DeviceContext_Flush(context);
    ok = SUCCEEDED(hr) && PresentProcessFenceEarlyWait == WAIT_TIMEOUT &&
         timed_wait(events[2], 2) == WAIT_OBJECT_0 && ok;

    PresentProcessFenceCompletedValue = ID3D11Fence_GetCompletedValue(fence);
    if (FAILED(hr)) PresentProcessFenceHRESULT = hr;
    if (ok && PresentProcessFenceCompletedValue >= 2) reached(STAGE_FENCE_EVENTS);
    else failed(STAGE_FENCE_EVENTS, FAILED(hr) ? hr : E_FAIL);
out:
    for (i = 0; i < FENCE_CASES; i++) if (events[i]) CloseHandle(events[i]);
    if (fence) ID3D11Fence_Release(fence);
    if (context4) ID3D11DeviceContext4_Release(context4);
    if (device5) ID3D11Device5_Release(device5);
}

DWORD WINAPI PresentProcessMain(void *peb)
{
    static const WCHAR class_name[] = L"PCGameRuntimePresentProcess";
    const D3D_FEATURE_LEVEL levels[] = {D3D_FEATURE_LEVEL_11_0, D3D_FEATURE_LEVEL_10_1, D3D_FEATURE_LEVEL_10_0};
    const D3D11_INPUT_ELEMENT_DESC layout_desc[] =
        {{"POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0}};
    const D3D11_VIEWPORT left_viewport = {0.0f, (float)BAND, WIDTH / 2.0f, (float)(HEIGHT - BAND), 0.0f, 1.0f};
    const D3D11_VIEWPORT right_viewport = {WIDTH / 2.0f, (float)BAND, WIDTH / 2.0f, (float)(HEIGHT - BAND), 0.0f, 1.0f};
    HINSTANCE instance = GetModuleHandleW(NULL);
    HMODULE dxgi = NULL, d3d = NULL;
    HWND window = NULL;
    IDXGIFactory1 *factory = NULL;
    IDXGIAdapter1 *adapter = NULL;
    ID3D11Device *device = NULL;
    ID3D11DeviceContext *context = NULL;
    IDXGISwapChain *swapchain = NULL;
    ID3D11Texture2D *back_buffer = NULL, *staging = NULL, *texture = NULL;
    ID3D11RenderTargetView *rtv = NULL;
    ID3D11VertexShader *vs = NULL;
    ID3D11InputLayout *input_layout = NULL;
    ID3D11PixelShader *ps_colour = NULL, *ps_texture = NULL;
    ID3D11Buffer *vb = NULL, *cb = NULL;
    ID3D11ShaderResourceView *srv = NULL;
    ID3D11SamplerState *sampler = NULL;
    ID3D11RasterizerState *rasterizer = NULL;
    factory_proc create_factory;
    device_proc create_device;
    D3D_FEATURE_LEVEL selected = 0;
    BOOL geometry = FALSE, colour = FALSE, textured = FALSE, all_presented = TRUE, window_destroyed = FALSE;
    DWORD frame, frames;
    ULONGLONG loop_start;
    HRESULT hr;

    (void)peb;
    QueryPerformanceFrequency(&frequency);
    QueryPerformanceCounter(&origin);
    PresentProcessMinPresentMicroseconds = 0xffffffffu;

    /* Window */
    {
        WNDCLASSEXW wc = {0};
        RECT rect = {0, 0, WIDTH, HEIGHT};
        wc.cbSize = sizeof(wc);
        wc.lpfnWndProc = window_proc;
        wc.hInstance = instance;
        wc.lpszClassName = class_name;
        SetLastError(0);
        if (!RegisterClassExW(&wc)) { failed(STAGE_CLASS, HRESULT_FROM_WIN32(GetLastError())); goto done; }
        reached(STAGE_CLASS);
        AdjustWindowRectEx(&rect, WS_OVERLAPPEDWINDOW, FALSE, 0);
        SetLastError(0);
        window = CreateWindowExW(0, class_name, L"PCGameRuntime D3D11 presentation", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                                 CW_USEDEFAULT, CW_USEDEFAULT, rect.right - rect.left, rect.bottom - rect.top,
                                 NULL, NULL, instance, NULL);
        if (!window) { failed(STAGE_WINDOW, HRESULT_FROM_WIN32(GetLastError())); goto done; }
        PresentProcessHwnd = (ULONGLONG)(ULONG_PTR)window;
        ShowWindow(window, SW_SHOW);
        UpdateWindow(window);
        pump_messages();
        if (GetClientRect(window, &rect))
        {
            PresentProcessClientWidth = rect.right - rect.left;
            PresentProcessClientHeight = rect.bottom - rect.top;
        }
        reached(STAGE_WINDOW);
    }

    /* DLLs, factory, adapter, device */
    SetLastError(0);
    if (!(dxgi = LoadLibraryW(L"dxgi.dll"))) { failed(STAGE_DXGI, HRESULT_FROM_WIN32(GetLastError())); goto done; }
    create_factory = (factory_proc)GetProcAddress(dxgi, "CreateDXGIFactory1");
    if (!create_factory) { failed(STAGE_DXGI, HRESULT_FROM_WIN32(GetLastError())); goto done; }
    reached(STAGE_DXGI);
    SetLastError(0);
    if (!(d3d = LoadLibraryW(L"d3d11.dll"))) { failed(STAGE_D3D11, HRESULT_FROM_WIN32(GetLastError())); goto done; }
    create_device = (device_proc)GetProcAddress(d3d, "D3D11CreateDevice");
    if (!create_device) { failed(STAGE_D3D11, HRESULT_FROM_WIN32(GetLastError())); goto done; }
    reached(STAGE_D3D11);

    hr = create_factory(&iid_factory1, (void **)&factory);
    if (FAILED(hr) || !factory) { failed(STAGE_FACTORY, hr); goto done; }
    reached(STAGE_FACTORY);

    /* Games enumerate the adapter and read its description first. If that is
     * missing, fall back to the default adapter so device creation is still
     * tested; the stage check stays clear. */
    hr = IDXGIFactory1_EnumAdapters1(factory, 0, &adapter);
    if (SUCCEEDED(hr) && adapter)
    {
        DXGI_ADAPTER_DESC1 desc;
        hr = IDXGIAdapter1_GetDesc1(adapter, &desc);
        if (SUCCEEDED(hr))
        {
            PresentProcessAdapterVendor = desc.VendorId;
            PresentProcessAdapterDevice = desc.DeviceId;
            PresentProcessAdapterVideoMemory = desc.DedicatedVideoMemory;
            reached(STAGE_ADAPTER);
        }
        else failed(STAGE_ADAPTER, hr);
    }
    else failed(STAGE_ADAPTER, hr);
    if (!(PresentProcessChecks & CHECK_BIT(STAGE_ADAPTER)))
    {
        PresentProcessAdapterFallback = 1;
        if (adapter) { IDXGIAdapter1_Release(adapter); adapter = NULL; }
    }

    hr = create_device((IDXGIAdapter *)adapter, adapter ? D3D_DRIVER_TYPE_UNKNOWN : D3D_DRIVER_TYPE_HARDWARE, NULL, 0,
                       levels, ARRAYSIZE(levels), D3D11_SDK_VERSION, &device, &selected, &context);
    PresentProcessFeatureLevel = (DWORD)selected;
    if (FAILED(hr) || !device || !context) { failed(STAGE_DEVICE, hr); goto done; }
    reached(STAGE_DEVICE);

    /* Swap chain, back buffer, readback target */
    {
        DXGI_SWAP_CHAIN_DESC desc = {0};
        desc.BufferDesc.Width = WIDTH;
        desc.BufferDesc.Height = HEIGHT;
        desc.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        desc.SampleDesc.Count = 1;
        desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        desc.BufferCount = 2;
        desc.OutputWindow = window;
        desc.Windowed = TRUE;
        desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        hr = IDXGIFactory1_CreateSwapChain(factory, (IUnknown *)device, &desc, &swapchain);
        if (FAILED(hr) || !swapchain) { failed(STAGE_SWAPCHAIN, hr); goto fence_test; }
        reached(STAGE_SWAPCHAIN);
    }
    hr = IDXGISwapChain_GetBuffer(swapchain, 0, &iid_texture2d, (void **)&back_buffer);
    if (SUCCEEDED(hr)) hr = ID3D11Device_CreateRenderTargetView(device, (ID3D11Resource *)back_buffer, NULL, &rtv);
    if (FAILED(hr) || !rtv) { failed(STAGE_RTV, hr); goto fence_test; }
    reached(STAGE_RTV);
    {
        D3D11_TEXTURE2D_DESC desc;
        ID3D11Texture2D_GetDesc(back_buffer, &desc);
        desc.Usage = D3D11_USAGE_STAGING;
        desc.BindFlags = 0;
        desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        desc.MiscFlags = 0;
        hr = ID3D11Device_CreateTexture2D(device, &desc, NULL, &staging);
        if (SUCCEEDED(hr) && staging) reached(STAGE_STAGING);
        else { failed(STAGE_STAGING, hr); PresentProcessReadbackHRESULT = hr; staging = NULL; }
    }

    /* Geometry: VS, input layout, vertex buffer */
    {
        const D3D11_BUFFER_DESC desc = {sizeof(quad), D3D11_USAGE_IMMUTABLE, D3D11_BIND_VERTEX_BUFFER, 0, 0, 0};
        const D3D11_SUBRESOURCE_DATA data = {quad, 0, 0};
        hr = ID3D11Device_CreateVertexShader(device, vs_code, sizeof(vs_code), NULL, &vs);
        if (SUCCEEDED(hr)) hr = ID3D11Device_CreateInputLayout(device, layout_desc, ARRAYSIZE(layout_desc),
                                                               vs_code, sizeof(vs_code), &input_layout);
        if (SUCCEEDED(hr)) hr = ID3D11Device_CreateBuffer(device, &desc, &data, &vb);
        PresentProcessGeometryHRESULT = hr;
        if (SUCCEEDED(hr)) { geometry = TRUE; reached(STAGE_GEOMETRY); }
        else failed(STAGE_GEOMETRY, hr);
    }

    /* Colour: PS + dynamic constant buffer, updated with Map(WRITE_DISCARD) */
    if (geometry)
    {
        const D3D11_BUFFER_DESC desc = {16, D3D11_USAGE_DYNAMIC, D3D11_BIND_CONSTANT_BUFFER, D3D11_CPU_ACCESS_WRITE, 0, 0};
        hr = ID3D11Device_CreatePixelShader(device, ps_colour_code, sizeof(ps_colour_code), NULL, &ps_colour);
        if (SUCCEEDED(hr)) hr = ID3D11Device_CreateBuffer(device, &desc, NULL, &cb);
        PresentProcessColourHRESULT = hr;
        if (SUCCEEDED(hr)) { colour = TRUE; reached(STAGE_COLOUR); }
        else failed(STAGE_COLOUR, hr);
    }

    /* Texture: PS + immutable texture + SRV + point/clamp sampler */
    if (geometry)
    {
        D3D11_TEXTURE2D_DESC desc = {0};
        D3D11_SAMPLER_DESC sampler_desc = {0};
        const D3D11_SUBRESOURCE_DATA data = {texture_data, 4 * sizeof(DWORD), 0};
        desc.Width = 4;
        desc.Height = 4;
        desc.MipLevels = 1;
        desc.ArraySize = 1;
        desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        desc.SampleDesc.Count = 1;
        desc.Usage = D3D11_USAGE_IMMUTABLE;
        desc.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        sampler_desc.Filter = D3D11_FILTER_MIN_MAG_MIP_POINT;
        sampler_desc.AddressU = D3D11_TEXTURE_ADDRESS_CLAMP;
        sampler_desc.AddressV = D3D11_TEXTURE_ADDRESS_CLAMP;
        sampler_desc.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP;
        sampler_desc.ComparisonFunc = D3D11_COMPARISON_NEVER;
        hr = ID3D11Device_CreatePixelShader(device, ps_texture_code, sizeof(ps_texture_code), NULL, &ps_texture);
        if (SUCCEEDED(hr)) hr = ID3D11Device_CreateTexture2D(device, &desc, &data, &texture);
        if (SUCCEEDED(hr)) hr = ID3D11Device_CreateShaderResourceView(device, (ID3D11Resource *)texture, NULL, &srv);
        if (SUCCEEDED(hr)) hr = ID3D11Device_CreateSamplerState(device, &sampler_desc, &sampler);
        PresentProcessTextureHRESULT = hr;
        if (SUCCEEDED(hr)) { textured = TRUE; reached(STAGE_TEXTURE); }
        else failed(STAGE_TEXTURE, hr);
    }

    {
        D3D11_RASTERIZER_DESC desc = {0};
        desc.FillMode = D3D11_FILL_SOLID;
        desc.CullMode = D3D11_CULL_NONE;
        desc.DepthClipEnable = TRUE;
        hr = ID3D11Device_CreateRasterizerState(device, &desc, &rasterizer);
        if (SUCCEEDED(hr)) reached(STAGE_RASTERIZER);
        else { failed(STAGE_RASTERIZER, hr); rasterizer = NULL; }
    }
    PresentProcessStartupMicroseconds = elapsed_microseconds();

    /* Frame loop */
    frames = PresentProcessFrameTarget;
    if (frames < 2) frames = 2;
    loop_start = elapsed_microseconds();
    for (frame = 0; frame < frames; frame++)
    {
        const BOOL first = frame == 0, last = frame == frames - 1;
        float clear[4], quad_colour[4];
        ULONGLONG before;
        DWORD spent;

        pump_messages();
        if (first) { set_colour(clear, first_clear); set_colour(quad_colour, first_colour); }
        else if (last) { set_colour(clear, last_clear); set_colour(quad_colour, last_colour); }
        else
        {
            /* Visible motion: both colours sweep once a second at 60 Hz. */
            const float phase = (float)(frame % 60) / 60.0f;
            clear[0] = phase; clear[1] = 0.25f; clear[2] = 1.0f - phase; clear[3] = 1.0f;
            quad_colour[0] = 1.0f - phase; quad_colour[1] = phase; quad_colour[2] = 0.5f; quad_colour[3] = 1.0f;
        }

        ID3D11DeviceContext_OMSetRenderTargets(context, 1, &rtv, NULL);
        ID3D11DeviceContext_ClearRenderTargetView(context, rtv, clear);
        if (rasterizer) ID3D11DeviceContext_RSSetState(context, rasterizer);
        if (geometry)
        {
            const UINT stride = sizeof(quad[0]), offset = 0;
            ID3D11DeviceContext_IASetInputLayout(context, input_layout);
            ID3D11DeviceContext_IASetPrimitiveTopology(context, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);
            ID3D11DeviceContext_IASetVertexBuffers(context, 0, 1, &vb, &stride, &offset);
            ID3D11DeviceContext_VSSetShader(context, vs, NULL, 0);
        }
        if (colour)
        {
            D3D11_MAPPED_SUBRESOURCE mapped;
            hr = ID3D11DeviceContext_Map(context, (ID3D11Resource *)cb, 0, D3D11_MAP_WRITE_DISCARD, 0, &mapped);
            if (SUCCEEDED(hr))
            {
                set_colour((float *)mapped.pData, quad_colour);
                ID3D11DeviceContext_Unmap(context, (ID3D11Resource *)cb, 0);
                ID3D11DeviceContext_PSSetShader(context, ps_colour, NULL, 0);
                ID3D11DeviceContext_PSSetConstantBuffers(context, 0, 1, &cb);
                ID3D11DeviceContext_RSSetViewports(context, 1, &left_viewport);
                ID3D11DeviceContext_Draw(context, 4, 0);
            }
            else
            {
                PresentProcessColourMapFailures++;
                PresentProcessColourHRESULT = hr;
            }
        }
        if (textured)
        {
            ID3D11DeviceContext_PSSetShader(context, ps_texture, NULL, 0);
            ID3D11DeviceContext_PSSetShaderResources(context, 0, 1, &srv);
            ID3D11DeviceContext_PSSetSamplers(context, 0, 1, &sampler);
            ID3D11DeviceContext_RSSetViewports(context, 1, &right_viewport);
            ID3D11DeviceContext_Draw(context, 4, 0);
        }
        if (first) reached(STAGE_FIRST_FRAME_ENCODED);

        if ((first || last) && staging)
        {
            const unsigned int slot = first ? 0 : 1;
            const enum stage stage = first ? STAGE_FIRST_READBACK : STAGE_LAST_READBACK;
            DWORD mismatch = read_back(context, staging, back_buffer, slot);
            PresentProcessPixelMismatch[slot] = mismatch;
            if (!mismatch) reached(stage);
            else failed(stage, mismatch == ~0u ? PresentProcessReadbackHRESULT : E_FAIL);
        }

        before = elapsed_microseconds();
        hr = IDXGISwapChain_Present(swapchain, 1, 0);
        spent = (DWORD)(elapsed_microseconds() - before);
        if (spent < PresentProcessMinPresentMicroseconds) PresentProcessMinPresentMicroseconds = spent;
        if (spent > PresentProcessMaxPresentMicroseconds) PresentProcessMaxPresentMicroseconds = spent;
        if (first) PresentProcessFirstPresentHRESULT = hr;
        if (hr != S_OK) PresentProcessLastNonOkPresentHRESULT = hr;
        if (FAILED(hr))
        {
            PresentProcessPresentFailures++;
            all_presented = FALSE;
            failed(first ? STAGE_FIRST_PRESENT : STAGE_ALL_PRESENTED, hr);
        }
        else
        {
            PresentProcessFramesPresented++;
            if (first) reached(STAGE_FIRST_PRESENT);
        }
    }
    PresentProcessLoopMicroseconds = elapsed_microseconds() - loop_start;
    if (all_presented) reached(STAGE_ALL_PRESENTED);
    /* The final readback runs inside the loop but belongs after this stage. */
    if (PresentProcessChecks & CHECK_BIT(STAGE_LAST_READBACK)) PresentProcessStage = STAGE_LAST_READBACK;

fence_test:
    /* After the frames, so presentation results exist even if a listener wait hangs. */
    test_fence(device, context);

done:
    PresentProcessCleanupStep = CLEANUP_STARTED;
    if (context)
    {
        ID3D11DeviceContext_ClearState(context);
        ID3D11DeviceContext_Flush(context);
    }
    if (rasterizer) ID3D11RasterizerState_Release(rasterizer);
    if (sampler) ID3D11SamplerState_Release(sampler);
    if (srv) ID3D11ShaderResourceView_Release(srv);
    if (texture) ID3D11Texture2D_Release(texture);
    if (ps_texture) ID3D11PixelShader_Release(ps_texture);
    if (cb) ID3D11Buffer_Release(cb);
    if (ps_colour) ID3D11PixelShader_Release(ps_colour);
    if (vb) ID3D11Buffer_Release(vb);
    if (input_layout) ID3D11InputLayout_Release(input_layout);
    if (vs) ID3D11VertexShader_Release(vs);
    if (staging) ID3D11Texture2D_Release(staging);
    if (rtv) ID3D11RenderTargetView_Release(rtv);
    if (back_buffer) ID3D11Texture2D_Release(back_buffer);
    PresentProcessCleanupStep = CLEANUP_CHILDREN_RELEASED;
    if (swapchain) IDXGISwapChain_Release(swapchain);
    PresentProcessCleanupStep = CLEANUP_SWAPCHAIN_RELEASED;
    if (context) ID3D11DeviceContext_Release(context);
    /* The last device reference destroys DXMT's command queue: listener
     * destroy, then joins of its encode, finish and listener threads. */
    PresentProcessCleanupStep = CLEANUP_DEVICE_RELEASE_CALLED;
    if (device) PresentProcessDeviceReferencesLeft = ID3D11Device_Release(device);
    PresentProcessCleanupStep = CLEANUP_DEVICE_RELEASED;
    if (adapter) IDXGIAdapter1_Release(adapter);
    if (factory) IDXGIFactory1_Release(factory);
    if (window) window_destroyed = DestroyWindow(window);
    UnregisterClassW(class_name, instance);
    PresentProcessCleanupStep = CLEANUP_WINDOW_DESTROYED;
    if (d3d) FreeLibrary(d3d);
    if (dxgi) FreeLibrary(dxgi);
    PresentProcessCleanupStep = CLEANUP_LIBRARIES_FREED;
    /* Every child object above must have released its device reference. */
    if (device && window_destroyed && !PresentProcessDeviceReferencesLeft)
    {
        PresentProcessChecks |= CHECK_BIT(STAGE_CLEANUP);
        if (PresentProcessChecks == REQUIRED_CHECKS) PresentProcessStage = STAGE_CLEANUP;
    }
    else if (device) failed(STAGE_CLEANUP, E_FAIL);
    return PresentProcessChecks == REQUIRED_CHECKS ? 0 : (PresentProcessFailedStage ? PresentProcessFailedStage : 0xff);
}

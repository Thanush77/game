// Original D3D11 swap-chain workload: creates a window, presents frames to it
// with vsync and verifies the last back buffer's pixels before presenting it.
// Prints one JSON verdict line.
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <cstdio>
#include <cstring>

template<class T> struct OwnedCOM {
    T *p = nullptr;
    ~OwnedCOM() { if (p) p->Release(); }
    T **out() { return &p; }
    T *operator->() { return p; }
};
static int failure(const char *stage, HRESULT hr) {
    std::fprintf(stderr, "{\"stage\":\"%s\",\"HRESULT\":\"0x%08lx\"}\n", stage, (unsigned long)hr);
    return 1;
}
#define CHECK(stage, expression) do { HRESULT hr = (expression); if (FAILED(hr)) return failure(stage, hr); } while (0)
// Progress markers on stderr locate a crash that never reaches a verdict.
static void progress(const char *stage) {
    std::fprintf(stderr, "[fixture] %s\n", stage);
    std::fflush(stderr);
}

static LRESULT CALLBACK window_proc(HWND hwnd, UINT message, WPARAM wparam, LPARAM lparam) {
    return DefWindowProcW(hwnd, message, wparam, lparam);
}

int main() {
    const int width = 1280, height = 720, frames = 300;
    HINSTANCE instance = GetModuleHandleW(nullptr);
    WNDCLASSW window_class = {};
    window_class.lpfnWndProc = window_proc;
    window_class.hInstance = instance;
    window_class.lpszClassName = L"PCGameRuntimePresent";
    progress("register-class");
    if (!RegisterClassW(&window_class)) return failure("RegisterClass", HRESULT_FROM_WIN32(GetLastError()));
    RECT rect = {0, 0, width, height};
    AdjustWindowRect(&rect, WS_OVERLAPPEDWINDOW, FALSE);
    HWND window = CreateWindowW(L"PCGameRuntimePresent", L"PCGameRuntime D3D11 present", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                                CW_USEDEFAULT, CW_USEDEFAULT, rect.right - rect.left, rect.bottom - rect.top,
                                nullptr, nullptr, instance, nullptr);
    progress("window-created");
    if (!window) return failure("CreateWindow", HRESULT_FROM_WIN32(GetLastError()));

    DXGI_SWAP_CHAIN_DESC swap_desc = {};
    swap_desc.BufferDesc.Width = width;
    swap_desc.BufferDesc.Height = height;
    swap_desc.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    swap_desc.SampleDesc.Count = 1;
    swap_desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    swap_desc.BufferCount = 2;
    swap_desc.OutputWindow = window;
    swap_desc.Windowed = TRUE;
    swap_desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
    OwnedCOM<IDXGISwapChain> swap;
    OwnedCOM<ID3D11Device> device;
    OwnedCOM<ID3D11DeviceContext> context;
    D3D_FEATURE_LEVEL requested = D3D_FEATURE_LEVEL_11_0, actual;
    CHECK("D3D11CreateDeviceAndSwapChain", D3D11CreateDeviceAndSwapChain(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0,
        &requested, 1, D3D11_SDK_VERSION, &swap_desc, swap.out(), device.out(), &actual, context.out()));

    progress("device-and-swapchain");
    OwnedCOM<ID3D11Texture2D> back_buffer, staging;
    CHECK("GetBuffer", swap->GetBuffer(0, __uuidof(ID3D11Texture2D), reinterpret_cast<void **>(back_buffer.out())));
    OwnedCOM<ID3D11RenderTargetView> view;
    CHECK("render-view", device->CreateRenderTargetView(back_buffer.p, nullptr, view.out()));
    D3D11_TEXTURE2D_DESC texture_desc = {};
    back_buffer->GetDesc(&texture_desc);
    texture_desc.Usage = D3D11_USAGE_STAGING;
    texture_desc.BindFlags = 0;
    texture_desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    texture_desc.MiscFlags = 0;
    CHECK("staging-texture", device->CreateTexture2D(&texture_desc, nullptr, staging.out()));

    const char *shader =
        "float4 VS(uint id : SV_VertexID) : SV_POSITION {"
        "float2 p[3] = {float2(-0.8,-0.8),float2(0.8,-0.8),float2(0,0.8)};"
        "return float4(p[id],0,1); }"
        "float4 PS() : SV_TARGET { return float4(1,0,0,1); }";
    OwnedCOM<ID3DBlob> vs_code, ps_code;
    CHECK("compile-VS", D3DCompile(shader, std::strlen(shader), "original-fixture", nullptr, nullptr, "VS", "vs_5_0", 0, 0, vs_code.out(), nullptr));
    CHECK("compile-PS", D3DCompile(shader, std::strlen(shader), "original-fixture", nullptr, nullptr, "PS", "ps_5_0", 0, 0, ps_code.out(), nullptr));
    OwnedCOM<ID3D11VertexShader> vs;
    OwnedCOM<ID3D11PixelShader> ps;
    CHECK("create-VS", device->CreateVertexShader(vs_code->GetBufferPointer(), vs_code->GetBufferSize(), nullptr, vs.out()));
    CHECK("create-PS", device->CreatePixelShader(ps_code->GetBufferPointer(), ps_code->GetBufferSize(), nullptr, ps.out()));
    D3D11_RASTERIZER_DESC raster_desc = {};
    raster_desc.FillMode = D3D11_FILL_SOLID;
    raster_desc.CullMode = D3D11_CULL_NONE;
    raster_desc.DepthClipEnable = TRUE;
    OwnedCOM<ID3D11RasterizerState> rasterizer;
    CHECK("rasterizer", device->CreateRasterizerState(&raster_desc, rasterizer.out()));

    progress("resources-ready");
    LARGE_INTEGER frequency, start, end;
    QueryPerformanceFrequency(&frequency);
    QueryPerformanceCounter(&start);
    int present_failures = 0;
    bool pass = false;
    for (int frame = 0; frame < frames; ++frame) {
        MSG message;
        if (frame == 0) progress("first-message-pump");
        while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) {
            TranslateMessage(&message);
            DispatchMessageW(&message);
        }
        // Cycle the background so presentation is visible; the last frame is
        // pure blue so its pixels have exact expected values.
        const bool last = frame == frames - 1;
        const float phase = (frame % 60) / 60.0f;
        const float colour[] = {last ? 0.0f : phase, last ? 0.0f : 0.25f, last ? 1.0f : 1.0f - phase, 1.0f};
        context->OMSetRenderTargets(1, &view.p, nullptr);
        D3D11_VIEWPORT viewport = {0, 0, (float)width, (float)height, 0, 1};
        context->RSSetViewports(1, &viewport);
        context->RSSetState(rasterizer.p);
        context->ClearRenderTargetView(view.p, colour);
        context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        context->VSSetShader(vs.p, nullptr, 0);
        context->PSSetShader(ps.p, nullptr, 0);
        context->Draw(3, 0);
        if (last) {
            // Flip-model back buffers are undefined after Present, so read first.
            context->CopyResource(staging.p, back_buffer.p);
            D3D11_MAPPED_SUBRESOURCE mapped;
            CHECK("readback", context->Map(staging.p, 0, D3D11_MAP_READ, 0, &mapped));
            const auto *pixels = static_cast<const unsigned char *>(mapped.pData);
            unsigned char centre[4], corner[4];
            std::memcpy(centre, pixels + (height / 2) * mapped.RowPitch + (width / 2) * 4, 4);
            std::memcpy(corner, pixels, 4);
            context->Unmap(staging.p, 0);
            pass = centre[0] == 255 && centre[1] == 0 && centre[2] == 0 && centre[3] == 255 &&
                   corner[0] == 0 && corner[1] == 0 && corner[2] == 255 && corner[3] == 255;
        }
        if (frame == 0) progress("first-present");
        if (FAILED(swap->Present(1, 0))) present_failures++;
        if (frame == 0) progress("first-present-returned");
    }
    QueryPerformanceCounter(&end);
    const double average_ms = 1000.0 * (double)(end.QuadPart - start.QuadPart) / (double)frequency.QuadPart / frames;
    std::printf("{\"workload\":\"d3d11-present\",\"featureLevel\":%u,\"frames\":%d,\"presentFailures\":%d,"
                "\"pixelsVerified\":%s,\"averageFrameMs\":%.3f,\"width\":%d,\"height\":%d}\n",
                actual, frames, present_failures, pass ? "true" : "false", average_ms, width, height);
    std::fflush(stdout);
    DestroyWindow(window);
    return present_failures == 0 && pass ? 0 : 2;
}

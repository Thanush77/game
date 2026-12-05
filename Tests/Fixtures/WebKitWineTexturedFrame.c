/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Authored Win64 D3D11 offscreen textured-frame diagnostic. No HWND, swapchain,
 * game, presentation, frame-rate claim, user input, or activation changes.
 * LoadLibrary/GetProcAddress invoke the original Wine/DXMT DLLs themselves.
 *
 * VS and PS bytecode below are copied EXACTLY from JitFreeWinePresentProcess.c,
 * which copied them from Wine dlls/d3d11/tests/d3d11.c. The unchanged PS uses
 * SV_POSITION.x/640 and .y/480. On this 16x16 target, a point-clamp 2x2 source
 * samples ONLY texel(0,0). Thus all256 RGBA8 pixels must be opaque red after a
 * contrasting blue sentinel clear. This proves first-texel texture binding,
 * a real Draw, and staging readback when executed successfully; it does not
 * qualify spatial sampling of the remaining source texels or presentation.
 *
 * Checks are completed-stage bits (bit0 unused). Stage is written BEFORE each
 * operation, and FailedStage/FailedHRESULT preserve the first returned error.
 * A fatal runtime fault therefore leaves the current operation identifiable.
 * Every COM child is released on every returning path; cleanup steps identify
 * a native teardown hang. No HRESULT or pixel success is manufactured.
 */
#define COBJMACROS
#include "windows.h"
#include "d3d11.h"
#include "dxgi.h"

_Static_assert(sizeof(void *) == 8, "The fixture requires Win64 AMD64");
_Static_assert(sizeof(DWORD) == 4, "RGBA8 readback requires DWORD32");

enum { WIDTH = 16, HEIGHT = 16, PIXELS = WIDTH * HEIGHT, SOURCE_WIDTH = 2 };
enum frame_stage {
    STAGE_DXGI = 1, STAGE_D3D11, STAGE_PROC, STAGE_DEVICE, STAGE_VS, STAGE_PS,
    STAGE_LAYOUT, STAGE_VERTEX_BUFFER, STAGE_SOURCE, STAGE_SRV, STAGE_SAMPLER,
    STAGE_TARGET, STAGE_RTV, STAGE_STAGING, STAGE_RASTERIZER, STAGE_ENCODE,
    STAGE_READBACK, STAGE_PIXELS, STAGE_CLEANUP
};
enum cleanup_step {
    CLEANUP_STARTED = 1, CLEANUP_UNMAPPED, CLEANUP_CONTEXT_CLEARED,
    CLEANUP_CHILDREN_RELEASED, CLEANUP_CONTEXT_RELEASED,
    CLEANUP_DEVICE_RELEASE_CALLED, CLEANUP_DEVICE_RELEASED,
    CLEANUP_LIBRARIES_FREED
};
#define CHECK_BIT(stage) (1u << (stage))
#define REQUIRED_CHECKS (((1u << (STAGE_CLEANUP + 1)) - 1u) & ~1u)
#define EXPECTED_PIXEL 0xff0000ffu
/* Independently computed FNV-1a32 over 256 repetitions of RGBA{255,0,0,255}. */
#define EXPECTED_HASH 0x39db7fc5u

__declspec(dllexport) volatile DWORD TexturedFrameStage, TexturedFrameChecks;
__declspec(dllexport) volatile DWORD TexturedFrameFailedStage, TexturedFrameError;
__declspec(dllexport) volatile HRESULT TexturedFrameHRESULT, TexturedFrameFailedHRESULT;
__declspec(dllexport) volatile DWORD TexturedFrameFeatureLevel;
__declspec(dllexport) volatile DWORD TexturedFrameWidth = WIDTH, TexturedFrameHeight = HEIGHT;
__declspec(dllexport) volatile DWORD TexturedFramePixelsChecked, TexturedFramePixelMismatch;
__declspec(dllexport) volatile DWORD TexturedFramePixelHash, TexturedFrameExpectedHash = EXPECTED_HASH;
__declspec(dllexport) volatile DWORD TexturedFrameExpectedPixel = EXPECTED_PIXEL;
__declspec(dllexport) volatile DWORD TexturedFrameFirstMismatchX = ~0u, TexturedFrameFirstMismatchY = ~0u;
__declspec(dllexport) volatile DWORD TexturedFrameFirstMismatchPixel;
__declspec(dllexport) volatile DWORD TexturedFramePixels[PIXELS];
__declspec(dllexport) volatile DWORD TexturedFrameRowPitch, TexturedFrameDepthPitch;
__declspec(dllexport) volatile DWORD TexturedFrameDrawCalls, TexturedFrameCleanupStep;
__declspec(dllexport) volatile ULONG TexturedFrameContextReferencesLeft, TexturedFrameDeviceReferencesLeft;
__declspec(dllexport) volatile DWORD TexturedFrameReturnValue = ~0u;

/* -nostdlib: the compiler may emit these for descriptor initialization. */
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

typedef HRESULT (WINAPI *device_proc)(IDXGIAdapter *, D3D_DRIVER_TYPE, HMODULE, UINT,
    const D3D_FEATURE_LEVEL *, UINT, UINT, ID3D11Device **,
    D3D_FEATURE_LEVEL *, ID3D11DeviceContext **);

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

/* Row-major 2x2 R8G8B8A8_UNORM: red, green; blue, white. Only red is sampled
 * by this exact shader/target-size combination; the other entries make the
 * limitation explicit and are not counted as verified output. */
static const DWORD source_pixels[4] = {0xff0000ffu, 0xff00ff00u, 0xffff0000u, 0xffffffffu};
static const float quad[4][3] = {
    {-1.0f, -1.0f, 0.0f}, {-1.0f, 1.0f, 0.0f},
    { 1.0f, -1.0f, 0.0f}, { 1.0f, 1.0f, 0.0f}
};
static const float sentinel_blue[4] = {0.0f, 0.0f, 1.0f, 1.0f};

static void starting(enum frame_stage stage)
{
    TexturedFrameStage = stage;
    TexturedFrameHRESULT = E_PENDING;
    SetLastError(0);
}
static void reached(enum frame_stage stage)
{
    TexturedFrameChecks |= CHECK_BIT(stage);
}
static void failed(enum frame_stage stage, HRESULT hr)
{
    if (TexturedFrameFailedStage) return;
    TexturedFrameFailedStage = stage;
    TexturedFrameFailedHRESULT = hr;
    TexturedFrameError = GetLastError();
}
static HRESULT last_error_hresult(void)
{
    const DWORD error = GetLastError();
    return error ? HRESULT_FROM_WIN32(error) : E_FAIL;
}
/* A successful HRESULT with a missing mandatory output is an actual broken
 * contract, not permission to continue or to claim success. */
static BOOL returned(enum frame_stage stage, HRESULT hr, const void *object)
{
    TexturedFrameHRESULT = hr;
    if (FAILED(hr) || !object)
    {
        failed(stage, FAILED(hr) ? hr : E_UNEXPECTED);
        return FALSE;
    }
    reached(stage);
    return TRUE;
}

DWORD WINAPI TexturedFrameMain(void *peb)
{
    HMODULE dxgi = NULL, d3d = NULL;
    ID3D11Device *device = NULL;
    ID3D11DeviceContext *context = NULL;
    ID3D11VertexShader *vs = NULL;
    ID3D11PixelShader *ps = NULL;
    ID3D11InputLayout *layout = NULL;
    ID3D11Buffer *vertices = NULL;
    ID3D11Texture2D *source = NULL, *target = NULL, *staging = NULL;
    ID3D11ShaderResourceView *srv = NULL;
    ID3D11RenderTargetView *rtv = NULL;
    ID3D11SamplerState *sampler = NULL;
    ID3D11RasterizerState *rasterizer = NULL;
    device_proc create_device = NULL;
    D3D_FEATURE_LEVEL selected = 0;
    BOOL mapped_live = FALSE, libraries_freed = TRUE;
    HRESULT hr;
    D3D11_MAPPED_SUBRESOURCE mapped = {0};
    const D3D_FEATURE_LEVEL levels[] = {D3D_FEATURE_LEVEL_10_0};
    const D3D11_INPUT_ELEMENT_DESC elements[] = {
        {"POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0}
    };
    const D3D11_VIEWPORT viewport = {0.0f, 0.0f, WIDTH, HEIGHT, 0.0f, 1.0f};
    const UINT stride = sizeof(quad[0]), offset = 0;
    (void)peb;

    starting(STAGE_DXGI);
    dxgi = LoadLibraryW(L"dxgi.dll");
    if (!dxgi) { failed(STAGE_DXGI, last_error_hresult()); goto done; }
    TexturedFrameHRESULT = S_OK;
    reached(STAGE_DXGI);
    starting(STAGE_D3D11);
    d3d = LoadLibraryW(L"d3d11.dll");
    if (!d3d) { failed(STAGE_D3D11, last_error_hresult()); goto done; }
    TexturedFrameHRESULT = S_OK;
    reached(STAGE_D3D11);
    starting(STAGE_PROC);
    create_device = (device_proc)GetProcAddress(d3d, "D3D11CreateDevice");
    if (!create_device) { failed(STAGE_PROC, last_error_hresult()); goto done; }
    TexturedFrameHRESULT = S_OK;
    reached(STAGE_PROC);

    starting(STAGE_DEVICE);
    hr = create_device(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, 0, levels, 1,
                      D3D11_SDK_VERSION, &device, &selected, &context);
    TexturedFrameHRESULT = hr;
    TexturedFrameFeatureLevel = (DWORD)selected;
    if (FAILED(hr) || !device || !context || selected != D3D_FEATURE_LEVEL_10_0)
    { failed(STAGE_DEVICE, FAILED(hr) ? hr : E_UNEXPECTED); goto done; }
    reached(STAGE_DEVICE);

    starting(STAGE_VS);
    hr = ID3D11Device_CreateVertexShader(device, vs_code, sizeof(vs_code), NULL, &vs);
    if (!returned(STAGE_VS, hr, vs)) goto done;
    starting(STAGE_PS);
    hr = ID3D11Device_CreatePixelShader(device, ps_texture_code, sizeof(ps_texture_code), NULL, &ps);
    if (!returned(STAGE_PS, hr, ps)) goto done;
    starting(STAGE_LAYOUT);
    hr = ID3D11Device_CreateInputLayout(device, elements, 1, vs_code, sizeof(vs_code), &layout);
    if (!returned(STAGE_LAYOUT, hr, layout)) goto done;
    {
        const D3D11_BUFFER_DESC desc = {sizeof(quad), D3D11_USAGE_IMMUTABLE,
                                      D3D11_BIND_VERTEX_BUFFER, 0, 0, 0};
        const D3D11_SUBRESOURCE_DATA data = {quad, 0, 0};
        starting(STAGE_VERTEX_BUFFER);
        hr = ID3D11Device_CreateBuffer(device, &desc, &data, &vertices);
        if (!returned(STAGE_VERTEX_BUFFER, hr, vertices)) goto done;
    }
    {
        D3D11_TEXTURE2D_DESC desc = {0};
        const D3D11_SUBRESOURCE_DATA data = {source_pixels, SOURCE_WIDTH * sizeof(DWORD), 0};
        desc.Width = SOURCE_WIDTH;
        desc.Height = SOURCE_WIDTH;
        desc.MipLevels = desc.ArraySize = 1;
        desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        desc.SampleDesc.Count = 1;
        desc.Usage = D3D11_USAGE_IMMUTABLE;
        desc.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        starting(STAGE_SOURCE);
        hr = ID3D11Device_CreateTexture2D(device, &desc, &data, &source);
        if (!returned(STAGE_SOURCE, hr, source)) goto done;
    }
    starting(STAGE_SRV);
    hr = ID3D11Device_CreateShaderResourceView(device, (ID3D11Resource *)source, NULL, &srv);
    if (!returned(STAGE_SRV, hr, srv)) goto done;
    {
        D3D11_SAMPLER_DESC desc = {0};
        desc.Filter = D3D11_FILTER_MIN_MAG_MIP_POINT;
        desc.AddressU = desc.AddressV = desc.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP;
        desc.MaxAnisotropy = 1;
        desc.ComparisonFunc = D3D11_COMPARISON_NEVER;
        desc.MinLOD = desc.MaxLOD = 0.0f;
        starting(STAGE_SAMPLER);
        hr = ID3D11Device_CreateSamplerState(device, &desc, &sampler);
        if (!returned(STAGE_SAMPLER, hr, sampler)) goto done;
    }
    {
        D3D11_TEXTURE2D_DESC desc = {0};
        desc.Width = WIDTH;
        desc.Height = HEIGHT;
        desc.MipLevels = desc.ArraySize = 1;
        desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        desc.SampleDesc.Count = 1;
        desc.Usage = D3D11_USAGE_DEFAULT;
        desc.BindFlags = D3D11_BIND_RENDER_TARGET;
        starting(STAGE_TARGET);
        hr = ID3D11Device_CreateTexture2D(device, &desc, NULL, &target);
        if (!returned(STAGE_TARGET, hr, target)) goto done;
        starting(STAGE_RTV);
        hr = ID3D11Device_CreateRenderTargetView(device, (ID3D11Resource *)target, NULL, &rtv);
        if (!returned(STAGE_RTV, hr, rtv)) goto done;
        desc.Usage = D3D11_USAGE_STAGING;
        desc.BindFlags = 0;
        desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        starting(STAGE_STAGING);
        hr = ID3D11Device_CreateTexture2D(device, &desc, NULL, &staging);
        if (!returned(STAGE_STAGING, hr, staging)) goto done;
    }
    {
        D3D11_RASTERIZER_DESC desc = {0};
        desc.FillMode = D3D11_FILL_SOLID;
        desc.CullMode = D3D11_CULL_NONE;
        desc.DepthClipEnable = TRUE;
        starting(STAGE_RASTERIZER);
        hr = ID3D11Device_CreateRasterizerState(device, &desc, &rasterizer);
        if (!returned(STAGE_RASTERIZER, hr, rasterizer)) goto done;
    }

    starting(STAGE_ENCODE);
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &rtv, NULL);
    ID3D11DeviceContext_ClearRenderTargetView(context, rtv, sentinel_blue);
    ID3D11DeviceContext_RSSetState(context, rasterizer);
    ID3D11DeviceContext_RSSetViewports(context, 1, &viewport);
    ID3D11DeviceContext_IASetInputLayout(context, layout);
    ID3D11DeviceContext_IASetPrimitiveTopology(context, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP);
    ID3D11DeviceContext_IASetVertexBuffers(context, 0, 1, &vertices, &stride, &offset);
    ID3D11DeviceContext_VSSetShader(context, vs, NULL, 0);
    ID3D11DeviceContext_PSSetShader(context, ps, NULL, 0);
    ID3D11DeviceContext_PSSetShaderResources(context, 0, 1, &srv);
    ID3D11DeviceContext_PSSetSamplers(context, 0, 1, &sampler);
    ID3D11DeviceContext_Draw(context, 4, 0);
    TexturedFrameDrawCalls = 1;
    TexturedFrameHRESULT = S_OK;
    reached(STAGE_ENCODE);

    /* Map READ synchronizes actual staging data; neither Flush nor a submitted
     * command alone is treated as GPU completion or successful pixels. */
    starting(STAGE_READBACK);
    ID3D11DeviceContext_CopyResource(context, (ID3D11Resource *)staging, (ID3D11Resource *)target);
    hr = ID3D11DeviceContext_Map(context, (ID3D11Resource *)staging, 0, D3D11_MAP_READ, 0, &mapped);
    TexturedFrameHRESULT = hr;
    if (FAILED(hr)) { failed(STAGE_READBACK, hr); goto done; }
    mapped_live = TRUE;
    TexturedFrameRowPitch = mapped.RowPitch;
    TexturedFrameDepthPitch = mapped.DepthPitch;
    if (!mapped.pData || mapped.RowPitch < WIDTH * sizeof(DWORD))
    { failed(STAGE_READBACK, E_UNEXPECTED); goto done; }
    reached(STAGE_READBACK);
    starting(STAGE_PIXELS);
    {
        DWORD hash = 2166136261u;
        UINT x, y, channel;
        for (y = 0; y < HEIGHT; y++)
        {
            const BYTE *row = (const BYTE *)mapped.pData + (SIZE_T)y * mapped.RowPitch;
            for (x = 0; x < WIDTH; x++)
            {
                const BYTE *rgba = row + (SIZE_T)x * sizeof(DWORD);
                const DWORD pixel = (DWORD)rgba[0] | (DWORD)rgba[1] << 8 |
                                    (DWORD)rgba[2] << 16 | (DWORD)rgba[3] << 24;
                TexturedFramePixels[y * WIDTH + x] = pixel;
                TexturedFramePixelsChecked++;
                if (pixel != EXPECTED_PIXEL)
                {
                    if (!TexturedFramePixelMismatch)
                    {
                        TexturedFrameFirstMismatchX = x;
                        TexturedFrameFirstMismatchY = y;
                        TexturedFrameFirstMismatchPixel = pixel;
                    }
                    TexturedFramePixelMismatch++;
                }
                for (channel = 0; channel < 4; channel++) hash = (hash ^ rgba[channel]) * 16777619u;
            }
        }
        TexturedFramePixelHash = hash;
        if (TexturedFramePixelsChecked != PIXELS || TexturedFramePixelMismatch || hash != EXPECTED_HASH)
        { TexturedFrameHRESULT = E_FAIL; failed(STAGE_PIXELS, E_FAIL); goto done; }
    }
    TexturedFrameHRESULT = S_OK;
    reached(STAGE_PIXELS);

done:
    TexturedFrameCleanupStep = CLEANUP_STARTED;
    if (mapped_live && context && staging)
        ID3D11DeviceContext_Unmap(context, (ID3D11Resource *)staging, 0);
    TexturedFrameCleanupStep = CLEANUP_UNMAPPED;
    if (context)
    {
        ID3D11DeviceContext_ClearState(context);
        ID3D11DeviceContext_Flush(context);
    }
    TexturedFrameCleanupStep = CLEANUP_CONTEXT_CLEARED;
    if (rasterizer) ID3D11RasterizerState_Release(rasterizer);
    if (sampler) ID3D11SamplerState_Release(sampler);
    if (srv) ID3D11ShaderResourceView_Release(srv);
    if (source) ID3D11Texture2D_Release(source);
    if (vertices) ID3D11Buffer_Release(vertices);
    if (layout) ID3D11InputLayout_Release(layout);
    if (ps) ID3D11PixelShader_Release(ps);
    if (vs) ID3D11VertexShader_Release(vs);
    if (staging) ID3D11Texture2D_Release(staging);
    if (rtv) ID3D11RenderTargetView_Release(rtv);
    if (target) ID3D11Texture2D_Release(target);
    TexturedFrameCleanupStep = CLEANUP_CHILDREN_RELEASED;
    if (context) TexturedFrameContextReferencesLeft = ID3D11DeviceContext_Release(context);
    TexturedFrameCleanupStep = CLEANUP_CONTEXT_RELEASED;
    TexturedFrameCleanupStep = CLEANUP_DEVICE_RELEASE_CALLED;
    if (device) TexturedFrameDeviceReferencesLeft = ID3D11Device_Release(device);
    TexturedFrameCleanupStep = CLEANUP_DEVICE_RELEASED;
    if (device && TexturedFrameDeviceReferencesLeft) failed(STAGE_CLEANUP, E_FAIL);
    if (d3d && !FreeLibrary(d3d)) { libraries_freed = FALSE; failed(STAGE_CLEANUP, last_error_hresult()); }
    if (dxgi && !FreeLibrary(dxgi)) { libraries_freed = FALSE; failed(STAGE_CLEANUP, last_error_hresult()); }
    TexturedFrameCleanupStep = CLEANUP_LIBRARIES_FREED;
    if (!TexturedFrameDeviceReferencesLeft && libraries_freed) reached(STAGE_CLEANUP);
    if (!TexturedFrameFailedStage && TexturedFrameChecks == REQUIRED_CHECKS)
    {
        TexturedFrameStage = STAGE_CLEANUP;
        TexturedFrameHRESULT = S_OK;
        TexturedFrameReturnValue = 0;
    }
    else TexturedFrameReturnValue = TexturedFrameFailedStage ? TexturedFrameFailedStage : 0xffu;
    return TexturedFrameReturnValue;
}

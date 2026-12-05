// Original D3D11 workload. Verifies pixels produced through the actual D3D API.
// Not compiled/run until a Windows compiler and real compatibility backend exist.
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
int main() {
    OwnedCOM<ID3D11Device> device;
    OwnedCOM<ID3D11DeviceContext> context;
    D3D_FEATURE_LEVEL requested = D3D_FEATURE_LEVEL_11_0, actual;
    CHECK("D3D11CreateDevice", D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0,
        &requested, 1, D3D11_SDK_VERSION, device.out(), &actual, context.out()));
    const char *shader =
        "float4 VS(uint id : SV_VertexID) : SV_POSITION {"
        "float2 p[3] = {float2(-0.8,-0.8),float2(0.8,-0.8),float2(0,0.8)};"
        "return float4(p[id],0,1); }"
        "float4 PS() : SV_TARGET { return float4(1,0,0,1); }";
    OwnedCOM<ID3DBlob> vsCode, psCode;
    CHECK("compile-VS", D3DCompile(shader, std::strlen(shader), "original-fixture", nullptr, nullptr, "VS", "vs_5_0", 0, 0, vsCode.out(), nullptr));
    CHECK("compile-PS", D3DCompile(shader, std::strlen(shader), "original-fixture", nullptr, nullptr, "PS", "ps_5_0", 0, 0, psCode.out(), nullptr));
    OwnedCOM<ID3D11VertexShader> vs;
    OwnedCOM<ID3D11PixelShader> ps;
    CHECK("create-VS", device->CreateVertexShader(vsCode->GetBufferPointer(), vsCode->GetBufferSize(), nullptr, vs.out()));
    CHECK("create-PS", device->CreatePixelShader(psCode->GetBufferPointer(), psCode->GetBufferSize(), nullptr, ps.out()));
    D3D11_TEXTURE2D_DESC td = {};
    td.Width = td.Height = 64; td.MipLevels = td.ArraySize = 1;
    td.Format = DXGI_FORMAT_R8G8B8A8_UNORM; td.SampleDesc.Count = 1;
    td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_RENDER_TARGET;
    OwnedCOM<ID3D11Texture2D> target, staging;
    CHECK("render-texture", device->CreateTexture2D(&td, nullptr, target.out()));
    td.Usage = D3D11_USAGE_STAGING; td.BindFlags = 0; td.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    CHECK("staging-texture", device->CreateTexture2D(&td, nullptr, staging.out()));
    OwnedCOM<ID3D11RenderTargetView> view;
    CHECK("render-view", device->CreateRenderTargetView(target.p, nullptr, view.out()));
    D3D11_RASTERIZER_DESC rd = {}; rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE;
    OwnedCOM<ID3D11RasterizerState> rasterizer;
    CHECK("rasterizer", device->CreateRasterizerState(&rd, rasterizer.out()));
    context->RSSetState(rasterizer.p);
    context->OMSetRenderTargets(1, &view.p, nullptr);
    D3D11_VIEWPORT viewport = {0, 0, 64, 64, 0, 1}; context->RSSetViewports(1, &viewport);
    const float black[] = {0, 0, 0, 1}; context->ClearRenderTargetView(view.p, black);
    context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    context->VSSetShader(vs.p, nullptr, 0); context->PSSetShader(ps.p, nullptr, 0);
    context->Draw(3, 0);
    context->CopyResource(staging.p, target.p);
    D3D11_MAPPED_SUBRESOURCE mapped;
    CHECK("readback", context->Map(staging.p, 0, D3D11_MAP_READ, 0, &mapped));
    const auto *pixels = static_cast<const unsigned char *>(mapped.pData);
    unsigned char center[4], corner[4];
    std::memcpy(center, pixels + 32 * mapped.RowPitch + 32 * 4, 4); std::memcpy(corner, pixels, 4);
    context->Unmap(staging.p, 0);
    bool pass = center[0] == 255 && center[1] == 0 && center[2] == 0 && center[3] == 255 &&
                corner[0] == 0 && corner[1] == 0 && corner[2] == 0 && corner[3] == 255;
    std::printf("{\"workload\":\"d3d11-triangle\",\"featureLevel\":%u,\"pixelsVerified\":%s}\n", actual, pass ? "true" : "false");
    return pass ? 0 : 2;
}

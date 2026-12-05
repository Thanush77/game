// Original D3D11 workload. Verifies pixels produced through the actual D3D API.
// GS must receive the actual per-vertex register payload from VS. SV_Position
// emits DCL_INPUT_SIV in a geometry shader and exercises DXMT's GS SIV path.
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
static int compile_shader(const char *source, const char *entry, const char *profile,
                          const char *stage, OwnedCOM<ID3DBlob> &code) {
    OwnedCOM<ID3DBlob> diagnostics;
    HRESULT hr = D3DCompile(source, std::strlen(source), "original-geometry-fixture",
                            nullptr, nullptr, entry, profile, 0, 0,
                            code.out(), diagnostics.out());
    if (FAILED(hr)) {
        if (diagnostics.p) {
            std::fwrite(diagnostics->GetBufferPointer(), 1, diagnostics->GetBufferSize(), stderr);
            std::fflush(stderr);
        }
        return failure(stage, hr);
    }
    return 0;
}
#define CHECK(stage, expression) do { HRESULT hr = (expression); if (FAILED(hr)) return failure(stage, hr); } while (0)
int main() {
    OwnedCOM<ID3D11Device> device;
    OwnedCOM<ID3D11DeviceContext> context;
    D3D_FEATURE_LEVEL requested = D3D_FEATURE_LEVEL_11_0, actual;
    CHECK("D3D11CreateDevice", D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0,
        &requested, 1, D3D11_SDK_VERSION, device.out(), &actual, context.out()));
    const char *shader = R"HLSL(
        struct Vertex { float4 pos : SV_Position; float2 payload : TEXCOORD0; };
        struct Pixel { float4 pos : SV_Position; float4 color : COLOR0; };
        Vertex VS(uint id : SV_VertexID) {
            float2 p[3] = {float2(-0.8,-0.8),float2(0.8,-0.8),float2(0,0.8)};
            Vertex v; v.pos = float4(p[id],0,1);
            v.payload = float2(float(id), float(id)+7.0); return v;
        }
        [maxvertexcount(3)]
        void GS(triangle Vertex v[3], inout TriangleStream<Pixel> stream) {
            bool good = all(v[0].payload == float2(0.0,7.0)) &&
                        all(v[1].payload == float2(1.0,8.0)) &&
                        all(v[2].payload == float2(2.0,9.0));
            for(uint i=0;i<3;i++) { Pixel p; p.pos=v[i].pos;
                p.color=good ? float4(1,0,0,1) : float4(0,0,1,1); stream.Append(p); }
        }
        float4 PS(Pixel p) : SV_Target { return p.color; }
    )HLSL";
    OwnedCOM<ID3DBlob> vsCode, gsCode, psCode;
    if (compile_shader(shader, "VS", "vs_5_0", "compile-VS", vsCode)) return 1;
    if (compile_shader(shader, "GS", "gs_5_0", "compile-GS", gsCode)) return 1;
    if (compile_shader(shader, "PS", "ps_5_0", "compile-PS", psCode)) return 1;
    // Print the actual declaration bytecode before calling the translator.
    OwnedCOM<ID3DBlob> assembly;
    if (SUCCEEDED(D3DDisassemble(gsCode->GetBufferPointer(), gsCode->GetBufferSize(), 0, nullptr, assembly.out()))) {
        std::fwrite(assembly->GetBufferPointer(), 1, assembly->GetBufferSize(), stderr);
        std::fflush(stderr);
    }
    OwnedCOM<ID3D11VertexShader> vs;
    OwnedCOM<ID3D11GeometryShader> gs;
    OwnedCOM<ID3D11PixelShader> ps;
    CHECK("create-VS", device->CreateVertexShader(vsCode->GetBufferPointer(), vsCode->GetBufferSize(), nullptr, vs.out()));
    CHECK("create-GS", device->CreateGeometryShader(gsCode->GetBufferPointer(), gsCode->GetBufferSize(), nullptr, gs.out()));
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
    context->GSSetShader(gs.p, nullptr, 0);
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
    std::printf("{\"workload\":\"d3d11-geometry\",\"featureLevel\":%u,\"pixelsVerified\":%s}\n", actual, pass ? "true" : "false");
    return pass ? 0 : 2;
}

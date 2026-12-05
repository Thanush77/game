#define COBJMACROS
#include <windows.h>
#include <d3d11.h>
#include "PreparedTriangleData.h"

enum { WIDTH=128, HEIGHT=128, FRAME_COUNT=96 };
static ID3D11Device *device;
static ID3D11DeviceContext *context;
static ID3D11Texture2D *target,*staging;
static ID3D11RenderTargetView *view;
static ID3D11Buffer *vertices,*constant;
static ID3D11VertexShader *vertex_shader;
static ID3D11PixelShader *pixel_shader;
static ID3D11InputLayout *layout;
static ID3D11RasterizerState *rasterizer;
static D3D11_MAPPED_SUBRESOURCE mapped;
static const D3D11_TEXTURE2D_DESC target_description={WIDTH,HEIGHT,1,1,DXGI_FORMAT_R8G8B8A8_UNORM,{1,0},D3D11_USAGE_DEFAULT,D3D11_BIND_RENDER_TARGET,0,0};
static const D3D11_TEXTURE2D_DESC staging_description={WIDTH,HEIGHT,1,1,DXGI_FORMAT_R8G8B8A8_UNORM,{1,0},D3D11_USAGE_STAGING,0,D3D11_CPU_ACCESS_READ,0};
static const D3D11_BUFFER_DESC vertex_description={48,D3D11_USAGE_DEFAULT,D3D11_BIND_VERTEX_BUFFER,0,0,0};
static const D3D11_BUFFER_DESC constant_description={16,D3D11_USAGE_DEFAULT,D3D11_BIND_CONSTANT_BUFFER,0,0,0};
static const D3D11_SUBRESOURCE_DATA initial_vertices={triangle_positions[0],0,0};
static const D3D11_INPUT_ELEMENT_DESC position_description={"POSITION",0,DXGI_FORMAT_R32G32B32A32_FLOAT,0,0,D3D11_INPUT_PER_VERTEX_DATA,0};
static const D3D11_VIEWPORT viewport={0,0,WIDTH,HEIGHT,0,1};
static const D3D11_RASTERIZER_DESC rasterizer_description={D3D11_FILL_SOLID,D3D11_CULL_NONE,FALSE,0,0,0,TRUE,FALSE,FALSE,FALSE};
static const UINT stride=16,offset=0;
static const float clear_color[4]={0,0,0,1};
static const float colors[2][4]={{1,0,0,1},{0,1,0,1}};

void TriangleMain(void) {
    if(FAILED(D3D11CreateDevice(NULL,D3D_DRIVER_TYPE_HARDWARE,NULL,0,NULL,0,D3D11_SDK_VERSION,&device,NULL,&context)))ExitProcess(1);
    if(FAILED(ID3D11Device_CreateTexture2D(device,&target_description,NULL,&target)))ExitProcess(2);
    if(FAILED(ID3D11Device_CreateTexture2D(device,&staging_description,NULL,&staging)))ExitProcess(3);
    if(FAILED(ID3D11Device_CreateRenderTargetView(device,(ID3D11Resource *)target,NULL,&view)))ExitProcess(4);
    if(FAILED(ID3D11Device_CreateBuffer(device,&vertex_description,&initial_vertices,&vertices)))ExitProcess(5);
    if(FAILED(ID3D11Device_CreateBuffer(device,&constant_description,NULL,&constant)))ExitProcess(6);
    if(FAILED(ID3D11Device_CreateVertexShader(device,vertex_bytecode,sizeof(vertex_bytecode),NULL,&vertex_shader)))ExitProcess(7);
    if(FAILED(ID3D11Device_CreatePixelShader(device,pixel_bytecode,sizeof(pixel_bytecode),NULL,&pixel_shader)))ExitProcess(8);
    if(FAILED(ID3D11Device_CreateInputLayout(device,&position_description,1,vertex_bytecode,sizeof(vertex_bytecode),&layout)))ExitProcess(9);
    if(FAILED(ID3D11Device_CreateRasterizerState(device,&rasterizer_description,&rasterizer)))ExitProcess(12);
    ID3D11DeviceContext_IASetInputLayout(context,layout);
    ID3D11DeviceContext_IASetVertexBuffers(context,0,1,&vertices,&stride,&offset);
    ID3D11DeviceContext_IASetPrimitiveTopology(context,D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    ID3D11DeviceContext_VSSetShader(context,vertex_shader,NULL,0);
    ID3D11DeviceContext_PSSetShader(context,pixel_shader,NULL,0);
    ID3D11DeviceContext_PSSetConstantBuffers(context,0,1,&constant);
    ID3D11DeviceContext_OMSetRenderTargets(context,1,&view,NULL);
    ID3D11DeviceContext_RSSetViewports(context,1,&viewport);
    ID3D11DeviceContext_RSSetState(context,rasterizer);
    for(UINT frame=0;frame<FRAME_COUNT;frame++) {
        ID3D11DeviceContext_UpdateSubresource(context,(ID3D11Resource *)vertices,0,NULL,triangle_positions[frame&15],0,0);
        ID3D11DeviceContext_UpdateSubresource(context,(ID3D11Resource *)constant,0,NULL,colors[frame&1],0,0);
        ID3D11DeviceContext_ClearRenderTargetView(context,view,clear_color);
        ID3D11DeviceContext_Draw(context,3,0);
        ID3D11DeviceContext_CopyResource(context,(ID3D11Resource *)staging,(ID3D11Resource *)target);
        if(FAILED(ID3D11DeviceContext_Map(context,(ID3D11Resource *)staging,0,D3D11_MAP_READ,0,&mapped)))ExitProcess(10);
        const UINT *pixels=mapped.pData;
        UINT center=pixels[(HEIGHT/2)*(mapped.RowPitch/4)+WIDTH/2];
        UINT expected=(frame&1) ? 0xff00ff00U : 0xff0000ffU;
        if(center!=expected || pixels[0]!=0xff000000U)ExitProcess(11);
        ID3D11DeviceContext_Unmap(context,(ID3D11Resource *)staging,0);
        Sleep(33);
    }
    ID3D11InputLayout_Release(layout);
    ID3D11RasterizerState_Release(rasterizer);
    ID3D11PixelShader_Release(pixel_shader);
    ID3D11VertexShader_Release(vertex_shader);
    ID3D11Buffer_Release(constant);
    ID3D11Buffer_Release(vertices);
    ID3D11RenderTargetView_Release(view);
    ID3D11Texture2D_Release(staging);
    ID3D11Texture2D_Release(target);
    ID3D11DeviceContext_Release(context);
    ID3D11Device_Release(device);
    ExitProcess(0);
}

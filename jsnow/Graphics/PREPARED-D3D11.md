# Prepared Windows DirectX 11 sample

## Real DirectX game extension, 4 November

Native-display update: current build20261104132341 adds CAMetalLayer display,
normal up-to120Hz request/pacing and actual drawable presentation timestamps.
Short current steady timing119.98899/s;separate creator-confirmed native manual
run119.95241/s over13.67209s. Startup gaps/zero-time records remain explicitly
retained. Native PNG work disabled;GPU samples capped17,timing ring4096.
See `Reports/local/jsnow-m5-20261102/native-presentation-device-receipt-v1.json`
and game2/JSNOW-M6-STATUS.md. The snapshot-only M5/M4 evidence below is historical;
the newer native mode does implement pacing. AAA/long heat remain unqualified.

The complete small-game path now runs on the physical iPhone. Official build
20261104130210/PID22740 produces17distinct GPU frames automatically and4683
frames/4680unique hashes in the separate27.072590333-second manual session;
native Windows exit/cleanup pass. Creator confirms the ball, held paddle controls
and Exit. Canonical receipt:
`Reports/local/jsnow-m5-20261102/directx-game-device-receipt-v1.json`.
No displayed-FPS/AAA/long-heat claim. Present is currently a snapshot diagnostic,
without display-vsync pacing; native presentation/timing is the next M6 task.

`PreparedGraphicsBackend.h` exposes an owned graphics context for composition
with `PreparedWin32` through `PreparedBackendRouter`. Object tables and mapped
texture ranges are distinct from the image, stack, thread state and CRT heap.
Guest handles/method tokens remain checked; an unsupported call is a stop.

The source-built GPL Trainraider/Pong PE now creates a windowed BGRA8 swap chain,
backbuffer/RTV, dynamic shader-resource texture, point/clamp sampler, six-vertex
float3/float2 layout and its embedded VS/PS. Initial physical builds pass these
actual constructor calls. Those early attempts had not yet rendered the game. See
`Reports/local/jsnow-m5-20261102/directx-device-auto-v1.json` onward for the
executed prefixes and the final v6 reports for actual gameplay evidence.

Dynamic WRITE_DISCARD mapping returns a checked guest address over a shared
Metal buffer used directly as the texture's backing. Its row pitch follows the
device's linear-texture alignment. Staging READ mapping stays separate. Texture
sizes/formats/usages, backing references, map permissions and total allocation
are bounded. Shader reflection supplies the real argument-table offsets and
GPU resource IDs; the backend admits only the bounded s0/t0 layout it supports.
PS preparation may wait for its vertex peer because the game creates PS first.

The six-vertex path samples the actual game framebuffer through the translated
pixel shader. Present captures actual completed GPU output. Opaque BGRA window
composition ignores alpha only for the diagnostic image; raw pixels/hashes and
the original shader are unchanged. PNG/readback and synchronous GPU waits are
diagnostic overhead, not the final display or a 120-FPS claim. The original M4
triangle path below is retained as historical qualification; its physical
evidence does not automatically qualify this newer implementation.

Builder: `Scripts/build_jsnow_directx_game_ios.py`. Runtime/UI:
`PreparedDirectXGame.mm`, `../Tests/PreparedDirectXGameApp.swift`. Held input
queues real WM_KEYDOWN/WM_KEYUP and Exit queues WM_CLOSE. No second Pong game
implementation, pre-rendered game footage or runtime x86 interpreter is linked.

## Earlier M4 sample qualification

Persistent execution also runs the unchanged PE on the physical iPhone in 59
slices with 58 yields, retaining CPU/backend state. Every one of its 96 GPU
frame hashes matches the earlier one-shot run. Build 20261102141929, PID 19776;
7,397 native / 0 interpreted instructions, 799 API calls, exit 0, debugger 0.
Evidence: `Reports/local/jsnow-m5-20261102/prepared-sessions-device-receipt.json`.
This is session resumption evidence, not a game or 120 FPS/heat qualification.

`Tests/Fixtures/JsnowPreparedD3D11.c` is an owned ordinary Windows C executable.
It calls D3D11CreateDevice and standard D3D11 COM interfaces. The sample creates
textures, buffers, shaders, input layout and rasterizer state; updates vertex and
constant buffers; clears and draws; copies the render target to staging; maps it;
checks actual center/corner pixels in the Windows code; and releases its objects.

The build generates 16 rotations of three vertex positions. Those are geometry
inputs, not rendered images. Every displayed image must be rasterized by the
Metal GPU following the Windows program's own Draw call. Vertex/constant-buffer
updates happen in that program's original control flow. Its 96-frame loop sleeps
33 ms per frame for visible observation; it is not a 120 FPS benchmark or a game.

`PreparePE.py` prepares all reachable instructions before signing. Normal Win64
unwind records are range-checked as metadata; exception handlers/chained unwind
remain unsupported. Compiler padding NOPs, 32/64-bit CMOV and known import tail
thunks are admitted with their CPU semantics. A separate conditional-move/padding
and tail-thunk fixture extends the host CPU controls. There is no runtime x86
decoder/interpreter or executable-memory generation in the sample application.

`PreparedPE.c` supplies a trusted native backend interface. Guest image/stack
access stays checked. The graphics backend exposes separate read-only object/
vtable data and temporarily readable mapped staging bytes. Guest values never
become host function or Objective-C pointers. Checked tokens resolve methods;
backend calls use the Win64 register/stack argument layout and verified return
frame. The console-only entry point still supplies no backend.

Argument widths follow the method signature: UINT/DWORD/enum parameters use
their low 32 bits, while pointers and SIZE_T retain all 64 bits. The upper half
of Win64 stack slots is not required to be initialized for 32-bit parameters.
The first combined device run exposed that distinction at UpdateSubresource;
its failed raw report is retained rather than relabeled as success.

`PreparedD3D11.mm` implements the narrow sample path with real Metal resources:

| Interface | Implemented sample methods |
|---|---|
| Global | D3D11CreateDevice, bounded Sleep |
| Device | CreateBuffer, CreateTexture2D, CreateRenderTargetView, CreateInputLayout, CreateVertexShader, CreatePixelShader, CreateRasterizerState |
| Context | VS/PSSetShader, IASetInputLayout/VertexBuffers/PrimitiveTopology, PSSetConstantBuffers, OMSetRenderTargets, RSSetState/Viewports, UpdateSubresource, ClearRenderTargetView, Draw, CopyResource, Map, Unmap |
| Objects | Bounded AddRef/Release handle operations |

This is not full D3D11 or full COM. The supported descriptors are deliberately
checked: 128×128 RGBA8 target/staging textures, float4 position vertices, one
constant buffer, a single vertex/pixel shader pair, no culling and triangle-list
draws. General resource-reference semantics, threading, DXGI/swap chains,
textures/samplers, indexed drawing, additional shader stages and queries remain
unsupported. Invalid or unsupported calls stop; they are not reported as
successful no-ops. QueryInterface and GetAsyncKeyState are not implemented here.

Shaders are prepared before Windows execution, and CreateVertexShader/
CreatePixelShader reuse those verified prepared libraries. The narrow backend
pairs the single vertex shader when preparing the pixel shader; it does not
claim general pipeline specialization. Clear/draw/copy currently wait for GPU
completion for correctness. Removing those waits requires proper resource and
frame synchronization in later performance work.

The internal SwiftUI app displays PNG snapshots of actual GPU readbacks received
from the Windows Map path. This observation path is diagnostic overhead; it is
not the final low-overhead display implementation. Reports contain the original
PE hash, native/interpreted instruction counts, called method identities,
per-image SHA-256/pixel probes, object cleanup and debugger state. The actual
Windows exit and readback checks must pass before component success is recorded.

Builder: `Scripts/build_jsnow_prepared_d3d11_ios.py`. It preserves the existing
internal app/account identity, reuses verified compiler inputs, builds sequentially
and signs through Apple's existing profile. It never installs an app or modifies
a user's game, save or Telegram payload. Physical build20261102130857 passes:
7,397native/0interpreted instructions,799API calls,96draws,16distinct GPU images,
correct per-frame Windows readback checks, exit0 and no live guest handles. No
debugger is attached. Receipt: Reports/local/jsnow-m4-20261102/prepared-d3d11-device-receipt.json.
This qualifies the bounded sample path. General user-upload preparation and
AAA gameplay/120 FPS/long-session heat remain separate unfinished milestones.

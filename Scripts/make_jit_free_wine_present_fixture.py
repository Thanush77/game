#!/usr/bin/env python3
"""Stage an ordinary Win64 window + D3D11 presentation workload.

Reuses the verified original Wine/DXMT closure of jit-free-wine-d3d unchanged.
Builds only the small fixture executable; nothing is executed and no game,
runtime or gameplay file changes. The expected.json written here describes
the exported results a host or device harness should read.
"""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-present')
parser.add_argument('--closure',type=Path,default=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-d3d',
    help='Staged fixture folder whose verified windows/system32 closure, apiset and licenses are reused')
args=parser.parse_args();digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
d3d=args.closure.resolve()
d3d_expected=json.loads((d3d/'expected.json').read_text())
changed=[p for p,sha in d3d_expected['sha256'].items() if p.startswith('windows/') or p in ('apiset.bin','WINE-COPYING.LIB','DXMT-COPYING.GPL-3.0') if digest(d3d/p)!=sha]
if changed:raise RuntimeError('Changed original Wine/DXMT closure: '+', '.join(changed))
out=args.output.resolve();system=out/'windows/system32';system.mkdir(parents=True,exist_ok=True)
source=ROOT/'Tests/Fixtures/JitFreeWinePresentProcess.c'
compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
subprocess.run([str(compiler),'-O2','-Wall','-Wextra','-Werror','-nostdlib','-Wl,--subsystem,windows',
    '-Wl,--entry,PresentProcessMain','-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
    str(source),'-luser32','-lkernel32','-o',str(out/'present-main.exe')],check=True)
for path in (d3d/'windows/system32').glob('*.dll'):shutil.copy2(path,system/path.name)
for name in ('apiset.bin','WINE-COPYING.LIB','DXMT-COPYING.GPL-3.0'):shutil.copy2(d3d/name,out/name)
paths=[out/'present-main.exe',out/'apiset.bin',out/'WINE-COPYING.LIB',out/'DXMT-COPYING.GPL-3.0',*sorted(system.glob('*.dll'))]
stages={'1':'RegisterClassExW','2':'CreateWindowExW 640x480 client, shown, first message pump',
    '3':'Load original dxgi.dll + CreateDXGIFactory1 export','4':'Load original d3d11.dll + D3D11CreateDevice export',
    '5':'CreateDXGIFactory1','6':'EnumAdapters1(0) + GetDesc1 (failure falls back to the default adapter)',
    '7':'D3D11CreateDevice, levels 11_0/10_1/10_0','8':'IDXGIFactory1::CreateSwapChain on the HWND (640x480 RGBA8, 2 buffers, FLIP_DISCARD)',
    '9':'GetBuffer(0) + CreateRenderTargetView','10':'Staging texture for readback',
    '11':'Geometry: VS + input layout + immutable vertex buffer','12':'Colour: PS + dynamic constant buffer',
    '13':'Texture: PS + immutable 4x4 texture + SRV + point/clamp sampler','14':'Rasterizer state',
    '15':'First frame encoded (clear + both draws)','16':'First-frame readback matches all probes',
    '17':'First Present(1,0) succeeded','18':'Every Present succeeded','19':'Last-frame readback matches all probes',
    '20':'ID3D11Device5/ID3D11DeviceContext4 + CreateFence + 3 events (runs after device creation even if swap chain/RTV failed)',
    '21':'Fence events set via DXMT listener thread: value already reached, signal-then-register, register-then-signal (no early set)',
    '22':'Cleanup: device refcount 0 (command queue destroyed, listener thread joined) and DestroyWindow succeeded'}
probes=[dict(x=320,y=60,path='clear'),dict(x=160,y=300,path='colour'),dict(x=400,y=200,path='texture',texel=[2,1]),
    dict(x=400,y=300,path='texture',texel=[2,2]),dict(x=400,y=420,path='texture',texel=[2,3]),dict(x=600,y=140,path='texture',texel=[3,1])]
result=dict(scope='Ordinary Win64 window + D3D11 swap chain presenting visible frames, plus ID3D11Fence events through the DXMT shared-event listener thread; original Wine/DXMT; no GTA',
    sourceSHA256=digest(source),scriptSHA256=digest(Path(__file__)),compilerSHA256=digest(compiler),
    closureFolder=str(d3d.relative_to(ROOT)),closureExpectedSHA256=digest(d3d/'expected.json'),
    sha256={str(p.relative_to(out)):digest(p) for p in paths},
    shaderProvenance='Wine dlls/d3d11/tests/d3d11.c (LGPL-2.1-or-later): default_vs_code, ps_color_code, test_texture ps_code; unchanged bytes, DXBC checksums valid',
    entryPoint='PresentProcessMain',diagnosticOnly=True,executed=False,physicalIPhoneTested=False,gtaVTested=False,
    stages=stages,
    exports=dict(progress=['PresentProcessStage','PresentProcessChecks','PresentProcessFailedStage','PresentProcessHRESULT','PresentProcessError'],
        perPathHRESULT=['PresentProcessGeometryHRESULT','PresentProcessColourHRESULT','PresentProcessTextureHRESULT',
                        'PresentProcessReadbackHRESULT','PresentProcessFirstPresentHRESULT','PresentProcessLastNonOkPresentHRESULT'],
        device=['PresentProcessAdapterFallback','PresentProcessFeatureLevel','PresentProcessAdapterVendor',
                'PresentProcessAdapterDevice','PresentProcessAdapterVideoMemory','PresentProcessHwnd',
                'PresentProcessClientWidth','PresentProcessClientHeight'],
        frames=['PresentProcessFrameTarget (input, default 120, minimum 2)','PresentProcessFramesPresented',
                'PresentProcessPresentFailures','PresentProcessColourMapFailures','PresentProcessMessages'],
        pixels=['PresentProcessPixels[2][6] (DWORD R|G<<8|B<<16|A<<24; [0]=first frame, [1]=last)',
                'PresentProcessPixelMismatch[2] (bit per probe; 0xffffffff = Map failed)'],
        timing=['PresentProcessStartupMicroseconds','PresentProcessLoopMicroseconds',
                'PresentProcessMinPresentMicroseconds','PresentProcessMaxPresentMicroseconds'],
        fence=['PresentProcessFenceHRESULT','PresentProcessFenceWait[3] (WaitForSingleObject result; 0xfffffffe = not run)',
               'PresentProcessFenceEarlyWait (must be 0x102 WAIT_TIMEOUT)','PresentProcessFenceWaitMicroseconds[3]',
               'PresentProcessFenceCompletedValue (>= 2)'],
        cleanup=['PresentProcessDeviceReferencesLeft',
                 'PresentProcessCleanupStep (1 started, 2 children released, 3 swap chain released, 4 final device release called, 5 device released, 6 window destroyed, 7 libraries freed; stuck at 4 = queue/listener join hang)']),
    probes=probes,
    expectedPixels=dict(firstFrame=['0xffff0000','0xff00ff00','0xff00ffff','0xffff00ff','0xffffffff','0x00000000'],
                        lastFrame=['0xffffff00','0xff0000ff','0xff00ffff','0xffff00ff','0xffffffff','0x00000000']),
    isolation=dict(clearPresent='Runs whenever stages 1-9 pass, even if geometry/colour/texture fail',
        textureVsColour='Texture path depends only on geometry, not on the colour path',
        visibleMotion='Clear band and colour quad sweep once a second between the verified frames',
        vsyncHint='Average Present interval near 16.7 ms suggests real display pacing; near 0 suggests no-op presentation'),
    success=dict(returnValue=0,PresentProcessChecks=0x7ffffe,PresentProcessStage=22,PresentProcessFenceWait=[0,0,0],
                 PresentProcessFenceEarlyWait=0x102,PresentProcessCleanupStep=7,PresentProcessFailedStage=0,
                 PresentProcessPresentFailures=0,PresentProcessPixelMismatch=[0,0],PresentProcessDeviceReferencesLeft=0))
(out/'expected.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(dict(status='STAGED_NOT_EXECUTED',files=len(paths),mainSHA256=result['sha256']['present-main.exe'],noGameFilesChanged=True)))

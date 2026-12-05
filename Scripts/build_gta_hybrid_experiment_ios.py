#!/usr/bin/env python3
"""Build/sign a separate real Windows GTA loader experiment; never install it.

Reuses only hash-matched original native providers and no-JIT Blink. Diagnostic
inputs are incomplete game assets, so this build cannot qualify gameplay.
"""
import argparse
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jit-free-compute-20261005/after-render-pipeline/ios-d3d'


def sha(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--native-memory', action='store_true', help='Opt in to the exact original NTDLL native memory candidate.')
    parser.add_argument('--api-backing-updates', action='store_true', help='Opt in to exclusive UC API updates after guest backing is mapped.')
    parser.add_argument('--session', action='store_true', help='Run real CreateProcess with private child graphics/native memory providers under one deadline.')
    parser.add_argument('--winsock', action='store_true', help='Enable checked offline native Wine hostname/numeric resolver services.')
    parser.add_argument('--winsock-fixture', action='store_true', help='Run an authored ordinary Windows Winsock smoke fixture instead of GTA; never qualifies GTA.')
    parser.add_argument('--crypt32', action='store_true', help='Enable checked original Wine native certificate services.')
    parser.add_argument('--crypt32-fixture', action='store_true', help='Run an authored Crypt32 Windows fixture; never qualifies GTA.')
    parser.add_argument('--opengl-lifecycle', action='store_true', help='Enable headless OpenGL DLL/thread initialization, without a GL context/renderer.')
    parser.add_argument('--opengl-fixture', action='store_true', help='Run an authored no-context OpenGL lifecycle fixture; never qualifies graphics/GTA.')
    parser.add_argument('--services-fixture', action='store_true', help='Exercise original Crypt32, headless GL and ANSI USER in one authored Windows process.')
    parser.add_argument('--authored-fixture',choices=['presentation','memory-status'],help='Independent ordinary Windows fixture; does not launch or qualify GTA.')
    parser.add_argument('--slice-instructions',type=int,default=20000,help='Bounded cooperative CPU instructions per slice; total startup deadline is unchanged.')
    parser.add_argument('--diagnostic-timeout-ms',type=int,default=60000,help='Bounded diagnostic duration, at most180000ms; separate from the requested10-second loading-screen target.')
    parser.add_argument('--split-roots',action='store_true',help='Explicit C: Wine / D: game capabilities; diagnostic inputs remain incomplete.')
    parser.add_argument('--block-dispatch',action='store_true',help='Explicit experimental decoded-data CPU blocks; no host code emission.')
    parser.add_argument('--block-profile',action='store_true',help='Bounded sampled CPU block inputs for a separate build-time compilation experiment.')
    parser.add_argument('--quiet-runtime',action='store_true',help='Disable per-call traces and thread/stack dumps; retain result counters, fault evidence and deadlines.')
    parser.add_argument('--aot-blocks',type=Path,help='Explicit reviewed generated CPU-block folder, compiled and signed with this separate probe. No runtime code generation.')
    parser.add_argument('--aot-chunked',action='store_true',help='Explicit repeated signed CPU batches with shared checked data views and <=1024-instruction deadline checks.')
    parser.add_argument('--samplers',action='store_true',help='Explicit checked original Metal sampler factories; no native pointer crosses the guest boundary.')
    parser.add_argument('--shader-translation',action='store_true',help='Checked original SM50 translator and guest-owned bitcode data mappings; requires direct backing.')
    parser.add_argument('--shader-object-limit',type=int,default=1024,help='Explicit bounded shader/compiler object capacity,1024..16384. Byte budgets remain enforced.')
    parser.add_argument('--game-textures',action='store_true',help='Bounded larger textures/mipmaps and BC formats when the Metal device supports them.')
    parser.add_argument('--debug-lines',action='store_true',help='Profiling: add line-level debug info (-g) to C objects; same optimization.')
    parser.add_argument('--opcode-histogram',action='store_true',help='Diagnostic: count generic-handler instructions by opcode in the runtime report.')
    parser.add_argument('--small-page-caches',action='store_true',help='A/B baseline: 64-entry data and code page caches (the previous sizes).')
    parser.add_argument('--pause-yield',type=int,default=0,help='End a guest thread slice after this many PAUSE instructions (pause-loop exit); 0 disables.')
    parser.add_argument('--native-object-cache',action='store_true',help='Bounded retained native function/pipeline cache; records hits/misses and factory CPU time.')
    parser.add_argument('--scalar-rep',action='store_true',help='Use the original scalar REP copy/fill path for a controlled performance comparison.')
    parser.add_argument('--game-render',action='store_true',help='Checked original game render passes and ordinary draw command batches.')
    parser.add_argument('--window-surfaces',action='store_true',help='Owned Windows HWND to real UIKit CAMetalLayer; no native Wine HWND forwarding.')
    parser.add_argument('--direct-backing',action='store_true',help='Explicit borrowed aligned data pages in the non-linear interpreter; no JIT or executable host mapping.')
    parser.add_argument('--producer-buffers',action='store_true',help='Checked CPU-producer shared buffers and private buffers; no guest pointer reaches Metal or native contents reaches guest.')
    parser.add_argument('--shared-events',action='store_true',help='Original native shared-event creation/value/signal, with checked same-device opaque handles.')
    parser.add_argument('--frame-copy',action='store_true',help='Exact signed CPU byte-copy loop with checked data views; no guest operation skipped.')
    parser.add_argument('--memory-search',action='store_true',help='Exact signed comparison/cursor-loop semantics with current bytes, permissions and budgets.')
    parser.add_argument('--idle-publication',action='store_true',help='Skip redundant outgoing publications only when no guest instruction was attempted after the last complete publication.')
    parser.add_argument('--product-pc-games',action='store_true',help='Build the PC Games app (local.PCGameRuntime): Play runs installed GTA from Documents/Incoming/GTA5 in a long session; no game files are bundled.')
    parser.add_argument('--telegram-client',action='store_true',help='Embed official TDLib and the consent-based Saved Messages download flow in PC Games.')
    parser.add_argument('--telegram-config',type=Path,default=ROOT / 'Reports/local/TelegramConfig.plist',help='Local application API credentials; values are never written to build reports.')
    parser.add_argument('--frame-capture',action='store_true',help='Diagnostic: save selected presented frames (raw BGRA + stats) to Documents.')
    parser.add_argument('--cpu-topology-host',action='store_true',help='Describe the device processors (counts, masks, logical-processor records) instead of one processor; the cooperative scheduler is unchanged.')
    parser.add_argument('--signing-profile',type=Path,help='Renewed profile for local.RuntimeDeviceProbe only.')
    parser.add_argument('--private-memory-mib',type=int,default=64,help='Explicit per-process private interpreted data budget, 1..1536 MiB. Over512 enables diagnostic overrides; over768 requires a bounded2GiB interpreter. Default remains64.')
    parser.add_argument('--kernel-object-limit',type=int,default=128,help='Explicit bounded NT object slots per process,128..4096. Default remains128.')
    parser.add_argument('--native-call-limit',type=int,default=4096,help='Explicit per-category call budget per process,1..1048576; deadline still enforced. Default remains4096.')
    parser.add_argument('--thread-limit',type=int,default=16,help='Explicit retained guest thread slots,16..256; exited handle identities remain valid. Default remains16.')
    args = parser.parse_args()
    if args.telegram_client and not args.product_pc_games:
        raise RuntimeError('Telegram downloads belong to the PC Games product')
    telegram = None
    if args.telegram_client:
        from telegram_build_inputs import load_telegram_inputs
        telegram = load_telegram_inputs(args.telegram_config)
    if args.authored_fixture and (not args.session or args.winsock_fixture or args.crypt32_fixture or args.opengl_fixture or args.services_fixture):
        raise RuntimeError('Authored fixture requires session and an exclusive fixture selector')
    if args.authored_fixture=='presentation' and not all((args.window_surfaces,args.game_render,args.shader_translation,args.producer_buffers,args.shared_events)):
        raise RuntimeError('Presentation requires the complete graphics path')
    if args.quiet_runtime and args.block_profile:raise RuntimeError('Quiet comparison requires block profiling disabled')
    if not 1024<=args.shader_object_limit<=16384:raise RuntimeError('Shader object capacity out of range')
    if not 1<=args.native_call_limit<=1048576:raise RuntimeError('Native call budget out of range')
    if not 16<=args.thread_limit<=256:raise RuntimeError('Thread capacity out of range')
    if not 0<=args.pause_yield<=4096:raise RuntimeError('PAUSE yield threshold must be 0..4096')
    if args.block_profile and not args.block_dispatch:raise RuntimeError('Block profiling requires block dispatch')
    if args.frame_copy and not args.block_dispatch:raise RuntimeError('Frame-copy dispatch requires block dispatch')
    if args.memory_search and not args.block_dispatch:raise RuntimeError('Memory search requires block dispatch')
    if args.aot_blocks and not args.block_dispatch:raise RuntimeError('Compiled CPU blocks require block dispatch')
    if args.aot_chunked and not args.aot_blocks:raise RuntimeError('Repeated borrowing requires reviewed signed CPU blocks')
    if not 1 <= args.slice_instructions <= 10000000:raise RuntimeError('Bounded CPU slice required')
    if not 1 <= args.diagnostic_timeout_ms <= (86400000 if args.product_pc_games else 180000):raise RuntimeError('Bounded diagnostic timeout required')
    if args.product_pc_games and not (args.split_roots and args.session and args.quiet_runtime):
        raise RuntimeError('PC Games plays the installed game folder in a quiet owned session')
    if not 1 <= args.private_memory_mib <= 1536:raise RuntimeError('Bounded private data memory budget required')
    if not 128<=args.kernel_object_limit<=4096:raise RuntimeError('Bounded NT object slots required')
    if args.winsock_fixture and not (args.winsock and args.session):
        raise RuntimeError('The Winsock fixture requires the reviewed Winsock child-session adapter')
    if args.crypt32_fixture and (not args.crypt32 or not args.session or args.winsock_fixture):
        raise RuntimeError('The Crypt32 fixture requires its provider/session and an exclusive fixture selector')
    if args.opengl_fixture and (not args.opengl_lifecycle or not args.session or args.winsock_fixture or args.crypt32_fixture):
        raise RuntimeError('The OpenGL lifecycle fixture requires its backend/session and an exclusive fixture selector')
    if args.services_fixture and (not args.crypt32 or not args.opengl_lifecycle or not args.session or args.winsock_fixture or args.crypt32_fixture or args.opengl_fixture):
        raise RuntimeError('The service fixture requires Crypt32/headless GL/session and an exclusive fixture selector')
    out = args.output.resolve()
    if out.exists():
        raise RuntimeError('Use a fresh output folder to preserve prior evidence')
    staged = args.inputs.resolve()
    inputs = json.loads((staged / 'inputs.json').read_text())
    if inputs.get('completeGameAssetsPresent') is not False or inputs.get('gameFilesModified') is not False:
        raise RuntimeError('Expected unchanged, partial startup inputs')
    for name, digest in inputs['inputSHA256'].items():
        if sha(staged / 'root' / name) != digest:
            raise RuntimeError('Staged input changed: ' + name)
    previous = json.loads((BASE / 'manifest.json').read_text())
    # This experiment recompiles bridge objects rather than silently accepting
    # stale diagnostics. The no-JIT core/provider archives keep exact identity.
    archive = ROOT / 'ThirdParty/build/blink-interpreter-ios/libblink-nojit.a'
    if sha(archive) != previous['armCoreSha256']:
        raise RuntimeError('Reviewed no-JIT Blink archive changed')
    config = ROOT / 'ThirdParty/build/blink-interpreter-ios/config.h'
    if sha(config) != previous['armConfigSha256'] or '\n#define DISABLE_JIT\n' not in config.read_text():
        raise RuntimeError('Expected interpreter-only CPU core')
    native = json.loads((ROOT / 'Reports/wine-ios-native-link.json').read_text())
    native_inputs = [ROOT / name for name in native['appLinkInputs']]
    for name, digest in previous['nativeInputSha256'].items():
        if sha(ROOT / name) != digest:
            raise RuntimeError('Original signed native input changed: ' + name)
    if native['missingSymbols'] or not native['strictLinkPassed']:
        raise RuntimeError('Original native provider is incomplete')
    profile = args.signing_profile.resolve() if args.signing_profile else BASE / 'RuntimeDeviceProbe.app/embedded.mobileprovision'
    signing = plistlib.loads(subprocess.check_output(['security', 'cms', '-D', '-i', str(profile)], stderr=subprocess.DEVNULL))
    if signing['ExpirationDate'].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        raise RuntimeError('Separate probe profile has expired')
    bundle_id='local.PCGameRuntime' if args.product_pc_games else 'local.RuntimeDeviceProbe'
    if signing['Entitlements'].get('application-identifier') != '5D24ZUVL72.'+bundle_id:
        raise RuntimeError('Expected the '+bundle_id+' application profile')
    certificates = {hashlib.sha1(data).hexdigest().upper() for data in signing['DeveloperCertificates']}
    identities = subprocess.check_output(['security', 'find-identity', '-v', '-p', 'codesigning'], text=True)
    identity = next((item for item in re.findall(r'\b[0-9A-F]{40}\b', identities) if item in certificates), None)
    if not identity:
        raise RuntimeError('Matching separate probe signing identity unavailable')
    out.mkdir(parents=True)
    build_id=str(uuid.uuid4()).upper()
    executable = 'PCGames' if args.product_pc_games else 'RuntimeDeviceProbe'
    app = out / (executable + '.app')
    app.mkdir()
    sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
    build = ROOT / 'ThirdParty/build/blink-interpreter-ios'
    core = ROOT / 'ThirdParty/downloads/blink-interpreter'
    sources = [ROOT / 'RuntimeDeviceProbe' / name for name in (
        'JitFreeModuleBridge.c', 'JitFreeMetalBridge.c', 'JitFreeShaderBridge.c', 'JitFreeGuestMemory.c',
        'JitFreeProcessEnvironment.c', 'JitFreeFileSystem.c', 'JitFreePEImage.c',
        'JitFreeWineBridge.c', 'JitFreeWineClockProvider.c', 'ExecutionProbe.c', 'JitFreeMetalProvider.m', 'JitFreeMetalSurfaceProvider.m')]
    sources += [ROOT / 'Tests/BlinkUnicornAdapter.c', ROOT / 'Tests/JitFreeGtaStartupProbe.c',
                ROOT / 'Tests/JitFreeNativeMemoryProbe.c']
    if args.winsock:
        sources += [ROOT / 'RuntimeDeviceProbe/JitFreeWinsockBridge.c',ROOT / 'RuntimeDeviceProbe/JitFreeWinsockProvider.c']
    if args.crypt32:
        sources += [ROOT / 'RuntimeDeviceProbe/JitFreeCrypt32Bridge.c',ROOT / 'RuntimeDeviceProbe/JitFreeCrypt32Provider.c']
    if args.opengl_lifecycle:sources += [ROOT / 'RuntimeDeviceProbe/JitFreeOpenGLLifecycle.c']
    if args.product_pc_games:sources += [ROOT / 'RuntimeDeviceProbe/TelegramClientBridge.c',
        ROOT / 'RuntimeDeviceProbe/PCGamesCloudFiles.c',ROOT / 'RuntimeDeviceProbe/PCGamesCloudEngine.c']
    if args.native_object_cache:sources += [ROOT / 'RuntimeDeviceProbe/JitFreeNativeObjectCache.c']
    aot_selection=None
    if args.aot_blocks:
        aot_folder=args.aot_blocks.resolve()
        # Generated files must remain local experiment inputs, and the exact
        # compiler and emitted C must match their retained selection record.
        aot_folder.relative_to(ROOT / 'Reports/local')
        aot_selection=json.loads((aot_folder / 'selection.json').read_text())
        if aot_selection.get('generatorSHA256')!=sha(ROOT / 'Scripts/generate_aot_block_replay.py'):
            raise RuntimeError('CPU-block generator changed since selection')
        if aot_selection.get('generatedSourceSHA256')!=sha(aot_folder / 'compiled-blocks.c'):
            raise RuntimeError('Compiled CPU block source changed since selection')
        sources += [aot_folder / 'compiled-blocks.c']
    swift = ROOT / ('Tests/PCGamesApp.swift' if args.product_pc_games else 'Tests/GtaStartupProbeApp.swift')
    swift_sources = [swift]
    if args.product_pc_games:
        swift_sources += [ROOT / p for p in ('PCGameRuntime/App/TelegramDownloadsModel.swift',
            'PCGameRuntime/App/TelegramDownloadsView.swift',
            'PCGameRuntime/Core/Networking/TelegramFileState.swift',
            'PCGameRuntime/Core/Networking/TelegramRangeReader.swift',
            'PCGameRuntime/Core/Networking/TelegramDownloadExport.swift',
            'PCGameRuntime/App/TelegramGameStore.swift',
            'CloudGaming/gameStream/HallowSavedCatalog.swift',
            'PCGameRuntime/App/BackgroundUploadKeepAlive.swift',
            'PCGameRuntime/App/WebAssemblyProbe.swift',
            'PCGameRuntime/WebKitGuestEngine/NTFileHost.swift',
            'PCGameRuntime/WebKitGuestEngine/CloudFileLease.swift',
            'PCGameRuntime/WebKitGuestEngine/GameFileService.swift',
            'PCGameRuntime/WebKitGuestEngine/GameFolderAccess.swift',
            'Tests/PCGamesBrand.swift')]
    # App icon, in-app logo and launch colour (Tests/PCGamesBrand/make_assets.swift).
    brand_assets = ROOT / 'Tests/PCGamesBrand/PCGamesAssets.xcassets'
    tracked = sources + swift_sources + [Path(__file__), ROOT / 'Scripts/prepare_gta_hybrid_experiment.py']
    if args.product_pc_games:tracked += sorted(p for p in brand_assets.rglob('*') if p.is_file())
    if args.product_pc_games:tracked += [ROOT / 'RuntimeDeviceProbe/TelegramClientBridge.h',
        ROOT / 'RuntimeDeviceProbe/PCGamesCloudFiles.h',ROOT / 'RuntimeDeviceProbe/PCGamesCloudEngine.h']
    if telegram:
        tracked += [ROOT / 'Scripts/telegram_build_inputs.py', telegram[0], *[p for p, _ in telegram[2]]]
    tracked += sorted((ROOT / 'RuntimeDeviceProbe').glob('JitFree*.h'))
    tracked += sorted((ROOT / 'RuntimeDeviceProbe').glob('JitFree*Kernel.inc'))
    tracked += [ROOT / 'RuntimeDeviceProbe/JitFreeMetalSurfaces.inc',ROOT / 'RuntimeDeviceProbe/JitFreeMetalPresentation.inc']
    if args.game_render:
        tracked += [ROOT / 'RuntimeDeviceProbe/JitFreeMetalRender.inc', ROOT / 'RuntimeDeviceProbe/JitFreeMetalBlit.inc', ROOT / 'ThirdParty/downloads/madeira/research/dxmt/src/winemetal/winemetal.h']
    tracked += [ROOT / 'RuntimeDeviceProbe/JitFreeWineChildLoader.inc',ROOT / 'RuntimeDeviceProbe/JitFreeDirectoryQuery.inc',ROOT / 'Tests/JitFreeNativeMemoryProbe.h',
                ROOT / 'Tests/BlinkUnicornAdapter.h',ROOT / 'Tests/BlinkFloat80.h',ROOT / 'Tests/BlinkFrameCopy.inc',ROOT / 'Tests/BlinkMemorySearch.inc']
    if args.block_profile:tracked += [ROOT / 'Tests/BlinkBlockProfile.inc']
    if args.aot_blocks:tracked += [ROOT / 'Tests/BlinkAotDispatch.inc',ROOT / 'Tests/AotBlockReplay.h',
        ROOT / 'Scripts/generate_aot_block_replay.py',aot_folder / 'selection.json']
    if args.winsock_fixture:tracked += [ROOT / 'Tests/Fixtures/JitFreeWineWinsockSmoke.c']
    if args.crypt32_fixture:tracked += [ROOT / 'Tests/Fixtures/JitFreeWineCrypt32Smoke.c']
    if args.opengl_fixture:tracked += [ROOT / 'Tests/Fixtures/JitFreeWineOpenGLLifecycleSmoke.c']
    if args.services_fixture:tracked += [ROOT / 'Tests/Fixtures/JitFreeWineRuntimeServicesSmoke.c']
    if args.authored_fixture:tracked += [ROOT / ('Tests/Fixtures/JitFreeWinePresentProcess.c' if args.authored_fixture=='presentation' else 'Tests/Fixtures/JitFreeWineMemoryStatusProcess.c')]
    if args.opengl_lifecycle:
        tracked += [ROOT / 'ThirdParty/downloads/madeira/wine/dlls/opengl32' / n for n in ('unixlib.h','unix_thunks.c','unix_wgl.c')]
    ca_bundle=ROOT / 'ThirdParty/downloads/madeira/app/Madeira/cacert.pem'
    if args.crypt32:tracked += [ca_bundle]
    source_hashes={str(p.relative_to(ROOT)):sha(p) for p in tracked}
    header = out / 'gta-startup-bridge.h'
    header.write_text('#define PC_JIT_FREE_BRIDGE 1\n#include "ExecutionProbe.h"\n#include "JitFreeMetalSurfaceProvider.h"\nint pc_gta_startup_probe(int,char **);\n')
    if args.product_pc_games:
        with header.open('a') as stream:stream.write('#include "TelegramClientBridge.h"\n#include "PCGamesCloudEngine.h"\n')
    environment = dict(os.environ, CLANG_MODULE_CACHE_PATH=str(out / 'module-cache'))
    objects = []
    with (out / 'build.log').open('w') as log:
        def run(command):
            subprocess.run(list(map(str, command)), cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT, check=True)
        for source in sources:
            flags = []
            if args.native_object_cache:flags += ['-DPC_JF_NATIVE_OBJECT_CACHE=1']
            if args.game_textures:flags += ['-DPC_JF_METAL_GAME_TEXTURES=1']
            if args.game_render:flags += ['-DPC_JF_METAL_GAME_RENDER=1']
            if args.shader_translation:
                if not args.direct_backing:raise RuntimeError('Shader translation requires direct backing')
                flags += ['-DPC_JF_SHADERS=1']
                flags += ['-DPC_JF_SHADER_OBJECT_LIMIT='+str(args.shader_object_limit)]
            flags += ['-DPC_JF_KERNEL_OBJECT_LIMIT='+str(args.kernel_object_limit)]
            flags += ['-DPC_JF_THREAD_LIMIT='+str(args.thread_limit)]
            if args.block_profile:flags += ['-DPC_BLINK_BLOCK_PROFILE=1']
            if args.aot_blocks:flags += ['-DPC_BLINK_AOT_BLOCKS=1']
            if args.aot_chunked:flags += ['-DPC_BLINK_AOT_CHUNKED_BATCH=1']
            if args.samplers:flags += ['-DPC_JF_GTA_SAMPLERS=1']
            if args.window_surfaces:flags += ['-DPC_JF_GTA_WINDOW_SURFACES=1']
            if args.direct_backing:flags += ['-DPC_BLINK_DIRECT_BACKING=1','-DPC_JF_METAL_EXTENDED_HANDLES=1']
            if args.producer_buffers:flags += ['-DPC_JF_GTA_PRODUCER_BUFFERS=1']
            if args.shared_events:flags += ['-DPC_JF_GTA_SHARED_EVENTS=1']
            if args.cpu_topology_host:flags += ['-DPC_JF_CPU_TOPOLOGY_HOST=1']
            if args.product_pc_games:flags += ['-DPC_JF_LONG_SESSION=1']
            if args.frame_capture:flags += ['-DPC_JF_FRAME_CAPTURE=1']
            if args.frame_copy:flags += ['-DPC_BLINK_FRAME_COPY=1']
            if args.memory_search:flags += ['-DPC_BLINK_MEMORY_SEARCH=1']
            if args.idle_publication:flags += ['-DPC_BLINK_IDLE_PUBLICATION_SKIP=1']
            if args.private_memory_mib>512:flags += ['-DPC_JF_EXTENDED_PRIVATE_BUDGET=1']
            if args.private_memory_mib>768:flags += ['-DPC_JF_LARGE_GAME_PRIVATE_BUDGET=1','-DPC_BLINK_LARGE_GAME_MAPPING_BUDGET=1']
            if args.winsock:flags += ['-DPC_JF_WINSOCK=1']
            if args.crypt32:flags += ['-DPC_JF_CRYPT32=1']
            if args.opcode_histogram:flags += ['-DPC_BLINK_OPCODE_HISTOGRAM=1']
            if args.debug_lines:flags += ['-g']
            if args.opengl_lifecycle:flags += ['-DPC_JF_OPENGL_LIFECYCLE=1']
            if source.suffix == '.m':
                flags.append('-fobjc-arc')
            if source.name == 'BlinkUnicornAdapter.c':
                flags += ['-DPC_BLINK_REP_CHUNKS='+('0' if args.scalar_rep else '1')]
                if args.small_page_caches:flags += ['-DPC_BLINK_INTEGER_PAGE_CACHE=64U','-DPC_BLINK_FETCH_PAGE_CACHE=64U']
                flags += ['-iquote', str(build), '-iquote', str(core)]
            if source.name == 'TelegramClientBridge.c' and telegram:
                flags += ['-DPCGR_TELEGRAM_CLIENT=1', '-DTDJSON_STATIC_DEFINE=1',
                          '-I'+str(ROOT / 'ThirdParty/downloads/tdlib'),
                          '-I'+str(ROOT / 'ThirdParty/build/tdlib-ios')]
            if source.name == 'JitFreeModuleBridge.c':
                flags += ['-DPC_JF_NATIVE_MEMORY=1', '-DPC_JF_API_BACKING=1']
                if not args.quiet_runtime:flags += ['-DPC_JF_NT_TRACE=1']
                if args.block_dispatch:flags+=['-DPC_JF_BLOCK_DISPATCH=1']
                if args.pause_yield:
                    if not args.block_dispatch or not 1<=args.pause_yield<=4096:raise RuntimeError('Pause yield needs block dispatch and a bounded threshold')
                    flags+=['-DPC_BLINK_PAUSE_YIELD='+str(args.pause_yield)+'U']
            if source.name == 'JitFreeFileSystem.c' and not args.quiet_runtime:
                flags += ['-DPC_JF_FILE_TRACE=1']
            if source.name == 'JitFreeGtaStartupProbe.c':
                if args.quiet_runtime:flags += ['-DPC_JF_QUIET_RUNTIME=1']
                flags += ['-DPC_JF_GTA_NATIVE_CALL_LIMIT='+str(args.native_call_limit)]
                flags += ['-DPC_JF_GTA_PRIVATE_MEMORY_LIMIT_BYTES='+str(args.private_memory_mib*1024*1024)+'ULL']
                flags += ['-Dmain=pc_gta_startup_probe', '-DPC_JF_GTA_ENGINE_NAME="Blink"',
                          '-DPC_JF_METAL_TEST_PROVIDER=pc_jf_metal_ios_provider', '-DPC_JF_NT_TRACE_FILE=1']
                if args.native_memory:
                    flags += ['-DPC_JF_GTA_NATIVE_MEMORY=1']
                if args.api_backing_updates:
                    flags += ['-DPC_JF_GTA_API_BACKING_UPDATES=1']
                if args.session:
                    flags += ['-DPC_JF_GTA_SESSION=1']
            obj = out / (source.stem + '.o')
            run(['xcrun', 'clang', '-target', 'arm64-apple-ios18.0', '-isysroot', sdk,
                 '-std=c11', '-Wall', '-Wextra', '-Werror', '-O3', '-DPC_JIT_FREE_BRIDGE=1',
                 '-I' + str(ROOT / 'RuntimeDeviceProbe'), '-I' + str(ROOT / 'Tests'),
                 '-I' + str(ROOT / 'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                 *flags, '-c', source, '-o', obj])
            objects.append(obj)
        # The native runtime already links libc++ and Security. Keep the TDLib
        # archive separate without adding duplicate copies of those libraries.
        telegram_links = [telegram[0], '-lz'] if telegram else []
        run(['xcrun', 'swiftc', '-target', 'arm64-apple-ios18.0', '-sdk', sdk, '-O', '-parse-as-library',
             '-D', 'PC_JIT_FREE_BRIDGE', '-Xcc', '-DPC_JIT_FREE_BRIDGE=1',
             *(['-D', 'PC_WEBKIT_GAME_FILES'] if args.product_pc_games else []),
             '-Xcc', '-I' + str(ROOT / 'RuntimeDeviceProbe'), '-import-objc-header', header,
             *swift_sources, *objects, archive, *native_inputs, *native['appLinkFlags'], *telegram_links,
             '-Xclang-linker', '-isysroot', '-Xclang-linker', sdk,
             '-Xlinker', '-syslibroot', '-Xlinker', sdk, '-o', app / executable])
        # APFS clones retain independent immutable inputs without multiplying
        # hundreds of MiB of identical data for each preserved experiment.
        run(['cp','-cR',staged / 'root',app / 'gta-startup-root'])
        if args.product_pc_games:
            # Players supply their own installed game; the app never ships it.
            shutil.rmtree(app / 'gta-startup-root/game')
        if args.crypt32:
            shutil.copy2(ca_bundle,app / 'cacert.pem')
        if telegram:
            (app / 'TelegramConfig.plist').write_bytes(plistlib.dumps(telegram[1]))
            notices = app / 'Telegram-Licenses'
            notices.mkdir()
            for source, name in telegram[2]:shutil.copy2(source, notices / name)
        if args.winsock_fixture:
            compiler=ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
            fixture=app / 'gta-startup-root/game/winsock-smoke.exe'
            run([compiler,'-O2','-nostdlib','-Wl,--subsystem,windows','-Wl,--entry,WinsockSmokeMain',
                 '-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
                 ROOT / 'Tests/Fixtures/JitFreeWineWinsockSmoke.c','-lkernel32','-lws2_32','-o',fixture])
            fixture_manifest=app / 'gta-startup-root/startup-inputs.json'
            fixture_inputs=json.loads(fixture_manifest.read_text())
            fixture_inputs.update(mainRelativePath='game/winsock-smoke.exe',authoredWindowsFixture=True,
                mainExecutableSHA256=sha(fixture))
            fixture_inputs['inputSHA256']['game/winsock-smoke.exe']=sha(fixture)
            fixture_manifest.write_text(json.dumps(fixture_inputs,indent=2)+'\n')
        if args.crypt32_fixture:
            compiler=ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
            fixture=app / 'gta-startup-root/game/crypt32-smoke.exe'
            run([compiler,'-O2','-nostdlib','-Wl,--subsystem,windows','-Wl,--entry,Crypt32SmokeMain',
                 '-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
                 ROOT / 'Tests/Fixtures/JitFreeWineCrypt32Smoke.c','-lkernel32','-lcrypt32','-o',fixture])
            fixture_manifest=app / 'gta-startup-root/startup-inputs.json'
            fixture_inputs=json.loads(fixture_manifest.read_text())
            fixture_inputs.update(mainRelativePath='game/crypt32-smoke.exe',authoredWindowsFixture=True,
                mainExecutableSHA256=sha(fixture))
            fixture_inputs['inputSHA256']['game/crypt32-smoke.exe']=sha(fixture)
            fixture_manifest.write_text(json.dumps(fixture_inputs,indent=2)+'\n')
        if args.opengl_fixture:
            compiler=ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
            fixture=app / 'gta-startup-root/game/opengl-lifecycle-smoke.exe'
            run([compiler,'-O2','-nostdlib','-Wl,--subsystem,windows','-Wl,--entry,OpenGLLifecycleSmokeMain',
                 '-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
                 ROOT / 'Tests/Fixtures/JitFreeWineOpenGLLifecycleSmoke.c','-lkernel32','-lopengl32','-o',fixture])
            fixture_manifest=app / 'gta-startup-root/startup-inputs.json'
            fixture_inputs=json.loads(fixture_manifest.read_text())
            fixture_inputs.update(mainRelativePath='game/opengl-lifecycle-smoke.exe',authoredWindowsFixture=True,
                mainExecutableSHA256=sha(fixture))
            fixture_inputs['inputSHA256']['game/opengl-lifecycle-smoke.exe']=sha(fixture)
            fixture_manifest.write_text(json.dumps(fixture_inputs,indent=2)+'\n')
        if args.services_fixture:
            compiler=ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
            fixture=app / 'gta-startup-root/game/runtime-services-smoke.exe'
            run([compiler,'-O2','-nostdlib','-Wl,--subsystem,windows','-Wl,--entry,RuntimeServicesSmokeMain',
                 '-DPC_JF_FIXTURE_PRIVATE_MEMORY_MIB='+str(args.private_memory_mib),
                 '-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
                 ROOT / 'Tests/Fixtures/JitFreeWineRuntimeServicesSmoke.c','-lkernel32','-lopengl32','-lcrypt32','-luser32','-o',fixture])
            fixture_manifest=app / 'gta-startup-root/startup-inputs.json'
            fixture_inputs=json.loads(fixture_manifest.read_text())
            fixture_inputs.update(mainRelativePath='game/runtime-services-smoke.exe',authoredWindowsFixture=True,
                mainExecutableSHA256=sha(fixture))
            fixture_inputs['inputSHA256']['game/runtime-services-smoke.exe']=sha(fixture)
            fixture_manifest.write_text(json.dumps(fixture_inputs,indent=2)+'\n')
        resource_manifest=app / 'gta-startup-root/startup-inputs.json'
        resource_inputs=json.loads(resource_manifest.read_text())
        if args.authored_fixture:
            presentation=args.authored_fixture=='presentation'
            name='present-main.exe' if presentation else 'memory-status.exe'
            source=ROOT / ('Tests/Fixtures/JitFreeWinePresentProcess.c' if presentation else 'Tests/Fixtures/JitFreeWineMemoryStatusProcess.c')
            compiler=ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
            fixture=app / 'gta-startup-root/game' / name
            run([compiler,'-O2','-Wall','-Wextra','-Werror','-nostdlib','-Wl,--subsystem,windows',
                 '-Wl,--entry,'+('PresentProcessMain' if presentation else 'MemoryStatusMain'),
                 '-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',source,'-lkernel32','-luser32','-o',fixture])
            resource_inputs.update(mainRelativePath='game/'+name,authoredWindowsFixture=True,
                mainExecutableSHA256=sha(fixture),authoredFixtureKind=args.authored_fixture)
            resource_inputs['inputSHA256']['game/'+name]=sha(fixture)
        resource_inputs.update(sliceInstructionBudget=args.slice_instructions,separateGameRoot=args.split_roots,
            diagnosticTimeoutMilliseconds=args.diagnostic_timeout_ms,diagnosticBuildID=build_id)
        resource_manifest.write_text(json.dumps(resource_inputs,indent=2)+'\n')
        shutil.copy2(profile, app / 'embedded.mobileprovision')
        nls = app / 'nls'
        nls.mkdir()
        for name in ('locale.nls', 'sortdefault.nls', 'l_intl.nls', 'c_1252.nls', 'c_437.nls', 'c_20127.nls', 'normnfc.nls'):
            shutil.copy2(ROOT / 'ThirdParty/downloads/madeira/app/Madeira/nls' / name, nls / name)
        brand_info = {}
        if args.product_pc_games:
            # Compiles Assets.car plus the home-screen icon files; actool
            # reports the matching CFBundleIcons keys in a partial plist.
            run(['xcrun', 'actool', brand_assets, '--compile', app, '--platform', 'iphoneos',
                 '--minimum-deployment-target', '18.0', '--target-device', 'iphone', '--app-icon', 'AppIcon',
                 '--output-partial-info-plist', out / 'brand-assets-info.plist',
                 '--output-format', 'human-readable-text', '--errors', '--warnings'])
            brand_info = plistlib.loads((out / 'brand-assets-info.plist').read_bytes())
            brand_info['UILaunchScreen'] = {'UIColorName': 'LaunchBackground'}
        (app / 'Info.plist').write_bytes(plistlib.dumps({
            'CFBundleIdentifier': bundle_id, 'CFBundleExecutable': executable,
            'CFBundleName': 'PC Games' if args.product_pc_games else 'GTA Startup Experiment',
            'CFBundleDisplayName': 'PC Games' if args.product_pc_games else 'GTA Startup Experiment',
            'CFBundlePackageType': 'APPL', 'CFBundleVersion': '1', 'CFBundleShortVersionString': '0.1',
            'PCGDiagnosticBuildID':build_id,
            'MinimumOSVersion': '18.0', 'UIDeviceFamily': [1], 'LSRequiresIPhoneOS': True,
            'UIRequiredDeviceCapabilities': ['arm64'], 'UIFileSharingEnabled': True,
            'LSSupportsOpeningDocumentsInPlace': True, 'UILaunchScreen': {},
            'UISupportedInterfaceOrientations': ['UIInterfaceOrientationLandscapeLeft', 'UIInterfaceOrientationLandscapeRight'],
            # Development builds keep a game upload alive with the screen off
            # (audio keep-alive). Not acceptable for App Store submission.
            **({'UIBackgroundModes': ['audio']} if args.product_pc_games else {}),
            **brand_info}))
        entitlements = out / 'Entitlements.plist'
        entitlements.write_bytes(plistlib.dumps(signing['Entitlements']))
        run(['codesign', '--force', '--sign', identity, '--entitlements', entitlements, app])
        run(['codesign', '--verify', '--strict', app])
    if source_hashes!={str(p.relative_to(ROOT)):sha(p) for p in tracked}:
        raise RuntimeError('Sources changed during compilation; preserved artifact must not be installed or qualified')
    manifest = {'schemaVersion': 1, 'status': 'SIGNED_REAL_GTA_STARTUP_EXPERIMENT_NOT_INSTALLED',
                'diagnosticBuildID':build_id,
                'recordedAt': datetime.now(timezone.utc).isoformat(),
                'scope': 'Unchanged Windows GTA executable + partial inputs, original Wine loader, signed Blink/native NT/Metal',
                'cpuJitEnabled': False, 'gameFilesModified': False, 'completeGameAssetsPresent': False,
                'nativeMemorySpecializationEnabled': args.native_memory,
                'apiBackingUpdatesContract': args.api_backing_updates,
                'nativeOwnedChildSessionEnabled': args.session,
                'sliceInstructionBudget':args.slice_instructions,'separateGameRoot':args.split_roots,
                'diagnosticTimeoutMilliseconds':args.diagnostic_timeout_ms,
                'privateMemoryLimitBytes':args.private_memory_mib*1024*1024,
                'kernelObjectLimit':args.kernel_object_limit,
                'experimentalExtendedPrivateBudgetEnabled':args.private_memory_mib>512,
                'experimentalLargeGamePrivateBudgetEnabled':args.private_memory_mib>768,
                'interpreterAggregateMappingLimitBytes':(2048 if args.private_memory_mib>768 else 1024)*1024*1024,
                'extendedDiagnostic':args.diagnostic_timeout_ms>60000,
                'experimentalBlockDispatchEnabled':args.block_dispatch,
                'experimentalBlockProfileEnabled':args.block_profile,
                'quietRuntimeEnabled':args.quiet_runtime,
                'experimentalSignedAotBlocksEnabled':bool(args.aot_blocks),
                'experimentalChunkedAotBorrowingEnabled':args.aot_chunked,
                'originalMetalSamplerFactoriesEnabled':args.samplers,
                'originalSM50TranslationEnabled':args.shader_translation,
                'shaderObjectLimit':args.shader_object_limit,
                'boundedGameTexturesEnabled':args.game_textures,
                'checkedGameRenderCommandsEnabled':args.game_render,
                'nativeWindowSurfacesEnabled':args.window_surfaces,
                'directInterpreterBackingEnabled':args.direct_backing,
                'sharedMetalGuestMappingsEnabled':args.direct_backing and args.producer_buffers,
                'metalHandleLimit':1024 if args.direct_backing else 128,
                'metalBufferLimitBytes':(64 if args.direct_backing else 1)*1024*1024,
                'metalBufferTotalLimitBytes':(256 if args.direct_backing else 16)*1024*1024,
                'originalMetalProducerBuffersEnabled':args.producer_buffers,
                'originalMetalSharedEventsEnabled':args.shared_events,
                'experimentalFrameCopyEnabled':args.frame_copy,
                'experimentalMemorySearchEnabled':args.memory_search,
                'experimentalIdlePublicationSkipEnabled':args.idle_publication,
                'nativeCallLimitPerCategoryPerProcess':args.native_call_limit,
                'threadSlotLimitPerProcess':args.thread_limit,
                'pauseYieldThreshold':args.pause_yield,
                'smallPageCaches':args.small_page_caches,
                'nativeObjectCacheEnabled':args.native_object_cache,
                'pageBoundedRepChunksEnabled':not args.scalar_rep,
                'telegramClientEmbedded':bool(telegram),
                'telegramArchiveSHA256':telegram[3]['archiveSHA256'] if telegram else None,
                'telegramAccountAuthenticated':False,
                'telegramDeviceDownloadVerified':False,
                'telegramCloudGameFilesystemIntegrated':False,
                'product':'PC Games (local.PCGameRuntime)' if args.product_pc_games else 'GTA startup experiment',
                'cpuTopology':'host' if args.cpu_topology_host else 'single',
                'aotSelection':aot_selection,
                'signingProfileUUID':signing['UUID'],
                'signingProfileExpiration':signing['ExpirationDate'].replace(tzinfo=timezone.utc).isoformat(),
                'offlineWinsockServicesEnabled': args.winsock,
                'originalCrypt32ServicesEnabled': args.crypt32,
                'headlessOpenGLLifecycleEnabled': args.opengl_lifecycle,
                'authoredWindowsFixture': args.winsock_fixture or args.crypt32_fixture or args.opengl_fixture or args.services_fixture,
                'requestedStartScreenDeadlineMilliseconds':10000,
                'standaloneGta10SecondsQualified':False,
                'standaloneGta60SecondsQualified': False, 'gtaGameplayTested': False,
                'executableSHA256': sha(app / executable),
                'gameExecutableSHA256': inputs['gameExecutableSHA256'],
                'inputSHA256': inputs['inputSHA256'], 'armCoreSHA256': sha(archive),
                'nativeInputSHA256': previous['nativeInputSha256'],
                'sourceSHA256': source_hashes}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'status': manifest['status'], 'app': str(app), 'executableSHA256': manifest['executableSHA256']}))


if __name__ == '__main__':
    main()

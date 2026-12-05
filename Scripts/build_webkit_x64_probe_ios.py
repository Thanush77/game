#!/usr/bin/env python3
"""Build/sign the isolated translator probe after exact-source host validation.

Uses the existing RuntimeDeviceProbe profile; never installs or changes PC Games.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_resource(source, destination):
    # New immutable bundle assets can share APFS blocks with their qualified
    # sources. Hashes and the eventual bundle signature still cover all bytes.
    source, destination = Path(source), Path(destination)
    result = subprocess.run(['/bin/cp', '-cp', str(source), str(destination)], capture_output=True)
    if result.returncode:
        shutil.copyfile(source, destination)
    if sha(source) != sha(destination):
        raise RuntimeError('Bundle resource copy mismatch: '+str(source))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host-validation', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--module-cache', type=Path, help='Reuse the public iOS SDK module cache between isolated probe builds.')
    p.add_argument('--d3d-host-report',type=Path,
        help='Include the original iOS D3D diagnostic after the exact portable path was exercised on the Mac.')
    p.add_argument('--original-shader-fixture',type=Path,help='Authored real original D3D shader parser witness; requires portable D3D report and pinned original native library.')
    p.add_argument('--window-host-report',type=Path,help='Passing exact-source original USER32 window diagnostic on the host.')
    p.add_argument('--original-window-fixture',type=Path,help='Authored Win64 window executable from the passing host diagnostic.')
    p.add_argument('--window-textured-fixture',type=Path,help='Authored combined USER32/textured D3D11 executable; requires both qualified component paths.')
    p.add_argument('--window-d3d-host-report',type=Path,help='Exact combined window/D3D host execution, including expected iOS library rejection.')
    p.add_argument('--profile', type=Path, default=ROOT/'Reports/local/standalone-start-screen-20261006/'
                   'probe-profile-renewal-done/derived/Build/Products/Release-iphoneos/'
                   'RuntimeDeviceProbe.app/embedded.mobileprovision')
    args = p.parse_args()
    if bool(args.window_textured_fixture)!=bool(args.window_d3d_host_report) or args.window_textured_fixture and \
        not(args.window_host_report and args.d3d_host_report and args.original_shader_fixture):
        raise RuntimeError('Combined window/D3D probe requires both original component reports and its shader fixture')
    validation = json.loads(args.host_validation.read_text())
    if validation.get('status') != 'HOST_QUALIFIED':
        raise RuntimeError('Passing host qualification required')
    shader=validation.get('nativeShaderTransport',{})
    if shader.get('passed') is not True or shader.get('checks')!=121 or shader.get('nativeHostExit')!=0 or shader.get('realShaderTranslationTested') is not False or \
        shader.get('nativeCleanup',{}).get('nativeObjects')!=0 or shader['nativeCleanup'].get('cleanupStatus')!=0:
        raise RuntimeError('Copied shader transport ownership/sanitizer qualification required')
    lifecycle = validation.get('userThreadLifecycle', {})
    if any(lifecycle.get(k) != v for k, v in {'passed': True, 'checks': 438,
        'originalCalls': 142, 'originalAttempts': 210, 'routes': ['syscall', 'wine-nt'],
        'threadLifecycleOnly': True, 'threadWindowsOrQueues': False,
        'atomicFailures': True, 'callerOwnedClientDataPreserved': True,
        'processOwnershipPreserved': True, 'graphicsQualified': False,
        'gtaVTested': False}.items()):
        raise RuntimeError('Original USER thread lifecycle regression required')
    admission=validation.get('webkit',{}).get('windowsProcess',{}).get('largeImageAdmission',{})
    for key,count in [('moduleAdmission',6312),('roundedImageAdmission',61)]:
        component=validation.get('webkit',{}).get('windowsProcess',{}).get(key,{})
        if component.get('passed') is not True or component.get('checks')!=count or component.get('failures')!=[] or \
            component.get('guestCPUExecuted') is not False or component.get('gpuExecuted') is not False:
            raise RuntimeError('Bounded module/rounded image component required: '+key)
    controls=validation.get('largeImageNegativeControls',{})
    if admission.get('passed') is not True or admission.get('checks')!=80 or admission.get('failures')!=[] or \
        controls.get('passed') is not True or len(controls.get('controls',[]))!=3 or \
        not all(c.get('detected') is True for c in controls['controls']):
        raise RuntimeError('Bounded larger executable admission and injected-defect evidence required')
    for name, digest in validation['sources'].items():
        if sha(ROOT/name) != digest:
            raise RuntimeError('Source changed after host validation: '+name)
    host = args.host_validation.resolve().parent
    window_report=None;window_sources={}
    if bool(args.window_host_report)!=bool(args.original_window_fixture):
        raise RuntimeError('Window report and fixture must be supplied together')
    if args.window_host_report:
        window_report=json.loads(args.window_host_report.read_text())
        client=window_report.get('originalClient',{});windows=window_report.get('windows',{})
        if window_report.get('passed') is not True or window_report.get('error') or window_report.get('diagnosticError') or \
            window_report.get('nativeFileHostExit')!=0 or window_report.get('nativeFileSanitizerOutput') or \
            window_report.get('nativeFileStats',{}).get('liveHandlesBeforeCleanup')!=0 or \
            any(client.get(k)!=v for k,v in {'Stage':10,'Checks':255,'Error':0,'CallbackMask':255,
                'CallbackCount':10,'MessageResult':'f123456789ab2345'}.items()) or \
            any(windows.get(k)!=v for k,v in {'created':1,'destroyed':1,'windows':0,'classes':0,
                'queuedMessages':0,'disposals':0,'nativePresentation':False}.items()) or \
            window_report.get('callbacks',{}).get('completed')!=9 or window_report['callbacks'].get('activeDepth')!=0 or \
            window_report.get('closedMemory',{}).get('mappedBytes')!=0 or \
            window_report.get('gtaVTested') is not False or window_report.get('renderedFrame') is not False:
            raise RuntimeError('Complete original window/callback ownership host qualification required')
        window_sources=window_report.get('diagnosticSources',{})
        expected_sources={str(Path('PCGameRuntime/WebKitGuestEngine')/name) for name in [
            'X64Wasm.js','WindowsRuntime.js','WindowsProcess.js','WindowsThreads.js','WindowsUser.js',
            'WindowsCallbacks.js','WindowsWindows.js','WinePreloadedLoader.js','WineWindowStartup.js']}
        expected_sources.update(['Scripts/probe_webkit_window_portable.js','Tests/Fixtures/WebKitWineWindow.c'])
        if set(window_sources)!=expected_sources:
            raise RuntimeError('Incomplete original window source closure')
        for name,digest in window_sources.items():
            if sha(ROOT/name)!=digest:raise RuntimeError('Window source changed after host execution: '+name)
        if sha(args.original_window_fixture)!=window_report.get('resources',{}).get('window-main.exe'):
            raise RuntimeError('Window fixture differs from host execution')
    for target, source in [('engine.js', 'PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
                           ('windows.js', 'PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
                           ('threads.js', 'PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),
                           ('process.js', 'PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
                           ('loader.js', 'PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),
                           ('user.js', 'PCGameRuntime/WebKitGuestEngine/WindowsUser.js'),
                           ('user-tests.js', 'Tests/WebKitWindowsUserTests.js'),
                           ('d3d-device-tests.js', 'Tests/WebKitD3DDeviceTests.js'),
                           ('file-attribute-tests.js', 'Tests/WebKitFileAttributeTests.js'),
                           ('apiset-lookup-tests.js', 'Tests/WebKitApiSetModuleLookupTests.js'),
                           ('large-image-tests.js', 'Tests/WebKitLargeImageAdmissionTests.js'),
                           ('module-admission-tests.js', 'Tests/WebKitModuleAdmissionTests.js'),
                           ('image-rounding-tests.js', 'Tests/WebKitImageRoundingTests.js'),
                           ('scalar-tests.js', 'Tests/WebKitScalarFloatTests.js'),
                           ('metal.js', 'PCGameRuntime/WebKitGuestEngine/WindowsMetal.js'),
                           ('commands.js', 'PCGameRuntime/WebKitGuestEngine/WindowsRenderCommands.js'),
                           ('tests.js', 'Tests/WebKitX64WasmTests.js')]:
        if sha(host/target) != sha(ROOT/source):
            raise RuntimeError('Host probe resource differs from validated source')
    if validation['webkit'].get('passed') is not True or validation['webkit'].get('checks', 0) < 100700 or \
       validation['webkit'].get('nativeHostBoundaryTested') is not True or \
       validation['webkit'].get('windowsComponent', {}).get('nativeWineClocks') is not True or \
       validation['webkit'].get('windowsMemory', {}).get('passed') is not True or \
       validation['webkit'].get('windowsProcess', {}).get('passed') is not True or \
       validation['webkit'].get('windowsTLS', {}).get('passed') is not True or \
       validation['webkit'].get('windowsIdentity', {}).get('passed') is not True or \
       validation['webkit'].get('windowsHeap', {}).get('passed') is not True or \
       validation['webkit'].get('loaderInstructions', {}).get('passed') is not True or \
       validation['webkit'].get('windowsNls', {}).get('passed') is not True or \
       validation['webkit'].get('windowsThreads', {}).get('passed') is not True or \
       validation['webkit'].get('windowsWin32Threads', {}).get('passed') is not True or \
       validation.get('webkitMetal',{}).get('passed') is not True:
        raise RuntimeError('Missing qualified public WebKit result')
    for name, digest in validation['windowsFixtures']['fixtures'].items():
        if sha(host/name) != digest:
            raise RuntimeError('Windows fixture differs from host qualification')
    if sha(host/'wine-clock.c') != validation['windowsFixtures']['clockSourceSHA256']:
        raise RuntimeError('Native Wine clock source differs from host qualification')
    signing = plistlib.loads(subprocess.check_output(['security', 'cms', '-D', '-i', str(args.profile)], stderr=subprocess.DEVNULL))
    if signing['ExpirationDate'].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        raise RuntimeError('Probe signing profile expired')
    bundle = 'local.RuntimeDeviceProbe'
    entitlement = signing['Entitlements']
    if entitlement.get('application-identifier') != '5D24ZUVL72.'+bundle:
        raise RuntimeError('Wrong probe signing profile')
    certificates = {hashlib.sha1(x).hexdigest().upper() for x in signing['DeveloperCertificates']}
    identities = subprocess.check_output(['security', 'find-identity', '-v', '-p', 'codesigning'], text=True)
    identity = next((x for x in re.findall(r'\b[0-9A-F]{40}\b', identities) if x in certificates), None)
    if not identity:
        raise RuntimeError('Matching signing identity missing')
    out = args.output.resolve()
    if out.exists():
        raise RuntimeError('Fresh output directory required')
    out.mkdir(parents=True)
    app = out/'RuntimeDeviceProbe.app'; app.mkdir()
    resources = app/'X64WasmProbe'; resources.mkdir()
    shader_sources={};native_shader_library=None
    assets = ['engine.js', 'windows.js', 'threads.js', 'process.js', 'loader.js', 'user.js', 'user-tests.js', 'd3d-device-tests.js', 'file-attribute-tests.js', 'apiset-lookup-tests.js', 'large-image-tests.js', 'module-admission-tests.js', 'image-rounding-tests.js', 'scalar-tests.js', 'metal.js', 'tests.js', 'index.html', *validation['windowsFixtures']['fixtures']]
    for name in assets:
        copy_resource(host/name, resources/name)
    graphics=resources/'graphics';graphics.mkdir()
    graphics_assets=[*validation['windowsFixtures']['fixtures'],'engine.js','windows.js','threads.js','process.js',
                     'metal.js','clear.js','startup.js','graphics-tests.js','index.html']
    for name in graphics_assets:
        copy_resource(host/'graphics'/name,graphics/name)
    # macOS metallib data cannot be used by an iOS Metal device. This pinned
    # original iOS Windows shader witness is tested on the physical target;
    # it is not claimed to have run on the Mac's native Metal driver.
    ios_shader=ROOT/'Reports/local/jit-free-shaders-20261005/fixtures/ios/metal-shader.exe'
    ios_shader_hash='b3b3e0d2deb2cd85c6641a5bf9b688d975aaec2b333933707e71a711c21d7c73'
    if sha(ios_shader)!=ios_shader_hash:raise RuntimeError('Original iOS shader witness changed')
    copy_resource(ios_shader,graphics/'metal-shader.exe')
    assets += ['graphics/'+name for name in graphics_assets]
    diagnostic_sources={}
    if args.d3d_host_report:
        d=json.loads(args.d3d_host_report.read_text());fixture=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-d3d'
        pins=json.loads((fixture/'expected.json').read_text())['sha256']
        if d.get('passed') is not False or d.get('originalClient',{}).get('Stage')!=4 or \
            d.get('originalClient',{}).get('Checks')!=15 or d.get('nativeMetalStats',{}).get('nativeLibraryErrors')!=1 or \
            d.get('nativeHostExit')!=0 or d.get('nativeSanitizerOutput') or d.get('stoppedMetalOperation')!=28 or \
            any(d.get('nativeFinalStats',{}).get(k)!=0 for k in ['liveHandles','nativeReferences','libraryDataBytes','cleanupFailures']):
            raise RuntimeError('Expected Mac rejection of the original iOS shader library was not captured')
        for name,digest in d.get('diagnosticSources',{}).items():
            relative=Path('PCGameRuntime/WebKitGuestEngine')/name
            if sha(ROOT/relative)!=digest:raise RuntimeError('Portable D3D source changed after host execution: '+name)
            diagnostic_sources[str(relative)]=digest
        if len(diagnostic_sources)!=9:raise RuntimeError('Incomplete portable D3D source closure')
        folder=resources/'d3d';folder.mkdir();d3d_assets=[]
        for name in ['engine.js','windows.js','threads.js','process.js','loader.js','user.js','commands.js','metal.js']:
            copy_resource(host/name,folder/name);d3d_assets.append(name)
        portable=ROOT/'PCGameRuntime/WebKitGuestEngine/WineD3DStartup.js'
        copy_resource(portable,folder/'d3d.js');d3d_assets.append('d3d.js')
        flat={}
        for name,digest in d['resources'].items():
            source=fixture/name if name in ['d3d-main.exe','apiset.bin'] else \
                fixture/'windows/system32'/name if name.endswith('.dll') else host/name
            expected=pins.get(str(source.relative_to(fixture))) if source.is_relative_to(fixture) else validation['windowsFixtures']['fixtures'].get(name)
            if expected!=digest or sha(source)!=digest:raise RuntimeError('Original D3D resource changed: '+name)
            copy_resource(source,folder/name);flat[name]=digest;d3d_assets.append(name)
        (folder/'d3d-pins.json').write_text(json.dumps(flat,sort_keys=True));d3d_assets.append('d3d-pins.json')
        (folder/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>Original D3D device diagnostic</title>'
            '<pre id="stage">Verifying original Wine/DXMT resources…</pre>'
            '<script src="engine.js"></script><script src="windows.js"></script><script src="threads.js"></script>'
            '<script src="process.js"></script><script src="loader.js"></script><script src="user.js"></script>'
            '<script src="commands.js"></script><script src="metal.js"></script><script src="d3d.js"></script><script>'
            '(async()=>{try{const resource=async name=>{const r=await fetch(name);if(!r.ok)throw Error("Missing diagnostic resource: "+name);return new Uint8Array(await r.arrayBuffer());};'
            'const pins=await(await fetch("d3d-pins.json")).json();'
            'const result=await PCWineD3DStartup.run(resource,r=>window.webkit.messageHandlers.hostService.postMessage(r),'
            '{pins,onStage:name=>document.getElementById("stage").textContent=name});'
            'window.webkit.messageHandlers.result.postMessage(JSON.stringify(result));'
            '}catch(error){window.webkit.messageHandlers.result.postMessage(JSON.stringify({passed:false,error:String(error)}));}})();'
            '</script>')
        d3d_assets.append('index.html');assets+=['d3d/'+name for name in d3d_assets]
        if args.original_shader_fixture:
            shader_fixture=args.original_shader_fixture.resolve()
            witness=json.loads(shader_fixture.with_suffix('.json').read_text())
            frame=witness.get('fixtureKind')=='textured-frame'
            if frame:
                buffers=validation.get('nativeMetalBuffers',{})
                controls=validation.get('bufferNegativeControls',[])
                if buffers.get('passed') is not True or buffers.get('checks',0)<65 or buffers.get('nativeHostExit')!=0 or \
                    buffers.get('nativeFinalStats',{}).get('nativeReferences')!=0 or buffers['nativeFinalStats'].get('cleanupFailures')!=0 or \
                    len(controls)!=3 or any(c.get('detected') is not True for c in controls):
                    raise RuntimeError('Textured fixture requires checked copied-buffer coherence and defect controls')
            witness_source='Tests/Fixtures/WebKitWineTexturedFrame.c' if frame else 'Tests/Fixtures/WebKitWineShaderProcess.c'
            if witness.get('fixtureKind') not in [None,'textured-frame'] or \
                witness.get('status')!=('AUTHORED_TEXTURED_FRAME_FIXTURE_COMPILED' if frame else 'AUTHORED_SHADER_FIXTURE_COMPILED') or sha(shader_fixture)!=witness['executableSHA256'] or \
                sha(ROOT/witness_source)!=witness['sourceSHA256']:
                raise RuntimeError('Original shader witness differs from its authored source/build')
            shader_sources[witness_source]=witness['sourceSHA256']
            folder_shader=resources/'d3d-shaders';folder_shader.mkdir()
            for name in d3d_assets:
                copy_resource(folder/name,folder_shader/name)
            copy_resource(shader_fixture,folder_shader/'d3d-main.exe')
            shader_adapter=ROOT/'PCGameRuntime/WebKitGuestEngine/WindowsShaders.js'
            copy_resource(shader_adapter,folder_shader/'shaders.js')
            shader_sources['PCGameRuntime/WebKitGuestEngine/WindowsShaders.js']=sha(shader_adapter)
            shader_pins={**flat,'d3d-main.exe':sha(shader_fixture)}
            (folder_shader/'d3d-pins.json').write_text(json.dumps(shader_pins,sort_keys=True))
            html=(folder/'index.html').read_text().replace('<script src="metal.js"></script>',
                '<script src="shaders.js"></script><script src="metal.js"></script>').replace('{pins,onStage:',
                '{pins,shaderParsing:true,shaderCompilation:'+('true' if witness.get('shaderCompilation') is True else 'false')+
                ',shaderLibraries:'+('true' if witness.get('shaderLibraries') is True else 'false')+
                ',texturedFrame:'+('true' if frame else 'false')+',onStage:')
            (folder_shader/'index.html').write_text(html)
            assets+=['d3d-shaders/'+name for name in [*d3d_assets,'shaders.js']]
            link_report=ROOT/'Reports/wine-ios-native-link.json'
            native=json.loads(link_report.read_text());library=ROOT/'ThirdParty/build/wine-ios-native-link/libWineNativeCheck.dylib'
            if native.get('strictLinkPassed') is not True or native.get('missingSymbols')!=[] or \
                native.get('undefinedSymbolsSuppressed') is not False or sha(library)!=native.get('librarySHA256'):
                raise RuntimeError('Pinned original iOS DXMT native library failed provenance/strict-link verification')
            frameworks=app/'Frameworks';frameworks.mkdir()
            embedded=frameworks/'libWineNativeCheck.dylib';copy_resource(library,embedded)
            subprocess.run(['xcrun','install_name_tool','-id','@rpath/libWineNativeCheck.dylib',str(embedded)],check=True)
            subprocess.run(['codesign','--force','--sign',identity,str(embedded)],check=True,capture_output=True)
            subprocess.run(['codesign','--verify','--strict',str(embedded)],check=True,capture_output=True)
            native_shader_library={'sourceSHA256':sha(library),'embeddedSHA256':sha(embedded),
                'strictLinkReportSHA256':sha(link_report),'originalProviderExecuted':False}
    elif args.original_shader_fixture:
        raise RuntimeError('Original shader fixture requires the exact portable D3D report')
    if window_report:
        folder=resources/'window';folder.mkdir();window_assets=[]
        for name in ['engine.js','windows.js','threads.js','process.js','loader.js','user.js']:
            copy_resource(host/name,folder/name);window_assets.append(name)
        for target,name in [('callbacks.js','WindowsCallbacks.js'),('window.js','WindowsWindows.js'),
                            ('window-startup.js','WineWindowStartup.js')]:
            copy_resource(ROOT/'PCGameRuntime/WebKitGuestEngine'/name,folder/target);window_assets.append(target)
        for name,digest in window_report['resources'].items():
            if Path(name).name!=name:raise RuntimeError('Invalid window resource path')
            source=args.original_window_fixture if name=='window-main.exe' else host/name
            if sha(source)!=digest:raise RuntimeError('Window resource differs from host execution: '+name)
            copy_resource(source,folder/name);window_assets.append(name)
        (folder/'window-pins.json').write_text(json.dumps(window_report['resources'],sort_keys=True))
        (folder/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>Original Wine window diagnostic</title>'
            '<pre id="stage">Verifying original Wine window resources…</pre>'
            '<script src="engine.js"></script><script src="windows.js"></script><script src="threads.js"></script>'
            '<script src="process.js"></script><script src="loader.js"></script><script src="user.js"></script>'
            '<script src="callbacks.js"></script><script src="window.js"></script><script src="window-startup.js"></script><script>'
            '(async()=>{try{const resource=async name=>{const r=await fetch(name);if(!r.ok)throw Error("Missing window resource: "+name);return new Uint8Array(await r.arrayBuffer());};'
            'const pins=await(await fetch("window-pins.json")).json();'
            'const result=await PCWineWindowStartup.run(resource,r=>window.webkit.messageHandlers.hostService.postMessage(r),'
            '{pins,onStage:name=>document.getElementById("stage").textContent=name});'
            'window.webkit.messageHandlers.result.postMessage(JSON.stringify(result));'
            '}catch(error){window.webkit.messageHandlers.result.postMessage(JSON.stringify({passed:false,error:String(error)}));}})();'
            '</script>')
        assets+=['window/'+name for name in [*window_assets,'window-pins.json','index.html']]
    combined_sources={}
    if args.window_textured_fixture:
        witness=json.loads(args.window_textured_fixture.with_suffix('.json').read_text())
        combined=json.loads(args.window_d3d_host_report.read_text())
        for key,path in [('sourceSHA256','Tests/Fixtures/WebKitWineWindowTexturedFrame.c'),
                         ('includedSourceSHA256','Tests/Fixtures/WebKitWineTexturedFrame.c')]:
            if witness.get(key)!=sha(ROOT/path):raise RuntimeError('Combined fixture source differs: '+path)
            combined_sources[path]=witness[key]
        if witness.get('status')!='AUTHORED_WINDOW_TEXTURED_FRAME_COMPILED' or \
            witness.get('executableSHA256')!=sha(args.window_textured_fixture) or \
            combined.get('resources',{}).get('d3d-main.exe')!=witness['executableSHA256'] or \
            combined.get('passed') is not False or combined.get('nativeHostExit')!=0 or \
            combined.get('nativeSanitizerOutput') or combined.get('stoppedMetalOperation')!=28 or \
            combined.get('nativeMetalStats',{}).get('nativeLibraryErrors')!=1 or \
            combined.get('nativeFileHostExit')!=0 or combined.get('nativeFileSanitizerOutput') or \
            any(combined.get('nativeFinalStats',{}).get(k)!=0 for k in ['liveHandles','nativeReferences','libraryDataBytes','cleanupFailures']) or \
            combined.get('windowClient',{}).get('Stage')!=3 or combined['windowClient'].get('CallbackMask')!=31 or \
            combined.get('windows',{}).get('created')!=1 or combined.get('callbacks',{}).get('completed')!=6:
            raise RuntimeError('Combined original window path and expected Mac iOS-library rejection required')
        names=['WineWindowD3DStartup.js','WindowsCallbacks.js','WindowsWindows.js','X64Wasm.js',
               'WindowsRuntime.js','WindowsProcess.js','WindowsThreads.js','WindowsUser.js','WindowsMetal.js',
               'WindowsRenderCommands.js','WinePreloadedLoader.js']
        if set(combined.get('diagnosticSources',{}))!=set(names):raise RuntimeError('Incomplete combined source closure')
        for name,digest in combined['diagnosticSources'].items():
            source=ROOT/'PCGameRuntime/WebKitGuestEngine'/name
            if sha(source)!=digest:raise RuntimeError('Combined source changed after host execution: '+name)
            combined_sources[str(source.relative_to(ROOT))]=digest
        folder=resources/'window-d3d';folder.mkdir();names=[]
        for source in (resources/'d3d-shaders').iterdir():
            if source.is_file():copy_resource(source,folder/source.name);names.append(source.name)
        copy_resource(args.window_textured_fixture,folder/'d3d-main.exe')
        pins=json.loads((folder/'d3d-pins.json').read_text());pins['d3d-main.exe']=witness['executableSHA256']
        (folder/'d3d-pins.json').write_text(json.dumps(pins,sort_keys=True))
        for target,name in [('callbacks.js','WindowsCallbacks.js'),('window.js','WindowsWindows.js'),
                            ('window-d3d.js','WineWindowD3DStartup.js')]:
            copy_resource(ROOT/'PCGameRuntime/WebKitGuestEngine'/name,folder/target);names.append(target)
        html=(folder/'index.html').read_text().replace('<script src="d3d.js"></script>',
            '<script src="callbacks.js"></script><script src="window.js"></script><script src="window-d3d.js"></script>')
        html=html.replace('PCWineD3DStartup.run','PCWineWindowD3DStartup.run')
        (folder/'index.html').write_text(html)
        assets+=['window-d3d/'+name for name in names]
    # Preserve the provisioning profile's authorized signing configuration.
    # This probe never attaches a debugger or prepares native executable pages.
    # A distribution-profile run is a separate qualification step.
    selected = {key: entitlement[key] for key in ['application-identifier',
        'com.apple.developer.team-identifier', 'get-task-allow', 'keychain-access-groups'] if key in entitlement}
    entitlements = out/'entitlements.plist'
    entitlements.write_bytes(plistlib.dumps(selected))
    copy_resource(args.profile, app/'embedded.mobileprovision')
    info = dict(CFBundleIdentifier=bundle, CFBundleExecutable='RuntimeDeviceProbe',
        CFBundleName='WebKit x64 Probe', CFBundleDisplayName='WebKit x64 Probe', CFBundlePackageType='APPL',
        CFBundleShortVersionString='1.0', CFBundleVersion=datetime.now().strftime('%Y%m%d%H%M%S'),
        MinimumOSVersion='17.0', LSRequiresIPhoneOS=True, UIDeviceFamily=[1],
        UIFileSharingEnabled=True, LSSupportsOpeningDocumentsInPlace=True,
        UISupportedInterfaceOrientations=['UIInterfaceOrientationPortrait', 'UIInterfaceOrientationLandscapeLeft',
                                         'UIInterfaceOrientationLandscapeRight'])
    info['X64WasmEngineSHA256'] = sha(resources/'engine.js')
    info['X64WasmHostValidationSHA256'] = sha(args.host_validation)
    (app/'Info.plist').write_bytes(plistlib.dumps(info))
    if native_shader_library:
        info['MinimumOSVersion']='18.0';(app/'Info.plist').write_bytes(plistlib.dumps(info))
    sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
    source = ROOT/'Tests/WebKitX64WasmDeviceApp.swift'
    service = ROOT/'Tests/WebKitX64HostService.swift'
    source_digest = sha(source)
    service_digest = sha(service)
    file_host = ROOT/'PCGameRuntime/WebKitGuestEngine/NTFileHost.swift'
    file_host_digest = sha(file_host)
    cache = args.module_cache.resolve() if args.module_cache else out/'ModuleCache'
    with (out/'build.log').open('w') as log:
        subprocess.run(['xcrun', 'clang', '-O2', '-Wall', '-Wextra', '-Werror', '-isysroot', sdk,
            '-target', 'arm64-apple-ios17.0', '-c', str(host/'wine-clock.c'), '-o', str(out/'wine-clock.o')],
            stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
        metal_objects=[]
        for relative in ['PCGameRuntime/WebKitGuestEngine/MetalHost.m','PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.c','RuntimeDeviceProbe/JitFreeMetalBridge.c','Tests/WebKitMetalPublicProvider.m','RuntimeDeviceProbe/JitFreeShaderBridge.c','PCGameRuntime/WebKitGuestEngine/WebKitShaderSnapshots.c','PCGameRuntime/WebKitGuestEngine/ShaderHost.m','PCGameRuntime/WebKitGuestEngine/ShaderNativeProvider.c']:
            obj=out/(Path(relative).stem+'.o');metal_objects.append(str(obj))
            subprocess.run(['xcrun','clang','-O2','-Wall','-Wextra','-Werror','-isysroot',sdk,
                '-target','arm64-apple-ios17.0','-I',str(ROOT/'RuntimeDeviceProbe'),'-I',str(ROOT/'PCGameRuntime/WebKitGuestEngine'),
                '-DPC_JF_METAL_GAME_TEXTURES=1','-DPC_JF_METAL_GAME_RENDER=1',*(['-DPC_WK_ORIGINAL_SHADERS=1'] if native_shader_library else []),'-c',str(ROOT/relative),'-o',str(obj)],
                stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        subprocess.run(['xcrun', 'swiftc', '-parse-as-library', '-O', '-sdk', sdk,
            '-target', 'arm64-apple-ios17.0', '-module-cache-path', str(cache),
            '-import-objc-header', str(ROOT/'Tests/WebKitX64ClockImports.h'),
            str(source), str(service), str(file_host), str(out/'wine-clock.o'),*metal_objects,
            *([str(app/'Frameworks/libWineNativeCheck.dylib'),'-Xlinker','-rpath','-Xlinker','@executable_path/Frameworks'] if native_shader_library else []), '-framework', 'UIKit', '-framework', 'SwiftUI', '-framework', 'WebKit','-framework','Metal',
            '-Xclang-linker', '-isysroot', '-Xclang-linker', sdk,
            '-Xlinker', '-syslibroot', '-Xlinker', sdk,
            '-o', str(app/'RuntimeDeviceProbe')], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
        subprocess.run(['codesign', '--force', '--sign', identity, '--entitlements', str(entitlements), str(app)],
            stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
        subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)],
            stdout=log, stderr=subprocess.STDOUT, check=True, timeout=30)
    if sha(source) != source_digest or sha(service) != service_digest or sha(file_host) != file_host_digest:
        raise RuntimeError('Device harness changed during build')
    report = dict(status='SIGNED_PROBE_READY', hostValidationSHA256=sha(args.host_validation),
        builderSHA256=sha(Path(__file__).resolve()),
        getTaskAllow=selected.get('get-task-allow', False),
        probeBuild=info['CFBundleVersion'], engineSHA256=info['X64WasmEngineSHA256'],
        deviceHarnessSHA256=source_digest, app=str(app), executableSHA256=sha(app/'RuntimeDeviceProbe'),
        nativeHostServiceSHA256=service_digest,
        nativeFileHostSHA256=file_host_digest,
        profileExpiresUTC=signing['ExpirationDate'].isoformat()+'Z',
        resources={name: sha(resources/name) for name in assets},
        nativeWineClockSourceSHA256=sha(host/'wine-clock.c'),
        iosShaderWitnessSHA256=ios_shader_hash,
        diagnosticSources={**diagnostic_sources,**shader_sources,**window_sources,**combined_sources},
        windowHostReportSHA256=sha(args.window_host_report) if args.window_host_report else None,
        originalWindowFixtureSHA256=sha(args.original_window_fixture) if args.original_window_fixture else None,
        windowD3DHostReportSHA256=sha(args.window_d3d_host_report) if args.window_d3d_host_report else None,
        originalWindowTexturedFixtureSHA256=sha(args.window_textured_fixture) if args.window_textured_fixture else None,
        originalShaderLibrary=native_shader_library,
        originalShaderFixtureSHA256=sha(args.original_shader_fixture) if args.original_shader_fixture else None,
        d3dHostReportSHA256=sha(args.d3d_host_report) if args.d3d_host_report else None,
        d3dHostScope='Original iOS Metal library rejection on Mac; iPhone D3D creation not yet verified' if diagnostic_sources else None,
        installed=False, gameplayAppChanged=False, gtaVTested=False)
    (out/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

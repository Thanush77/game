#!/usr/bin/env python3
"""Run original Windows startup on the Mac through the current jsnow CPU.

This is NOT an iPhone simulator. Uses the real Mac Metal component provider;
UIKit presentation and the iOS shader converter are unavailable. Record those
differences explicitly; neither success nor failure establishes iPhone FPS.
Input roots are opened read-only. No device, signing or Telegram account access.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler-build', type=Path, required=True)
    p.add_argument('--wine-root', type=Path, required=True)
    p.add_argument('--game-root', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--seconds', type=int, default=180)
    args = p.parse_args()
    if not 1 <= args.seconds <= 600:
        raise ValueError('Bounded host diagnostic required')
    compiler = json.loads(args.compiler_build.read_text())
    if not compiler['buildSucceeded']:
        raise ValueError('Successful current CPU build required')
    for name, digest in compiler['sourcesSHA256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('CPU build source changed: ' + name)
    wine, game = args.wine_root.resolve(), args.game_root.resolve()
    for f in (wine / 'windows/system32/ntdll.dll', game / 'GTA5.exe', game / 'PlayGTAV.exe'):
        if not f.is_file() or f.is_symlink():
            raise ValueError('Expected original regular input: ' + str(f))
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    sources = [ROOT / 'RuntimeDeviceProbe' / name for name in (
        'JitFreeModuleBridge.c', 'JitFreeMetalBridge.c', 'JitFreeGuestMemory.c',
        'JitFreeProcessEnvironment.c', 'JitFreeFileSystem.c', 'JitFreePEImage.c',
        'JitFreeWineBridge.c', 'JitFreeWineClockProvider.c', 'JitFreeWinsockBridge.c',
        'JitFreeWinsockProvider.c', 'JitFreeCrypt32Bridge.c', 'JitFreeCrypt32Provider.c',
        'JitFreeOpenGLLifecycle.c')]
    sources += [ROOT / name for name in (
        'Tests/BlinkUnicornAdapter.c', 'Tests/JitFreeNativeClock.c', 'Tests/JitFreeNativeMemoryProbe.c',
        'Tests/JitFreeGtaStartupProbe.c', 'Tests/JitFreeMetalHostProvider.m',
        'jsnow/CPU/Precompiled/CompiledBlocks.c', 'jsnow/Runtime/NativeSessionControl.c')]
    sources += [args.compiler_build.resolve().parent / 'generated/SignedBlocks.c']
    wine_src = ROOT / 'ThirdParty/downloads/madeira/wine'
    native_tables = {
        wine_src / 'dlls/ws2_32/unixlib.c': 'ws2_32',
        wine_src / 'dlls/crypt32/unixlib.c': 'crypt32',
    }
    sources += list(native_tables)
    objects = plistlib.loads((ROOT / 'PCGameRuntime-jsnow.xcodeproj/project.pbxproj').read_bytes())['objects']
    target = next(o for o in objects.values() if o.get('isa') == 'PBXNativeTarget' and o.get('name') == 'PCGameRuntime')
    release = next(objects[k]['buildSettings'] for k in objects[target['buildConfigurationList']]['buildConfigurations']
                   if objects[k]['name'] == 'Release')
    excluded = {'PC_JF_SHADERS', 'PC_JF_GTA_WINDOW_SURFACES'}
    defines = [d for d in release['GCC_PREPROCESSOR_DEFINITIONS']
               if d != '$(inherited)' and d.split('=')[0] not in excluded]
    defines += ['PC_BLINK_AOT_BLOCKS=1', 'PC_JSNOW_SIGNED_BLOCKS=1', 'PC_BLINK_BULK_FRAME_COPY=1',
                'PC_BLINK_BLOCK_PROFILE=1', 'PC_JF_NT_TRACE_FILE=1']
    # Keep the product's bounds, scheduler and native-block engine. Platform
    # exceptions above are recorded, never advertised as supported operations.
    common = ['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', '-std=c11', '-O3',
              '-g', '-Wall', '-Wextra', '-Werror', '-fblocks',
              '-I' + str(ROOT / 'RuntimeDeviceProbe'), '-I' + str(ROOT / 'Tests'),
              '-I' + str(ROOT / 'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
              '-iquote', str(ROOT / 'ThirdParty/downloads/blink-interpreter'),
              *['-D' + d for d in defines]]
    main = out / 'main.c'
    main.write_text('''#include "NativeSessionControl.h"
#include <stdio.h>
#include <string.h>
struct wine_log_channel { unsigned char flags;char name[15]; };
unsigned char __wine_dbg_get_channel_flags(struct wine_log_channel *c){return c->flags=2;}
int __wine_dbg_header(int c,struct wine_log_channel *ch,const char *f){
 (void)c;return fprintf(stderr,"[native-wine:%s:%s] ",ch->name,f);
}
int __wine_dbg_output(const char *s){size_t n=strlen(s);return fwrite(s,1,n,stderr)==n ? (int)n : -1;}
int main(int n,char **v){return jsnow_native_run(n,v,0);}
''')
    sources.append(main)
    tracked = sources + list((ROOT / 'RuntimeDeviceProbe').glob('JitFree*.h'))
    tracked += list((ROOT / 'RuntimeDeviceProbe').glob('JitFree*.inc'))
    tracked += list((ROOT / 'Tests').glob('Blink*.inc')) + list((ROOT / 'Tests').glob('Blink*.h'))
    tracked += [Path(__file__).resolve(), ROOT / 'Tests/AotBlockReplay.h', ROOT / 'jsnow/Compiler/SignedBlocks.h']
    tracked += [ROOT / 'ThirdParty/build/wine-interpreter-x64/include/config.h', wine_src / 'include/wine/debug.h']
    inventory = {str(f.relative_to(ROOT)): sha(f) for f in tracked}
    original_inputs = {str(f): sha(f) for f in (game / 'GTA5.exe', game / 'PlayGTAV.exe')}
    commands, compiled = [], []
    with (out / 'build.log').open('w') as log:
        for i, source in enumerate(sources):
            flags = []
            if source.name == 'JitFreeGtaStartupProbe.c':
                flags += ['-Dmain=pc_gta_startup_probe', '-DPC_JF_METAL_TEST_PROVIDER=pc_jf_metal_host_provider',
                          '-DPC_JF_GTA_NATIVE_MEMORY=1', '-DPC_JF_GTA_API_BACKING_UPDATES=1', '-DPC_JF_GTA_SESSION=1',
                          '-DPC_JF_QUIET_RUNTIME=1', '-DPC_JF_GTA_PRIVATE_MEMORY_LIMIT_BYTES=1610612736ULL',
                          '-DPC_JF_GTA_NATIVE_CALL_LIMIT=4294967295U']
            if source == main:
                flags += ['-I' + str(ROOT / 'jsnow/Runtime')]
            obj = out / ('object-' + str(i) + '.o')
            if source in native_tables:
                name = native_tables[source]
                command = ['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', '-O2', '-fPIC',
                           '-fno-strict-aliasing', '-D__WINESRC__', '-D_NTSYSTEM_', '-D_ACRTIMP=', '-DWINBASEAPI=',
                           '-DWINE_UNIX_LIB', '-DWINE_NO_TRACE_MSGS', '-DWINE_NO_DEBUG_MSGS',
                           '-D__wine_unix_call_funcs=' + name + '_unix_call_funcs',
                           '-D__wine_unix_call_wow64_funcs=' + name + '_unix_call_wow64_funcs',
                           '-I' + str(ROOT / 'ThirdParty/build/wine-interpreter-x64/include'),
                           '-I' + str(wine_src / 'include'), '-I' + str(source.parent),
                           '-c', str(source), '-o', str(obj)]
            else:
                command = common + flags + ['-c', str(source), '-o', str(obj)]
            commands.append(command)
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=300)
            compiled.append(str(obj))
        binary = out / 'jsnow-mac-startup'
        command = ['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', *compiled,
                   str(ROOT / 'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'),
                   '-pthread', '-lm', '-framework', 'Foundation', '-framework', 'Metal',
                   '-framework', 'Security', '-framework', 'CoreGraphics', '-o', str(binary)]
        commands.append(command)
        subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    compiled_proof = {'scope': 'Mac startup diagnostic, same CPU/bounds; different native GPU provider',
                      'sourceSHA256': inventory, 'binarySHA256': sha(binary), 'defines': defines,
                      'excludedIOSDefines': sorted(excluded), 'commands': commands}
    (out / 'compiled.json').write_text(json.dumps(compiled_proof, indent=2) + '\n')
    command = [str(binary), str(wine), str(ROOT / 'ThirdParty/downloads/madeira/app/Madeira/nls'),
               str(game), 'PlayGTAV.exe', str(out / 'runtime.json'), str(args.seconds * 1000), '1000000', 'split-roots']
    (out / 'run-command.json').write_text(json.dumps(command, indent=2) + '\n')
    began = time.monotonic()
    with (out / 'execution.log').open('w') as log:
        result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=args.seconds + 60)
    changed = [name for name, digest in inventory.items() if sha(ROOT / name) != digest]
    changed_game = [name for name, digest in original_inputs.items() if sha(Path(name)) != digest]
    report = {'scope': 'Original game startup on Intel Mac through jsnow; not an iPhone emulation or FPS benchmark',
              'createdUTC': datetime.now(timezone.utc).isoformat(), 'harnessReturncode': result.returncode,
              'wallSeconds': time.monotonic() - began, 'sourceChanged': changed, 'gameInputsChanged': changed_game,
              'originalGameInputsSHA256': original_inputs, 'jitEnabled': False, 'phoneUsed': False,
              'physicalIPhoneTested': False, 'completeGameAssetsPresent': False,
              'platformDifferences': ['Intel Mac CPU, not A19 Pro', 'Mac GPU/component provider, not iOS native DXMT table',
                                      'No UIKit drawable/presentation or iOS shader compiler',
                                      'Original Mac Wine native DNS/crypto tables; no host GnuTLS/PFX provider',
                                      'Profiler enabled; host timing is not product performance',
                                      'Existing original startup-asset subset, not full ZIP extraction'],
              'gameplayQualified': False, 'fpsQualified': False}
    (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('harnessReturncode', 'wallSeconds', 'sourceChanged', 'gameInputsChanged', 'physicalIPhoneTested')}))
    if changed or changed_game:
        raise ValueError('Diagnostic inputs changed')


if __name__ == '__main__':
    main()

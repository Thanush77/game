#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compile and link the original title host against baked ARM64 iOS gameplay.

This produces native linkage evidence, not a signed/installed iPhone game.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core-build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    active = subprocess.check_output(['ps', '-Ao', 'comm'], text=True).splitlines()
    if any(Path(n.strip()).name in {'make', 'cmake', 'clang', 'clang++', 'swiftc', 'swift-frontend', 'xcodebuild', 'ld'} for n in active):
        raise ValueError('Build lane occupied')
    core = args.core_build.resolve()
    build = json.loads((core/'receipt.json').read_text())
    if (build['status'] != 'PHASE0_NATIVE_SOURCE_CORE_BUILT_NOT_GAMEPLAY' or
            build['target'] != 'ios' or build['gameLogic'] != 'baked-native-gameplay-blocks'):
        raise ValueError('Verified baked iOS game archive required')
    for name, expected in build['sourceSHA256'].items():
        if sha(ROOT/name) != expected:
            raise ValueError('Baked source changed: ' + name)
    if sha(core/'libjsnow_phase0.a') != build['librarySHA256']:
        raise ValueError('Baked library changed')
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = ROOT/'ThirdParty/downloads/jsnow-phase0-tyrquake'/('tyrquake-'+build['revision'])
    inputs = [Path(__file__).resolve(), ROOT/'jsnow/Phase0/TitleHost.c', ROOT/'jsnow/Phase0/TitleHost.h']
    receipt = {
        'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
        'coreReceiptSHA256': sha(core/'receipt.json'),
        'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in inputs},
        'target': 'arm64-apple-ios18.0', 'commands': [],
        'phoneUsed': False, 'signedAppProduced': False, 'phase0Complete': False,
        'fps120Qualified': False, 'tenPercentQualified': False, 'fiveHourHeatQualified': False,
    }
    lane = ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as stream:
        stream.write('\nPHASE0 iOS host/link sole build lane '+out.name+'\n')

    def run(command, label):
        command = list(map(str, command))
        receipt['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as stdout, (out/(label+'.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True, timeout=90)

    try:
        sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
        flags = ['-target', 'arm64-apple-ios18.0', '-isysroot', sdk]
        obj = out/'TitleHost.o'
        run(['xcrun', 'clang', *flags, '-std=gnu11', '-O2', '-fno-strict-aliasing',
             '-DHAVE_STDINT_H', '-DHAVE_INTTYPES_H', '-D__LIBRETRO__', '-DNQ_HACK',
             '-Wall', '-Wextra', '-Werror', '-I'+str(source/'common'),
             '-I'+str(source/'libretro-common/include'), '-MMD', '-MF', out/'TitleHost.d',
             '-c', ROOT/'jsnow/Phase0/TitleHost.c', '-o', obj], 'compile-host')
        archive = out/'libjsnow_phase0_title.a'
        run(['xcrun', 'libtool', '-static', '-o', archive, obj, core/'libjsnow_phase0.a'], 'archive')
        linked = out/'libjsnow_phase0_linkcheck.dylib'
        # The local dylib forces the linker to resolve the public host's entire
        # reachable engine. It is never downloaded or loaded by a phone app.
        run(['xcrun', 'clang', *flags, '-dynamiclib', '-Wl,-force_load,'+str(archive),
             '-framework', 'CoreFoundation', '-o', linked], 'link')
        run(['xcrun', 'otool', '-l', linked], 'load-commands')
        run(['xcrun', 'nm', '-u', linked], 'imports')
        run(['xcrun', 'nm', '-g', linked], 'symbols')
        symbols = (out/'symbols.stdout').read_text()
        for name in ('jn_title_open', 'jn_title_step', 'jn_title_snapshot', 'jn_title_audio_copy',
                     'jn_qc_program_matches', 'jn_qc_native_statement_count'):
            if ' _'+name+'\n' not in symbols:
                raise ValueError('Expected linked native symbol missing: '+name)
        loads = (out/'load-commands.stdout').read_text()
        if 'platform 2\n' not in loads and 'platform IOS\n' not in loads:
            raise ValueError('Linked Mach-O is not an iOS-device binary')
        for name, expected in receipt['sourceSHA256'].items():
            if sha(ROOT/name) != expected:
                raise ValueError('Source changed during build: '+name)
        receipt.update(status='NATIVE_GAME_HOST_COMPILED_AND_LINKED_FOR_ARM64_IOS_NOT_DEPLOYED',
                       archive=str(archive), archiveSHA256=sha(archive), linkCheckSHA256=sha(linked),
                       originalGameplayStatements=build['gameplayBake']['statementCount'],
                       runtimeCodeGeneration=False, externalFrontendAppRequired=False)
    except BaseException as error:
        receipt['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
        with lane.open('a') as stream:
            stream.write('PHASE0 iOS host/link DONE '+receipt['status']+'; lane released\n')
    print(json.dumps({'status': receipt['status'], 'output': str(out)}))


if __name__ == '__main__':
    main()

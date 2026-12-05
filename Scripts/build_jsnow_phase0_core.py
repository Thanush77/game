#!/usr/bin/env python3
"""Build the pinned complete-game source adapter, without RetroArch or a JIT."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REVISION = '67db338ff4d27fdbcead61d4e54938d758ae62cb'
SOURCE_SHA = '57d42b71613c092303cf8be817ef3d84c867e3c7ec9d61f06bd890c26d4c15c2'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--target', choices=['macos', 'ios'], required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    active = subprocess.check_output(['ps', '-Ao', 'comm'], text=True).splitlines()
    if any(Path(n.strip()).name in {'make', 'cmake', 'clang', 'clang++', 'swiftc', 'swift-frontend', 'xcodebuild', 'ld'} for n in active):
        raise ValueError('Another build occupies the lane')
    source = a.source.resolve()
    if source.name != 'tyrquake-' + REVISION or sha(source.parent/'source.tar.gz') != SOURCE_SHA:
        raise ValueError('Pinned source archive/revision required')
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    receipt = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
               'revision': REVISION, 'sourceArchiveSHA256': SOURCE_SHA,
               'target': a.target, 'commands': [], 'sourceSHA256': {},
               'phoneUsed': False, 'gameExecuted': False, 'phase0Complete': False}
    lane = ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW PHASE0 CORE sole sequential build ' + out.name + '\n')

    def run(command, label, **kwargs):
        command = list(map(str, command))
        receipt['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, timeout=120, check=True, **kwargs)

    try:
        # Reuse the actual upstream source selection, including the vendored
        # WAV/FLAC/Vorbis decoders. This make target prints metadata only.
        makefile = out/'source-list.mk'
        makefile.write_text('CORE_DIR := '+str(source)+'\nplatform := osx\n'
                            'STATIC_LINKING := 0\nHAVE_NETWORKING := 0\n'
                            'USE_CODEC_WAVE := 1\nUSE_CODEC_FLAC := 1\nUSE_CODEC_VORBIS := 1\n'
                            'include '+str(source/'Makefile.common')+'\n'
                            '$(info JSNOW_SOURCES=$(SOURCES_C))\n'
                            '$(info JSNOW_INCLUDES=$(INCFLAGS))\n'
                            '.PHONY: jsnow-list\njsnow-list:\n\t@:\n')
        run(['make', '-f', makefile, 'jsnow-list'], 'source-list')
        lines = (out/'source-list.stdout').read_text().splitlines()
        units = [Path(n) for n in next(n for n in lines if n.startswith('JSNOW_SOURCES=')).split('=', 1)[1].split()]
        includes = next(n for n in lines if n.startswith('JSNOW_INCLUDES=')).split('=', 1)[1].split()
        sdk_name = 'iphoneos' if a.target == 'ios' else 'macosx'
        sdk = subprocess.check_output(['xcrun', '--sdk', sdk_name, '--show-sdk-path'], text=True).strip()
        triple = 'arm64-apple-ios18.0' if a.target == 'ios' else 'x86_64-apple-macos14.0'
        flags = ['-target', triple, '-isysroot', sdk, '-std=gnu99', '-O2', '-fPIC',
                 '-fno-strict-aliasing', '-fwrapv', '-DHAVE_STRINGS_H', '-DHAVE_STDINT_H',
                 '-DHAVE_INTTYPES_H', '-D__LIBRETRO__', '-DNQ_HACK', '-DQBASEDIR=.',
                 '-DTYR_VERSION=0.62', '-DINLINE=inline', '-DFRONTEND_SUPPORTS_RGB565',
                 '-DUSE_CODEC_WAVE', '-DUSE_CODEC_FLAC', '-DUSE_CODEC_VORBIS', '-DVORBIS_USE_TREMOR',
                 *includes]
        objects = []
        dependency_files = []
        for i, unit in enumerate(units):
            if not unit.is_relative_to(source) or not unit.is_file():
                raise ValueError('Source selection outside pinned tree')
            obj = out/(str(i)+'-'+unit.stem+'.o')
            dep = obj.with_suffix('.d')
            local_flags = []
            if unit.parent == source/'deps/libvorbis/lib':
                local_flags = ['-include', str(unit.parent/'fvorbis_rename.h'),
                               '-I'+str(unit.parent), '-I'+str(source/'deps/libvorbis/include')]
            run(['xcrun', 'clang', *flags, *local_flags, '-MMD', '-MF', dep, '-c', unit, '-o', obj], str(i)+'-'+unit.stem)
            objects.append(obj)
            dependency_files.append(dep)
            (out/'progress.json').write_text(json.dumps({'compiled': i+1, 'total': len(units), 'source': str(unit.relative_to(source))}))
        library = out/'libjsnow_phase0.a'
        run(['xcrun', 'libtool', '-static', '-o', library, *objects], 'archive')
        for dep in dependency_files:
            for name in dep.read_text().replace('\\\n', ' ').split(':', 1)[1].split():
                path = Path(name).resolve()
                if path.is_relative_to(ROOT):
                    receipt['sourceSHA256'][str(path.relative_to(ROOT))] = sha(path)
        for path in [Path(__file__).resolve(), source/'Makefile.common', source/'LICENSE.txt', source/'readme.txt', source/'readme-id.txt']:
            receipt['sourceSHA256'][str(path.relative_to(ROOT))] = sha(path)
        receipt.update(status='PHASE0_NATIVE_SOURCE_CORE_BUILT_NOT_GAMEPLAY',
                       unitCount=len(units), library=str(library), librarySHA256=sha(library),
                       networkBackend='none', renderer='upstream-software-rasterizer',
                       gameLogic='upstream-QuakeC-interpreter-not-yet-AOT',
                       externalFrontendAppRequired=False, jitUsed=False)
    except BaseException as e:
        receipt['failure'] = type(e).__name__+': '+str(e)
        raise
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
        with lane.open('a') as f:
            f.write('JSNOW PHASE0 CORE DONE '+receipt['status']+' lane released\n')
    print(json.dumps({'status': receipt['status'], 'units': receipt['unitCount'], 'target': a.target}))


if __name__ == '__main__':
    main()

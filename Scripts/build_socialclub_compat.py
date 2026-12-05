#!/usr/bin/env python3
"""Build and inspect the separately prepared DLL; never install or execute it."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'Reports/local/socialclub-compat-test'
SDK = ROOT / 'Reports/local/launcher-compatibility-review/repack-sdk/full'
DOWNLOAD = ROOT / 'ThirdParty/downloads/botan-2.19.5-verified-download'
TOOLCHAIN = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal'
TOOLCHAIN_SHA = 'bd85a3975723815cef28dbbd2ca2cb0c926f6b348a12a0453f39f7af273cb3f7'
BOTAN_SHA = 'dfeea0e0a6f26d6724c4af01da9a7b88487adb2d81ba7c72fcaf52db522c9ad4'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(args, log, cwd=ROOT):
    with (OUT / log).open('w') as stream:
        subprocess.run([str(arg) for arg in args], cwd=cwd, stdout=stream,
                       stderr=subprocess.STDOUT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reuse-botan', action='store_true', help='Reuse only the previously hashed static library')
    args = parser.parse_args()
    manifest = json.loads((OUT / 'manifest.json').read_text())
    if digest(OUT / 'src/socialclub.cpp') != manifest['patchedSourceSHA256']:
        raise RuntimeError('Prepared source changed without a matching review manifest')
    for name, sha in manifest['originalSDKHashes'].items():
        if digest(SDK / name) != sha:
            raise RuntimeError('Supplied SDK differs: ' + name)
    if digest(TOOLCHAIN.with_suffix('.tar.xz')) != TOOLCHAIN_SHA:
        raise RuntimeError('Pinned compiler archive differs')
    download = json.loads((DOWNLOAD / 'download.json').read_text())
    archive = DOWNLOAD / 'Botan-2.19.5.tar.xz'
    if not download['xzIntegrityVerified'] or digest(archive) != BOTAN_SHA or download['sha256'] != BOTAN_SHA:
        raise RuntimeError('Botan archive has not passed integrity checks')
    source = DOWNLOAD / 'Botan-2.19.5'
    with tarfile.open(archive, 'r:xz') as reader:
        if not source.exists():
            with tempfile.TemporaryDirectory(dir=DOWNLOAD, prefix='extract-') as staging:
                reader.extractall(staging, filter='data')
                (Path(staging) / source.name).rename(source)
        for member in reader.getmembers():
            if member.isfile() and (DOWNLOAD / member.name).read_bytes() != reader.extractfile(member).read():
                raise RuntimeError('Botan source differs from complete archive: ' + member.name)
    instructions = list(source.rglob('AGENTS.md'))
    if instructions:
        raise RuntimeError('Read new vendor instructions before building: ' + str(instructions))
    build = ROOT / 'ThirdParty/build/botan-socialclub'
    cc = TOOLCHAIN / 'bin/x86_64-w64-mingw32-clang++'
    configure = [sys.executable, source / 'configure.py', '--cpu=x86_64', '--os=mingw',
                 '--cc=clang', '--cc-bin=' + str(cc),
                 '--ar-command=' + str(TOOLCHAIN / 'bin/llvm-ar'),
                 '--with-build-dir=' + str(build), '--disable-shared-library',
                 '--minimized-build',
                 '--enable-modules=aes,cbc,sha1,hmac,pbkdf2,auto_rng,rsa,pem,emsa_pkcs1,system_rng,hex,base64',
                 '--disable-sse2', '--disable-ssse3', '--disable-sse4.1', '--disable-sse4.2',
                 '--disable-avx2', '--disable-bmi2', '--disable-rdrand', '--disable-rdseed',
                 '--disable-aes-ni', '--disable-sha-ni']
    library = build / 'libbotan-2.a'
    if args.reuse_botan:
        reuse = json.loads((OUT / 'botan-reuse.json').read_text())
        if reuse['compilerArchiveSHA256'] != TOOLCHAIN_SHA or reuse['botanDownload']['sha256'] != BOTAN_SHA or digest(library) != reuse['librarySHA256']:
            raise RuntimeError('Cached Botan build does not match verified provenance')
        print('Reusing verified portable static Botan', flush=True)
    else:
        print('Configuring portable static Botan', flush=True)
        run(configure, 'botan-configure.log', source)
        print('Building crypto library with two workers', flush=True)
        run(['make', '-j2', '-f', build / 'Makefile', 'libs'], 'botan-build.log', source)
    if not library.exists():
        raise RuntimeError('Expected Botan static archive was not produced')
    resource = OUT / 'version.o'
    run([TOOLCHAIN / 'bin/x86_64-w64-mingw32-windres', OUT / 'src/version.rc', resource], 'resource-build.log')
    flags = ['-std=c++17', '-O2', '-fno-omit-frame-pointer', '-shared', '-static',
             '-Wl,--no-insert-timestamp', '-Wl,--strip-all']
    binary = OUT / 'socialclub.dll'
    print('Linking separate Windows x64 test DLL', flush=True)
    run([cc, *flags, OUT / 'src/socialclub.cpp', OUT / 'src/encrypt.cpp',
         OUT / 'src/tinyxml2.cpp', OUT / 'src/socialclub.def', resource,
         '-I' + str(build / 'build/include'), '-I' + str(SDK / 'MinHook/include'),
         library, SDK / 'MinHook/lib/libMinHook.a', '-lpsapi', '-lkernel32',
         '-luser32', '-lws2_32', '-lcrypt32', '-lbcrypt', '-o', binary], 'dll-build.log')
    pe = json.loads(subprocess.check_output([ROOT / '.build/debug/runtime-tool', 'inspect', binary], text=True))
    if pe['architecture'] != 'x86-64' or pe['format'] != 'PE32+':
        raise RuntimeError('DLL architecture differs')
    exports = subprocess.check_output([TOOLCHAIN / 'bin/llvm-readobj', '--coff-exports', binary], text=True)
    if not re.search(r'Ordinal: 1\s+Name: getInterface\s', exports):
        raise RuntimeError('Required ordinal-1 getInterface export missing')
    (OUT / 'pe.json').write_text(json.dumps(pe, indent=2) + '\n')
    (OUT / 'exports.txt').write_text(exports)
    manifest.update(status='BUILT_HOST_CHECKED_DEVICE_UNTESTED',
                    botanDownload=download, botanStaticSHA256=digest(library),
                    compilerArchiveSHA256=TOOLCHAIN_SHA, compilerFlags=flags,
                    dllSHA256=digest(binary), dllBytes=binary.stat().st_size,
                    imports=sorted({item['library'].lower() for item in pe['imports']}),
                    requiredExport={'name': 'getInterface', 'ordinal': 1},
                    hostBoundsTest=json.loads((OUT / 'candidate-bounds-test.json').read_text()),
                    originalGameModified=False, deviceTested=False, gameplayVerified=False)
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('DLL built and inspected; NOT installed or device-tested:', binary, flush=True)


if __name__ == '__main__':
    main()

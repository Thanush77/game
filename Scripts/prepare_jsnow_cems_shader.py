#!/usr/bin/env python3
"""Prepare an isolated static arithmetic shader candidate using CEMS generation."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
import cems_shader_baker as baker


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(source, output, compile_ios=False):
    # Parse and pin inputs before creating any output or invoking a compiler.
    source = Path(source).resolve(strict=True)
    baker.require(source.stat().st_size <= baker.MAX_WORDS * 4, 'SPIR-V file size')
    data = source.read_bytes()
    module = baker.validate(data)
    provenance = baker.upstream_sources()
    output = Path(output).resolve()
    baker.require(not output.exists(), 'Fresh preparation directory required')
    live = subprocess.check_output(['ps', '-Ao', 'comm'], text=True).splitlines()
    baker.require(not any(Path(x.strip()).name in {'clang', 'clang++', 'swiftc', 'swift-frontend',
                  'make', 'cmake', 'xcodebuild', 'ld', 'libtool'} for x in live), 'Build lane occupied')
    output.mkdir(parents=True)
    receipt = dict(schema='jsnow.cems-offline-arithmetic/1', status='INCOMPLETE',
        startedUTC=datetime.now(timezone.utc).isoformat(), profile=baker.PROFILE,
        inputSHA256=hashlib.sha256(data).hexdigest(), upstreamRevision=provenance['revision'],
        upstreamSHA256=provenance['filesSHA256'], commands=[],
        phoneUsed=False, gameExecuted=False, gameReady=False, performanceQualified=False,
        dynamicCompilerInKernel=False, signedIOSDeliveryQualified=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW CEMS OFFLINE SHADER sole sequential lane ' + output.name + '\n')

    def run(args, name, timeout=90):
        args = [str(x) for x in args]
        receipt['commands'].append(args)
        receipt['stage'] = name
        (output / 'progress.json').write_text(json.dumps({'stage': name}) + '\n')
        with (output / (name + '.stdout')).open('w') as so, (output / (name + '.stderr')).open('w') as se:
            subprocess.run(args, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=timeout)

    try:
        (output / 'input.spv').write_bytes(data)
        (output / 'generator.cpp').write_text(baker.offline_generator_source())
        (output / 'module.cpp').write_text(baker.driver_source(module))
        run(['xcrun', 'clang++', '-std=c++17', '-O1', '-ffp-contract=off', '-Wall', '-Wextra', '-Werror',
             '-I', baker.UPSTREAM / 'icd', output / 'generator.cpp', output / 'module.cpp',
             '-o', output / 'generate'], 'build-generator')
        run([output / 'generate'], 'generate-source')
        generated = (output / 'generate-source.stdout').read_text()
        kernel, entry = baker.kernel_source(generated, module, receipt['inputSHA256'])
        (output / 'kernel.cpp').write_text(kernel)
        (output / 'kernel.h').write_text('#pragma once\n#include <stddef.h>\n#include <stdint.h>\n'
            '#ifdef __cplusplus\nextern "C" {\n#endif\nint ' + entry +
            '(const float*,size_t,float*,size_t,uint32_t);\n#ifdef __cplusplus\n}\n#endif\n')
        receipt['entry'] = entry
        if compile_ios:
            sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
            run(['xcrun', '--sdk', 'iphoneos', 'clang++', '-target', 'arm64-apple-ios18.0',
                 '-isysroot', sdk, '-std=c++17', '-O2', '-ffp-contract=off', '-Wall', '-Wextra', '-Werror',
                 '-I', baker.UPSTREAM / 'icd', '-I', baker.UPSTREAM / 'src',
                 '-c', output / 'kernel.cpp', '-o', output / 'kernel-ios.o'], 'compile-ios')
            run(['xcrun', '--sdk', 'iphoneos', 'libtool', '-static', '-o', output / 'libkernel-ios.a',
                 output / 'kernel-ios.o'], 'archive-ios')
            run(['xcrun', 'nm', '-u', output / 'kernel-ios.o'], 'kernel-undefined')
            symbols = (output / 'kernel-undefined.stdout').read_text()
            baker.require(not any(n in symbols for n in ('system', 'dlopen', 'dlsym', 'exec', 'popen', 'jit')),
                          'compiler/loader symbol in iOS kernel')
            receipt['arm64IOSArchiveCompiled'] = True
        receipt['artifactSHA256'] = {p.name: sha(p) for p in output.iterdir() if p.is_file()
            and p.name not in ('receipt.json', 'progress.json')}
        receipt['sourceSHA256'] = {str(p.relative_to(ROOT)): sha(p) for p in
            (Path(__file__).resolve(), ROOT / 'jsnow/Bakery/cems_shader_baker.py',
             baker.UPSTREAM / 'provenance.json')}
        receipt['status'] = 'STATIC_CEMS_ARITHMETIC_CANDIDATE_PREPARED_NOT_GAMEPLAY_OR_PHONE_QUALIFIED'
    except BaseException as e:
        receipt['failure'] = type(e).__name__ + ': ' + str(e)
        raise
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (output / 'receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW CEMS OFFLINE SHADER DONE ' + receipt['status'] + ' lane released\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--compile-ios', action='store_true')
    args = parser.parse_args()
    result = prepare(args.input, args.output, args.compile_ios)
    print(json.dumps({'status': result['status'], 'entry': result['entry'], 'output': str(args.output)}))


if __name__ == '__main__':
    main()

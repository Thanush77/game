#!/usr/bin/env python3
"""Check the changed first-party native-region contract, not general game FPS."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--generated', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    manifest = args.generated.resolve() / 'manifest.json'
    generated = manifest.with_name('SignedRegions.c')
    source = json.loads(manifest.read_text())
    if sha(generated) != source['generatedSourceSHA256']:
        raise ValueError('Generated native code changed')
    for name, digest in source['sourceSHA256'].items():
        if sha(Path(name)) != digest:
            raise ValueError('Rebuild changed compiler input: ' + name)
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    sources = [ROOT / n for n in ['jsnow/Tests/SignedRegionChecks.c', 'Tests/BlinkUnicornAdapter.c',
        'jsnow/CPU/Precompiled/CompiledBlocks.c', 'jsnow/Compiler/SignedRegions.h',
        'Tests/BlinkUnicornAdapter.h', 'Tests/AotBlockReplay.h']]
    tracked = sources + sorted((ROOT / 'Tests').glob('Blink*.inc')) + [generated, manifest, Path(__file__).resolve()]
    before = {str(f): sha(f) for f in tracked}
    receipt = {'scope': 'First-party connected native CPU regions only; not a full game/phone performance result',
        'startedUTC': datetime.now(timezone.utc).isoformat(), 'status': 'INCOMPLETE',
        'sourceSHA256': before, 'commands': [], 'phoneUsed': False, 'gameExecuted': False,
        'gameFilesModified': False, 'fpsQualified': False, 'phoneBudgetQualified': False}

    def run(command, name, timeout=180):
        receipt['commands'].append([str(c) for c in command])
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout,
            env=dict(os.environ, ASAN_OPTIONS='halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
        (out / (name+'.log')).write_text(result.stdout + result.stderr)
        result.check_returncode()
        return result.stdout

    includes = ['-I'+str(ROOT/'Tests'), '-I'+str(ROOT/'jsnow/Compiler'),
        '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        '-iquote', str(ROOT/'ThirdParty/downloads/blink-interpreter')]
    defines = ['-DPC_BLINK_AOT_BLOCKS=1', '-DPC_JSNOW_SIGNED_REGIONS=1']
    try:
        binary = out / 'region-checks'
        run(['xcrun', 'clang', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', *defines, *includes,
            *map(str, sources[:3]), str(generated),
            str(ROOT/'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'),
            '-pthread', '-lm', '-o', str(binary)], 'host-build')
        run([str(binary), str(out/'checks.json')], 'semantics')
        receipt['checks'] = json.loads((out/'checks.json').read_text())
        # Timing uses a separate release binary, never sanitizer instrumentation.
        release = out/'region-release'
        run(['xcrun', 'clang', '-std=c11', '-O3', '-Wall', '-Wextra', '-Werror',
            *defines, *includes, *map(str, sources[:3]), str(generated),
            str(ROOT/'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'),
            '-pthread', '-lm', '-o', str(release)], 'release-build')
        run([str(release), '--benchmark', str(out/'timings.json')], 'timings')
        import statistics
        rows=json.loads((out/'timings.json').read_text())['samples']
        summary=[]
        for entry in sorted({r['entry'] for r in rows}):
            groups={mode:[r for r in rows if r['entry']==entry and r['mode']==mode]
                for mode in ['existing-block-dispatch','connected-region']}
            medians={mode:statistics.median(r['nanoseconds']/r['calls'] for r in samples)
                for mode,samples in groups.items()}
            summary.append({'entry':entry,'medianNanosecondsPerCall':medians,
                'localRatio':medians['existing-block-dispatch']/medians['connected-region']})
        receipt['localTimingSummary']=summary
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        base = ['xcrun', 'clang', '-target', 'arm64-apple-ios18.0', '-isysroot', sdk,
                '-std=c11', '-O3', '-Wall', '-Wextra', '-Werror', *includes,
                '-iquote', str(ROOT/'ThirdParty/build/blink-interpreter-ios')]
        run(base + ['-c', str(generated), '-o', str(out/'regions-ios.o')], 'ios-regions')
        run(base + defines + ['-c', str(ROOT/'Tests/BlinkUnicornAdapter.c'),
            '-o', str(out/'adapter-ios.o')], 'ios-adapter')
        run(base + ['-DPC_BLINK_AOT_BLOCKS=1', '-c', str(ROOT/'Tests/BlinkUnicornAdapter.c'),
            '-o', str(out/'default-adapter-ios.o')], 'default-ios-adapter')
        imports = run(['xcrun', 'nm', '-u', str(out/'default-adapter-ios.o')], 'default-imports')
        if '_pc_jsnow_signed_region' in imports:
            raise ValueError('Default runtime unexpectedly depends on experimental regions')
        native_imports = run(['xcrun', 'nm', '-u', str(out/'regions-ios.o')], 'region-imports')
        forbidden = ['_mmap', '_mprotect', '_vm_protect', '_mach_vm_protect', '_ptrace',
                     '_pthread_jit_write_protect_np', '_task_for_pid', '_dlopen']
        if any(line.split()[-1] in forbidden for line in native_imports.splitlines() if line.split()):
            raise ValueError('Unexpected executable memory or debugging import')
        run(base + ['-c', str(ROOT/'jsnow/CPU/Precompiled/CompiledBlocks.c'),
            '-o', str(out/'original-blocks-ios.o')], 'original-ios-blocks')
        core=ROOT/'ThirdParty/build/blink-interpreter-ios/libblink-nojit.a'
        archive=out/'libjsnow-cpu-regions.a'
        run(['xcrun','libtool','-static','-o',str(archive),str(out/'regions-ios.o'),
            str(out/'adapter-ios.o'),str(out/'original-blocks-ios.o'),str(core)], 'archive')
        receipt['cpuArchive']={'path':str(archive),'sha256':sha(archive),
            'coreArchiveSHA256':sha(core),'target':'arm64-apple-ios18.0',
            'appLinked':False,'appInstalled':False,'runtimeOptInRequired':True}
        receipt['changedInputs'] = [name for name, digest in before.items() if sha(Path(name)) != digest]
        if receipt['changedInputs']:
            raise ValueError('Validation inputs changed')
        receipt['status'] = 'PASS_CONNECTED_NATIVE_REGION_CONTRACT_ONLY'
    finally:
        receipt['completedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'result.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({'status': receipt['status'], **receipt['checks']}))


if __name__ == '__main__':
    main()

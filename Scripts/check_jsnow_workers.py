#!/usr/bin/env python3
"""Exercise bounded serialized workers using a real SDK-built owned x64 PE."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Sole build lane occupied')
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_workers.py', 'Tests/Fixtures/JsnowWorker.c', 'Tests/PreparedWorkerChecks.c',
             'Tests/PreparedBackendRouterChecks.c', 'jsnow/Windows/PreparedBackendRouter.c', 'jsnow/Windows/PreparedBackendRouter.h',
             'Tests/PreparedMemoryProtectionChecks.c', 'Tests/PreparedWriteBufferChecks.c',
             *['jsnow/Windows/' + n for n in ('PreparedPE.c', 'PreparedPE.h', 'PreparedAddressSpace.h',
                                             'PreparedWin32.c', 'PreparedWin32.h', 'PreparedGDI.c',
                                             'PreparedGDI.h', 'PreparedText.m')],
             *['jsnow/Compiler/' + p.name for p in (ROOT / 'jsnow/Compiler').glob('*.py')],
             *['jsnow/Windows/' + p.name for p in (ROOT / 'jsnow/Windows').glob('*.inc')]]
    report = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in names},
              'decoderSHA256': sha(args.decoder), 'commands': [], 'checks': [],
              'scope': 'one serialized process lease; legacy64KiB and opt-in4KiB..1MiB reserve/commit stacks; backend-free and no TLS callbacks',
              'publicCreateThreadImplemented': False, 'guardPageGrowthImplemented': False,
              'originalDLLExecuted': False, 'phone10PercentQualified': False, 'sixHourHeatQualified': False,
              'windowsThreadpoolImplemented': False, 'dynamicDLLLoaderImplemented': False,
              'lifetimeComponentIntegrated': False, 'originalGTAReplayed': False,
              'gameplayQualified': False, 'phoneUsed': False, 'fpsQualified': False,
              'longSessionHeatQualified': False, 'cachePolicyImplemented': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW SERIALIZED WORKERS sole sequential lane ' + out.name + '\n')

    def run(command, label):
        command = list(map(str, command))
        report['commands'].append(command)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        (out / (label + '.log')).write_text(result.stdout + result.stderr)
        result.check_returncode()
        return result.stdout

    try:
        for name in names:
            target = out / 'sources' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        compiler = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        macsdk = run(['xcrun', '--sdk', 'macosx', '--show-sdk-path'], 'mac-sdk').strip()
        flags = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-isysroot', macsdk, '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined', '-fno-omit-frame-pointer', '-pthread', '-I', ROOT / 'jsnow/Windows']
        report['fixtures'] = []
        for variant, mode in (('plain', 0), ('static-tls', 1), ('tls-notifications', 2)):
            pe = out / (variant + '.exe')
            extra = ['-DJN_WORKER_TLS=' + str(mode), '-Wl,--undefined,_tls_used'] if mode else []
            run([compiler, '-O0', '-fno-builtin', '-nostdlib', '-Wl,--entry,WorkerRoot', '-Wl,--subsystem,console',
                 '-Wl,--no-insert-timestamp', '-Wl,--no-gc-sections', *extra,
                 ROOT / 'Tests/Fixtures/JsnowWorker.c', '-lkernel32', '-o', pe], variant + '-windows-fixture')
            symbols = run([compiler.parent / 'llvm-nm', '-n', pe], variant + '-windows-symbols')
            values = {}
            for line in symbols.splitlines():
                fields = line.split()
                if len(fields) == 3 and fields[2] in ('WorkerEntry', 'WorkerRecords', 'WorkerShared'):
                    values[fields[2]] = int(fields[0], 16)
            assert len(values) == 3
            prepared = out / (variant + '-prepared')
            manifest = prepare(pe, args.decoder.resolve(), prepared, partial=True)
            if mode == 0:
                report['reservedStackImagePlacementsRejected'] = []
                for image_base in (0x70400000, 0x709ff000, 0x703ff000):
                    original = bytearray(pe.read_bytes())
                    pe_offset = struct.unpack_from('<I', original, 0x3c)[0]
                    struct.pack_into('<Q', original, pe_offset + 48, image_base)
                    bad = out / ('reserved-stack-' + hex(image_base) + '.exe')
                    bad.write_bytes(original)
                    try:
                        prepare(bad, args.decoder.resolve(), out / (bad.stem + '-prepared'), partial=True)
                    except ValueError as error:
                        assert 'overlaps reserved runtime region: WORKER_STACK' in str(error), str(error)
                        report['reservedStackImagePlacementsRejected'].append(image_base)
                    else:
                        raise AssertionError('Reserved worker stack image admitted')
            assert bool(manifest['tls']['callbacks']) == (mode == 2)
            assert bool(manifest['tls']['indexRVA']) == (mode != 0)
            report['fixtures'].append({'name': variant, 'symbols': values, 'inputSHA256': sha(pe),
                                       'manifestSHA256': sha(prepared / 'manifest.json')})
            defines = ['-DWORKER_ENTRY=' + hex(values['WorkerEntry']), '-DWORKER_RECORDS=' + hex(values['WorkerRecords']),
                       '-DWORKER_SHARED=' + hex(values['WorkerShared'])]
            for level in ('O1', 'O3'):
                binary = out / (variant + '-' + level)
                run(['xcrun', 'clang', *flags, '-' + level, *defines, prepared / 'PreparedProgram.c',
                     ROOT / 'Tests/PreparedWorkerChecks.c', '-o', binary], variant + '-' + level + '-build')
                result = json.loads(run([binary], variant + '-' + level + '-run'))
                if mode == 2:
                    assert result['tlsNotificationsRejectedBeforeWorker'] and result['noGuestWorkerExecuted']
                else:
                    required = ('realPreparedWindowsWorkerCodeExecuted', 'sharedImageAndPermissions', 'separateCPUStackTEBTLS',
                                'returnDistinctFromProcessExit', 'rootCanReleaseBeforeWorkers', 'cancelAccessAndChangedCodeRejected',
                                'unsafeBackendRejected', 'processWideExit', 'unfinishedWorkerReleaseRejected',
                                'identityExhaustionSaturates', 'sizedStackReserveCommitAndLargeGuestAccess')
                    assert all(result[n] is True for n in required)
                    assert result['staticTLSInitializedAndReadByGuest'] == bool(mode)
                    assert result['processLeaseBusyRejections'] == 4
                    assert not any(result[n] for n in ('concurrentGuestExecution', 'windowsThreadpoolImplemented', 'gameExecuted'))
                report['checks'].append({'fixture': variant, 'optimization': level, **result})
        prepared = out / 'static-tls-prepared'
        memory = out / 'memory-regression'
        run(['xcrun', 'clang', *flags, '-O1', ROOT / 'Tests/PreparedMemoryProtectionChecks.c',
             ROOT / 'jsnow/Windows/PreparedPE.c', '-o', memory], 'memory-build')
        report['memoryRegression'] = json.loads(run([memory], 'memory-run'))
        barrier = out / 'write-buffer-regression'
        run(['xcrun', 'clang', *flags, '-O1', ROOT / 'Tests/PreparedWriteBufferChecks.c',
             *[ROOT / 'jsnow/Windows' / n for n in ('PreparedPE.c', 'PreparedWin32.c', 'PreparedGDI.c', 'PreparedText.m')],
             '-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-o', barrier], 'write-buffer-build')
        report['writeBufferRegression'] = json.loads(run([barrier], 'write-buffer-run'))
        router = out / 'router-regression'
        run(['xcrun', 'clang', *flags, '-O1', ROOT / 'Tests/PreparedBackendRouterChecks.c',
             ROOT / 'jsnow/Windows/PreparedBackendRouter.c', '-o', router], 'router-build')
        report['routerRegression'] = json.loads(run([router], 'router-run'))
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        objects = []
        for source in (ROOT / 'jsnow/Windows/PreparedPE.c', prepared / 'PreparedProgram.c'):
            obj = out / (source.stem + '-arm64.o')
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-target', 'arm64-apple-ios18.0',
                 '-isysroot', sdk, '-I', ROOT / 'jsnow/Windows', '-c', source, '-o', obj], source.stem + '-arm64')
            objects.append(obj)
        archive = out / 'libJsnowWorkers-arm64.a'
        run(['xcrun', 'libtool', '-static', '-o', archive, *objects], 'arm64-archive')
        report['arm64ArchiveInfo'] = run(['xcrun', 'lipo', '-info', archive], 'arm64-info').strip()
        report['arm64CompilationOnly'] = True
        assert all(sha(ROOT / n) == h for n, h in report['sourceSHA256'].items())
        report['status'] = 'SIZED_STACK_RESERVE_COMMIT_AND_REAL_PREPARED_GUEST_ACCESS_VERIFIED_NOT_WIN32_CREATETHREAD_OR_GTA'
        report['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW SERIALIZED WORKERS DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({'status': report['status'], 'checks': report['checks'], 'arm64CompilationOnly': report['arm64CompilationOnly']}))


if __name__ == '__main__':
    main()

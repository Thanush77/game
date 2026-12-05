#!/usr/bin/env python3
"""Compare a bounded original GTA prefix with archived and worker-capable cores."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-m6-20261105'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--qualified-run', type=Path, default=BASE / 'workers-v6')
    parser.add_argument('--baseline-sources', type=Path, default=BASE / 'worker-core-before-v1')
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    qualified = args.qualified_run.resolve() / 'receipt.json'
    worker = json.loads(qualified.read_text())
    assert worker['status'] in ('SERIALIZED_PREPARED_GUEST_WORKERS_VERIFIED_NOT_WIN32_THREADPOOL_OR_GTA',
                               'RESTRICTED_WORKER_TLS_FLS_SERVICES_AND_REJECTIONS_VERIFIED_NOT_GTA_OR_THREADPOOL',
                               'ISOLATED_PREPARED_DLL_EXPORTS_ENTRY_AND_LIFETIME_VERIFIED_NOT_PROCESS_LOADER_OR_GTA',
                               'FIXED_BASE_EXE_AND_TWO_DLLS_SHARED_PROCESS_GUARDED_CALLS_VERIFIED_NOT_AUTOMATIC_LOADER_OR_GTA',
                               'PRELINKED_DLL_LIFECYCLE_STATIC_TLS_AND_ENTRY_RETURN_VERIFIED_NOT_FULL_LOADER_OR_GTA',
                               'PRELINKED_MODULE_NAMESPACE_AND_REAL_GUEST_EXPORT_LOOKUPS_VERIFIED_NOT_REFERENCE_UNLOAD_OR_GTA',
                               'TRUSTED_SAME_PROCESS_DLL_DETACH_UNMAP_AND_LIFETIME_TICKETS_VERIFIED_NOT_GUEST_FREE_LIBRARY_OR_GTA',
                               'MAPPED_WINDOWS_CALLBACK_RELEASE_ENTRY_AND_REAL_TYPED_LIFETIME_VERIFIED_NOT_GUEST_QUEUE_OR_GTA')
    assert all(sha(ROOT / n) == h for n, h in worker['sourceSHA256'].items())
    prepared = BASE / 'gta-startup-v11/prepared'
    manifest = json.loads((prepared / 'manifest.json').read_text())
    v11 = json.loads((prepared.parent / 'receipt.json').read_text())
    assert sha(prepared / 'manifest.json') == v11['manifestSHA256']
    assert all(sha(prepared / n) == h for n, h in {**manifest['binaryAssets'], **manifest['translationUnits']}.items())
    assert sha(prepared / 'PreparedOriginal.bin') == worker.get('gameSHA256', v11['gameSHA256']) == 'e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7'
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_worker_startup_prefix.py', 'Tests/PreparedOwnedStartup.c',
             'Tests/PreparedStartupObserver.c', 'Tests/PreparedStartupObserver.h',
             *['jsnow/Windows/' + n for n in ('PreparedPE.c', 'PreparedPE.h', 'PreparedImageLifecycle.inc','PreparedImageNamespace.inc','PreparedSimpleCallbacks.inc', 'PreparedAddressSpace.h',
                                             'PreparedWin32.c', 'PreparedWin32.h', 'PreparedGDI.c', 'PreparedGDI.h',
                                             'PreparedText.m', 'PreparedBackendRouter.c', 'PreparedBackendRouter.h')]]
    proof = {'status': 'INCOMPLETE', 'commands': [], 'sourceSHA256': {n: sha(ROOT / n) for n in names},
             'workerReceiptSHA256': sha(qualified), 'preparedManifestSHA256': sha(prepared / 'manifest.json'),
             'instructionCeiling': 64000000, 'processDeadlineSeconds': 45, 'originalEntryRestartedEachRun': True,
             'workerCreatedInGTA': False, 'latestFullBoundaryReplayed': False,
             'gameplayQualified': False, 'phoneUsed': False, 'fpsQualified': False, 'longSessionHeatQualified': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW WORKER ORIGINAL PREFIX sole sequential lane ' + out.name + '\n')

    def run(command, label, timeout=120):
        command = list(map(str, command))
        proof['commands'].append(command)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (out / (label + '.log')).write_text(result.stdout + result.stderr)
        result.check_returncode()
        return result.stdout

    try:
        for n in names:
            p = out / 'sources' / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((ROOT / n).read_bytes())
        before = args.baseline_sources.resolve()
        archive = json.loads((before / 'manifest.json').read_text())['filesSHA256']
        for n, h in archive.items():
            assert sha(before / n) == h
        prior = before / 'jsnow/Windows/PreparedPE.c'
        proof['priorCoreSHA256'] = sha(prior)
        prior_win32 = before / 'jsnow/Windows/PreparedWin32.c'
        if not prior_win32.exists():prior_win32=ROOT / 'jsnow/Windows/PreparedWin32.c'
        proof['priorWin32SHA256'] = sha(prior_win32)
        proof['baselineSourcesManifestSHA256'] = sha(before / 'manifest.json')
        flags = ['-std=c11', '-O1', '-gline-tables-only', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-fno-omit-frame-pointer',
                 '-I', ROOT / 'jsnow/Windows', '-I', ROOT / 'Tests']
        objects = []
        for name in manifest['translationUnits']:
            source = prepared / name
            obj = out / (source.stem + '.o')
            extra = ['-Wa,-I' + str(prepared)] if source.suffix == '.S' else flags
            run(['xcrun', 'clang', *extra, '-c', source, '-o', obj], source.stem + '-build')
            objects.append(obj)
        services = [ROOT / 'jsnow/Windows' / n for n in ('PreparedGDI.c', 'PreparedBackendRouter.c', 'PreparedText.m')]
        for name in ('PreparedOwnedStartup.c', 'PreparedStartupObserver.c'):
            services.append(ROOT / 'Tests' / name)
        common = []
        for source in services:
            obj = out / (source.stem + '.o')
            run(['xcrun', 'clang', *flags, '-c', source, '-o', obj], source.stem + '-build')
            common.append(obj)
        results = []
        proof['runs'] = []
        for label, source in (('prior', prior), ('current', ROOT / 'jsnow/Windows/PreparedPE.c')):
            binary = out / ('startup-' + label)
            backend=prior_win32 if label=='prior' else ROOT / 'jsnow/Windows/PreparedWin32.c'
            run(['xcrun', 'clang', *flags, *objects, *common, source, backend, '-framework', 'CoreGraphics',
                 '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread', '-o', binary], label + '-link')
            start = time.monotonic()
            data = json.loads(run([binary, ROOT / 'Reports/local/gta-readiness/GTA5.exe', '64000000'], label + '-run', 45))
            assert (data['status'], data['nativeInstructions'], data['interpreterInstructions'], data['exited']) == (5, 64000000, 0, 0)
            proof['runs'].append({'core': label, 'elapsedSeconds': time.monotonic() - start,
                                  'nativeInstructions': data['nativeInstructions'], 'apiCalls': data['apiCalls'],
                                  'resumeAddress': data['resumeAddress'], 'sampleCount': len(data['sliceSamples'])})
            results.append(data)
        assert results[0] == results[1], 'Preserve both raw traces; investigate differences without projecting fields'
        proof['allRecordedRegistersMemoryAPIsAndResultsIdentical'] = True
        assert all(sha(ROOT / n) == h for n, h in proof['sourceSHA256'].items())
        proof['status'] = 'ORIGINAL_64M_PREFIX_IDENTICAL_WITH_WORKER_CORE_NOT_FURTHER_STARTUP_OR_FULL_BOUNDARY'
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW WORKER ORIGINAL PREFIX DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'runs': proof['runs']}))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Verify production upload import intake; optional read-only cached PE inventory."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ['CloudGaming/gameStream/' + name for name in [
    'HallowSavedCatalog.swift', 'HallowNativeUpload.swift', 'HallowGamePreparation.swift',
    'native_upload_probe.swift', 'pe_requirements_probe.swift']]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--owned-pe', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    receipt = {'status': 'INCOMPLETE', 'createdUTC': datetime.now(timezone.utc).isoformat(),
               'sources': {}, 'commands': [], 'phoneUsed': False, 'liveTelegram': False,
               'gameExecuted': False, 'currentTelegramGameIdentityVerified': False,
               'gameplayQualified': False, 'phone10PercentQualified': False,
               'fps120Qualified': False, 'fiveHourHeatQualified': False}
    pipeline = ROOT / 'Reports/local/wine-pipeline.log'
    lane = False

    def run(label, command, timeout=300):
        command = list(map(str, command))
        receipt['commands'].append({'label': label, 'command': command})
        with (out / (label + '.stdout')).open('wb') as stdout, (out / (label + '.stderr')).open('wb') as stderr:
            process = subprocess.Popen(command, cwd=ROOT, stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                code = process.wait(timeout=timeout)
            except BaseException:
                # The Swift driver can leave a compiling child alive after it
                # is killed. Retire only this check's private process group.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                raise
            if code:
                raise subprocess.CalledProcessError(code, command)
        return (out / (label + '.stdout')).read_bytes()

    try:
        busy = {'swiftc', 'swift-frontend', 'xcodebuild', 'clang', 'clang++', 'make', 'gmake', 'cmake', 'ninja', 'ld'}
        processes = subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()
        if any(Path(p.strip()).name in busy for p in processes):
            raise RuntimeError('Build lane occupied')
        receipt['pipelineBefore'] = pipeline.read_text().splitlines()[-8:]
        with pipeline.open('a') as log:
            log.write(f'\nHALLOW PE REQUIREMENTS sole Swift ASan -j1 lane {out.name}\n')
        lane = True
        tracked = SOURCES + [str(Path(__file__).relative_to(ROOT))]
        for relative in tracked:
            target = out / 'sources' / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())
            receipt['sources'][relative] = {'sha256': sha(target), 'snapshot': str(target.relative_to(out))}
        command = ['xcrun', 'swiftc', '-Onone', '-g', '-whole-module-optimization', '-warnings-as-errors', '-j', '1', '-num-threads', '1',
                   '-sanitize=address', '-swift-version', '5', '-parse-as-library',
                   '-D', 'HALLOW_NATIVE_UPLOAD_TEST', '-D', 'HALLOW_PE_REQUIREMENTS_TEST']
        run('build', command + [out / 'sources' / name for name in SOURCES] + ['-o', out / 'requirements-checks'])
        execute = [out / 'requirements-checks']
        if args.owned_pe:
            execute += ['--inspect-pe', args.owned_pe.resolve()]
        receipt['checks'] = json.loads(run('checks', execute, timeout=90))
        owned = receipt['checks'].get('ownedSource')
        if owned:
            inventory_path = ROOT / 'Reports/local/jsnow-design-20261108/a-to-z-v1/gta-contract-inventory.json'
            inventory = json.loads(inventory_path.read_text())
            expected = 'e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7'
            if owned['sha256'] == expected:
                prior = sorted((value['library'].lower(), value['name']) for value in inventory['imports'].values())
                current = sorted((library['name'].lower(), symbol.get('name') or '#' + str(symbol['ordinal']))
                                 for library in owned['requirements']['libraries'] if not library.get('delayLoaded')
                                 for symbol in library['symbols'])
                delayed = [library for library in owned['requirements']['libraries'] if library.get('delayLoaded')]
                receipt['cachedGTAComparison'] = {
                    'archivedInventorySHA256': sha(inventory_path),
                    'sameOriginalSHA256': True, 'priorImportCount': len(prior),
                    'currentStaticImportCount': len(current), 'staticImportMultisetsEqual': prior == current,
                    'delayLibraryCount': len(delayed),
                    'delaySymbolCount': sum(len(library['symbols']) for library in delayed),
                    'scope': 'archived executable metadata only, not current Telegram identity or execution'}
        receipt['sourcesMatchCurrent'] = all(sha(ROOT / name) == item['sha256']
                                             for name, item in receipt['sources'].items())
        if not receipt['sourcesMatchCurrent']:
            raise RuntimeError('Sources changed during verification')
        receipt['status'] = 'PE_STATIC_DELAY_REQUIREMENTS_AND_UPLOAD_INTAKE_VERIFIED_NOT_GAMEPLAY'
    except Exception as error:
        receipt['error'] = str(error)
        raise
    finally:
        receipt['artifactsSHA256'] = {str(path.relative_to(out)): sha(path)
                                      for path in out.rglob('*') if path.is_file() and path.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
        if lane:
            with pipeline.open('a') as log:
                log.write(f"HALLOW PE REQUIREMENTS DONE {receipt['status']} {out.name}; lane released\n")
        print(json.dumps({'status': receipt['status'], 'receipt': str(out / 'receipt.json')}))


if __name__ == '__main__':
    main()

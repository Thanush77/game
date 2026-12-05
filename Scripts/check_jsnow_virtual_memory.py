#!/usr/bin/env python3
"""Qualify the actual GTA candidate data-allocation dependency; no game replay."""
import argparse
from datetime import datetime, timezone
import difflib
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_bytes())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reuse', type=Path, action='append', default=[])
    a = parser.parse_args()
    before = BASE / 'virtual-memory-before-v1'
    frozen = read(before / 'manifest.json')
    old = read(BASE / 'gta-live-initializer-startup-v2/receipt.json')
    assert frozen['priorReceiptSHA256'] == sha(BASE / 'gta-live-initializer-startup-v2/receipt.json')
    for n, d in frozen['filesSHA256'].items():
        assert sha(before / n) == old['sourceSHA256'][n] == d, n
    busy = {'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='], text=True).splitlines())
    out = a.output.resolve(); out.relative_to(ROOT / 'Reports/local'); out.mkdir(parents=True, exist_ok=False)
    names = {'Scripts/check_jsnow_virtual_memory.py','Tests/Fixtures/JsnowVirtualAlloc.c',
             'Tests/PreparedVirtualMemoryChecks.c','Tests/PreparedWin32ServiceChecks.c',
             'Tests/PreparedMemoryProtectionChecks.c'}
    names.update(str(p.relative_to(ROOT)) for p in (ROOT / 'jsnow/Windows').glob('*') if p.suffix in ('.h','.c','.inc','.m'))
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    r = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
             sourceBeforeManifestSHA256=sha(before / 'manifest.json'),
             candidateInvestigationSHA256=sha(BASE / 'initializer-memory-boundary-v1.json'),
             sourceSHA256={n:sha(ROOT / n) for n in sorted(names)}, decoderSHA256=sha(decoder),
             intentionalChangedSources=sorted(frozen['filesSHA256']), commands=[], checks=[],
             supported='bounded guest data reserve/commit/same-protection recommit/query/protect/whole release',
             unsupported=['decommit','different-protection recommit','write-watch','executable allocation'],
             gameExecuted=False, phoneUsed=False, gameplayQualified=False, fps120Qualified=False,
             phone10PercentQualified=False, fiveHourHeatQualified=False, windowsOracleUsed=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    def store(): (out / 'receipt.json').write_text(json.dumps(r, indent=2) + '\n')
    def run(cmd, label):
        cmd = list(map(str, cmd)); r['commands'].append(cmd); r['stage'] = label; store()
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(cmd, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=180)
        return (out / (label + '.stdout')).read_text()
    with lane.open('a') as f: f.write('\nJSNOW VIRTUAL MEMORY sole sequential build lane ' + out.name + '\n')
    try:
        for n in names:
            target = out / 'sources' / n; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes((ROOT / n).read_bytes())
        (out / 'intentional.patch').write_text(''.join(''.join(difflib.unified_diff(
            (before / n).read_text().splitlines(True), (ROOT / n).read_text().splitlines(True),
            fromfile='before/' + n, tofile='current/' + n)) for n in sorted(frozen['filesSHA256'])))
        cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        common = ['-std=c11','-Wall','-Wextra','-Werror','-I',out / 'sources/jsnow/Windows']
        support = [out / 'sources/jsnow/Windows' / n for n in ('PreparedWin32.c','PreparedGDI.c','PreparedText.m')]
        frameworks = ['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        reusable = []
        for prior in a.reuse:
            saved = read(prior / 'receipt.json')
            # A checker-only repair need not recompile identical native code.
            # Require the complete sealed source closure and the exact binary,
            # PE and generated translation hashes; record every reuse below.
            assert set(r['sourceSHA256']) - {'Scripts/check_jsnow_virtual_memory.py'} <= set(saved['sourceSHA256'])
            for n,d in saved['sourceSHA256'].items():
                if n != 'Scripts/check_jsnow_virtual_memory.py': assert sha(ROOT / n) == d,n
            for n,d in saved['artifactSHA256'].items(): assert sha(prior / n) == d,n
            reusable.append((prior,saved))
        r['reusedBinaries'] = []
        units0 = []
        for scenario in range(6):
            name = f'fixture-{scenario}'; pe = out / (name + '.exe')
            run([cc,'-O0','-Wall','-Wextra','-Werror','-fno-builtin','-nostdlib','-Wl,--entry,VmMain',
                 '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',f'-DVM_SCENARIO={scenario}',
                 out / 'sources/Tests/Fixtures/JsnowVirtualAlloc.c','-lkernel32','-o',pe], name + '-pe')
            folder = out / (name + '-prepared'); m = prepare(pe, decoder, folder, backend_imports=True, partial=True)
            r['sourceSHA256'].update(m['sourceSHA256'])
            assert not m['unsupportedInstructions'] and not m['runtimeCodeGeneration'], m['unsupportedInstructions']
            units = [folder / n for n in m['translationUnits']] or [folder / 'PreparedProgram.c']
            binary = out / name
            cached = None
            for directory,saved in reusable:
                if name not in saved['artifactSHA256']: continue
                parent = read(directory / (name + '-prepared/manifest.json'))
                if sha(directory / (name + '.exe')) == sha(pe) and parent['generatedSourceSHA256'] == m['generatedSourceSHA256']:
                    cached = directory / name; break
            if cached:
                binary.write_bytes(cached.read_bytes());binary.chmod(0o700)
                r['reusedBinaries'].append(dict(path=str(cached),sha256=sha(cached)))
            else:
                run(['xcrun','clang',*common,'-O1','-fsanitize=address,undefined','-fno-sanitize-recover=all',
                     *units,out / 'sources/jsnow/Windows/PreparedPE.c',*support,
                     out / 'sources/Tests/PreparedWin32ServiceChecks.c',*frameworks,'-o',binary], name + '-build')
            result = json.loads(run([binary], name + '-run'))
            expected = [0,3,3,9,9,3][scenario]
            assert result['status'] == expected and not result['interpreterInstructions'], result
            assert result['exited'] == (scenario == 0) and not result['exitCode'], result
            if scenario in (3,4): assert result['missingFunction'] == ('VirtualFree' if scenario == 3 else 'VirtualAlloc'), result
            if scenario in (1,2,5):
                # Generated guest load/store faults currently report target0;
                # the checked instruction address identifies the access. Do
                # not invent a fault address absent from the actual receipt.
                assert result['stopTarget'] == '0x0' and result['stopAddress'] != '0x0', result
                op = m['operations'][int(result['stopAddress'],16) - 0x140000000]
                assert op['opcode'] in (0x88,0x8a,0xc6,0x0f), op
                result['faultInstruction'] = op
            r['checks'].append(dict(scenario=scenario,manifestSHA256=sha(folder / 'manifest.json'),**result)); store()
            if scenario == 0: units0 = units
        for level in ('O1','O3'):
            binary = out / ('core-' + level)
            run(['xcrun','clang',*common,'-' + level,'-fsanitize=address,undefined','-fno-sanitize-recover=all',
                 *units0,out / 'sources/Tests/PreparedVirtualMemoryChecks.c','-o',binary], 'core-' + level + '-build')
            core = json.loads(run([binary], 'core-' + level + '-run'))
            assert core['checks'] >= 40 and core['hostMappingsReleased'] and not core['gameExecuted'], core
            r['checks'].append(dict(optimization=level,**core)); store()
        guards = out / 'guards'
        run(['xcrun','clang',*common,'-O2','-fsanitize=address,undefined','-fno-sanitize-recover=all',
             out / 'sources/Tests/PreparedMemoryProtectionChecks.c',out / 'sources/jsnow/Windows/PreparedPE.c','-o',guards],'guards-build')
        r['codeGuardRegression'] = json.loads(run([guards],'guards-run')); assert r['codeGuardRegression']['cases'] == 5
        sdk = run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip(); objects = []
        for i, source in enumerate([out / 'sources/jsnow/Windows/PreparedPE.c',support[0],*units0]):
            target = out / f'arm64-{i}.o'
            run(['xcrun','clang',*common,'-O2','-target','arm64-apple-ios18.0','-isysroot',sdk,'-c',source,'-o',target],f'arm64-{i}')
            objects.append(target)
        run(['xcrun','ar','rcs',out / 'partial-arm64.a',*objects],'arm64-archive')
        r['arm64CompilationOnly'] = True
        assert all(sha(ROOT / n) == d for n, d in r['sourceSHA256'].items())
        r['stage'] = 'complete'; r['status'] = 'PROCESS_SHARED_DATA_VM_QUALIFIED_WITH_EXACT_GTA_CANDIDATE_SIZE_NOT_GAMEPLAY'
    except BaseException as error:
        r['failure'] = type(error).__name__ + ': ' + str(error); raise
    finally:
        r['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        r['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        store()
        with lane.open('a') as f: f.write('JSNOW VIRTUAL MEMORY DONE ' + r['status'] + ' lane released\n')
    print(json.dumps({k:r[k] for k in ('status','checks','codeGuardRegression','arm64CompilationOnly')}))

if __name__ == '__main__': main()

#!/usr/bin/env python3
"""Qualify reached Windows1252 byte-to-UTF16 conversion against primary mapping facts."""
import argparse
from datetime import datetime, timezone
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    prior = BASE / 'gta-codepage-connected-startup-v1'
    prior_path = prior / 'verified-receipt.json'
    old = read(prior_path)
    analysis_path = BASE / 'connected-transition-v1.json'
    analysis = read(analysis_path)
    assert old['status'] == 'LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256'] == sha(prior_path)
    assert analysis['nextMissingFunction'] == 'MultiByteToWideChar'
    assert analysis['status'] == 'ACTUAL_ORIGINAL_GTA_NEW_CODE_WINDOW_PROGRESS_VERIFIED_NOT_GAMEPLAY'
    assert read(prior / 'reentry.stdout') == old['result']
    recovery_path=Path(old['reportRecoveryReceiptPath']);recovery=read(recovery_path)
    assert sha(recovery_path)==old['reportRecoveryReceiptSHA256']
    assert recovery['rawReceiptSHA256']==old['rawNativeReceiptSHA256']==sha(prior/'receipt.json')
    for name,digest in recovery['artifactSHA256'].items():assert sha(recovery_path.parent/name)==digest,name
    for name,digest in recovery['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    reference_path=BASE/'windows1252-mapping-reference-v1/receipt.json';reference=read(reference_path)
    text=(reference_path.parent/'bestfit1252.txt').read_text()
    assert sha(reference_path.parent/'bestfit1252.txt')==reference['sourceSHA256']
    section=text.split('MBTABLE 256',1)[1].split('WCTABLE',1)[0]
    entries={int(a,16):int(b,16)for a,b in re.findall(r'^0x([0-9a-fA-F]+)\s+0x([0-9a-fA-F]+)',section,re.M)}
    assert set(entries)==set(range(256))
    expected=b''.join(entries[i].to_bytes(2,'little')for i in range(256))
    assert expected.hex()==reference['utf16LEHex'] and hashlib.sha256(expected).hexdigest()==reference['utf16LESHA256']
    for name, digest in old['artifactSHA256'].items():
        assert sha(prior / name) == digest, name
    before = BASE / 'multibyte-before-v1'
    frozen = read(before / 'manifest.json')
    changed = set(frozen['filesSHA256'])
    assert changed == {'jsnow/Windows/PreparedWin32.c'}
    assert frozen['startupReceiptSHA256'] == sha(prior_path)
    assert frozen['analysisSHA256'] == sha(analysis_path)
    for name, digest in old['sourceSHA256'].items():
        assert sha(prior / 'sources' / name) == digest, name
        if name in changed:
            assert sha(before / name) == digest == frozen['filesSHA256'][name]
        else:
            assert sha(ROOT / name) == digest, name
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v11/decode-pe'
    out.mkdir(parents=True, exist_ok=False)
    names = set(old['sourceSHA256']) | {
        'Scripts/check_jsnow_multibyte.py', 'Tests/Fixtures/JsnowMultiByte.c',
        'Tests/PreparedMultiByteChecks.c', 'Scripts/analyze_jsnow_environment_transition.py', 'Scripts/analyze_jsnow_command_line_transition.py',
        'Scripts/analyze_jsnow_spin_transition.py', 'Scripts/analyze_jsnow_callback_transition.py',
        'Scripts/compare_jsnow_text_startup.py','Scripts/inspect_jsnow_text_startup.py',
        'Scripts/recover_jsnow_connected_report.py','Scripts/compare_jsnow_nested_text_startup.py','Scripts/inspect_jsnow_nested_text_startup.py'}
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
                  startupReceiptSHA256=sha(prior_path), verifiedPriorAnalysisSHA256=sha(analysis_path),
                  beforeManifestSHA256=sha(before / 'manifest.json'), intentionalChangedRuntimeSources=sorted(changed),
                  sourceSHA256={n: sha(ROOT / n) for n in sorted(names)}, commands=[], checks=[], regressions=[],
                  referenceReceiptSHA256=sha(reference_path),mappingReferenceSHA256=reference['utf16LESHA256'],
                  recoveredStartupReceiptSHA256=sha(prior_path),rawStartupReceiptSHA256=sha(prior/'receipt.json'),
                  phoneUsed=False, gameExecuted=False, gameplayQualified=False,
                  errorProfile='Explicit Windows1252 / CP_ACP; flags0/1; up to4096input bytes; UTF16 units',
                  rejectionPolicy='Other pages/flags, short buffers, overlap and invalid memory stop; understood parameter errors87',
                  references=[
                      'https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-multibytetowidechar',
                      reference['sourceURL']])
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as stream:
        stream.write('\nJSNOW MULTIBYTE sole sequential build lane ' + out.name + '\n')

    def run(command, label):
        command = list(map(str, command))
        report['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True, timeout=300)
        return (out / (label + '.stdout')).read_text()

    try:
        for name in names:
            dest = out / 'sources' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT / name).read_bytes())
        (out / 'intentional.patch').write_text(''.join(''.join(difflib.unified_diff(
            (before / n).read_text().splitlines(True), (ROOT / n).read_text().splitlines(True),
            fromfile='before/' + n, tofile='current/' + n)) for n in sorted(changed)))
        cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        (out/'mapping-expected.bin').write_bytes(expected)
        fixture = out / 'multibyte.exe'
        run([cc, '-O0', '-Wall', '-Wextra', '-Werror', '-nostdlib', '-fno-builtin', '-Wl,--entry,MbMain',
             '-Wl,--subsystem,console', '-Wl,--no-insert-timestamp', out / 'sources/Tests/Fixtures/JsnowMultiByte.c',
             '-lkernel32', '-o', fixture], 'sdk-fixture')
        symbols = {}
        for line in run([cc.parent / 'llvm-nm', '-n', fixture], 'symbols').splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[2].startswith('Mb'):
                symbols[fields[2]] = int(fields[0], 16)
        defines = ['-D' + re.sub(r'(?<!^)(?=[A-Z])', '_', name).upper() + '=' + hex(value)
                   for name, value in symbols.items()]
        manifest = prepare(fixture, decoder, out / 'prepared', backend_imports=True, partial=True)
        assert not manifest['unsupportedInstructions'], manifest['unsupportedInstructions']
        report['fixtureSHA256'] = sha(fixture)
        report['fixtureManifestSHA256'] = sha(out / 'prepared/manifest.json')
        units = [out / 'prepared' / n for n in manifest['translationUnits']] or [out / 'prepared/PreparedProgram.c']
        previous_checks = BASE / 'wide-conversion-v1'
        previous_qualification = read(previous_checks / 'receipt.json')
        for name, digest in previous_qualification['artifactSHA256'].items():
            assert sha(previous_checks / name) == digest, name
        old_manifest = read(previous_checks / 'prepared/manifest.json')
        old_units = [previous_checks / 'prepared' / n for n in old_manifest['translationUnits']] or [previous_checks / 'prepared/PreparedProgram.c']
        old_command = next(c for c in previous_qualification['commands'] if '-o' in c and c[c.index('-o') + 1] == str(previous_checks / 'O1'))
        old_defines = [v for v in old_command if v.startswith('-DWC_')]
        error_checks = BASE / 'last-error-v1'
        error_proof = read(error_checks / 'receipt.json')
        for name, digest in error_proof['artifactSHA256'].items(): assert sha(error_checks / name) == digest, name
        error_manifest = read(error_checks / 'prepared/manifest.json')
        error_units = [error_checks / 'prepared' / n for n in error_manifest['translationUnits']] or [error_checks / 'prepared/PreparedProgram.c']
        error_command = next(c for c in error_proof['commands'] if '-o' in c and c[c.index('-o')+1] == str(error_checks / 'O1'))
        error_defines = [v for v in error_command if v.startswith('-DERROR_')]
        page_checks=BASE/'code-page-v1';page_proof=read(page_checks/'receipt.json')
        for name,digest in page_proof['artifactSHA256'].items():assert sha(page_checks/name)==digest,name
        page_manifest=read(page_checks/'prepared/manifest.json')
        page_units=[page_checks/'prepared'/n for n in page_manifest['translationUnits']] or [page_checks/'prepared/PreparedProgram.c']
        page_command=next(c for c in page_proof['commands']if '-o'in c and c[c.index('-o')+1]==str(page_checks/'O1'))
        page_defines=[v for v in page_command if v.startswith('-DCODE_PAGE_')]
        flags = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-I', out / 'sources/jsnow/Windows']
        graphics = [out / 'sources/jsnow/Windows/PreparedGDI.c', out / 'sources/jsnow/Windows/PreparedText.m']
        frameworks = ['-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread']
        for level in ['O1', 'O3']:
            sanitized = ['-' + level, '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer']
            binary = out / level
            run(['xcrun', 'clang', *flags, *sanitized, *defines, *units,
                 out / 'sources/Tests/PreparedMultiByteChecks.c', *graphics, *frameworks, '-o', binary], level + '-build')
            actual = json.loads(run([binary,out/'mapping-expected.bin'], level + '-run'))
            assert actual['sdkCases']==28 and actual['directCases']==5 and actual['rejectedCases']==27 and actual['parameterErrors']==4,actual
            report['checks'].append(dict(optimization=level, **actual))
            binary = out / ('conversion-' + level)
            run(['xcrun', 'clang', *flags, *sanitized, *old_defines, *old_units,
                 out / 'sources/Tests/PreparedWideConversionChecks.c', *graphics, *frameworks, '-o', binary], 'conversion-' + level + '-build')
            actual = json.loads(run([binary], 'conversion-' + level + '-run'))
            assert actual == read(previous_checks / (level + '-run.stdout'))
            conversion = actual
            binary = out / ('error-' + level)
            run(['xcrun', 'clang', *flags, *sanitized, *error_defines, *error_units,
                 out / 'sources/Tests/PreparedLastErrorChecks.c', *graphics, *frameworks, '-o', binary], 'error-' + level + '-build')
            actual = json.loads(run([binary], 'error-' + level + '-run'))
            assert actual == read(error_checks / (level + '-run.stdout'))
            error=actual
            binary=out/('page-'+level)
            run(['xcrun','clang',*flags,*sanitized,*page_defines,*page_units,
                 out/'sources/Tests/PreparedCodePageChecks.c',*graphics,*frameworks,'-o',binary],'page-'+level+'-build')
            actual=json.loads(run([binary],'page-'+level+'-run'))
            assert actual==read(page_checks/(level+'-run.stdout'))
            report['regressions'].append(dict(optimization=level,conversionChecks=conversion,lastErrorChecks=error,pageQueryChecks=actual))
            cp_dir=BASE/'cpinfo-v2';cp_proof=read(cp_dir/'receipt.json')
            for name,digest in cp_proof['artifactSHA256'].items():assert sha(cp_dir/name)==digest,name
            cp_manifest=read(cp_dir/'prepared/manifest.json')
            cp_units=[cp_dir/'prepared'/n for n in cp_manifest['translationUnits']] or [cp_dir/'prepared/PreparedProgram.c']
            cp_cmd=next(c for c in cp_proof['commands']if '-o'in c and c[c.index('-o')+1]==str(cp_dir/'O1'))
            cp_defines=[v for v in cp_cmd if v.startswith('-DINFO_')]
            binary=out/('cpinfo-'+level)
            run(['xcrun','clang',*flags,*sanitized,*cp_defines,*cp_units,out/'sources/Tests/PreparedCPInfoChecks.c',*graphics,*frameworks,'-o',binary],'cpinfo-'+level+'-build')
            actual=json.loads(run([binary],'cpinfo-'+level+'-run'));assert actual==read(cp_dir/(level+'-run.stdout'))
            report['regressions'][-1]['cpInfoChecks']=actual
        guard_dir = BASE / 'file-type-v3'
        guard_receipt = read(guard_dir / 'receipt.json')
        guard = guard_dir / 'memory-O3'
        assert sha(guard) == guard_receipt['artifactSHA256']['memory-O3']
        actual = json.loads(run([guard], 'core-guards'))
        assert actual == old['optimizedGuardChecks']
        report['coreGuards'] = actual
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        objects = []
        for index, source in enumerate([out / 'sources/jsnow/Windows/PreparedPE.c', out / 'sources/jsnow/Windows/PreparedWin32.c', *units]):
            obj = out / ('arm64-' + str(index) + '.o')
            run(['xcrun', 'clang', *flags, '-O2', '-target', 'arm64-apple-ios18.0', '-isysroot', sdk,
                 '-c', source, '-o', obj], 'arm64-' + str(index))
            objects.append(obj)
        archive = out / 'libJsnowMultiByte-arm64.a'
        run(['xcrun', 'libtool', '-static', '-o', archive, *objects], 'arm64-archive')
        report['partialArm64ArchiveInfo'] = run(['xcrun', 'lipo', '-info', archive], 'arm64-info').strip()
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        report['status'] = 'WINDOWS1252_MULTIBYTE_CONVERSION_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        with lane.open('a') as stream:
            stream.write('JSNOW MULTIBYTE DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({k: report[k] for k in ['status', 'checks', 'partialArm64ArchiveInfo']}))


if __name__ == '__main__':
    main()

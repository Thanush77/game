#!/usr/bin/env python3
"""Check that central PE builders seal the core's local include dependencies."""
import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(
        ['ps', '-Ao', 'comm='], text=True).splitlines()), 'Compiler lane occupied'
    names = ['Scripts/check_jsnow_runtime_source_intake.py', 'jsnow/Compiler/PreparePE.py',
             'Scripts/build_jsnow_prepared_hello.py', 'Scripts/build_jsnow_prepared_game.py',
             'Scripts/build_jsnow_directx_startup.py']
    pending = ['jsnow/Windows/PreparedPE.c']
    dependencies = set()
    while pending:
        name = pending.pop()
        if name in dependencies:
            continue
        dependencies.add(name)
        path = ROOT / name
        for include in re.findall(r'^#include "([^"\n]+)"', path.read_text(), re.M):
            target = path.parent / include
            assert target.is_file(), str(target)
            pending.append(str(target.relative_to(ROOT)))
    names += sorted(dependencies)
    out.mkdir(exist_ok=False)
    report = dict(status='INCOMPLETE', sourceSHA256={n: sha(ROOT / n) for n in names},
                  runtimeDependencies=sorted(dependencies), commands=[], phoneUsed=False,
                  gameplayQualified=False)
    for name in names:
        target = out / 'sources' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    try:
        for name in names[:5]:
            tree = ast.parse((ROOT / name).read_text())
            if name.startswith('Scripts/build_'):
                literals = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
                            and isinstance(n.value, str)}
                assert dependencies <= literals, (name, sorted(dependencies - literals))
        sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
        from PreparePE import prepare
        fixture = ROOT / 'Reports/local/jsnow-m6-20261105/memory-protection-v4/unchanged.exe'
        decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        manifest = prepare(fixture, decoder, out / 'prepared', backend_imports=True, partial=True)
        assert dependencies <= set(manifest['sourceSHA256'])
        report.update(ownedFixtureSHA256=sha(fixture), decoderSHA256=sha(decoder),
                      manifestSHA256=sha(out / 'prepared/manifest.json'))
        for name, digest in manifest['sourceSHA256'].items():
            assert sha(ROOT / name) == digest
            target = out / 'frozen' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        frozen = out / 'frozen/jsnow/Windows'
        helper = frozen / 'PreparedTargetMembership.h'
        data = helper.read_bytes()
        helper.unlink()
        cmd = ['xcrun', 'clang', '-std=c11', '-Wall', '-Wextra', '-Werror',
               '-fsyntax-only', '-I', str(frozen), str(frozen / 'PreparedPE.c')]
        report['commands'].append(cmd)
        rejected = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        (out / 'missing-helper.stderr').write_text(rejected.stderr)
        helper.write_bytes(data)
        assert rejected.returncode != 0 and 'PreparedTargetMembership.h' in rejected.stderr
        report['commands'].append(cmd)
        accepted = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        (out / 'complete-runtime.stderr').write_text(accepted.stderr)
        accepted.check_returncode()
        assert all(sha(ROOT / n) == h for n, h in report['sourceSHA256'].items())
        report.update(status='RUNTIME_SOURCE_INTAKE_AND_MISSING_HEADER_REJECTION_QUALIFIED_NOT_GAMEPLAY',
                      centralBuilderListsChecked=3, frozenRuntimeCompiles=True,
                      missingHelperRejected=True)
    except BaseException as exc:
        report['failure'] = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                   if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'])


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Isolate a validation-only static intake profile; never edit active sources.

Measured GTA intake exceeds the small prototype's 64-window/64-root limits.
The candidate keeps all decode/emission/guard logic and the 65,536-instruction
ceiling. Only explicit partial, large-image, original-entry preparation may
request up to 512 windows, 2 MiB captured bytes and 8,192 roots.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    inspection_path = BASE / 'constructor-bulk-intake-investigation-v1.json'
    inspection = json.loads(inspection_path.read_bytes())
    assert inspection['findings']['originalConstructorEntries'] == 8061
    assert inspection['prefixInvestigation']['missingDirectEdgePages'] == 188
    active = ROOT / 'jsnow/Compiler/PreparePE.py'
    before, candidate = active.read_text(), active.read_text()
    changes = [
        ('execution_window_byte_limit=65536):', 'execution_window_byte_limit=65536,constructor_intake_profile=False):'),
        ('    if type(execution_window_byte_limit) is not int or not 1<=execution_window_byte_limit<=262144:',
         '    if type(constructor_intake_profile) is not bool:\n'
         '        raise ValueError("Explicit boolean constructor intake profile required")\n'
         '    if constructor_intake_profile and not (large_image and partial and entry_startup and not allow_exports and program_namespace is None):\n'
         '        raise ValueError("Constructor intake requires explicit large-image partial entry-startup preparation")\n'
         '    window_limit=512 if constructor_intake_profile else 64\n'
         '    root_limit=8192 if constructor_intake_profile else 64\n'
         '    byte_limit=2097152 if constructor_intake_profile else 262144\n'
         '    if type(execution_window_byte_limit) is not int or not 1<=execution_window_byte_limit<=byte_limit:'),
        ('len(execution_windows)>64):', 'len(execution_windows)>window_limit):'),
        ('raise ValueError("At most64 bounded code windows required")',
         'raise ValueError("At most%d bounded code windows required" % window_limit)'),
        ('len(execution_entry_roots)>64):', 'len(execution_entry_roots)>root_limit):'),
        ('raise ValueError("At most64 explicit execution entry roots required")',
         'raise ValueError("At most%d explicit execution entry roots required" % root_limit)'),
        ('    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\\n")',
         '    if constructor_intake_profile:\n'
         '        manifest["constructorIntakeStaticProfile"]={"maximumWindows":512,"maximumRoots":8192,"maximumCapturedBytes":2097152,"maximumStaticInstructions":65536,"defaultLimitsUnchanged":True,"runtimeLimitsChanged":False}\n'
         '    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\\n")'),
    ]
    for old, new in changes:
        assert candidate.count(old) == 1, old
        candidate = candidate.replace(old, new)
    assert 'if not 1<=maximum_instructions<=65536:' in candidate
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(exist_ok=False)
    names = {str(p.relative_to(ROOT)) for p in (ROOT / 'jsnow/Compiler').iterdir() if p.is_file()}
    names |= {str(p.relative_to(ROOT)) for p in (ROOT / 'jsnow/Windows').glob('Prepared*') if p.is_file()}
    names |= {'Scripts/generate_aot_block_replay.py'}
    hashes = {name: sha(ROOT / name) for name in sorted(names)}
    for name in sorted(names):
        dest = out / 'compiler-tree' / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['cp', '-c', ROOT / name, dest], check=True)
    new_source = out / 'compiler-tree/jsnow/Compiler/PreparePE.py'
    new_source.write_text(candidate)
    assert active.read_text() == before and sha(active) == hashes['jsnow/Compiler/PreparePE.py']
    report = dict(status='ISOLATED_CONSTRUCTOR_STATIC_INTAKE_PROFILE_DESIGNED_NOT_QUALIFIED_OR_ACTIVE',
        originalInspectionSHA256=sha(inspection_path), activeSourceSHA256=sha(active),
        candidateSHA256=sha(new_source), measuredOriginalConstructors=8061,
        activeCompilerChanged=False, runtimeChanged=False, codeAdmitted=False,
        candidateChangesOnlyStaticIntakeValidationAndExplicitManifest=True,
        originalWindowLimit=64, candidateExplicitWindowLimit=512,
        originalRootLimit=64, candidateExplicitRootLimit=8192,
        originalMaximumCapturedBytes=262144, candidateExplicitMaximumCapturedBytes=2097152,
        staticInstructionCeilingUnchanged=65536, nativeExecutionAllowanceChanged=False,
        originalFilesSHA256=hashes,
        sourceSHA256={'Scripts/design_jsnow_constructor_static_profile.py': sha(__file__)},
        artifactSHA256={str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()})
    (out / 'design.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'candidateSHA256', 'activeCompilerChanged')}))


if __name__ == '__main__':
    main()

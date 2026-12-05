#!/usr/bin/env python3
"""Check opt-in offline capacity above 65,536 instructions; no native limits change."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
import shutil

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def owned_fixture(raw):
    """Add original, owned MOV/RET fixtures to the already owned CPUID PE."""
    result = bytearray(raw)
    nt = struct.unpack_from('<I', result, 0x3c)[0]
    count = struct.unpack_from('<H', result, nt + 6)[0]
    optional = nt + 24
    section = optional + struct.unpack_from('<H', result, nt + 20)[0] + count * 40
    headers = struct.unpack_from('<I', result, optional + 60)[0]
    assert section + 40 <= headers
    assert not any(result[section:section + 40])
    rva = struct.unpack_from('<I', result, optional + 56)[0]
    assert rva == 0x6000
    disk = (len(result) + 511) & ~511
    result += bytes(disk - len(result))
    code = b''.join(b'\xb8' + struct.pack('<I', i) + b'\x90' * 8 + b'\xc3' + b'\xcc' * 2 for i in range(8192))
    assert len(code) == 131072
    result += code
    struct.pack_into('<H', result, nt + 6, count + 1)
    struct.pack_into('<I', result, optional + 56, rva + len(code))
    original_code_size = struct.unpack_from('<I', result, optional + 4)[0]
    struct.pack_into('<I', result, optional + 4, original_code_size + len(code))
    result[section:section + 8] = b'.jncons\0'
    struct.pack_into('<IIIIIIHHI', result, section + 8, len(code), rva, len(code), disk, 0, 0, 0, 0, 0x60000020)
    return bytes(result), rva, code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    design_folder = BASE / 'constructor-complete-profile-design-v1'
    design = read(design_folder / 'design.json')
    assert sha(ROOT / 'jsnow/Compiler/PreparePE.py') == design['activeCompilerSHA256']
    for name, digest in design['artifacts'].items():
        assert sha(design_folder / name) == digest
    candidate = design_folder / 'compiler-tree'
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(exist_ok=False)
    parent = BASE / 'cpuid-v2'
    fixture = parent / 'cpuid.exe'
    assert sha(fixture) == read(parent / 'receipt.json')['artifactSHA256']['cpuid.exe']
    raw, start, code = owned_fixture(fixture.read_bytes())
    expanded = out / 'OwnedConstructorScale.exe'
    expanded.write_bytes(raw)
    digest = sha(expanded)
    windows = [dict(rva=start + i, hex=code[i:i + 1024].hex(), provenanceSHA256=digest)
               for i in range(0, len(code), 1024)]
    roots = [dict(rva=start + i * 16, provenanceSHA256=digest) for i in range(8192)]
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        designSHA256=sha(design_folder / 'design.json'), candidateSHA256=design['candidateSHA256'],
        activeSourceSHA256=design['activeCompilerSHA256'], ownedFixtureSHA256=digest,
        originalOwnedFixtureSHA256=sha(fixture), controls=[], commands=[],
        activeCompilerChanged=False, runtimeChanged=False, originalGamePatched=False,
        ownedFixtureIsNotOriginalGame=True, nativeExecutionPerformed=False, phoneUsed=False)

    def perform(name, tree, source, options, expected=None):
        opts = out / (name + '.options.json')
        opts.write_text(json.dumps(options) + '\n')
        program = ('import json,sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);'
            'from PreparePE import prepare;'
            'prepare(Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[4]),**json.loads(Path(sys.argv[5]).read_bytes()))')
        command = [sys.executable, '-c', program, str(tree / 'jsnow/Compiler'), str(source),
                   str(decoder), str(out / name), str(opts)]
        report['commands'].append(command)
        with (out / (name + '.stdout')).open('w') as so, (out / (name + '.stderr')).open('w') as se:
            result = subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, timeout=180)
        if expected:
            error = (out / (name + '.stderr')).read_text()
            assert result.returncode and expected in error and not (out / name).exists(), (name, error[-1000:])
            report['controls'].append(dict(case=name, expectedRejection=expected))
            return None
        assert not result.returncode, (name, (out / (name + '.stderr')).read_text()[-2000:])
        return read(out / name / 'manifest.json')

    try:
        default = dict(backend_imports=True, partial=True, large_image=True, entry_startup=True)
        base = perform('default-base', BASE/'constructor-static-profile-design-v1/compiler-tree', fixture, default)
        same = perform('default-candidate', candidate, fixture, default)
        assert {k: v for k, v in base.items() if k != 'sourceSHA256'} == {
            k: v for k, v in same.items() if k != 'sourceSHA256'}
        source_difference = [key for key, value in base['sourceSHA256'].items() if same['sourceSHA256'][key] != value]
        assert source_difference == ['jsnow/Compiler/PreparePE.py']
        opts = dict(default, constructor_intake_profile=True, extended_constructor_intake_profile=True, maximum_instructions=131072, execution_windows=windows,
                    execution_entry_roots=roots, execution_window_byte_limit=131072)
        present = perform('scale-candidate', candidate, expanded, opts)
        assert len(present['executionEntryRoots']) == 8192 and len(present['executionCodeWindows']) == 128
        assert present['constructorIntakeStaticProfile'] == dict(maximumWindows=512,
            maximumRoots=8192, maximumCapturedBytes=2097152, maximumStaticInstructions=131072,
            defaultLimitsUnchanged=True, runtimeLimitsChanged=False)
        assert present['preparedInstructionGuardVersion'] == 2 and not present['runtimeCodeGeneration']
        assert not present['interpreterFallbackAvailable']
        assert present['maximumStaticInstructions'] == 131072
        # The scale fixture deliberately contains more than the default 8,192
        # operations; preparation below requests the existing 65,536 ceiling.
        report['defaultGraphAndGeneratedSourcesIdenticalExceptValidatorSourceHash'] = True
        report['newPreparedOperations'] = present['reachableInstructions']
        for i in range(8192):
            rva = start + i * 16
            for address, raw in ((rva, b'\xb8' + struct.pack('<I', i)), (rva + 13, b'\xc3'),*((rva+5+j,b'\x90')for j in range(8))):
                op = present['operations'][str(address)]
                assert op['bytes'] == op['guardExpectedBytes'] == raw.hex()
                assert op.get('control') != 'unsupported'
        report['allOwned8192MovNopsReturnBodiesByteGuarded'] = True
        assert present['reachableInstructions'] > 65536
        no_profile = dict(opts,constructor_intake_profile=False,extended_constructor_intake_profile=False,maximum_instructions=65536)
        perform('default-still-rejects-batch', candidate, expanded, no_profile, 'At most64 bounded code windows')
        cases = [
            ('profile-type', dict(opts, constructor_intake_profile=1), 'Explicit boolean'),
            ('small-image', dict(opts, large_image=False), 'Constructor intake requires'),
            ('non-partial', dict(opts, partial=False), 'Constructor intake requires'),
            ('metadata-entry', dict(opts, entry_startup=False), 'Constructor intake requires'),
            ('exports', dict(opts, allow_exports=True), 'Constructor intake requires'),
            ('namespace', dict(opts, program_namespace='jn_test'), 'Constructor intake requires'),
            ('too-many-windows', dict(opts, execution_windows=windows * 5), 'At most512 bounded code windows'),
            ('too-many-roots', dict(opts, execution_entry_roots=roots + roots[:1]), 'At most8192 explicit execution entry roots'),
            ('too-many-bytes', dict(opts, execution_window_byte_limit=2097153), 'Bounded code-window byte limit'),
            ('new-static-limit', dict(opts, maximum_instructions=131073), 'Bounded static instruction limit'),
            ('old-profile-limit', dict(opts, extended_constructor_intake_profile=False,maximum_instructions=65537), 'Bounded static instruction limit'),
            ('extended-type', dict(opts, extended_constructor_intake_profile=1), 'requires explicit boolean'),
            ('extended-without-profile', dict(opts, constructor_intake_profile=False), 'requires constructor intake profile'),
            ('static-limit-type', dict(opts, maximum_instructions=True), 'Bounded static instruction limit'),
            ('static-limit-float', dict(opts, maximum_instructions=131072.0), 'Bounded static instruction limit'),
            ('duplicate-root', dict(opts, execution_entry_roots=roots[:1] * 2), 'Duplicate execution entry root'),
            ('root-without-window', dict(opts, execution_entry_roots=[dict(roots[0], rva=0x1000)]), 'requires a bounded guarded code window'),
            ('overlap', dict(opts, execution_windows=windows[:1] * 2), 'Overlapping code windows'),
            ('invalid-provenance', dict(opts, execution_windows=[dict(windows[0], provenanceSHA256='bad')]), 'Bounded code window/provenance'),
        ]
        for label, options, expected in cases:
            perform(label, candidate, expanded, options, expected)
        assert sha(ROOT / 'jsnow/Compiler/PreparePE.py') == design['activeCompilerSHA256']
        report['status'] = 'ISOLATED_EXTENDED_CONSTRUCTOR_PROFILE_DEFAULTS_AND_OVER_65536_GUARDED_OPS_QUALIFIED_NOT_NATIVE_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['sourceSHA256'] = {'Scripts/check_jsnow_extended_constructor_profile.py': sha(__file__)}
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        # Preserve all generated evidence in one archive; bound temporary disk use.
        directories=[p for p in out.iterdir()if p.is_dir()]
        if directories:
            archive=out/'generated-evidence.tar.gz'
            originals={str(p.relative_to(out)):sha(p)for d in directories for p in d.rglob('*')if p.is_file()}
            with tarfile.open(archive,'w:gz',compresslevel=3)as tar:
                for d in directories:tar.add(d,arcname=d.name)
            with tarfile.open(archive,'r:gz')as tar:
                for name,digest in originals.items():
                    with tar.extractfile(name)as member:assert hashlib.sha256(member.read()).hexdigest()==digest
            report['archivedEvidenceSHA256']=originals
            for d in directories:shutil.rmtree(d)
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                  if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], controls=len(report['controls']),
                         newPreparedOperations=report['newPreparedOperations'])))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Qualify bounded offline window capacity for reached initializer preparation.

Old 64/512/513-window modes stay identical. A separate explicit opt-in permits
at most 1024 windows inside the same 2 MiB/131072-operation bounds. This avoids
changing a validator for each additional disjoint, actually reached routine.
No native execution limit or instruction semantics changes.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
from qualify_jsnow_initializer_window_profile import inventory, protected_window_count, MODULES
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'Reports/local/jsnow-gta-intake-20261109'
PARENT_PROOF = BASE/'initializer-window-profile-qualified-v1/receipt.json'
PARENT_TREE = PARENT_PROOF.parent/'compiler-tree'
PARENT = BASE/'gta-observed-scalar-object-code-v1'
CAPTURE = BASE/'gta-scalar-object-startup-v2'
CAPTURE_SHA = '6c28e4c1d59383c5c8db5b0236511cd77f542200e8f7a2b4f6fe24e4d643bfe6'
PARENT_SHA = '0618bad6ecf25ee6086bf282dbef476be225839d1b52523d13008508156684ea'
PARENT_PREPARE_SHA = '1c2f834428d2fedb1dba6b1022d3ba3d4f0f0760d02a4cafc17a73cbfb799b75'
SCHEMA = 'jsnow.bounded-initializer-window-profile/1'
STATUS = 'BOUNDED_INITIALIZER_WINDOW_CAPACITY_DEFAULTS_AND_BOUNDARIES_QUALIFIED_NOT_GAMEPLAY'
PROFILE_METADATA = dict(schema=SCHEMA, maximumWindows=1024, previousWindowCapacity=513,
                        defaultLimitsUnchanged=True, runtimeLimitsChanged=False)
LEGACY_METADATA = dict(schema='jsnow.additional-initializer-window-profile/1', maximumWindows=513,
                       addedWindowCapacity=1, defaultLimitsUnchanged=True, runtimeLimitsChanged=False)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def changed_source(original):
    changes = [
        ('additional_initializer_window=False):',
         'additional_initializer_window=False,bounded_initializer_windows=False):'),
        ('    window_limit=513 if additional_initializer_window else 512 if constructor_intake_profile else 64',
         '    if type(bounded_initializer_windows) is not bool:\n'
         '        raise ValueError("Bounded initializer windows requires explicit boolean")\n'
         '    if bounded_initializer_windows and not additional_initializer_window:\n'
         '        raise ValueError("Bounded initializer windows requires additional initializer profile")\n'
         '    window_limit=1024 if bounded_initializer_windows else 513 if additional_initializer_window else 512 if constructor_intake_profile else 64'),
        ('    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\\n")',
         '    if bounded_initializer_windows:\n'
         '        manifest["boundedInitializerWindowsProfile"]=' + repr(PROFILE_METADATA) + '\n'
         '    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\\n")'),
    ]
    result = original
    for old, new in changes:
        assert result.count(old) == 1, old
        result = result.replace(old, new)
    return result


def measured_geometry():
    capture, parent = read(CAPTURE/'receipt.json'), read(PARENT/'receipt.json')
    assert sha(CAPTURE/'receipt.json') == CAPTURE_SHA and sha(PARENT/'receipt.json') == PARENT_SHA
    assert capture['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY' and capture['stage'] == 'complete'
    assert capture['preparedReceiptSHA256'] == PARENT_SHA
    assert capture['result']['status'] == 10 and capture['result']['stopAddress'] == '0x140bc48a0'
    assert not capture['result']['observationWallLimitReached']
    for name in ('post-stop-request-plan.json', 'post-stop-responses.jsonl', 'reentry.stdout'):
        assert sha(CAPTURE/name) == capture['artifactSHA256'][name]
    assert sha(PARENT/'prepared/manifest.json') == parent['manifestSHA256']
    manifest, windows = read(PARENT/'prepared/manifest.json'), read(PARENT/'execution-windows.json')
    intervals = sorted((w['rva'], w['rva']+len(bytes.fromhex(w['hex']))) for w in windows)
    regions = []
    for a, z in intervals:
        if regions and a <= regions[-1][1]: regions[-1] = regions[-1][0], max(z, regions[-1][1])
        else: regions.append((a, z))
    spans = [(int(a), int(a)+op['length']) for a, op in manifest['operations'].items()]
    body = read(CAPTURE/'post-stop-request-plan.json')['body']; rows = body['instructions']
    expected = ['488d05d9d7e900','488901','33c0','894108','48894118','894120','488bc1','c3']
    assert [r['hex'] for r in rows] == expected and body['bytes'] == 26 and body['end'] == 'return'
    lo, hi = rows[0]['address']-0x140000000, rows[-1]['address']+rows[-1]['length']-0x140000000
    assert (lo, hi) == (0xbc48a0, 0xbc48ba)
    pages = capture['result']['postStopCodeBand']['pages']
    page = next(p for p in pages if p['first']['address'] == '0x140bc4000')
    assert page['requestAdmitted'] and page['first'] == page['second'] and page['first']['readable']
    assert bytes.fromhex(''.join(expected)) == bytes.fromhex(page['first']['hex'])[0x8a0:0x8ba]
    assert all(hi <= a or lo >= z for a, z in regions)
    extra = [(r['address']-0x140000000, r['address']+r['length']-0x140000000) for r in rows]
    old_min = protected_window_count(regions, spans)
    new_min = protected_window_count(sorted(regions+[(lo, hi)]), spans+extra)
    assert len(windows) == old_min == 513 and new_min == 514
    total = sum(z-a for a, z in regions); assert total == 1695901
    return dict(previousWindows=513, previousCompleteSpanMinimum=old_min, candidateCompleteSpanMinimum=new_min,
                previousCapturedBytes=total, addedCapturedBytes=26, candidateCapturedBytes=total+26,
                capturedByteHeadroom=2097152-total-26, gapsInvented=0, previousSourceBytesRemoved=0,
                runtimeLimitsChanged=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve(); out.relative_to(BASE)
    assert out.parent == BASE and not out.exists()
    old = inventory(PARENT_TREE); assert old['jsnow/Compiler/PreparePE.py'] == PARENT_PREPARE_SHA
    prior = read(PARENT_PROOF)
    assert sha(PARENT_PROOF) == 'd35b2e152d053885c2033b582fafac0b3de4c95351b646e4cc30d6b9c5329852'
    assert prior['candidateTreeSHA256'] == old
    geometry = measured_geometry()
    fixture_path = BASE/'cpuid-v2/cpuid.exe'
    assert sha(fixture_path) == read(BASE/'cpuid-v2/receipt.json')['artifactSHA256']['cpuid.exe']
    decoder = ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == read(PARENT/'prepared/manifest.json')['decoderSHA256']
    sources = [Path(__file__), ROOT/'Scripts/qualify_jsnow_initializer_window_profile.py',
               ROOT/'Scripts/check_jsnow_extended_constructor_profile.py']
    evidence = [PARENT_PROOF, PARENT/'receipt.json', PARENT/'prepared/manifest.json', PARENT/'execution-windows.json',
                CAPTURE/'receipt.json', CAPTURE/'post-stop-request-plan.json', CAPTURE/'reentry.stdout',
                BASE/'cpuid-v2/receipt.json']
    lane = ROOT/'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(); tree = out/'compiler-tree'
    shutil.copytree(PARENT_TREE, tree, ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    prepare = tree/'jsnow/Compiler/PreparePE.py'; prepare.write_text(changed_source(prepare.read_text()))
    candidate = inventory(tree)
    assert set(candidate) == set(old) and [n for n in old if old[n] != candidate[n]] == ['jsnow/Compiler/PreparePE.py']
    from check_jsnow_extended_constructor_profile import owned_fixture
    raw, start, code = owned_fixture(fixture_path.read_bytes())
    fixture = out/'OwnedBoundedInitializerWindows.exe'; fixture.write_bytes(raw); digest = sha(fixture)
    windows = [dict(rva=start+i*16, hex=code[i*16:(i+1)*16].hex(), provenanceSHA256=digest) for i in range(1025)]
    roots = [dict(rva=w['rva'], provenanceSHA256=digest) for w in windows]
    report = dict(schema=SCHEMA, status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        compilerTree=str(tree), parentCompilerTree=str(PARENT_TREE), parentProfileProofSHA256=sha(PARENT_PROOF),
        parentPreparePESHA256=PARENT_PREPARE_SHA, candidatePreparePESHA256=sha(prepare),
        parentCompilerModuleSHA256={f'jsnow/Compiler/{n}.py':old[f'jsnow/Compiler/{n}.py'] for n in MODULES},
        candidateCompilerModuleSHA256={f'jsnow/Compiler/{n}.py':candidate[f'jsnow/Compiler/{n}.py'] for n in MODULES},
        parentTreeSHA256=old, candidateTreeSHA256=candidate, geometry=geometry,
        maximumWindows=1024, maximumWindowBytes=4096, maximumCapturedBytes=2097152,
        maximumRoots=8192, maximumStaticInstructions=131072, checks=[], commands=[],
        sourceSHA256={str(p.relative_to(ROOT)):sha(p) for p in sources},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p) for p in evidence}, decoderSHA256=sha(decoder),
        onlyPreparePEChanged=True, activeCompilerChanged=False, runtimeChanged=False,
        nativeExecutionPerformed=False, phoneUsed=False, gameplayQualified=False)
    with lane.open('a') as log: log.write('\nJSNOW BOUNDED INITIALIZER WINDOW CAPACITY sole offline preparation lane '+out.name+'\n')

    def perform(name, compiler_tree, source, options, error=None):
        opts = out/(name+'.options.json'); opts.write_text(json.dumps(options)+'\n')
        program = ('import json,sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from PreparePE import prepare;'
                   'prepare(Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[4]),**json.loads(Path(sys.argv[5]).read_bytes()))')
        cmd = [sys.executable,'-B','-c',program,str(compiler_tree/'jsnow/Compiler'),str(source),str(decoder),str(out/name),str(opts)]
        report['commands'].append(cmd)
        with (out/(name+'.stdout')).open('w') as so, (out/(name+'.stderr')).open('w') as se:
            result = subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,timeout=180)
        diagnostic = (out/(name+'.stderr')).read_text()
        if error:
            assert result.returncode and error in diagnostic and not (out/name).exists(), (name, diagnostic[-1500:])
            report['checks'].append(dict(case=name,rejected=True,expectedError=error)); return None
        assert not result.returncode, (name, diagnostic[-2000:])
        manifest = read(out/name/'manifest.json')
        report['checks'].append(dict(case=name,accepted=True,windows=len(manifest['executionCodeWindows'])))
        return manifest

    def same_except_source(a, b):
        assert {k:v for k,v in a.items() if k!='sourceSHA256'} == {k:v for k,v in b.items() if k!='sourceSHA256'}
        assert [k for k in a['sourceSHA256'] if a['sourceSHA256'][k]!=b['sourceSHA256'][k]] == ['jsnow/Compiler/PreparePE.py']

    try:
        default = dict(backend_imports=True,partial=True,large_image=True,entry_startup=True)
        same_except_source(perform('default-parent',PARENT_TREE,fixture_path,default), perform('default-candidate',tree,fixture_path,default))
        common = dict(default,constructor_intake_profile=True,extended_constructor_intake_profile=True,
                      maximum_instructions=131072,execution_window_byte_limit=1025*16)
        for count in (512,513):
            opts = dict(common,execution_windows=windows[:count],execution_entry_roots=roots[:count],additional_initializer_window=count==513)
            same_except_source(perform(str(count)+'-parent',PARENT_TREE,fixture,opts), perform(str(count)+'-candidate',tree,fixture,opts))
        opts = dict(common,additional_initializer_window=True,bounded_initializer_windows=True,
                    execution_windows=windows[:1024],execution_entry_roots=roots[:1024])
        admitted = perform('1024-opted-in',tree,fixture,opts)
        assert admitted['constructorIntakeStaticProfile']['maximumWindows'] == 1024
        assert admitted['boundedInitializerWindowsProfile'] == PROFILE_METADATA
        assert admitted['additionalInitializerWindowProfile'] == LEGACY_METADATA
        for i in range(1024):
            at = start+i*16
            for address, raw_instruction in [(at,code[i*16:i*16+5]),(at+13,b'\xc3')]+[(at+5+j,b'\x90') for j in range(8)]:
                op = admitted['operations'][str(address)]
                assert op['bytes'] == op['guardExpectedBytes'] == raw_instruction.hex() and op.get('control') != 'unsupported'
        rejected = [
            ('514-without-new-opt-in',dict(opts,bounded_initializer_windows=False,execution_windows=windows[:514],execution_entry_roots=roots[:514]),'At most513 bounded code windows'),
            ('1025-reject',dict(opts,execution_windows=windows,execution_entry_roots=roots),'At most1024 bounded code windows'),
            ('capacity-integer',dict(opts,bounded_initializer_windows=1),'requires explicit boolean'),
            ('capacity-string',dict(opts,bounded_initializer_windows='yes'),'requires explicit boolean'),
            ('capacity-no-legacy',dict(opts,additional_initializer_window=False),'requires additional initializer profile'),
            ('capacity-no-extended',dict(opts,extended_constructor_intake_profile=False),'requires extended constructor profile'),
            ('capacity-no-base',dict(opts,constructor_intake_profile=False,extended_constructor_intake_profile=False),'requires extended constructor profile'),
            ('no-partial',dict(opts,partial=False),'Constructor intake requires'),
            ('no-entry',dict(opts,entry_startup=False),'Constructor intake requires'),
            ('exports',dict(opts,allow_exports=True),'Constructor intake requires'),
            ('oversized-static',dict(opts,maximum_instructions=131073),'Bounded static instruction limit'),
            ('oversized-bytes',dict(opts,execution_window_byte_limit=2097153),'Bounded code-window byte limit'),
            ('oversized-window',dict(opts,execution_windows=[dict(windows[0],hex=(b'\x90'*4097).hex())],execution_entry_roots=[]),'Bounded code window/provenance'),
            ('bad-provenance',dict(opts,execution_windows=[dict(windows[0],provenanceSHA256='bad')],execution_entry_roots=[]),'Bounded code window/provenance'),
            ('overlap',dict(opts,execution_windows=windows[:1]*2,execution_entry_roots=[]),'Overlapping code windows'),
            ('too-many-roots',dict(opts,execution_entry_roots=roots[:1]*8193),'At most8192 explicit execution entry roots'),
            ('root-outside',dict(opts,execution_entry_roots=[dict(roots[0],rva=start+131071)]),'requires a bounded guarded code window'),
            ('duplicate-root',dict(opts,execution_entry_roots=roots[:1]*2),'Duplicate execution entry root'),
        ]
        for name, options, error in rejected: perform(name,tree,fixture,options,error)
        report.update(status=STATUS,default512Unchanged=True,legacy513Unchanged=True,
                      defaultManifestUnchangedExceptPreparePEHash=True,opted1024Accepted=True,
                      over1025Rejected=True,all1024OwnedBodiesByteGuarded=True,legacyProfileMetadataUnchanged=True,
                      rejectedControls=len(rejected))
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error); raise
    finally:
        assert inventory(PARENT_TREE) == old and inventory(tree) == candidate
        assert all(sha(ROOT/n) == v for n,v in report['sourceSHA256'].items())
        assert all(sha(ROOT/n) == v for n,v in report['evidenceSHA256'].items())
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat(); report['artifactSHA256'] = inventory(out)
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as log: log.write('JSNOW BOUNDED INITIALIZER WINDOW CAPACITY DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report[k] for k in ('status','legacy513Unchanged','opted1024Accepted','over1025Rejected','rejectedControls')}))


if __name__ == '__main__': main()

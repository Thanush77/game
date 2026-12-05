#!/usr/bin/env python3
"""Qualify one measured extra OFFLINE code window, without changing runtime limits.

Preserve the frozen compiler and all code sources. A separate tree adds an
explicit opt-in to hold the reached 360-byte initializer alongside all earlier
captured bytes. Owned PE fixtures exercise the actual preparation entry point;
this is not original-game execution or a performance measurement.
"""
import argparse
from bisect import bisect_left
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
PARENT_TREE = BASE / 'constructor-complete-profile-design-v1/compiler-tree'
PARENT = BASE / 'gta-observed-sqrt-body-code-v1'
CAPTURE = BASE / 'gta-sqrt-body-startup-v1'
PARENT_PREPARE_SHA = 'c7709bf3c9a74157acdb0f16427098a6927d86efd371a4eead9a2935a7b769bd'
CAPTURE_SHA = '872ce443fdadcfcef288f767e272a0fd30852f2be3c02c5cde2437d5d3d6ac38'
MODULES = ('PreparePE', 'CompileBlocks', 'PrepareInstructions',
           'PrepareVectorInstructions', 'PrepareFloatingInstructions',
           'PEMetadata', 'PEImageStorage', 'PartitionPrepared', 'PreparedUnits')
SCHEMA = 'jsnow.additional-initializer-window-profile/1'
STATUS = 'ADDITIONAL_INITIALIZER_WINDOW_PROFILE_DEFAULTS_AND_BOUNDARIES_QUALIFIED_NOT_GAMEPLAY'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def inventory(tree):
    return {str(p.relative_to(tree)): sha(p) for p in sorted(tree.rglob('*'))
            if p.is_file() and '__pycache__' not in p.parts}


def changed_source(original):
    changes = [
        ('extended_constructor_intake_profile=False):',
         'extended_constructor_intake_profile=False,additional_initializer_window=False):'),
        ('    window_limit=512 if constructor_intake_profile else 64',
         '    if type(additional_initializer_window) is not bool:\n'
         '        raise ValueError("Additional initializer window requires explicit boolean")\n'
         '    if additional_initializer_window and not (constructor_intake_profile and extended_constructor_intake_profile):\n'
         '        raise ValueError("Additional initializer window requires extended constructor profile")\n'
         '    window_limit=513 if additional_initializer_window else 512 if constructor_intake_profile else 64'),
        ('manifest["constructorIntakeStaticProfile"]={"maximumWindows":512,',
         'manifest["constructorIntakeStaticProfile"]={"maximumWindows":window_limit,'),
        ('    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\\n")',
         '    if additional_initializer_window:\n'
         '        manifest["additionalInitializerWindowProfile"]={"schema":"' + SCHEMA + '","maximumWindows":513,"addedWindowCapacity":1,"defaultLimitsUnchanged":True,"runtimeLimitsChanged":False}\n'
         '    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\\n")'),
    ]
    result = original
    for old, new in changes:
        assert result.count(old) == 1, old
        result = result.replace(old, new)
    return result


def protected_window_count(regions, spans):
    """Furthest legal cuts: no source gaps, no split instruction, max 4096 bytes."""
    spans = sorted(spans)
    starts, maxima = [a for a, _ in spans], []
    for _, z in spans:
        maxima.append(max(z, maxima[-1] if maxima else 0))
    count = 0
    for lo, hi in regions:
        at = lo
        while at < hi:
            end = min(hi, at + 4096)
            while True:
                i = bisect_left(starts, end) - 1
                crossing = []
                while i >= 0 and maxima[i] > end:
                    a, z = spans[i]
                    if a < end < z:
                        crossing.append(a)
                    i -= 1
                if not crossing:
                    break
                end = min(crossing)
            assert at < end
            at = end
            count += 1
    return count


def measured_geometry():
    capture, parent = read(CAPTURE / 'receipt.json'), read(PARENT / 'receipt.json')
    assert sha(CAPTURE / 'receipt.json') == CAPTURE_SHA
    assert capture['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
    assert capture['stage'] == 'complete' and capture['result']['stopAddress'] == '0x1406a8048'
    for name in ('post-stop-request-plan.json','post-stop-responses.jsonl','reentry.stdout'):
        assert sha(CAPTURE/name) == capture['artifactSHA256'][name]
    assert capture['preparedReceiptSHA256'] == sha(PARENT / 'receipt.json')
    assert sha(PARENT / 'prepared/manifest.json') == parent['manifestSHA256']
    manifest = read(PARENT / 'prepared/manifest.json')
    windows = read(PARENT / 'execution-windows.json')
    intervals = sorted((w['rva'], w['rva'] + len(bytes.fromhex(w['hex']))) for w in windows)
    regions = []
    for a, z in intervals:
        if regions and a <= regions[-1][1]:
            regions[-1] = (regions[-1][0], max(z, regions[-1][1]))
        else:
            regions.append((a, z))
    spans = [(int(a), int(a) + op['length']) for a, op in manifest['operations'].items()]
    body = read(CAPTURE / 'post-stop-request-plan.json')['body']
    rows = body['instructions']
    assert len(rows) == 78 and body['bytes'] == 360 and body['end'] == 'return'
    lo, hi = rows[0]['address'] - 0x140000000, rows[-1]['address'] + rows[-1]['length'] - 0x140000000
    assert (lo, hi) == (0x6a8048, 0x6a81b0)
    page = next(p for p in capture['result']['postStopCodeBand']['pages']
                if p['first']['address'] == '0x1406a8000')
    assert page['requestAdmitted'] and page['first'] == page['second'] and page['first']['readable']
    assert bytes.fromhex(''.join(row['hex'] for row in rows)) == bytes.fromhex(page['first']['hex'])[0x48:0x1b0]
    assert all(hi <= a or lo >= z for a, z in regions)
    old_minimum = protected_window_count(regions, spans)
    new_spans = [(r['address'] - 0x140000000, r['address'] + r['length'] - 0x140000000) for r in rows]
    new_minimum = protected_window_count(sorted(regions + [(lo, hi)]), spans + new_spans)
    assert len(windows) == old_minimum == 512 and new_minimum == 513
    total = sum(z-a for a, z in regions)
    assert total == 1695541 and hi-lo == 360
    return dict(previousWindows=512, previousCompleteSpanMinimum=old_minimum,
                candidateCompleteSpanMinimum=new_minimum, previousCapturedBytes=total,
                addedCapturedBytes=360, candidateCapturedBytes=total+360,
                capturedByteHeadroom=2097152-total-360, gapsInvented=0,
                previousSourceBytesRemoved=0, runtimeLimitsChanged=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(BASE)
    assert out.parent == BASE and not out.exists()
    protected_paths = (PARENT_TREE, PARENT, CAPTURE, BASE/'cpuid-v2')
    assert all(out != p and p not in out.parents for p in protected_paths)
    old_inventory = inventory(PARENT_TREE)
    assert old_inventory['jsnow/Compiler/PreparePE.py'] == PARENT_PREPARE_SHA
    script_sha = sha(__file__)
    evidence = {str(p.relative_to(ROOT)): sha(p) for p in (
        PARENT/'receipt.json', PARENT/'prepared/manifest.json', PARENT/'execution-windows.json',
        CAPTURE/'receipt.json', CAPTURE/'post-stop-request-plan.json',
        ROOT/'Scripts/check_jsnow_extended_constructor_profile.py', BASE/'cpuid-v2/receipt.json')}
    geometry = measured_geometry()
    decoder = ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == read(PARENT/'prepared/manifest.json')['decoderSHA256']
    lane = ROOT/'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir()
    tree = out/'compiler-tree'
    shutil.copytree(PARENT_TREE, tree, ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    prepare = tree/'jsnow/Compiler/PreparePE.py'
    prepare.write_text(changed_source(prepare.read_text()))
    candidate_inventory = inventory(tree)
    assert set(candidate_inventory) == set(old_inventory)
    assert [n for n in old_inventory if candidate_inventory[n] != old_inventory[n]] == ['jsnow/Compiler/PreparePE.py']
    fixture_path = BASE/'cpuid-v2/cpuid.exe'
    assert sha(fixture_path) == read(BASE/'cpuid-v2/receipt.json')['artifactSHA256']['cpuid.exe']
    from check_jsnow_extended_constructor_profile import owned_fixture
    raw, start, code = owned_fixture(fixture_path.read_bytes())
    fixture = out/'OwnedInitializerWindows.exe'
    fixture.write_bytes(raw)
    fixture_sha = sha(fixture)
    windows = [dict(rva=start+i*16, hex=code[i*16:(i+1)*16].hex(), provenanceSHA256=fixture_sha) for i in range(514)]
    roots = [dict(rva=w['rva'],provenanceSHA256=fixture_sha) for w in windows]
    report = dict(schema=SCHEMA,status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        compilerTree=str(tree),parentCompilerTree=str(PARENT_TREE),
        parentPreparePESHA256=PARENT_PREPARE_SHA,candidatePreparePESHA256=sha(prepare),
        parentCompilerModuleSHA256={f'jsnow/Compiler/{n}.py':old_inventory[f'jsnow/Compiler/{n}.py'] for n in MODULES},
        candidateCompilerModuleSHA256={f'jsnow/Compiler/{n}.py':candidate_inventory[f'jsnow/Compiler/{n}.py'] for n in MODULES},
        parentTreeSHA256=old_inventory,candidateTreeSHA256=candidate_inventory,
        maximumWindows=513,maximumWindowBytes=4096,maximumCapturedBytes=2097152,
        maximumRoots=8192,maximumStaticInstructions=131072,geometry=geometry,
        onlyPreparePEChanged=True,activeCompilerChanged=False,runtimeChanged=False,
        nativeExecutionPerformed=False,phoneUsed=False,gameplayQualified=False,
        sourceSHA256={str(Path(__file__).relative_to(ROOT)):script_sha},
        evidenceSHA256=evidence,decoderSHA256=sha(decoder),checks=[],commands=[])
    with lane.open('a') as log:
        log.write('\nJSNOW INITIALIZER WINDOW PROFILE sole offline preparation lane '+out.name+'\n')

    def perform(name, compiler_tree, source, options, expected=None):
        opts = out/(name+'.options.json')
        opts.write_text(json.dumps(options)+'\n')
        program = ('import json,sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);'
                   'from PreparePE import prepare;prepare(Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[4]),'
                   '**json.loads(Path(sys.argv[5]).read_bytes()))')
        command = [sys.executable,'-B','-c',program,str(compiler_tree/'jsnow/Compiler'),str(source),
                   str(decoder),str(out/name),str(opts)]
        report['commands'].append(command)
        with (out/(name+'.stdout')).open('w') as so,(out/(name+'.stderr')).open('w') as se:
            process = subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,timeout=180)
        error = (out/(name+'.stderr')).read_text()
        if expected:
            assert process.returncode and expected in error and not (out/name).exists(), (name,error[-1500:])
            report['checks'].append(dict(case=name,rejected=True,expectedError=expected))
            return None
        assert process.returncode == 0, (name,error[-2000:])
        result = read(out/name/'manifest.json')
        report['checks'].append(dict(case=name,accepted=True,windows=len(result['executionCodeWindows'])))
        return result

    try:
        default = dict(backend_imports=True,partial=True,large_image=True,entry_startup=True)
        old = perform('default-parent',PARENT_TREE,fixture_path,default)
        new = perform('default-candidate',tree,fixture_path,default)
        assert {k:v for k,v in old.items() if k!='sourceSHA256'} == {k:v for k,v in new.items() if k!='sourceSHA256'}
        assert [k for k in old['sourceSHA256'] if old['sourceSHA256'][k]!=new['sourceSHA256'][k]] == ['jsnow/Compiler/PreparePE.py']
        common = dict(default,constructor_intake_profile=True,extended_constructor_intake_profile=True,
            maximum_instructions=131072,execution_window_byte_limit=513*16,
            execution_windows=windows[:513],execution_entry_roots=roots[:513])
        old512 = perform('512-parent',PARENT_TREE,fixture,dict(common,execution_windows=windows[:512],execution_entry_roots=roots[:512]))
        new512 = perform('512-candidate',tree,fixture,dict(common,execution_windows=windows[:512],execution_entry_roots=roots[:512]))
        assert {k:v for k,v in old512.items() if k!='sourceSHA256'} == {k:v for k,v in new512.items() if k!='sourceSHA256'}
        opts = dict(common,additional_initializer_window=True)
        admitted = perform('513-opted-in',tree,fixture,opts)
        assert admitted['constructorIntakeStaticProfile']['maximumWindows']==513
        assert admitted['additionalInitializerWindowProfile']==dict(schema=SCHEMA,maximumWindows=513,addedWindowCapacity=1,defaultLimitsUnchanged=True,runtimeLimitsChanged=False)
        for i in range(513):
            rva = start+i*16
            for address, raw_instruction in [(rva,code[i*16:i*16+5]),(rva+13,b'\xc3')]+[(rva+5+j,b'\x90') for j in range(8)]:
                op = admitted['operations'][str(address)]
                assert op['bytes']==op['guardExpectedBytes']==raw_instruction.hex() and op.get('control')!='unsupported'
        rejected = [
            ('513-parent-reject',PARENT_TREE,common,'At most512 bounded code windows'),
            ('513-default-reject',tree,common,'At most512 bounded code windows'),
            ('514-reject',tree,dict(opts,execution_windows=windows,execution_entry_roots=roots),'At most513 bounded code windows'),
            ('profile-integer',tree,dict(opts,additional_initializer_window=1),'requires explicit boolean'),
            ('profile-string',tree,dict(opts,additional_initializer_window='yes'),'requires explicit boolean'),
            ('no-extended-profile',tree,dict(opts,extended_constructor_intake_profile=False),'requires extended constructor profile'),
            ('no-base-profile',tree,dict(opts,constructor_intake_profile=False,extended_constructor_intake_profile=False),'requires extended constructor profile'),
            ('no-partial',tree,dict(opts,partial=False),'Constructor intake requires'),
            ('no-entry',tree,dict(opts,entry_startup=False),'Constructor intake requires'),
            ('exports',tree,dict(opts,allow_exports=True),'Constructor intake requires'),
            ('oversized-static',tree,dict(opts,maximum_instructions=131073),'Bounded static instruction limit'),
            ('oversized-bytes',tree,dict(opts,execution_window_byte_limit=2097153),'Bounded code-window byte limit'),
            ('oversized-window',tree,dict(opts,execution_windows=[dict(windows[0],hex=(b'\x90'*4097).hex())],execution_entry_roots=[]),'Bounded code window/provenance'),
            ('bad-provenance',tree,dict(opts,execution_windows=[dict(windows[0],provenanceSHA256='bad')],execution_entry_roots=[]),'Bounded code window/provenance'),
            ('overlap',tree,dict(opts,execution_windows=windows[:1]*2,execution_entry_roots=[]),'Overlapping code windows'),
            ('too-many-roots',tree,dict(opts,execution_entry_roots=roots[:1]*8193),'At most8192 explicit execution entry roots'),
            ('root-outside',tree,dict(opts,execution_entry_roots=[dict(roots[0],rva=start+131071)]),'requires a bounded guarded code window'),
            ('duplicate-root',tree,dict(opts,execution_entry_roots=roots[:1]*2),'Duplicate execution entry root'),
        ]
        for name,compiler_tree,options,error in rejected:
            perform(name,compiler_tree,fixture,options,error)
        report.update(default512Unchanged=True,defaultManifestUnchangedExceptPreparePEHash=True,
            opted513Accepted=True,over514Rejected=True,all513OwnedBodiesByteGuarded=True,
            rejectedControls=len(rejected),status=STATUS)
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error)
        raise
    finally:
        assert inventory(PARENT_TREE)==old_inventory and inventory(tree)==candidate_inventory
        assert sha(__file__)==script_sha and all(sha(ROOT/n)==v for n,v in evidence.items())
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']=inventory(out)
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW INITIALIZER WINDOW PROFILE DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report[k] for k in ('status','default512Unchanged','opted513Accepted','over514Rejected','rejectedControls')}))


if __name__=='__main__':
    main()

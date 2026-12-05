#!/usr/bin/env python3
"""Qualify captured-root provenance, preserved code, routing and ARM64 compilation.

This does not establish Windows equivalence for the entire newly discovered
graph, complete initialization or gameplay. Unsupported paths remain stops.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FOLDER = BASE/'gta-captured-startup-code-v1'
PARENT = BASE/'gta-all-captured-initializers-code-v2'
SMALL = BASE/'gta-large-object-code-v1'
PRIOR = BASE/'gta-byte-flags-code-v1'


def validate(manifest, previous, small, roots, ledger, parent_roots, windows):
    assert manifest['inputSHA256'] == previous['inputSHA256'] == small['inputSHA256']
    assert manifest['binaryAssets'] == previous['binaryAssets'] == small['binaryAssets']
    assert manifest['sourceSHA256'] == previous['sourceSHA256']
    semantic = lambda op:{k:v for k,v in op.items() if k != 'codeWindowSHA256'}
    changed = [at for at,op in previous['operations'].items()
               if semantic(op) != semantic(manifest['operations'][at])]
    assert changed == [str(0x333e70)]
    assert all(semantic(op) == semantic(manifest['operations'][at]) for at,op in small['operations'].items())
    assert roots == parent_roots and len(roots) == 8088
    new_roots = ledger['newRoots']
    assert len(new_roots) == 3836 and len({x['rva'] for x in new_roots}) == 3836
    assert [x['rva'] for x in roots[-3836:]] == [x['rva'] for x in new_roots]
    assert len(ledger['deferredUncapturedRoots']) == 1
    assert ledger['deferredUncapturedRoots'][0]['targetRVA'] == 0x19ae000
    assert 0x19ae000 not in {x['rva'] for x in roots}
    assert len(windows) <= 512 and sum(len(bytes.fromhex(w['hex'])) for w in windows) <= 2097152
    profile = manifest['constructorIntakeStaticProfile']
    assert profile == dict(maximumWindows=512, maximumRoots=8192, maximumCapturedBytes=2097152,
                           maximumStaticInstructions=131072, defaultLimitsUnchanged=True, runtimeLimitsChanged=False)
    assert 65536 < len(manifest['operations']) <= 131072
    window_data = [(w['rva'], bytes.fromhex(w['hex'])) for w in windows]
    guarded = 0; unsupported = 0
    for at,op in manifest['operations'].items():
        if op.get('control') == 'unsupported': unsupported += 1
        if 'guardExpectedBytes' not in op:
            # Original image operations use the existing original-image guard.
            # Newly captured operations require expected bytes or an explicit stop.
            assert at in small['operations'] or op.get('control') == 'unsupported'
            continue
        assert op['guardExpectedBytes'] == op['bytes'] and len(bytes.fromhex(op['bytes'])) == op['length']
        if at not in small['operations']:
            address = int(at)
            window = next(((lo,data) for lo,data in window_data if lo <= address
                           and address+op['length'] <= lo+len(data)), None)
            assert window is not None
            offset = address-window[0]
            assert window[1][offset:offset+op['length']].hex() == op['bytes']
        guarded += 1
    return dict(instructions=len(manifest['operations']), newCapturedEntryRoots=3836,
                deferredUncapturedEntryRoots=1, guardedOperations=guarded, explicitUnsupportedOperations=unsupported,
                previousSupportedSemanticsPreserved=True, wholeWindowsOracle=False)


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--output', type=Path, required=True)
    out = p.parse_args().output.resolve(); out.relative_to(BASE)
    recipe = read(FOLDER/'receipt.json'); core.verify_files(FOLDER, recipe)
    assert recipe['status'] == 'MATCHED_CAPTURED_STARTUP_WITH_LARGE_OBJECT_PREPARED_NOT_EXECUTED'
    parent_receipt = read(PARENT/'receipt.json'); core.verify_files(PARENT, parent_receipt)
    qpath = BASE/'large-object-qualified-v1/receipt.json'; q = read(qpath); core.verify_files(qpath.parent, q)
    assert q['status'] == 'ORIGINAL_LARGE_OBJECT_INTEL_AND_MODEL_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256'] == sha(SMALL/'receipt.json')
    capacity = BASE/'constructor-complete-profile-qualified-v1/receipt.json'
    core.verify_files(capacity.parent, read(capacity))
    assert sha(capacity) == recipe['extendedProfileQualificationSHA256']
    ledger = read(PARENT/'code-provenance.json')
    assert sha(PARENT/'code-provenance.json') == parent_receipt['codeProvenanceSHA256']
    captured = read(BASE/'gta-object-clear-startup-v1/reentry.stdout')
    earlier = read(BASE/'gta-six-record-startup-v1/reentry.stdout')
    def pages(r):
        assert r['constructorIntakeCPUResultAndSnapshotUnchanged']
        return {int(x['window']['address'],16):bytes.fromhex(x['window']['hex'])
                for x in r['constructorIntakeAtStop']['windows'] if x['requestAdmitted'] and x['window']['readable']}
    first, second = pages(captured), pages(earlier); assert first == second
    for item in ledger['newRoots']:
        address = 0x140000000+item['rva']; slot = int(item['tableSlotAddress'],16)
        assert int.from_bytes(first[slot&~4095][slot&4095:(slot&4095)+8],'little') == address
        prefix = bytes.fromhex(item['matchedRootPrefixHex'])
        assert prefix and all(first[(address+i)&~4095][(address+i)&4095] == v for i,v in enumerate(prefix))
    manifest, previous, small = [read(d/'prepared/manifest.json') for d in (FOLDER,PARENT,SMALL)]
    roots, parent_roots = [read(d/'execution-entry-roots.json') for d in (FOLDER,PARENT)]
    windows = read(FOLDER/'execution-windows.json')
    proof = validate(manifest, previous, small, roots, ledger, parent_roots, windows)
    groups = read(FOLDER/'layout.json')['groups']; parent_groups = read(PARENT/'layout.json')['groups']
    assert groups[:-1] == parent_groups and len(groups) == 271 and len(groups[-1]) == 29
    old_groups = read(PRIOR/'layout.json')['groups']; assert groups[:len(old_groups)] == old_groups
    for g in range(len(old_groups)):
        if g == 30: assert sha(FOLDER/'prepared'/f'PreparedGroup-{g}.c') == sha(SMALL/'prepared'/f'PreparedGroup-{g}.c')
        else: assert sha(FOLDER/'prepared'/f'PreparedGroup-{g}.c') == sha(PRIOR/'prepared'/f'PreparedGroup-{g}.c')
    for g in range(145,270): assert sha(FOLDER/'prepared'/f'PreparedGroup-{g}.c') == sha(PARENT/'prepared'/f'PreparedGroup-{g}.c')
    assert sections((FOLDER/'prepared/PreparedGroup-270.c').read_text()) == sections((SMALL/'prepared/PreparedGroup-145.c').read_text())
    busy = {'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    names = ('Scripts/check_jsnow_captured_startup.py',)
    r = dict(status='INCOMPLETE', preparationReceiptSHA256=sha(FOLDER/'receipt.json'),
             manifestSHA256=sha(FOLDER/'prepared/manifest.json'), constructorQualificationSHA256=sha(qpath),
             extendedProfileQualificationSHA256=sha(capacity), sourceSHA256={n:sha(ROOT/n) for n in names},
             proof=proof, checks=[], alteredEvidenceRejected=[], commands=[],
             gameFrameProduced=False, phoneUsed=False, wholeWindowsOracle=False)
    def store(): (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(command,label):
        command=list(map(str,command));r['commands'].append(command);store()
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return (out/(label+'.stdout')).read_text()
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW CAPTURED STARTUP sole qualification lane '+out.name+'\n')
    try:
        for label in ('root','deferred','guard','original','runtime-limit'):
            bad_manifest=dict(manifest);bad_roots=list(roots);bad_ledger=dict(ledger)
            if label=='root': bad_roots[-1]=dict(bad_roots[-1],rva=0)
            if label=='deferred':bad_ledger['deferredUncapturedRoots']=[]
            if label=='guard':
                ops=dict(manifest['operations']);key=str(0x333e70);ops[key]=dict(ops[key],guardExpectedBytes='00');bad_manifest['operations']=ops
            if label=='original':bad_manifest['inputSHA256']='0'*64
            if label=='runtime-limit':bad_manifest['constructorIntakeStaticProfile']=dict(manifest['constructorIntakeStaticProfile'],runtimeLimitsChanged=True)
            try:validate(bad_manifest,previous,small,bad_roots,bad_ledger,parent_roots,windows)
            except (AssertionError,KeyError,ValueError):r['alteredEvidenceRejected'].append(label)
            else:raise AssertionError('Altered evidence accepted: '+label)
        owners={at:g for g,values in enumerate(groups) for at in values};order=sorted(owners)
        assert set(order)==set(map(int,manifest['operations'])) and len(order)==sum(map(len,groups))
        routing=(BASE/'byte-flags-qualified-v1/DispatchRouting.c').read_text()
        routing,n=re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n','',routing);assert n==145
        at=routing.index('static const uint64_t targets[]=')
        routing=routing[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(len(groups)))+routing[at:]
        routing,n=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',routing);assert n==1
        routing,n=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',routing);assert n==1
        routing=routing.replace(r'\"groups\":145',r'\"groups\":271');route=out/'DispatchRouting.c';route.write_text(routing)
        for opt in ('O1','O3'):
            binary=out/('routes-'+opt)
            flags=['xcrun','clang','-std=c11','-'+opt,'-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',ROOT/'jsnow/Windows']
            run([*flags,FOLDER/'prepared/PreparedEntry.c',route,'-o',binary],opt+'-routes-build')
            result=json.loads(run([binary],opt+'-routes-run'))
            assert result==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,routing=result));store()
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        # Independently compile every newly added group, and the changed old group.
        for g in [30,*range(145,271)]:
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-c',FOLDER/'prepared'/f'PreparedGroup-{g}.c','-o',out/f'group-{g}-arm64.o'],f'arm64-{g}')
        r.update(status='CAPTURED_STARTUP_PROVENANCE_ROUTES_AND_ARM64_COMPILES_QUALIFIED_NOT_GAMEPLAY',
                 arm64GroupsCompiled=127, arm64CompilationOnly=True)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        store()
        with lane.open('a') as f:f.write('JSNOW CAPTURED STARTUP DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ('status','proof','checks','arm64GroupsCompiled')}))


if __name__=='__main__': main()

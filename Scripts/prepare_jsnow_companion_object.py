#!/usr/bin/env python3
"""Prepare only the exact captured companion constructor without changing native bounds."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import struct
import check_jsnow_constructor_batch_model as core
from prepare_jsnow_constructor_batch_aligned import merge_windows
from prepare_jsnow_stable_indexed_layout import layout_functions
from prepare_jsnow_compact_state import BLOCK
from compare_jsnow_stable_indexed_progress import sections

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
START,LENGTH=0x333f10,153


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();current=BASE/'gta-captured-startup-code-v1'
    parent=read(current/'receipt.json');core.verify_files(current,parent)
    assert parent['status']=='MATCHED_CAPTURED_STARTUP_WITH_LARGE_OBJECT_PREPARED_NOT_EXECUTED'
    capacity_path=BASE/'constructor-complete-profile-qualified-v1/receipt.json'
    capacity=read(capacity_path);core.verify_files(capacity_path.parent,capacity)
    assert sha(capacity_path)==parent['extendedProfileQualificationSHA256']
    qpath=BASE/'large-object-qualified-v1/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='ORIGINAL_LARGE_OBJECT_INTEL_AND_MODEL_QUALIFIED_NOT_GAMEPLAY'

    old=read(current/'prepared/manifest.json');assert sha(current/'prepared/manifest.json')==parent['manifestSHA256']
    capture_dir=BASE/'gta-byte-flags-startup-v1';capture=read(capture_dir/'receipt.json');core.verify_files(capture_dir,capture)
    assert capture['status']=='ORIGINAL_GTA_BYTE_FLAGS_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert capture['comparison']['all28121PriorAPIRecordsCompared']
    analysis_path=BASE/'companion-object-investigation-v1/analysis.json';analysis=read(analysis_path)
    assert analysis['status']=='CAPTURED_ORIGINAL_COMPANION_OBJECT_CONSTRUCTOR_INSPECTED_NOT_EXECUTED'
    assert analysis['captureReceiptSHA256']==sha(capture_dir/'receipt.json')
    assert len(analysis['decodedFunction']['instructions'])==29
    assert [x['targetRVA']for x in analysis['decodedFunction']['controlEdges']]==[0x129c674]
    result=capture['result'];assert result==read(capture_dir/'reentry.stdout')
    assert result['status']==10 and result['resumeAddress']==result['stopTarget']=='0x140333e70'
    assert len(result['apiTrace'])==28583 and all(c['handled'] for c in result['apiTrace'])
    assert result['postStopCodeBandCPUResultAndSnapshotUnchanged']
    raw=bytes.fromhex(analysis['selectedOriginalCode'][0]['hex']);assert len(raw)==LENGTH
    selected=[]
    added=[]
    for lo,data in [(START,raw)]+selected:
        page_index=next(i for i,p in enumerate(result['postStopCodeBand']['pages'])if int(p['first']['address'],16)<=lo+0x140000000 and lo+0x140000000+len(data)<=int(p['first']['address'],16)+p['first']['bytes'])
        page=result['postStopCodeBand']['pages'][page_index];assert page['requestAdmitted'] and page['first']==page['second'] and page['first']['readable']
        offset=lo+0x140000000-int(page['first']['address'],16);assert bytes.fromhex(page['first']['hex'])[offset:offset+len(data)]==data
        for copy in (0,1):added.append(dict(receiptSHA256=sha(capture_dir/'receipt.json'),pageIndex=page_index,copy=copy,rva=lo,hex=data.hex(),capturedBytes=4096,selectedBytes=len(data)))
    assert old['operations'][str(START)].get('codeWindowRequired')
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
    refs=[e for e in analysis['decodedFunction']['controlEdges']if e['kind'] in ('jump','call-handoff-not-executed')]
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    ledger = dict(schema='jsnow.original-companion-object-captured-code/1',
                  priorPreparationSHA256=sha(current/'receipt.json'), captureSHA256=sha(capture_dir/'receipt.json'),
                  addedCheckedCaptures=added, originalInputSHA256=sha(original), exactCompanionBytesOnly=True, originalReferences=refs, declaredIndirectRoots=[])
    (out/'code-provenance.json').write_text(json.dumps(ledger, indent=2)+'\n')
    ledger_sha = sha(out/'code-provenance.json')
    windows = read(current/'execution-windows.json')
    windows = merge_windows([(w['rva'], bytes.fromhex(w['hex'])) for w in windows]+[(START, raw)]+selected, old['operations'], ledger_sha)
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    roots = read(current/'execution-entry-roots.json')
    options = dict(backend_imports=True, partial=True, maximum_instructions=131072, large_image=True,
                   entry_startup=True, constructor_intake_profile=True, extended_constructor_intake_profile=True, execution_windows=windows,
                   execution_entry_roots=roots, execution_window_byte_limit=total)
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots), ('options.json', options)):
        (out/name).write_text(json.dumps(value, indent=2)+'\n')
    projection = read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
    names = ('Scripts/prepare_jsnow_companion_object.py', 'Scripts/jsnow_unpack_low.py', 'Scripts/jsnow_unpack_high.py', 'Scripts/prepare_jsnow_stable_indexed_layout.py',
             'Scripts/prepare_jsnow_constructor_batch_aligned.py', 'Scripts/prepare_jsnow_compact_state.py',
             'Scripts/compare_jsnow_stable_indexed_progress.py')
    r = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(current/'receipt.json'),
             captureReceiptSHA256=sha(capture_dir/'receipt.json'), codeProvenanceSHA256=ledger_sha,
             actualParentInvestigationSHA256=sha(analysis_path),
             sourceSHA256={n:sha(ROOT/n) for n in names},
             activeCompilerChanged=False, instructionEmittersChanged=False, offlineInstructionExtensionInherited=True, runtimeChanged=False,
             executionBoundsChanged=False, originalGamePatched=False, liveByteGuardsRequired=True,
             onlyNewEntryRootsAdded=[], actualNewContinuationExecuted=False, phoneUsed=False, gameFrameProduced=False,
             parentQualificationSHA256=sha(qpath), extendedProfileQualificationSHA256=sha(capacity_path),
             capturedRootsLedgerSHA256=parent['capturedRootsLedgerSHA256'])
    try:
        candidate = BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0, str(candidate)); import PrepareInstructions; import PreparePE
        from jsnow_unpack_low import install
        install(PrepareInstructions)
        from jsnow_unpack_high import install as install_high
        install_high(PrepareInstructions)
        fixed = set(map(int, read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json')['operations']))
        prior_groups = read(current/'layout.json')['groups']; state = {}
        def partition(body, ops, base, chunk_size=512):
            extra = sorted(set(ops)-fixed)
            addresses = sorted(set(ops)-set(map(int, old['operations'])))
            assert addresses and len(addresses)<=512  # New direct dependencies outside this window remain guarded or explicit missing-code stops.
            groups = prior_groups+[addresses]
            fn, units, _ = layout_functions(groups)
            newbody, count = fn(body, ops, base, chunk_size)
            lo, hi = min(extra)+base, max(extra)+base
            key = '        switch(jn_prepared_target_groups[low]) {'
            value = (f'        size_t group;\n        if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;\n'
                     f'        else if(cpu->ip<UINT64_C({lo}))group=low/512;\n'
                     '        else group=jn_prepared_target_groups[low];\n        switch(group) {')
            assert newbody.count(key) == 1
            at = newbody.index(key); newbody[at:at+1] = value.splitlines()
            owners = {at:g for g, members in enumerate(groups) for at in members}
            for index, at in enumerate(sorted(ops)):
                assert ((index-len(extra))//512 if at+base>hi else index//512 if at+base<lo else owners[at]) == owners[at]
            state.update(groups=groups, units=units, minimum=lo, maximum=hi, appendedCount=len(extra))
            return newbody, count
        def units(*args, **kwargs): return state['units'](*args, **kwargs)
        PreparePE.partition_dispatch = partition; PreparePE.translation_units = units
        decoder = ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        new = PreparePE.prepare(original, decoder, out/'prepared', **options)
        new['operations'] = {str(k):v for k,v in new['operations'].items()}
        assert new['sourceSHA256'] == old['sourceSHA256'] and new['binaryAssets'] == old['binaryAssets']
        semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
        changed = [at for at, op in old['operations'].items() if semantic(new['operations'][at]) != semantic(op)]
        assert changed==[str(START)]
        assert all(old['operations'][at].get('codeWindowRequired') and any(lo<=int(at)<lo+len(data) for lo,data in [(START,raw)]+selected) for at in changed)
        assert new['operations'][str(START)]['guardExpectedBytes'] == '4053'
        # Preserve already qualified compact scalar bodies exactly.
        raw_parent = Path(projection['projectionParentPath'])
        raw_functions = core.functions((raw_parent/'prepared/PreparedProgram.c').read_text())
        old_functions = core.functions((current/'prepared/PreparedProgram.c').read_text())
        inherited = {v['function'] for v in projection['projectionFunctions']}; seen = set(); full = set()
        def inherit(match):
            if match[1] in inherited:
                assert match[0] == raw_functions[match[1]]
                seen.add(match[1]); return old_functions[match[1]]
            full.add(match[1]); return match[0]
        for path in [out/'prepared/PreparedProgram.c', *(out/'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(inherit, path.read_text()))
        assert seen == inherited
        functions = core.functions((out/'prepared/PreparedProgram.c').read_text())
        assert all(functions.get(k) == v for k,v in old_functions.items())
        unchanged, changed_groups = [], []
        for g in range(len(prior_groups)):
            left, right = current/'prepared'/f'PreparedGroup-{g}.c', out/'prepared'/f'PreparedGroup-{g}.c'
            if sha(left) == sha(right): unchanged.append(g)
            else:
                x, y = sections(left.read_text()), sections(right.read_text())
                assert set(x) == set(y) and {at for at in x if x[at] != y[at]} <= set(map(int,changed))
                changed_groups.append(g)
        assert changed_groups
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1', groups=state['groups']), indent=2)+'\n')
        new['offlineCompilerExtension']=old['offlineCompilerExtension']
        new['nativeStateProjection'] = dict(old['nativeStateProjection'], parentReceiptSHA256=r['previousPreparationReceiptSHA256'],
                                            inheritedByteIdenticalFunctions=True, newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-companion-object-layout/1', layoutSHA256=sha(out/'layout.json'),
            basePreparationReceiptSHA256=r['previousPreparationReceiptSHA256'], oldGroupsByteIdentical=False,
            unchangedPriorGroups=unchanged, changedPriorGroups=changed_groups, newGroup=len(prior_groups),
            outsideAppendedRangeFastPath={k:state[k] for k in ('minimum','maximum','appendedCount')})
        new['generatedSourceSHA256'] = sha(out/'prepared/PreparedProgram.c')
        new['translationUnits'] = {n:sha(out/'prepared'/n) for n in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new, indent=2)+'\n')
        for name, digest in new['binaryAssets'].items():
            dest = out/'prepared'/name; assert sha(dest) == digest
            temporary = dest.with_name(dest.name+'.clone')
            subprocess.run(['cp','-c',current/'prepared'/name,temporary], check=True); temporary.replace(dest)
        r.update(status='ACTUAL_MATCHED_COMPANION_OBJECT_PREPARED_NOT_EXECUTED',
                 manifestSHA256=sha(out/'prepared/manifest.json'), preparedInstructions=new['reachableInstructions'],
                 windows=len(windows), capturedBytes=total, replacedLiveCoverageStops=changed,
                 priorScalarBodiesPreserved=len(old_functions), unchangedPriorGroups=unchanged, changedPriorGroups=changed_groups,
                 onlyNewOperationRVAs=sorted(set(map(int,new['operations']))-set(map(int,old['operations']))),
                 explicitUnsupportedStops=new['unsupportedInstructions'])
    except BaseException as error:
        r['failure'] = type(error).__name__+': '+str(error); raise
    finally:
        (out/'preparer-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r, indent=2)+'\n')
    print(json.dumps({k:r[k] for k in ('status','preparedInstructions','windows','capturedBytes','replacedLiveCoverageStops')}))


if __name__ == '__main__': main()

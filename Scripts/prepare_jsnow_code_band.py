#!/usr/bin/env python3
"""Admit matched original code at the reached constructor and its captured dependency band.

This adds original code coverage, not replacement game logic or a new API.
All prior supported operations, scalar bodies, guards and group ownership stay.
"""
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
START, LENGTH = 0xfa564, 4096


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--forward-band-pages',type=int,default=8)
    a = p.parse_args();assert 1<=a.forward_band_pages<=24
    current = BASE/'gta-compact-pool-init-code-v1'
    parent = read(current/'receipt.json'); core.verify_files(current, parent)
    old = read(current/'prepared/manifest.json')
    assert sha(current/'prepared/manifest.json') == parent['manifestSHA256']
    capture_dir = BASE/'gta-code-band-capture-v1'
    capture = read(capture_dir/'receipt.json'); core.verify_files(capture_dir, capture)
    assert capture['status']=='ORIGINAL_GTA_CODE_BAND_CAPTURE_OBSERVATION_ONLY_NOT_GAMEPLAY'
    assert capture['comparison']['all25795PriorAPIRecordsCompared']
    result = capture['result']; assert result == read(capture_dir/'reentry.stdout')
    analysis_path = BASE/'code-band-boundary-investigation-v1.json'
    analysis = read(analysis_path); core.verify_files(BASE, analysis)
    assert analysis['captureReceiptSHA256'] == sha(capture_dir/'receipt.json')
    assert analysis['status'] == 'ACTUAL_ORIGINAL_GTA_BOUNDARY_INSPECTED_NOT_GAMEPLAY'
    assert analysis['priorAPIRecordsCompared']==25795
    assert result['status']==10 and result['resumeAddress']==result['stopTarget']==hex(START+0x140000000)
    assert len(result['apiTrace'])==25795 and all(c['handled'] for c in result['apiTrace'])
    final=result['sliceSamples'][-1]
    assert final['registers'][1]=='0x141f8de38' and final['registers'][4]=='0x7000feb8'
    views=result['terminalImageObservation']['windows']
    assert all(views[i]['requestAdmitted'] and views[i]['window']['readable'] for i in (0,1))
    assert views[0]['window']==views[1]['window']
    window=views[0]['window'];assert window['bytes']==4096 and window['address']==hex(START+0x140000000)
    raw=bytes.fromhex(window['hex'])[:LENGTH]
    assert raw.hex().startswith('48895c240848896c24104889742418574883ec20488bf1')
    assert old['operations'][str(START)].get('codeWindowRequired')
    call=old['operations'][str(0xdec18)]
    assert call['bytes']=='e847b90100' and call['callTarget']==START
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['inputSHA256']
    added = [dict(receiptSHA256=sha(capture_dir/'receipt.json'), windowIndex=i,
                  rva=START, hex=raw.hex(), capturedBytes=4096, selectedBytes=LENGTH) for i in (0, 1)]
    assert result['postStopCodeBandCPUResultAndSnapshotUnchanged'] is True
    band=result['postStopCodeBand'];assert band['maximumPages']==32 and band['copies']==2
    first=START&~4095;selected=[]
    for index,pair in enumerate(band['pages']):
        assert pair['first']==pair['second'];w=pair['first'];at=int(w['address'],16)-0x140000000
        if first<=at<first+4096*a.forward_band_pages:
            assert pair['requestAdmitted'] and w['readable'] and w['bytes']==4096
            selected.append((at,bytes.fromhex(w['hex'])))
            for key in ('first','second'):
                added.append(dict(receiptSHA256=sha(capture_dir/'receipt.json'),sourcePath=f'postStopCodeBand.pages.{index}.{key}',rva=at,hex=w['hex'],capturedBytes=4096,selectedBytes=4096))
    assert len(selected)==a.forward_band_pages
    for index,pair in enumerate(band['explicitDependencies']):
        assert pair['first']==pair['second'] and pair['requestAdmitted'];w=pair['first']
        assert w['readable'] and w['bytes']==4096 and pair['rva'] in (0x4000,0x14e000)
        selected.append((pair['rva'],bytes.fromhex(w['hex'])))
        for key in ('first','second'):
            added.append(dict(receiptSHA256=sha(capture_dir/'receipt.json'),sourcePath=f'postStopCodeBand.explicitDependencies.{index}.{key}',rva=pair['rva'],hex=w['hex'],capturedBytes=4096,selectedBytes=4096))
    # The original reached code passes a literal callback to an already prepared
    # iterator, which copies R9 to RSI and calls RSI. Preparing this dependency
    # never forces that branch or permits a different runtime target.
    refs=[]
    for at,n,encoded,target in ((0xfa5a3,7,'4c8d0dee9bf0ff',0x4198),(0xfa5b4,5,'e8bf71f0ff',0x1778),(0xfa5c6,5,'e845440500',0x14ea10)):
        data=raw[at-START:at-START+n];assert data.hex()==encoded and at+n+struct.unpack_from('<i',data,n-4)[0]==target
        refs.append(dict(sourceRVA=at,bytes=encoded,targetRVA=target))
    for at,encoded in ((0x178c,'498bf1'),(0x179a,'488bcf'),(0x179d,'ffd6')):
        assert old['operations'][str(at)]['bytes']==old['operations'][str(at)]['guardExpectedBytes']==encoded
    assert any(at<=0x4198<at+len(data) for at,data in selected)
    assert any(at<=0x14ea10<at+len(data) for at,data in selected)
    out = a.output.resolve(); out.relative_to(BASE); out.mkdir(exist_ok=False)
    ledger = dict(schema='jsnow.original-compact-pool-init-captured-code/1',
                  priorPreparationSHA256=sha(current/'receipt.json'), captureSHA256=sha(capture_dir/'receipt.json'),
                  addedCheckedCaptures=added, originalInputSHA256=sha(original), forwardBandPages=a.forward_band_pages, originalReferences=refs, declaredIndirectRoots=[0x4198])
    (out/'code-provenance.json').write_text(json.dumps(ledger, indent=2)+'\n')
    ledger_sha = sha(out/'code-provenance.json')
    windows = read(current/'execution-windows.json')
    windows = merge_windows([(w['rva'], bytes.fromhex(w['hex'])) for w in windows]+[(START, raw)]+selected, old['operations'], ledger_sha)
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    roots = read(current/'execution-entry-roots.json')
    assert all(v['rva']!=0x4198 for v in roots)
    roots=roots+[dict(rva=0x4198,provenanceSHA256=ledger_sha)]
    options = dict(backend_imports=True, partial=True, maximum_instructions=65536, large_image=True,
                   entry_startup=True, constructor_intake_profile=True, execution_windows=windows,
                   execution_entry_roots=roots, execution_window_byte_limit=total)
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots), ('options.json', options)):
        (out/name).write_text(json.dumps(value, indent=2)+'\n')
    projection = read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
    names = ('Scripts/prepare_jsnow_code_band.py', 'Scripts/jsnow_unpack_low.py', 'Scripts/prepare_jsnow_stable_indexed_layout.py',
             'Scripts/prepare_jsnow_constructor_batch_aligned.py', 'Scripts/prepare_jsnow_compact_state.py',
             'Scripts/compare_jsnow_stable_indexed_progress.py')
    r = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(current/'receipt.json'),
             captureReceiptSHA256=sha(capture_dir/'receipt.json'), codeProvenanceSHA256=ledger_sha,
             actualParentInvestigationSHA256=sha(analysis_path),
             sourceSHA256={n:sha(ROOT/n) for n in names},
             activeCompilerChanged=False, instructionEmittersChanged=False, offlineInstructionExtensionInherited=True, runtimeChanged=False,
             executionBoundsChanged=False, originalGamePatched=False, liveByteGuardsRequired=True,
             onlyNewEntryRootsAdded=[0x4198], actualNewContinuationExecuted=False, phoneUsed=False, gameFrameProduced=False,
             parentQualificationSHA256=sha(BASE/'code-band-observer-qualified-v1/receipt.json'))
    try:
        candidate = BASE/'constructor-static-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0, str(candidate)); import PrepareInstructions; import PreparePE
        from jsnow_unpack_low import install
        install(PrepareInstructions)
        fixed = set(map(int, read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json')['operations']))
        prior_groups = read(current/'layout.json')['groups']; state = {}
        def partition(body, ops, base, chunk_size=512):
            extra = sorted(set(ops)-fixed)
            addresses = sorted(set(ops)-set(map(int, old['operations'])))
            assert addresses  # New direct dependencies outside this window remain guarded or explicit missing-code stops.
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
        assert str(START) in changed
        assert all(old['operations'][at].get('codeWindowRequired') and any(lo<=int(at)<lo+len(data) for lo,data in [(START,raw)]+selected) for at in changed)
        assert new['operations'][str(START)]['guardExpectedBytes'] == '48895c2408'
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
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-compact-pool-init-layout/1', layoutSHA256=sha(out/'layout.json'),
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
        r.update(status='ACTUAL_MATCHED_CODE_BAND_AND_DECLARED_CALLBACK_PREPARED_NOT_EXECUTED',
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

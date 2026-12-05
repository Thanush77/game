#!/usr/bin/env python3
"""Prepare the reached range predicate and its observed conditional delegation entry.

The delegated callback's original behavior is not replaced with an owned result.
Its body is guarded original code; functional qualification focuses on the
actually reached pure range predicate. Unsupported dependencies remain stops.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_jsnow_constructor_batch_model as core
from prepare_jsnow_stable_indexed_layout import layout_functions
from prepare_jsnow_compact_state import BLOCK
from compare_jsnow_stable_indexed_progress import sections

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
START,LENGTH=0x12e5508,37


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();current=BASE/'gta-virtual-method-code-v1'
    parent=read(current/'receipt.json');core.verify_files(current,parent)
    assert parent['status']=='MATCHED_ORIGINAL_VIRTUAL_METHOD_PREPARED_NOT_EXECUTED'
    capacity_path=BASE/'constructor-complete-profile-qualified-v1/receipt.json'
    capacity=read(capacity_path);core.verify_files(capacity_path.parent,capacity)
    assert sha(capacity_path)==parent['extendedProfileQualificationSHA256']
    old=read(current/'prepared/manifest.json');assert sha(current/'prepared/manifest.json')==parent['manifestSHA256']
    qpath=BASE/'virtual-method-qualified-v1/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='ORIGINAL_VIRTUAL_METHOD_INTEL_BOUNDED_HANDOFFS_TLS_MODEL_AND_ROUTES_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(current/'receipt.json')
    returns=BASE/'virtual-method-return-qualified-v1/receipt.json';rq=read(returns);core.verify_files(returns.parent,rq)
    assert rq['status']=='ORIGINAL_VIRTUAL_METHOD_RETURN_FLAGS_TLS_WIDTH_ORACLES_QUALIFIED_NOT_GAMEPLAY'
    assert rq['priorQualificationSHA256']==sha(qpath)
    capture_dir=BASE/'gta-virtual-method-startup-v1';capture=read(capture_dir/'receipt.json');core.verify_files(capture_dir,capture)
    assert capture['status']=='ORIGINAL_GTA_VIRTUAL_METHOD_STARTUP_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert capture['comparison']['all29244PriorAPIRecordsCompared']
    result=capture['result'];assert result==read(capture_dir/'reentry.stdout')
    assert result['status']==6 and result['resumeAddress']=='0x1412e19ab'and result['stopTarget']=='0x1412e5508'
    assert result['terminalImageObservation']['cpuResultAndSnapshotUnchanged'] and result['postStopCodeBandCPUResultAndSnapshotUnchanged']
    analysis_path=BASE/'virtual-range-investigation-v1.json';analysis=read(analysis_path)
    assert analysis['captureReceiptSHA256']==sha(capture_dir/'receipt.json')and analysis['targetRVA']==START
    raw=bytes.fromhex(analysis['originalMethodHex']);assert len(raw)==LENGTH
    page=result['postStopCodeBand']['pages'][analysis['methodPageIndex']]
    assert page['requestAdmitted']and page['first']['readable']and page['first']==page['second']
    offset=START+0x140000000-int(page['first']['address'],16)
    assert bytes.fromhex(page['first']['hex'])[offset:offset+LENGTH]==raw
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
    old_roots=read(current/'execution-entry-roots.json');assert not {START,0x12e1bb4}&{x['rva']for x in old_roots}
    assert str(START)not in old['operations']and str(0x12e1bb4)not in old['operations']
    old_windows=read(current/'execution-windows.json')
    callback_window=next(w for w in old_windows if w['rva']<=0x12e1bb4< w['rva']+len(w['hex'])//2)
    table=next(w['window']for w in result['terminalImageObservation']['windows']if w['window']['address']=='0x141b4b1e0')
    assert table['readable']and int.from_bytes(bytes.fromhex(table['hex'])[80:88],'little')==0x1412e1bb4
    for candidate in result['postStopCodeBand']['pages']:
        if candidate['first']['address']=='0x1412e1000':
            assert candidate['requestAdmitted']and candidate['first']['readable']and candidate['first']==candidate['second']
            cb=bytes.fromhex(callback_window['hex']);begin=0x12e1bb4-callback_window['rva']
            assert cb[begin:begin+32]==bytes.fromhex(candidate['first']['hex'])[0xbb4:0xbb4+32]
            break
    else:raise AssertionError('Conditional callback paired bytes unavailable')
    assert all(max(START,w['rva'])>=min(START+LENGTH,w['rva']+len(w['hex'])//2)for w in old_windows)
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    ledger=dict(schema='jsnow.original-virtual-range-and-conditional-entry/1',priorPreparationSHA256=sha(current/'receipt.json'),
        captureSHA256=sha(capture_dir/'receipt.json'),originalInputSHA256=sha(original),rootRVA=START,
        originalMethodHex=raw.hex(),pairedMethodPage=analysis['methodPageIndex'],onlyNewCapturedBytes=LENGTH,
        callerRVA=0x12e19ab,callerVtableAddress='0x141b4b1e0',callerSlotAddress='0x141b4b2e0',
        callerSlotHex=table['hex'][512:528],conditionalDelegationRootRVA=0x12e1bb4,conditionalSlotAddress='0x141b4b230',
        conditionalSlotHex=table['hex'][160:176],conditionalRootActuallyReached=False,
        conditionalRootGuardedOriginalBodyNotStub=True,conditionalRootWholeFunctionOracle=False)
    (out/'code-provenance.json').write_text(json.dumps(ledger,indent=2)+'\n');ledger_sha=sha(out/'code-provenance.json')
    roots=old_roots+[dict(rva=at,provenanceSHA256=ledger_sha)for at in (START,0x12e1bb4)]
    windows=sorted(old_windows+[dict(rva=START,hex=raw.hex(),provenanceSHA256=ledger_sha)],key=lambda w:w['rva'])
    total=sum(len(w['hex'])//2 for w in windows)
    options=dict(backend_imports=True,partial=True,maximum_instructions=131072,large_image=True,entry_startup=True,constructor_intake_profile=True,extended_constructor_intake_profile=True,
        execution_windows=windows,execution_entry_roots=roots,execution_window_byte_limit=total)
    for name,value in (('execution-windows.json',windows),('execution-entry-roots.json',roots),('options.json',options)):
        (out/name).write_text(json.dumps(value,indent=2)+'\n')
    projection = read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
    names = ('Scripts/prepare_jsnow_virtual_range.py', 'Scripts/jsnow_unpack_low.py', 'Scripts/jsnow_unpack_high.py', 'Scripts/prepare_jsnow_stable_indexed_layout.py',
             'Scripts/prepare_jsnow_constructor_batch_aligned.py', 'Scripts/prepare_jsnow_compact_state.py',
             'Scripts/compare_jsnow_stable_indexed_progress.py')
    r = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(current/'receipt.json'),
             captureReceiptSHA256=sha(capture_dir/'receipt.json'), codeProvenanceSHA256=ledger_sha,
             actualParentInvestigationSHA256=sha(analysis_path),
             sourceSHA256={n:sha(ROOT/n) for n in names},
             activeCompilerChanged=False, instructionEmittersChanged=False, offlineInstructionExtensionInherited=True, runtimeChanged=False,
             executionBoundsChanged=False, originalGamePatched=False, liveByteGuardsRequired=True,
             onlyNewEntryRootsAdded=[START,0x12e1bb4], actualNewContinuationExecuted=False, phoneUsed=False, gameFrameProduced=False,
             parentQualificationSHA256=sha(qpath), extendedProfileQualificationSHA256=sha(capacity_path),
             capturedRootsLedgerSHA256=parent['codeProvenanceSHA256'],byteUnionUnchanged=False,
             onlyNewCapturedBytes=LENGTH,returnOracleQualificationSHA256=sha(returns),
             conditionalDelegationBodyWholeFunctionOracle=False)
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
            assert addresses and len(ops)<=131072  # New direct dependencies outside this window remain guarded or explicit missing-code stops.
            groups = prior_groups+[addresses[i:i+512]for i in range(0,len(addresses),512)]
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
        assert changed==[]
        assert new['operations'][str(START)]['guardExpectedBytes']=='4c8b4108'
        assert all(new['operations'][str(op['rva'])]['guardExpectedBytes']==op['hex']for op in analysis['instructions'])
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
        assert not changed_groups
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1', groups=state['groups']), indent=2)+'\n')
        new['offlineCompilerExtension']=old['offlineCompilerExtension']
        new['nativeStateProjection'] = dict(old['nativeStateProjection'], parentReceiptSHA256=r['previousPreparationReceiptSHA256'],
                                            inheritedByteIdenticalFunctions=True, newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-original-virtual-range-layout/1', layoutSHA256=sha(out/'layout.json'),
            basePreparationReceiptSHA256=r['previousPreparationReceiptSHA256'], oldGroupsByteIdentical=True,
            unchangedPriorGroups=unchanged, changedPriorGroups=changed_groups, newGroups=list(range(len(prior_groups),len(state['groups']))),
            outsideAppendedRangeFastPath={k:state[k] for k in ('minimum','maximum','appendedCount')})
        new['generatedSourceSHA256'] = sha(out/'prepared/PreparedProgram.c')
        new['translationUnits'] = {n:sha(out/'prepared'/n) for n in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new, indent=2)+'\n')
        for name, digest in new['binaryAssets'].items():
            dest = out/'prepared'/name; assert sha(dest) == digest
            temporary = dest.with_name(dest.name+'.clone')
            subprocess.run(['cp','-c',current/'prepared'/name,temporary], check=True); temporary.replace(dest)
        r.update(status='MATCHED_ORIGINAL_VIRTUAL_RANGE_AND_CONDITIONAL_DELEGATION_PREPARED_NOT_EXECUTED',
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

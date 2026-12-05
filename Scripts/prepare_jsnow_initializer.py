#!/usr/bin/env python3
"""Prepare four exact original initializer/helper bodies with qualified packed conversion."""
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
START,LENGTH=0xd9f92c,137


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();current=BASE/'gta-virtual-range-code-v1'
    parent=read(current/'receipt.json');core.verify_files(current,parent)
    assert parent['status']=='MATCHED_ORIGINAL_VIRTUAL_RANGE_AND_CONDITIONAL_DELEGATION_PREPARED_NOT_EXECUTED'
    capacity_path=BASE/'constructor-complete-profile-qualified-v1/receipt.json'
    capacity=read(capacity_path);core.verify_files(capacity_path.parent,capacity)
    assert sha(capacity_path)==parent['extendedProfileQualificationSHA256']
    qpath=BASE/'packed-int-float-qualified-v2/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='EXACT_PACKED_INTEGER_FLOAT_CONVERSION_MATCHES_INTEL_WITH_EXPLICIT_CONTROL_REJECTIONS_NOT_GAMEPLAY'
    old=read(current/'prepared/manifest.json');assert sha(current/'prepared/manifest.json')==parent['manifestSHA256']
    capture_dir=BASE/'gta-initializer-dependencies-startup-v1';capture=read(capture_dir/'receipt.json');core.verify_files(capture_dir,capture)
    assert capture['status']=='ORIGINAL_GTA_INITIALIZER_DEPENDENCIES_CAPTURED_SAME_STOP_NOT_GAMEPLAY'
    assert capture['comparison']['all29585PriorAPIRecordsCompared']
    analysis_path=BASE/'initializer-dependency-investigation-v1.json';analysis=read(analysis_path)
    assert analysis['captureReceiptSHA256']==sha(capture_dir/'receipt.json')
    result=capture['result'];assert result==read(capture_dir/'reentry.stdout')
    assert result['status']==10 and result['resumeAddress']==result['stopTarget']=='0x140d9f92c'
    assert len(result['apiTrace'])==29585 and all(c['handled'] for c in result['apiTrace'])
    assert result['postStopCodeBandCPUResultAndSnapshotUnchanged']
    first_path=BASE/'range-next-initializer-investigation-v1.json';first=read(first_path)
    prior_capture=BASE/'gta-virtual-range-startup-v1';prior_raw=read(prior_capture/'reentry.stdout')
    assert first['captureReceiptSHA256']==sha(prior_capture/'receipt.json')
    ranges=[];added=[]
    for fn in first['functions']:
        lo=fn['startRVA'];data=bytes.fromhex(fn['hex'])
        page=prior_raw['postStopCodeBand']['pages'][fn['pageIndex']]
        assert page['requestAdmitted']and page['first']['readable']and page['first']==page['second']
        offset=lo+0x140000000-int(page['first']['address'],16)
        assert bytes.fromhex(page['first']['hex'])[offset:offset+len(data)]==data
        ranges.append((lo,data))
        added.append(dict(captureSHA256=sha(prior_capture/'receipt.json'),pageIndex=fn['pageIndex'],paired=True,rva=lo,hex=data.hex()))
    lo=analysis['sharedHelperRVA'];data=bytes.fromhex(analysis['sharedHelperHex'])
    page=result['initializerDependenciesAtStop']['ranges'][0]
    assert page['matchedReadableCopies']and page['first']==page['second']and page['first']['readable']
    offset=lo+0x140000000-int(page['first']['address'],16)
    assert bytes.fromhex(page['first']['hex'])[offset:offset+len(data)]==data
    ranges.append((lo,data));added.append(dict(captureSHA256=sha(capture_dir/'receipt.json'),rangeIndex=0,paired=True,rva=lo,hex=data.hex()))
    assert [(lo,len(data)) for lo,data in ranges]==[(0xd9f92c,137),(0xda65a8,102),(0xda5f90,52),(0x24dee0,39)]
    assert old['operations'][str(START)].get('codeWindowRequired')and old['operations'][str(START)]['bytes']=='aa'
    raw=ranges[0][1];selected=ranges[1:]
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
    refs=[*analysis['sharedHelperCalls'],*[edge for f in first['functions']for edge in f['directCalls']]]
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    ledger = dict(schema='jsnow.original-initializer-captured-code/1',
                  priorPreparationSHA256=sha(current/'receipt.json'), captureSHA256=sha(capture_dir/'receipt.json'),
                  addedCheckedCaptures=added, originalInputSHA256=sha(original), exactOriginalFunctionBytes=True, originalReferences=refs, declaredIndirectRoots=[])
    (out/'code-provenance.json').write_text(json.dumps(ledger, indent=2)+'\n')
    ledger_sha = sha(out/'code-provenance.json')
    windows = read(current/'execution-windows.json')
    kept=[]
    for w in windows:
        low=w['rva'];high=low+len(bytes.fromhex(w['hex']))
        overlapping=[(lo,data)for lo,data in ranges if max(low,lo)<min(high,lo+len(data))]
        if overlapping:
            assert len(overlapping)==1
            lo,data=overlapping[0];assert lo<=low and high<=lo+len(data)
            assert bytes.fromhex(w['hex'])==data[low-lo:high-lo]
        else:kept.append(w)
    windows=sorted(kept+[dict(rva=lo,hex=data.hex(),provenanceSHA256=ledger_sha)for lo,data in ranges],key=lambda w:w['rva'])
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    roots = read(current/'execution-entry-roots.json')
    options = dict(backend_imports=True, partial=True, maximum_instructions=131072, large_image=True,
                   entry_startup=True, constructor_intake_profile=True, extended_constructor_intake_profile=True, execution_windows=windows,
                   execution_entry_roots=roots, execution_window_byte_limit=total)
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots), ('options.json', options)):
        (out/name).write_text(json.dumps(value, indent=2)+'\n')
    projection = read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
    names = ('Scripts/prepare_jsnow_initializer.py', 'Scripts/jsnow_packed_int_float.py', 'Scripts/jsnow_unpack_low.py', 'Scripts/jsnow_unpack_high.py', 'Scripts/prepare_jsnow_stable_indexed_layout.py',
             'Scripts/prepare_jsnow_constructor_batch_aligned.py', 'Scripts/prepare_jsnow_compact_state.py',
             'Scripts/compare_jsnow_stable_indexed_progress.py')
    r = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(current/'receipt.json'),
             captureReceiptSHA256=sha(capture_dir/'receipt.json'), codeProvenanceSHA256=ledger_sha,
             actualParentInvestigationSHA256=sha(analysis_path),
             initializerInvestigationSHA256=sha(first_path), qualifiedPackedConversionSHA256=sha(qpath),
             onlyNewCompilerInstructionBytes='0f5bc0', onlyNewCompilerInstructionAddress=0x140da65bf,
             unknownNestedCalleeStillExplicitStop=True,
             sourceSHA256={n:sha(ROOT/n) for n in names},
             activeCompilerChanged=False, instructionEmittersChanged=True, offlineInstructionExtensionInherited=True, runtimeChanged=False,
             executionBoundsChanged=False, originalGamePatched=False, liveByteGuardsRequired=True,
             onlyNewEntryRootsAdded=[], actualNewContinuationExecuted=False, phoneUsed=False, gameFrameProduced=False,
             parentQualificationSHA256=sha(qpath), extendedProfileQualificationSHA256=sha(capacity_path),
             capturedRootsLedgerSHA256=parent['codeProvenanceSHA256'])
    try:
        candidate = BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0, str(candidate)); import PrepareInstructions; import PreparePE
        from jsnow_unpack_low import install
        install(PrepareInstructions)
        from jsnow_unpack_high import install as install_high
        install_high(PrepareInstructions)
        from jsnow_packed_int_float import install as install_packed
        install_packed(PrepareInstructions,frozenset({0x140da65bf}))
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
        assert changed==[str(START)]
        assert all(old['operations'][at].get('codeWindowRequired') and any(lo<=int(at)<lo+len(data) for lo,data in [(START,raw)]+selected) for at in changed)
        assert new['operations'][str(START)]['guardExpectedBytes']=='488bc4'
        conversion=new['operations'][str(0xda65bf)]
        assert conversion['bytes']==conversion['guardExpectedBytes']=='0f5bc0'and 'special'in conversion
        assert 'precision=0' in '\n'.join(conversion['special'])
        assert new['operations'][str(0x13772a8)].get('codeWindowRequired')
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
        new['offlineCompilerExtension']=dict(source='Scripts/jsnow_packed_int_float.py',sha256=sha(ROOT/'Scripts/jsnow_packed_int_float.py'),
            scope='exact original 0f5bc0 at140da65bf only; retained MXCSR subset; no other old emitter changes',
            qualificationSHA256=sha(qpath),inheritedExtension=old['offlineCompilerExtension'])
        new['nativeStateProjection'] = dict(old['nativeStateProjection'], parentReceiptSHA256=r['previousPreparationReceiptSHA256'],
                                            inheritedByteIdenticalFunctions=True, newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-original-initializer-layout/1', layoutSHA256=sha(out/'layout.json'),
            basePreparationReceiptSHA256=r['previousPreparationReceiptSHA256'], oldGroupsByteIdentical=False,
            unchangedPriorGroups=unchanged, changedPriorGroups=changed_groups, newGroups=list(range(len(prior_groups),len(state['groups']))),
            outsideAppendedRangeFastPath={k:state[k] for k in ('minimum','maximum','appendedCount')})
        new['generatedSourceSHA256'] = sha(out/'prepared/PreparedProgram.c')
        new['translationUnits'] = {n:sha(out/'prepared'/n) for n in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new, indent=2)+'\n')
        for name, digest in new['binaryAssets'].items():
            dest = out/'prepared'/name; assert sha(dest) == digest
            temporary = dest.with_name(dest.name+'.clone')
            subprocess.run(['cp','-c',current/'prepared'/name,temporary], check=True); temporary.replace(dest)
        r.update(status='MATCHED_ORIGINAL_INITIALIZER_AND_EXACT_CONVERSION_PREPARED_NOT_EXECUTED',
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

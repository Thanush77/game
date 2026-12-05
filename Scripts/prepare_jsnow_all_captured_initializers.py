#!/usr/bin/env python3
"""Prepare all currently captured original CRT initializer entries; preserve existing bodies and native bounds."""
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
TABLE_START,TABLE_END=0x19b0ed8,0x19c0ac8


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();current=BASE/'gta-byte-flags-code-v1'
    parent=read(current/'receipt.json');core.verify_files(current,parent)
    old=read(current/'prepared/manifest.json');assert sha(current/'prepared/manifest.json')==parent['manifestSHA256']
    capture_dir=BASE/'gta-object-clear-startup-v1';capture=read(capture_dir/'receipt.json');core.verify_files(capture_dir,capture)
    earlier_dir=BASE/'gta-six-record-startup-v1';earlier=read(earlier_dir/'receipt.json');core.verify_files(earlier_dir,earlier)
    assert capture['comparison']['all27855PriorAPIRecordsCompared']
    assert capture['gameSHA256']==earlier['gameSHA256']==old['inputSHA256']
    capacity_dir=BASE/'constructor-complete-profile-qualified-v1';capacity=read(capacity_dir/'receipt.json');core.verify_files(capacity_dir,capacity)
    assert capacity['status']=='ISOLATED_EXTENDED_CONSTRUCTOR_PROFILE_DEFAULTS_AND_OVER_65536_GUARDED_OPS_QUALIFIED_NOT_NATIVE_GAMEPLAY'
    limit_path=BASE/'constructor-complete-profile-old-limit-control-v2/receipt.json';limit=read(limit_path);core.verify_files(limit_path.parent,limit)
    assert limit['status']=='OLD_65536_STATIC_LIMIT_REJECTS_THE_SAME_OVER_LIMIT_OWNED_PROGRAM'
    design_dir=BASE/'constructor-complete-profile-design-v1';design=read(design_dir/'design.json')
    assert capacity['designSHA256']==sha(design_dir/'design.json')
    assert sha(ROOT/'jsnow/Compiler/PreparePE.py')==design['activeCompilerSHA256']
    for name,digest in design['artifacts'].items():assert sha(design_dir/name)==digest
    result=capture['result'];assert result==read(capture_dir/'reentry.stdout')
    old_roots=read(current/'execution-entry-roots.json');existing={x['rva']for x in old_roots};assert len(existing)==len(old_roots)
    def pages(value):
        assert value['constructorIntakeCPUResultAndSnapshotUnchanged']
        return {int(x['window']['address'],16):bytes.fromhex(x['window']['hex'])for x in value['constructorIntakeAtStop']['windows']if x['requestAdmitted']and x['window']['readable']}
    first,second=pages(result),pages(earlier['result']);assert first==second
    windows=read(current/'execution-windows.json');new_roots=[];deferred=[]
    for address in range(0x140000000+TABLE_START,0x140000000+TABLE_END,8):
        page=address&~4095;assert page in first
        target=struct.unpack_from('<Q',first[page],address-page)[0]
        if not target or target-0x140000000 in existing:continue
        rva=target-0x140000000
        if target&~4095 not in first:
            deferred.append(dict(slotAddress=hex(address),targetRVA=rva,reason='No matched target page; not admitted'));continue
        assert str(rva)not in old['operations']
        window=next(w for w in windows if w['rva']<=rva<w['rva']+len(bytes.fromhex(w['hex'])))
        offset=rva-window['rva'];raw=bytes.fromhex(window['hex'])
        prefix=bytearray()
        while len(prefix)<min(15,len(raw)-offset):
            next_address=target+len(prefix);next_page=next_address&~4095
            if next_page not in first:break
            size=min(15-len(prefix),len(raw)-offset-len(prefix),4096-(next_address&4095))
            prefix+=first[next_page][next_address&4095:(next_address&4095)+size]
        assert prefix and raw[offset:offset+len(prefix)]==bytes(prefix)
        new_roots.append(dict(rva=rva,tableSlotAddress=hex(address),matchedRootPrefixHex=prefix.hex()))
    assert len(new_roots)==3836 and len(deferred)==1
    assert len(existing|{x['rva']for x in new_roots})==8088<=8192
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    ledger=dict(schema='jsnow.all-captured-original-initializers/1',parentPreparationSHA256=sha(current/'receipt.json'),captureReceiptSHA256=sha(capture_dir/'receipt.json'),independentEarlierCaptureSHA256=sha(earlier_dir/'receipt.json'),originalSHA256=sha(original),tableStartRVA=TABLE_START,tableEndRVA=TABLE_END,newRoots=new_roots,deferredUncapturedRoots=deferred,existingWindowsUnchanged=True,liveByteGuardsRequired=True,wholeInitializationNotEstablished=True)
    (out/'code-provenance.json').write_text(json.dumps(ledger,indent=2)+'\n');ledger_sha=sha(out/'code-provenance.json')
    roots=old_roots+[dict(rva=x['rva'],provenanceSHA256=ledger_sha)for x in new_roots]
    total=sum(len(bytes.fromhex(w['hex']))for w in windows)
    options=dict(backend_imports=True,partial=True,maximum_instructions=131072,large_image=True,entry_startup=True,constructor_intake_profile=True,extended_constructor_intake_profile=True,execution_windows=windows,execution_entry_roots=roots,execution_window_byte_limit=total)
    for name,value in [('execution-windows.json',windows),('execution-entry-roots.json',roots),('options.json',options)]:(out/name).write_text(json.dumps(value,indent=2)+'\n')
    projection = read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
    names = ('Scripts/prepare_jsnow_all_captured_initializers.py', 'Scripts/jsnow_unpack_low.py', 'Scripts/jsnow_unpack_high.py', 'Scripts/prepare_jsnow_stable_indexed_layout.py',
             'Scripts/prepare_jsnow_constructor_batch_aligned.py', 'Scripts/prepare_jsnow_compact_state.py',
             'Scripts/compare_jsnow_stable_indexed_progress.py')
    r = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(current/'receipt.json'),
             captureReceiptSHA256=sha(capture_dir/'receipt.json'), codeProvenanceSHA256=ledger_sha,
             actualParentInvestigationSHA256=sha(BASE/'constructor-root-coverage-assessment-v1.json'), extendedStaticProfileQualificationSHA256=sha(capacity_dir/'receipt.json'), oldStaticLimitControlSHA256=sha(limit_path),
             sourceSHA256={n:sha(ROOT/n) for n in names},
             activeCompilerChanged=False, instructionEmittersChanged=False, offlineInstructionExtensionInherited=True, offlineStaticIntakeCapacityExtended=True, runtimeChanged=False,
             executionBoundsChanged=False, originalGamePatched=False, liveByteGuardsRequired=True,
             onlyNewEntryRootsAdded=[x['rva']for x in new_roots], actualNewContinuationExecuted=False, phoneUsed=False, gameFrameProduced=False,
             parentQualificationSHA256=sha(BASE/'byte-flags-qualified-v1/receipt.json'))
    try:
        candidate = design_dir/'compiler-tree/jsnow/Compiler'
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
            assert addresses and len(addresses)<131072  # Only offline graph capacity changes; native limits do not.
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
        assert new['binaryAssets']==old['binaryAssets']
        assert [k for k,v in old['sourceSHA256'].items()if new['sourceSHA256'][k]!=v]==['jsnow/Compiler/PreparePE.py']
        assert new['sourceSHA256']['jsnow/Compiler/PreparePE.py']==design['candidateSHA256']
        semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
        changed = [at for at, op in old['operations'].items() if semantic(new['operations'][at]) != semantic(op)]
        assert changed==[], 'Existing instruction semantics changed during root-only expansion'
        for item in new_roots:
            op=new['operations'][str(item['rva'])]
            assert op['bytes']==op['guardExpectedBytes'] and item['matchedRootPrefixHex'].startswith(op['bytes'])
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
        new['extendedConstructorStaticProfileEvidence']=dict(designSHA256=sha(design_dir/'design.json'),qualificationSHA256=sha(capacity_dir/'receipt.json'),oldLimitControlSHA256=sha(limit_path),nativeExecutionLimitsChanged=False)
        new['nativeStateProjection'] = dict(old['nativeStateProjection'], parentReceiptSHA256=r['previousPreparationReceiptSHA256'],
                                            inheritedByteIdenticalFunctions=True, newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-captured-initializers-layout/1', layoutSHA256=sha(out/'layout.json'),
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
        r.update(status='MATCHED_REMAINING_CAPTURED_INITIALIZERS_PREPARED_NOT_EXECUTED',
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

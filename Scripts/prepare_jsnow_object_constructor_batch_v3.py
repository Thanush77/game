#!/usr/bin/env python3
"""Prepare one actually captured object constructor and its direct callee using unchanged emitters.

No native compiler, guest, phone, new instruction semantics, API or execution
root is used here. Prior supported bodies/guards and all seven extension
admission records must remain byte-identical; absent windows remain stops.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK
from prepare_jsnow_stable_indexed_layout import layout_functions
from prepare_jsnow_signed_div_memory_batch import signed_proof,conversion_proof

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
BASE_ADDRESS,PC=0x140000000,0x140a52450
PARENT=BASE/'gta-observed-array-compactor-code-v1'
PLAN=BASE/'observed-object-constructor-plan-v2'
EXTENSIONS=('offlineCompilerExtension','unsignedDiv32Extension','packedIntegerFloatSiteExtension',
    'packedDoubleIntegerExtension','memoryUnpackExtension','signedDivMemory32Extension',
    'capturedPackedIntFloatExtension')


ORIGINAL_GUARD_FORMS={0xa538d5:'488b4510',0xa538d9:'4889c1',
    0xa538dc:'e89af22800',0xa538e1:'e9474e2b00'}
GUARD_DIAGNOSIS=BASE/'object-constructor-guard-diagnosis-v2.json'


def preserve_original_guard_metadata(decoded,previous,original_reader,windows,diagnosis):
    """Keep the exact four prior ORIGINAL guard descriptions, before emission.

    Readers/windows/metadata are trusted only after the caller binds their real
    input receipts. This pure seam validates everything before returning a new
    mapping; it never mutates input on acceptance or rejection. It does not
    remove a guard or change supported instruction effects.
    """
    assert diagnosis['status']=='INCOMPLETE_CANDIDATE_IMPLICIT_ORIGINAL_GUARDS_MADE_EXPLICIT_DIAGNOSED_NOT_ADMITTED'
    assert diagnosis['count']==len(diagnosis['rows'])==4
    rows={row['rva']:row for row in diagnosis['rows']}
    assert len(rows)==4 and set(rows)==set(ORIGINAL_GUARD_FORMS)
    eligible={int(address)for address,prior in previous.items()
        if prior.get('control')!='unsupported'and 'guardExpectedBytes'not in prior
        and int(address)in decoded and 'guardExpectedBytes'in decoded[int(address)]}
    assert eligible==set(ORIGINAL_GUARD_FORMS)
    records=[]
    for rva,form in ORIGINAL_GUARD_FORMS.items():
        old,current=previous[str(rva)],decoded[rva]
        row=rows[rva]
        assert row['address']==hex(BASE_ADDRESS+rva) and row['old']==old and row['new']==current
        assert old.get('control')!='unsupported'and 'guardExpectedBytes'not in old
        assert not old.get('preparationScopeStop')
        assert set(current)==set(old)|{'guardExpectedBytes','codeWindowSHA256'}
        assert {k:v for k,v in current.items()if k not in ('guardExpectedBytes','codeWindowSHA256')}==old
        expected=bytes.fromhex(form)
        assert 0<len(expected)<=15 and old['length']==current['length']==len(expected)
        assert old['bytes']==current['bytes']==current['guardExpectedBytes']==form
        assert original_reader(rva,len(expected),5)==expected
        covering=[window for window in windows if window['rva']<=rva and
            rva+len(expected)<=window['rva']+len(bytes.fromhex(window['hex']))]
        assert len(covering)==1
        window=covering[0];data=bytes.fromhex(window['hex'])
        assert data[rva-window['rva']:rva-window['rva']+len(expected)]==expected
        assert hashlib.sha256(data).hexdigest()==current['codeWindowSHA256']
        records.append(dict(rva=rva,address=hex(BASE_ADDRESS+rva),bytes=form,
            oldMetadataSHA256=hashlib.sha256(json.dumps(old,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
            regeneratedMetadataSHA256=hashlib.sha256(json.dumps(current,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
            pairedWindowSHA256=current['codeWindowSHA256'],originalAndPairedBytesEqual=True,
            exactOldMetadataRetained=True,guardRemoved=False))
    result=dict(decoded)
    for rva in ORIGINAL_GUARD_FORMS:result[rva]=copy.deepcopy(previous[str(rva)])
    return result,records


def main():
    global PARENT,PLAN
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('output','parent','plan','qualification','conversions','structure','original'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    out,PARENT,PLAN,qp,cqp,sqp,original=[getattr(args,n).resolve() for n in
        ('output','parent','plan','qualification','conversions','structure','original')]
    for path in (out,PARENT,PLAN,qp,cqp,sqp,original):path.relative_to(BASE)
    assert PARENT==BASE/'gta-observed-array-compactor-code-v1'
    assert not out.exists(),'Fresh preparation directory required'
    plan,recipe=read(PLAN/'receipt.json'),read(PARENT/'receipt.json')
    core.verify_files(PLAN,plan);core.verify_files(PARENT,recipe)
    assert all(sha(ROOT/name)==digest for name,digest in recipe['sourceSHA256'].items())
    assert all(sha(ROOT/name)==digest for name,digest in plan['sourceSHA256'].items())
    assert plan['status']=='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED'
    assert plan['schema']=='jsnow.actual-object-constructor-plan/1' and plan['plannerVersion']==2
    assert plan['comparisonValidatedAsSerializedJSON']
    assert plan['previousPreparationReceiptSHA256']==sha(PARENT/'receipt.json')
    old=read(PARENT/'prepared/manifest.json')
    diagnosis=read(GUARD_DIAGNOSIS)
    failed_path=BASE/'gta-observed-object-constructor-code-v2'
    failed=read(failed_path/'receipt.json')
    assert failed['status']=='INCOMPLETE' and failed['failure'].startswith('AssertionError')
    assert diagnosis['oldManifestSHA256']==sha(PARENT/'prepared/manifest.json')
    assert diagnosis['incompleteManifestSHA256']==sha(failed_path/'prepared/manifest.json')
    assert failed['artifactSHA256']['prepared/manifest.json']==diagnosis['incompleteManifestSHA256']
    assert sha(PARENT/'prepared/manifest.json')==plan['manifestSHA256']==recipe['manifestSHA256']
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert plan['rootListUnchanged'] and not plan['newRoots'] and not plan['discoveryPerformed']
    assert plan['decoderInvoked'] and plan['decoderUsedOnlyForBoundedCapturedLayout']
    assert plan['selectedCapturedPages']==2 and plan['newCapturedBytes']==8192
    assert plan['parentLeafOnlyQualification'] and not plan['wholeParentRoutineEquivalenceClaimed']
    assert all(sha(ROOT/name)==digest for name,digest in plan['evidenceSHA256'].items())
    windows=read(PLAN/'execution-windows.json');roots=read(PLAN/'execution-entry-roots.json')
    assert sha(PLAN/'execution-windows.json')==plan['windowsSHA256']
    assert roots==old['executionEntryRoots']==read(PARENT/'execution-entry-roots.json')
    assert sha(PLAN/'execution-entry-roots.json')==plan['rootListSHA256']
    prior_windows=read(PARENT/'execution-windows.json')
    from plan_jsnow_captured_frontiers import union_sources
    from jsnow_post_stop_requests import _captured
    old_spans=[(w['rva'],bytes.fromhex(w['hex']))for w in prior_windows]
    spans=[(w['rva'],bytes.fromhex(w['hex']))for w in windows]
    new_pages=[]
    for page_rva in (0xa52000,0xa53000):
        page=_captured([(at,data,'/planned-window')for at,data in spans],page_rva,4096)
        assert len(page)==4096
        assert not any(at<page_rva+4096 and page_rva<at+len(data)for at,data in old_spans)
        new_pages.append((page_rva,page))
    assert union_sources(spans)==union_sources(old_spans+new_pages)
    assert len(windows)<=512 and sum(len(bytes.fromhex(w['hex']))for w in windows)<=2097152
    from jsnow_post_stop_requests import DECODER
    assert sha(original)==old['inputSHA256']==plan['originalInputSHA256']
    assert sha(DECODER)==old['decoderSHA256']==plan['decoderSHA256']
    qualification,conversions,structure=read(qp),read(cqp),read(sqp)
    for path,proof in ((qp,qualification),(cqp,conversions),(sqp,structure)):core.verify_files(path.parent,proof)
    signed_proof(qualification,qp);conversion_proof(conversions,cqp)
    assert sha(qp)==plan['qualificationSHA256']==recipe['emitterQualificationSHA256']==old['signedDivMemory32Extension']['qualificationSHA256']
    assert sha(cqp)==plan['capturedConversionQualificationSHA256']==recipe['capturedConversionQualificationSHA256']==old['capturedPackedIntFloatExtension']['qualificationSHA256']
    assert sha(sqp)==plan['structuralQualificationSHA256']
    assert structure['status']=='BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert structure['preparationReceiptSHA256']==sha(PARENT/'receipt.json')
    ledger=read(PLAN/'code-provenance.json')
    assert ledger['schema']=='jsnow.actual-object-constructor-capture/1'
    assert ledger['actualStop']==ledger['objectConstructorAddress']==plan['objectConstructorAddress']==hex(PC)
    assert ledger['objectConstructorBytes']==plan['objectConstructorBytes']=='48895c2408'
    assert ledger['capturedBodyInstructions']==plan['capturedBodyInstructions']==30
    assert ledger['capturedBodyBytes']==plan['capturedBodyBytes']==104
    assert ledger['capturedBodyEnd']==plan['capturedBodyEnd']=='return'
    assert ledger['directCalleeAddress']==plan['directCalleeAddress']=='0x140a53224'
    assert ledger['capturedCalleeInstructions']==plan['capturedCalleeInstructions']==38
    assert ledger['capturedCalleeBytes']==plan['capturedCalleeBytes']==137
    assert ledger['capturedCalleeEnd']==plan['capturedCalleeEnd']=='return'
    assert ledger['maximumObjectAccessEndOffsetExclusive']==plan['maximumObjectAccessEndOffsetExclusive']==0x66
    assert len(ledger['memoryAccessCandidates'])==29
    assert {tag:sum(row['body']==tag for row in ledger['memoryAccessCandidates'])for tag in ('constructor','direct-callee')}=={'constructor':18,'direct-callee':11}
    assert ledger['runtimePermittedReadsAndWritesRequired'] and plan['runtimePermittedReadsAndWritesRequired']
    assert ledger['observedObjectFields']==plan['observedObjectFields']
    assert ledger['unobservedDependencies']==plan['unobservedDependencies']
    assert ledger['requiredDependencyStops']==plan['requiredDependencyStops']
    assert ledger['missingDependencyValuesInferred'] is False and plan['missingDependencyValuesInferred'] is False
    assert ledger['callerReturnCorroborated'] and not ledger['callerReturnInferred']
    assert ledger['actualCallerReturn']=='0x1405c5ee2' and ledger['callerReturnStackOffset']==0
    caller=ledger['guardedCaller']
    assert caller['address']=='0x1405c5edd' and caller['bytes']=='e86ec54800'
    assert caller['target']==hex(PC) and caller['returnAddress']=='0x1405c5ee2'
    assert ledger['retainedPrefixRecordsCompared']==plan['retainedPrefixRecordsCompared']==35459
    assert ledger['apiDispatchDelta']==plan['apiDispatchDelta']==7
    assert ledger['inheritedExtensions']=={name:old[name]for name in EXTENSIONS}
    assert len(ledger['instructions'])==68 and ledger['instructions'][0]['address']==hex(PC)
    assert all(row['decoded']['allowed']or row['bytes']in ('f30f104b10','0f2f0d2f1cf700')for row in ledger['instructions'])
    assert all(not row['provenReached']for row in ledger['instructions'][1:])
    assert ledger['instructions'][0]['provenReached']
    for tag,count,size in (('constructor',30,104),('direct-callee',38,137)):
        rows=[row for row in ledger['instructions']if row['body']==tag]
        assert len(rows)==count and sum(row['decoded']['length']for row in rows)==size
        assert rows[-1]['bytes']=='c3'
    capture=Path(plan['capturePath']).resolve();capture.relative_to(BASE)
    assert capture==BASE/'gta-array-compactor-startup-v1'
    assert all(out!=protected and protected not in out.parents for protected in
        (PARENT,PLAN,qp.parent,cqp.parent,sqp.parent,capture,BASE/'registry-runtime-v2'))
    actual=read(capture/'receipt.json');core.verify_files(capture,actual)
    assert actual['stage']=='complete' and 'OBSERVED_NOT_GAMEPLAY'in actual['status']
    assert sha(capture/'receipt.json')==plan['captureReceiptSHA256']
    assert actual['preparedReceiptSHA256']==sha(PARENT/'receipt.json') and actual['manifestSHA256']==recipe['manifestSHA256']
    raw=actual['result'];assert raw==read(capture/'reentry.stdout')
    assert raw['status']==10 and raw['stopAddress']==raw['resumeAddress']==hex(PC) and raw['stopTarget']==hex(PC)
    assert not raw['interpreterInstructions'] and not raw['apiTraceTruncated'] and len(raw['apiTrace'])==35459
    assert actual['apiDispatchDelta']==7 and actual['comparison']['allPriorAPIRecordsCompared']
    reached=old['operations'][str(PC-BASE_ADDRESS)]
    assert reached['control']=='unsupported' and reached['codeWindowRequired'] and reached['bytes']=='56'
    assert reached['length']==1 and 'guardExpectedBytes'not in reached and not reached.get('preparationScopeStop')
    # Replacing a missing-window placeholder is not refreshing an old supported
    # instruction or admitting a previously unsupported new encoding.
    names=set(recipe['sourceSHA256'])|{
        'Scripts/prepare_jsnow_object_constructor_batch_v3.py','Scripts/plan_jsnow_stopped_object_constructor_v2.py',
        'Scripts/prepare_jsnow_signed_div_memory_batch.py','Scripts/jsnow_atomic_source_rewrite.py',
        'Scripts/jsnow_inherited_preparation_scope.py','Scripts/jsnow_preparation_scope.py',
        'Scripts/prepare_jsnow_stable_indexed_layout.py','Scripts/prepare_jsnow_compact_state.py',
        'Scripts/compare_jsnow_stable_indexed_progress.py','Scripts/check_jsnow_constructor_batch_model.py',
        'jsnow/Compiler/PartitionPrepared.py','jsnow/Compiler/PreparedUnits.py'}
    names.update(plan['sourceSHA256'])
    names=tuple(sorted(names))
    report=dict(status='INCOMPLETE',planningReceiptSHA256=sha(PLAN/'receipt.json'),planningPath=str(PLAN),
        preparationParentPath=str(PARENT),originalInputPath=str(original),previousPreparationReceiptSHA256=sha(PARENT/'receipt.json'),
        captureReceiptSHA256=plan['captureReceiptSHA256'],parentQualificationSHA256=sha(qp),
        emitterQualificationPath=str(qp),emitterQualificationSHA256=sha(qp),
        capturedConversionQualificationPath=str(cqp),capturedConversionQualificationSHA256=sha(cqp),
        parentStructuralQualificationPath=str(sqp),parentStructuralQualificationSHA256=sha(sqp),
        sourceSHA256={name:sha(ROOT/name)for name in names},originalGamePatched=False,runtimeChanged=False,
        guardRepresentationDiagnosisPath=str(GUARD_DIAGNOSIS),guardRepresentationDiagnosisSHA256=sha(GUARD_DIAGNOSIS),
        evidenceSHA256={str(path.relative_to(ROOT)):sha(path)for path in (GUARD_DIAGNOSIS,failed_path/'receipt.json',failed_path/'prepared/manifest.json')},
        exactPriorOriginalGuardsPreservedBeforeEmission=True,
        instructionEmittersChanged=False,entryRootsChanged=False,emitterScopesChanged=False,exactExistingEmitterNewAddressOnly=False,
        specificCapturedObjectConstructorOnly=True,allInheritedExtensionsByteIdentical=True,executionBoundsChanged=False,
        staticInstructionCeilingUnchanged=131072,liveByteAndExecuteGuardsRequired=True,
        actualNewContinuationExecuted=False,newBodiesIndependentlyQualified=False,wholeCallerBehaviorQualified=False,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    report['minimumWorkingFreeBytes']=3_000_000_000
    report['workingFreeBytesAtPreflight']=shutil.disk_usage(ROOT).free
    assert report['workingFreeBytesAtPreflight']>=report['minimumWorkingFreeBytes'],'Reserve at least3GB before regeneration'
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir()
    options=read(PARENT/'options.json')
    assert options['maximum_instructions']==old['maximumStaticInstructions']==131072
    assert options['execution_entry_roots']==roots
    options['execution_windows']=windows
    options['execution_window_byte_limit']=sum(len(bytes.fromhex(w['hex']))for w in windows)
    for name in ('execution-windows.json','execution-entry-roots.json','code-provenance.json'):
        subprocess.run(['cp','-pc',PLAN/name,out/name],check=True)
    (out/'options.json').write_text(json.dumps(options,indent=2)+'\n')
    state = {}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:
        log.write('\nJSNOW CURRENT CAPTURED FRONTIERS sole offline preparation lane '+out.name+'\n')
    try:
        compiler = BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0, str(compiler))
        import PreparePE
        import PrepareInstructions as pi
        assert sha(compiler/'PreparePE.py') == old['sourceSHA256']['jsnow/Compiler/PreparePE.py']
        for name in ('jsnow/Compiler/PartitionPrepared.py','jsnow/Compiler/PreparedUnits.py'):
            assert sha(ROOT/name) == old['sourceSHA256'][name]
        from jsnow_unpack_low import install
        from jsnow_unpack_high import install as install_high
        from jsnow_packed_int_float import install as install_int_float
        from jsnow_packed_float_int import install as install_float_int
        install(pi)
        install_high(pi)
        install_int_float(pi, frozenset(old['packedIntegerFloatSiteExtension']['admittedAddresses']))
        install_float_int(pi, frozenset(old['offlineCompilerExtension']['admittedAddresses']))
        from jsnow_packed_double_int import install as install_double
        install_double(pi, frozenset(old['packedDoubleIntegerExtension']['admittedAddresses']))
        from jsnow_unpack_memory import install as install_memory_unpack
        install_memory_unpack(pi, frozenset(old['memoryUnpackExtension']['admittedAddresses']))
        from jsnow_packed_int_float_destinations import install as install_captured
        install_captured(pi,frozenset(old['capturedPackedIntFloatExtension']['admittedAddresses']))
        from jsnow_unsigned_div32 import install as install_div32
        previous_special = install_div32(pi, old['unsignedDiv32Extension']['admittedAddresses'])
        assert PreparePE.special_instruction is previous_special
        from jsnow_signed_div_memory32 import install as install_signed_div
        install_signed_div(pi,frozenset(old['signedDivMemory32Extension']['admittedAddresses']))
        PreparePE.special_instruction = pi.special_instruction
        original_decode=PreparePE.decode_program
        from jsnow_inherited_preparation_scope import restore
        def preserve_scope(*args,**kwargs):
            decoded=original_decode(*args,**kwargs)
            restored,inherited=restore(decoded,old['operations'])
            assert len(inherited)==10
            state['inheritedExplicitStops']=inherited
            restored,guard_records=preserve_original_guard_metadata(restored,old['operations'],args[0].read,windows,diagnosis)
            state['originalGuardRepresentationsRetained']=guard_records
            return restored
        PreparePE.decode_program=preserve_scope
        fixed = set(map(int, read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json')['operations']))
        old_groups = read(PARENT/'layout.json')['groups']

        def partition(body, operations, base, chunk_size=512):
            extra = sorted(set(operations)-fixed)
            added = sorted(set(operations)-set(map(int, old['operations'])))
            assert set(map(int, old['operations'])) <= set(operations)
            groups = old_groups+[added[i:i+512] for i in range(0,len(added),512)]
            p, units, _ = layout_functions(groups)
            result, count = p(body, operations, base, chunk_size)
            lo, hi = min(extra)+base, max(extra)+base
            key = '        switch(jn_prepared_target_groups[low]) {'
            replacement = (f'        size_t group;\n        if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;\n'
                f'        else if(cpu->ip<UINT64_C({lo}))group=low/512;\n'
                '        else group=jn_prepared_target_groups[low];\n        switch(group) {')
            assert result.count(key) == 1
            index = result.index(key)
            result[index:index+1] = replacement.splitlines()
            owners = {a:g for g, addresses in enumerate(groups) for a in addresses}
            for index, address in enumerate(sorted(operations)):
                assert ((index-len(extra))//512 if address+base>hi else index//512 if address+base<lo else owners[address]) == owners[address]
            state.update(groups=groups, units=units, minimum=lo, maximum=hi,
                         appendedCount=len(extra), newOperationRVAs=added)
            return result, count

        PreparePE.partition_dispatch = partition
        PreparePE.translation_units = lambda *a, **kw:state['units'](*a, **kw)
        # The production entrypoint recomputes the original graph before
        # overlaying captured windows. Do not supply old addresses as a substitute.
        new = PreparePE.prepare(original, DECODER, out/'prepared', **options)
        new['operations'] = {str(k):v for k,v in new['operations'].items()}
        assert new['sourceSHA256'] == old['sourceSHA256'] and new['binaryAssets'] == old['binaryAssets']
        # Reuse the byte-identical immutable images immediately, before large
        # source rewriting. The original input/game file is never replaced.
        report['earlyClonedBinaryAssets']=[]
        for name,digest in new['binaryAssets'].items():
            path=out/'prepared'/name
            assert sha(path)==digest==sha(PARENT/'prepared'/name)
            temp=path.with_name(path.name+'.clone')
            subprocess.run(['cp','-pc',PARENT/'prepared'/name,temp],check=True)
            temp.replace(path)
            report['earlyClonedBinaryAssets'].append(name)
        assert new['executionEntryRoots'] == old['executionEntryRoots']
        assert new['maximumStaticInstructions'] == 131072
        from plan_jsnow_captured_frontiers import validate_windows, production_pe_type
        pe = production_pe_type()(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
        spans = [(w['rva'],bytes.fromhex(w['hex'])) for w in windows]
        validate_windows(pe, spans, old['operations'], windows, plan['provenanceSHA256'])
        changed, made_explicit, hashes_only = [], [], []
        for address, op in old['operations'].items():
            current = new['operations'][address]
            if op.get('control') == 'unsupported':
                semantic = lambda value:{k:v for k,v in value.items() if k != 'codeWindowSHA256'}
                if semantic(op) != semantic(current):
                    assert op.get('codeWindowRequired') or op.get('codeWindowBoundary'), address
                    assert current.get('guardExpectedBytes') == current['bytes'] and 'codeWindowSHA256' in current
                    changed.append(int(address))
                continue
            if 'guardExpectedBytes' not in op and 'guardExpectedBytes' in current:
                assert current['guardExpectedBytes'] == current['bytes'] == op['bytes']
                assert pe.read(int(address),op['length'],5).hex() == op['bytes']
                made_explicit.append(int(address))
            else:
                assert op.get('guardExpectedBytes') == current.get('guardExpectedBytes'), address
            strip = lambda value:{k:v for k,v in value.items() if k not in ('codeWindowSHA256','guardExpectedBytes')}
            assert strip(op) == strip(current), address
            if op != current and int(address) not in made_explicit:
                hashes_only.append(int(address))
        # This narrow successor must not rewrite any prior supported guard.
        assert made_explicit==[]
        reached=new['operations'][str(PC-BASE_ADDRESS)]
        assert reached['bytes']==reached['guardExpectedBytes']=='48895c2408' and reached.get('control')!='unsupported'
        for row in ledger['instructions']:
            at=int(row['address'],16);operation=new['operations'][str(at-BASE_ADDRESS)]
            assert operation['bytes']==operation['guardExpectedBytes']==row['bytes']
            assert operation.get('control')!='unsupported'
        missing_callee=new['operations'][str(0x1091658)]
        assert missing_callee.get('control')=='unsupported' and missing_callee.get('codeWindowRequired')
        assert not missing_callee.get('special') and not missing_callee['successors']
        # Every changed or newly discovered instruction must have its entire
        # expected byte span in one captured window. Unknown edges stay stops.
        for address in set(state['newOperationRVAs'])|set(changed):
            op = new['operations'][str(address)]
            if op.get('codeWindowRequired'):
                assert op['control'] == 'unsupported' and not op['successors']
                continue
            expected = bytes.fromhex(op['guardExpectedBytes'])
            covering = [w for w in windows if w['rva'] <= address and address+len(expected) <= w['rva']+len(bytes.fromhex(w['hex']))]
            assert len(covering) == 1
            w = covering[0]
            assert bytes.fromhex(w['hex'])[address-w['rva']:address-w['rva']+len(expected)] == expected
            assert op['codeWindowSHA256'] == hashlib.sha256(bytes.fromhex(w['hex'])).hexdigest()
        projection = read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
        baseline = core.functions((Path(projection['projectionParentPath'])/'prepared/PreparedProgram.c').read_text())
        previous_functions = core.functions((PARENT/'prepared/PreparedProgram.c').read_text())
        inherited = {v['function'] for v in projection['projectionFunctions']}
        seen = set()

        def preserve(match):
            name = match[1]
            if name in previous_functions:
                if match[0] != previous_functions[name]:
                    assert name in inherited and match[0] == baseline[name], name
                seen.add(name)
                return previous_functions[name]
            return match[0]

        from jsnow_atomic_source_rewrite import replace_regions
        report['sourceFilesAtomicallyRewritten']=0;report['unchangedSourceFilesNotRewritten']=0
        for path in [out/'prepared/PreparedProgram.c', *(out/'prepared').glob('PreparedGroup-*.c')]:
            text=path.read_text();patches=[]
            for match in BLOCK.finditer(text):
                replacement=preserve(match)
                if replacement!=match[0]:patches.append((match.start(),match.end(),replacement))
            if replace_regions(path,text,patches):report['sourceFilesAtomicallyRewritten']+=1
            else:report['unchangedSourceFilesNotRewritten']+=1
            del text,patches
        assert seen == set(previous_functions)
        unchanged_groups, changed_groups = [], []
        for g in range(len(old_groups)):
            prior_path, current_path = PARENT/'prepared'/f'PreparedGroup-{g}.c', out/'prepared'/f'PreparedGroup-{g}.c'
            if sha(prior_path) == sha(current_path):
                unchanged_groups.append(g)
            else:
                left, right = sections(prior_path.read_text()), sections(current_path.read_text())
                assert set(left) == set(right) == set(old_groups[g])
                changed_groups.append(g)
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1',groups=state['groups']),indent=2)+'\n')
        new['offlineCompilerExtension'] = old['offlineCompilerExtension']
        new['unsignedDiv32Extension'] = old['unsignedDiv32Extension']
        new['offlinePreparationScope']=dict(schema='jsnow.inherited-stops-candidate-batch/1',
            inheritedExplicitStops=state['inheritedExplicitStops'],
            parentReceiptSHA256=report['previousPreparationReceiptSHA256'],
            newlyDiscoveredBodiesQualified=False)
        new['nativeStateProjection'] = dict(old['nativeStateProjection'],parentReceiptSHA256=report['previousPreparationReceiptSHA256'],inheritedByteIdenticalFunctions=True)
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-captured-frontier-layout/1',
            layoutSHA256=sha(out/'layout.json'),basePreparationReceiptSHA256=report['previousPreparationReceiptSHA256'],
            oldGroupMembershipUnchanged=True,unchangedPriorGroups=unchanged_groups,changedPriorGroups=changed_groups,
            newGroups=list(range(len(old_groups),len(state['groups']))),
            outsideAppendedRangeFastPath={k:state[k] for k in ('minimum','maximum','appendedCount')})
        for name in EXTENSIONS:
            new[name]=old[name]
        assert all(new[name]==old[name] for name in EXTENSIONS)
        new['generatedSourceSHA256'] = sha(out/'prepared/PreparedProgram.c')
        new['translationUnits'] = {n:sha(out/'prepared'/n) for n in new['translationUnits']}
        manifest_path=out/'prepared/manifest.json';manifest_temp=manifest_path.with_name('manifest.rewrite.json')
        try:
            with manifest_temp.open('x')as stream:
                json.dump(new,stream,indent=2);stream.write('\n')
            os.replace(manifest_temp,manifest_path)
        finally:
            if manifest_temp.exists():manifest_temp.unlink()
        for name,digest in {**new['binaryAssets'],**{n:d for n,d in new['translationUnits'].items() if old['translationUnits'].get(n)==d}}.items():
            path = out/'prepared'/name
            assert sha(path) == digest
            temp = path.with_name(path.name+'.clone')
            subprocess.run(['cp','-pc',PARENT/'prepared'/name,temp],check=True)
            temp.replace(path)
        assert all(sha(ROOT/n) == d for n,d in report['sourceSHA256'].items())
        assert all(sha(ROOT/n)==d for n,d in report['evidenceSHA256'].items())
        assert all(sha(ROOT/n)==d for n,d in plan['evidenceSHA256'].items())
        report.update(status='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),preparedInstructions=new['reachableInstructions'],
            windows=len(windows),capturedBytes=new['executionWindowByteLimit'],
            replacedCoverageStops=changed,
            admittedExistingUnsupportedStops=[],newOperationRVAs=state['newOperationRVAs'],
            priorOriginalGuardsMadeExplicit=made_explicit,priorChangesOnlyWindowDigest=hashes_only,
            originalGuardRepresentationsRetained=state['originalGuardRepresentationsRetained'],
            changedPriorGroups=changed_groups,unchangedPriorGroups=unchanged_groups,
            newGroups=list(range(len(old_groups),len(state['groups']))),
            graphGrowthKnown=True,addedOperations=len(state['newOperationRVAs']),
            inheritedExplicitStops=state['inheritedExplicitStops'],
            allPriorScalarBodiesByteIdentical=True,originalGraphRecomputedByProductionDecoder=True,
            capturedObjectConstructorInstructions=30,capturedObjectConstructorBytes=104,
            capturedDirectCalleeInstructions=38,capturedDirectCalleeBytes=137,
            inheritedExtensionMetadata={name:new[name]for name in EXTENSIONS},
            unobservedDependencies=ledger['unobservedDependencies'],requiredDependencyStops=ledger['requiredDependencyStops'],
            missingDependencyValuesInferred=False,existingCheckedFPDataReadUnchanged=True,
            unsupportedInstructions=new['unsupportedInstructions'])
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW CURRENT CAPTURED FRONTIERS DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report[k] for k in ('status','preparedInstructions','addedOperations','windows','changedPriorGroups')}))


if __name__ == '__main__':
    main()

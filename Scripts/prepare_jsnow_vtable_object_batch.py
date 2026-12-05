#!/usr/bin/env python3
"""Prepare one exact captured vtable-object body under a separately qualified offline window profile.

All prior windows, instruction effects, roots and return tokens are preserved.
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

sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK
from prepare_jsnow_stable_indexed_layout import layout_functions
from prepare_jsnow_signed_div_memory_batch import signed_proof,conversion_proof
from prepare_jsnow_object_constructor_batch_v3 import preserve_original_guard_metadata,GUARD_DIAGNOSIS,ORIGINAL_GUARD_FORMS
from plan_jsnow_stopped_vtable_object import inherited_transfer,sqrt_proof,window_profile,validate_windows,PROFILE_METADATA,PROFILE_SOURCE,CAPACITY_SOURCE,ALL_EXTENSIONS,FORMS,ORIGINAL_CONTEXT,ORIGINAL_CAPTURE,SQRT_SOURCE
from jsnow_declared_ret_transfer import install as install_transfer

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
BASE_ADDRESS,PC=0x140000000,0x140bc48a0
PARENT=BASE/'gta-observed-scalar-object-code-v1'
PLAN=BASE/'observed-vtable-object-plan-v1'


def main():
    global PARENT,PLAN
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('output','parent','plan','qualification','conversions','structure','transfer-qualification','sqrt-qualification','window-profile-proof','original'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    out,PARENT,PLAN,qp,cqp,sqp,tqp,fqp,wqp,original=[getattr(args,n).resolve() for n in
        ('output','parent','plan','qualification','conversions','structure','transfer_qualification','sqrt_qualification','window_profile_proof','original')]
    for path in (out,PARENT,PLAN,qp,cqp,sqp,tqp,fqp,wqp,original):path.relative_to(BASE)
    assert PARENT==BASE/'gta-observed-scalar-object-code-v1' and out.parent==BASE and not out.exists()
    plan,recipe=read(PLAN/'receipt.json'),read(PARENT/'receipt.json')
    core.verify_files(PLAN,plan);core.verify_files(PARENT,recipe)
    for record in (recipe,plan):
        assert all(sha(ROOT/name)==value for name,value in record['sourceSHA256'].items())
    assert all(sha(ROOT/name)==value for name,value in plan['evidenceSHA256'].items())
    assert plan['status']=='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED'
    assert plan['schema']=='jsnow.actual-vtable-object-plan/1' and plan['comparisonValidatedAsSerializedJSON']
    assert plan['previousPreparationReceiptSHA256']==sha(PARENT/'receipt.json')
    old=read(PARENT/'prepared/manifest.json')
    assert sha(PARENT/'prepared/manifest.json')==plan['manifestSHA256']==recipe['manifestSHA256']
    assert recipe['specificCapturedScalarObjectOnly'] and recipe['exactPriorOriginalGuardsPreservedBeforeEmission']
    assert len(recipe['originalGuardRepresentationsRetained'])==4
    diagnosis=read(GUARD_DIAGNOSIS)
    assert all(old['operations'][str(row['rva'])]==row['old'] for row in diagnosis['rows'])
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert plan['rootListUnchanged'] and not plan['newRoots'] and not plan['discoveryPerformed']
    assert plan['decoderInvoked'] and plan['decoderUsedOnlyForBoundedCapturedLayout']
    assert plan['selectedCapturedPages']==1 and plan['newCapturedBytes']==26 and plan['priorWindowsByteIdentical'] and not plan['windowsByteIdentical']
    assert plan['parentLeafOnlyQualification'] and not plan['wholeParentRoutineEquivalenceClaimed']
    windows=read(PLAN/'execution-windows.json');roots=read(PLAN/'execution-entry-roots.json')
    assert sha(PLAN/'execution-windows.json')==plan['windowsSHA256']
    assert roots==old['executionEntryRoots']==read(PARENT/'execution-entry-roots.json')
    assert sha(PLAN/'execution-entry-roots.json')==plan['rootListSHA256']
    prior_windows=read(PARENT/'execution-windows.json')
    from plan_jsnow_captured_frontiers import union_sources
    from jsnow_post_stop_requests import _captured,DECODER
    old_spans=[(w['rva'],bytes.fromhex(w['hex']))for w in prior_windows]
    spans=[(w['rva'],bytes.fromhex(w['hex']))for w in windows]
    assert len(prior_windows)==513 and len(windows)==514
    assert [w for w in windows if w['rva']!=PC-BASE_ADDRESS]==prior_windows
    assert [w for w in windows if w['rva']==PC-BASE_ADDRESS]==[dict(rva=PC-BASE_ADDRESS,hex=''.join(FORMS),provenanceSHA256=plan['provenanceSHA256'])]
    assert len(windows)==514 and sum(len(bytes.fromhex(w['hex']))for w in windows)<=2097152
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
    assert ledger['schema']=='jsnow.actual-vtable-object-capture/1'
    assert ledger['actualStop']==ledger['vtableObjectAddress']==plan['vtableObjectAddress']==hex(PC)
    assert ledger['vtableObjectBytes']==''.join(FORMS)
    assert ledger['capturedBodyInstructions']==plan['capturedBodyInstructions']==8
    assert ledger['capturedBodyBytes']==plan['capturedBodyBytes']==26 and ledger['capturedBodyEnd']=='return'
    assert ledger['retainedPrefixRecordsCompared']==plan['retainedPrefixRecordsCompared']==36719
    assert ledger['apiDispatchDelta']==plan['apiDispatchDelta']==139
    assert ledger['inheritedExtensions']=={name:old[name]for name in ALL_EXTENSIONS}
    assert [row['bytes']for row in ledger['instructions']]==list(FORMS)
    assert ledger['instructions'][0]['provenReached'] and all(not row['provenReached']for row in ledger['instructions'][1:])
    assert all(not row['instructionEffectsProvenExecuted'] for row in ledger['instructions'])
    assert len(ALL_EXTENSIONS)==9
    assert ledger['priorWindowsByteIdentical'] and ledger['ordinaryReturnCatalogByteIdentical']
    capture=Path(plan['capturePath']).resolve();capture.relative_to(BASE)
    assert capture==BASE/'gta-scalar-object-startup-v2'
    assert all(out!=protected and protected not in out.parents for protected in
        (PARENT,PLAN,qp.parent,cqp.parent,sqp.parent,tqp.parent,fqp.parent,wqp.parent,capture,ORIGINAL_CONTEXT,ORIGINAL_CAPTURE,BASE/'registry-runtime-v2'))
    actual=read(capture/'receipt.json');core.verify_files(capture,actual)
    assert actual['stage']=='complete' and actual['status']=='BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
    assert sha(capture/'receipt.json')==plan['captureReceiptSHA256']
    assert actual['preparedReceiptSHA256']==sha(PARENT/'receipt.json') and actual['manifestSHA256']==recipe['manifestSHA256']
    raw=actual['result'];assert raw==read(capture/'reentry.stdout')
    assert raw['status']==10 and raw['stopAddress']==raw['resumeAddress']==raw['stopTarget']==hex(PC)
    assert not raw['interpreterInstructions'] and not raw['apiTraceTruncated'] and len(raw['apiTrace'])==36719
    assert actual['apiDispatchDelta']==139 and actual['comparison']['priorAPIRecordsCompared']==36580
    binding=inherited_transfer(old,recipe,tqp)
    assert binding==plan['declaredReturnBinding']==ledger['declaredReturnBinding']
    assert sha(tqp)==plan['declaredReturnQualificationSHA256']==ledger['declaredReturnQualificationSHA256']
    sqrt=read(fqp);sqrt_proof(sqrt,fqp)
    assert sha(fqp)==plan['sqrtQualificationSHA256'] and Path(plan['sqrtQualificationPath']).resolve()==fqp
    reached=old['operations'][str(PC-BASE_ADDRESS)]
    assert reached==ledger['oldUnsupportedPlaceholder'] and reached['control']=='unsupported'
    assert reached==dict(opcode=0,kind=0,length=1,bytes='c6',control='unsupported',successors=[],codeWindowRequired=True)
    profile=read(wqp);compiler_tree=window_profile(profile,wqp,old)
    assert sha(wqp)==plan['windowProfileProofSHA256'] and Path(plan['windowProfileProofPath']).resolve()==wqp
    assert Path(plan['compilerTree']).resolve()==compiler_tree
    names=set(recipe['sourceSHA256'])|set(plan['sourceSHA256'])|{
        'Scripts/prepare_jsnow_vtable_object_batch.py','Scripts/plan_jsnow_stopped_vtable_object.py',
        'Scripts/prepare_jsnow_object_constructor_batch_v3.py','Scripts/jsnow_atomic_source_rewrite.py',
        'Scripts/jsnow_inherited_preparation_scope.py','Scripts/jsnow_preparation_scope.py',
        'Scripts/prepare_jsnow_stable_indexed_layout.py','Scripts/prepare_jsnow_compact_state.py',
        'Scripts/compare_jsnow_stable_indexed_progress.py','Scripts/check_jsnow_constructor_batch_model.py',
        'jsnow/Compiler/PartitionPrepared.py','jsnow/Compiler/PreparedUnits.py','Scripts/jsnow_declared_ret_transfer.py',
        SQRT_SOURCE,'Scripts/check_jsnow_packed_sqrt.py',PROFILE_SOURCE,CAPACITY_SOURCE}
    report=dict(status='INCOMPLETE',planningReceiptSHA256=sha(PLAN/'receipt.json'),planningPath=str(PLAN),
        preparationParentPath=str(PARENT),originalInputPath=str(original),previousPreparationReceiptSHA256=sha(PARENT/'receipt.json'),
        captureReceiptSHA256=plan['captureReceiptSHA256'],parentQualificationSHA256=sha(qp),
        emitterQualificationPath=str(qp),emitterQualificationSHA256=sha(qp),
        capturedConversionQualificationPath=str(cqp),capturedConversionQualificationSHA256=sha(cqp),
        declaredReturnQualificationPath=str(tqp),declaredReturnQualificationSHA256=sha(tqp),declaredReturnBinding=binding,
        originalDeclaredReturnContext=plan['originalDeclaredReturnContext'],originalDeclaredReturnCapture=plan['originalDeclaredReturnCapture'],
        inheritedReturnPolicyEvidenceRemainsHistorical=True,sqrtQualificationPath=str(fqp),sqrtQualificationSHA256=sha(fqp),
        windowProfileProofPath=str(wqp),windowProfileProofSHA256=sha(wqp),compilerTree=str(compiler_tree),
        parentStructuralQualificationPath=str(sqp),parentStructuralQualificationSHA256=sha(sqp),
        sourceSHA256={name:sha(ROOT/name)for name in sorted(names)},originalGamePatched=False,runtimeChanged=False,
        evidenceSHA256={str(path.relative_to(ROOT)):sha(path)for path in (GUARD_DIAGNOSIS,tqp,fqp,wqp,capture/'receipt.json',capture/'reentry.stdout')},
        guardRepresentationDiagnosisPath=str(GUARD_DIAGNOSIS),guardRepresentationDiagnosisSHA256=sha(GUARD_DIAGNOSIS),
        exactPriorOriginalGuardsPreservedBeforeEmission=True,instructionEmittersChanged=False,emitterScopesChanged=False,
        existingCompilerSourcesChanged=True,compilerPreparationProfileChanged=True,onlyPreparePECompilerSourceChanged=True,entryRootsChanged=False,exactExistingEmitterNewAddressOnly=False,
        specificCapturedVtableObjectOnly=True,allInheritedExtensionsByteIdentical=True,allNineInheritedExtensionsByteIdentical=True,
        ordinaryCallContinuationsAdded=[],ordinaryReturnCatalogGrowthOnly=False,globalReturnSitesByteIdentical=True,windowsByteIdentical=False,priorWindowsByteIdentical=True,
        executionBoundsChanged=False,staticInstructionCeilingUnchanged=131072,liveByteAndExecuteGuardsRequired=True,
        actualNewContinuationExecuted=False,newBodiesIndependentlyQualified=False,wholeCallerBehaviorQualified=False,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    report['minimumWorkingFreeBytes']=3_000_000_000
    report['workingFreeBytesAtPreflight']=shutil.disk_usage(ROOT).free
    assert report['workingFreeBytesAtPreflight']>=report['minimumWorkingFreeBytes']
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir()
    options=read(PARENT/'options.json')
    assert options['maximum_instructions']==old['maximumStaticInstructions']==131072
    assert options['execution_entry_roots']==roots
    assert options['additional_initializer_window'] is True
    options['bounded_initializer_windows']=True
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
        compiler = compiler_tree/'jsnow/Compiler'
        sys.path.insert(0, str(compiler))
        import PreparePE
        import PrepareInstructions as pi
        assert Path(PreparePE.__file__).resolve()==compiler/'PreparePE.py'
        assert sha(compiler/'PreparePE.py') == sha(compiler_tree/'jsnow/Compiler/PreparePE.py')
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
        from jsnow_packed_sqrt import install as install_sqrt
        install_sqrt(pi,frozenset(old['capturedSqrtPSExtension']['admittedAddresses']))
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
        install_transfer(PreparePE,binding)
        PreparePE.translation_units = lambda *a, **kw:state['units'](*a, **kw)
        # The production entrypoint recomputes the original graph before
        # overlaying captured windows. Do not supply old addresses as a substitute.
        new = PreparePE.prepare(original, DECODER, out/'prepared', **options)
        new['operations'] = {str(k):v for k,v in new['operations'].items()}
        assert new['sourceSHA256']==dict(old['sourceSHA256'],**{'jsnow/Compiler/PreparePE.py':sha(compiler_tree/'jsnow/Compiler/PreparePE.py')})
        assert new['binaryAssets']==old['binaryAssets']
        assert new['boundedInitializerWindowsProfile']==PROFILE_METADATA
        assert new['additionalInitializerWindowProfile']==old['additionalInitializerWindowProfile']
        assert new['constructorIntakeStaticProfile']==dict(old['constructorIntakeStaticProfile'],maximumWindows=1024)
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
        from plan_jsnow_captured_frontiers import production_pe_type
        pe = production_pe_type()(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
        spans = [(w['rva'],bytes.fromhex(w['hex'])) for w in windows]
        validate_windows(pe, old_spans+[(PC-BASE_ADDRESS,bytes.fromhex(''.join(FORMS)))], old['operations'], windows, prior_windows, plan['provenanceSHA256'])
        changed, made_explicit, hashes_only = [], [], []
        for address, op in old['operations'].items():
            current = new['operations'][address]
            if op.get('control') == 'unsupported':
                if int(address)==PC-BASE_ADDRESS:
                    assert op==ledger['oldUnsupportedPlaceholder'] and op['codeWindowRequired'] and op['bytes']=='c6' and op['length']==1
                    decoded=ledger['instructions'][0]['decoded']
                    assert all(current[key]==value for key,value in decoded.items())
                    assert current.get('control') is None and current['successors']==[PC-BASE_ADDRESS+7]
                    effect=pi.special_instruction(decoded,PC)
                    assert effect is not None and current.get('special')==effect or effect is None and 'special'not in current
                    assert decoded['allowed'] or effect is not None
                    assert current['guardExpectedBytes']==current['bytes']==FORMS[0]=='488d05d9d7e900'
                    changed.append(int(address))
                else:
                    assert current==op,address
                continue
            if 'guardExpectedBytes' not in op and 'guardExpectedBytes' in current:
                assert current['guardExpectedBytes'] == current['bytes'] == op['bytes']
                assert pe.read(int(address),op['length'],5).hex() == op['bytes']
                made_explicit.append(int(address))
            else:
                assert op.get('guardExpectedBytes') == current.get('guardExpectedBytes'), address
            strip = lambda value:{k:v for k,v in value.items() if k not in ('codeWindowSHA256','guardExpectedBytes')}
            assert op == current, address
            if op != current and int(address) not in made_explicit:
                hashes_only.append(int(address))
        # This narrow successor must not rewrite any prior supported guard.
        assert made_explicit==[]
        assert changed==[PC-BASE_ADDRESS]
        assert state['newOperationRVAs']==sorted(int(row['address'],16)-BASE_ADDRESS for row in ledger['instructions'][1:])
        assert new['returnSites']==old['returnSites']
        assert len(new['operations'])==len(old['operations'])+7
        for row in ledger['instructions']:
            operation=new['operations'][str(int(row['address'],16)-BASE_ADDRESS)]
            assert operation['bytes']==operation['guardExpectedBytes']==row['bytes']
            assert operation.get('control')!='unsupported'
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
        for name in ALL_EXTENSIONS:new[name]=old[name]
        assert all(new[name]==old[name] for name in ALL_EXTENSIONS)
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
        window_profile(profile,wqp,old)
        report.update(status='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),preparedInstructions=new['reachableInstructions'],
            windows=len(windows),capturedBytes=new['executionWindowByteLimit'],
            replacedCoverageStops=changed,
            admittedExistingUnsupportedStops=[],newlyQualifiedSemanticStops=[],newOperationRVAs=state['newOperationRVAs'],
            priorOriginalGuardsMadeExplicit=made_explicit,priorChangesOnlyWindowDigest=hashes_only,
            originalGuardRepresentationsRetained=state['originalGuardRepresentationsRetained'],
            changedPriorGroups=changed_groups,unchangedPriorGroups=unchanged_groups,
            newGroups=list(range(len(old_groups),len(state['groups']))),
            graphGrowthKnown=True,addedOperations=len(state['newOperationRVAs']),
            inheritedExplicitStops=state['inheritedExplicitStops'],
            allPriorScalarBodiesByteIdentical=True,originalGraphRecomputedByProductionDecoder=True,
            capturedVtableObjectInstructions=8,capturedVtableObjectBytes=26,capturedSqrtPSExtension=new['capturedSqrtPSExtension'],
            declaredRetTransferExtension=new['declaredRetTransferExtension'],
            inheritedExtensionMetadata={name:new[name]for name in ALL_EXTENSIONS},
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

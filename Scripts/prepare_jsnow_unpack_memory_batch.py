#!/usr/bin/env python3
"""Prospective exact memory-unpack builder; preserve sealed earlier sources.

This is bounded offline preparation. It neither runs GTA nor admits new roots,
instruction semantics, API behavior or dynamic code on an installed iPhone.
"""
import argparse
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

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
PARENT = BASE/'gta-observed-double-conversion-code-v1'
PLAN = BASE/'observed-unpack-memory-plan-v1'
SITES = {0x14196aa2f:'0f14154ab50800',0x14196aa57:'0f141522b50800',
         0x14196aa82:'0f1415f7b40800',0x14196aab0:'0f141dc9b40800'}


def main():
    global PARENT,PLAN
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--parent',type=Path,required=True)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--qualification',type=Path,required=True)
    parser.add_argument('--original',type=Path,required=True)
    parser.add_argument('--emitter-qualification',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve();PARENT=args.parent.resolve();PLAN=args.plan.resolve()
    qp=args.qualification.resolve();original=args.original.resolve()
    eqp=args.emitter_qualification.resolve();eqp.relative_to(BASE)
    for path in (PARENT,PLAN,qp,original):path.relative_to(BASE)
    out.relative_to(BASE)
    assert not out.exists(), 'Fresh preparation directory required'
    assert all(out != protected and protected not in out.parents
               for protected in (PARENT, PLAN, qp.parent, eqp.parent, BASE/'registry-runtime-v2'))
    plan, recipe = read(PLAN/'receipt.json'), read(PARENT/'receipt.json')
    core.verify_files(PLAN, plan)
    core.verify_files(PARENT, recipe)
    assert plan['status']=='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED'
    assert plan['schema']=='jsnow.actual-unpack-memory-plan/1'
    assert plan['plannerVersion']==2 and plan['comparisonValidatedAsSerializedJSON']
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert plan['previousPreparationReceiptSHA256'] == sha(PARENT/'receipt.json')
    old = read(PARENT/'prepared/manifest.json')
    assert sha(PARENT/'prepared/manifest.json') == plan['manifestSHA256'] == recipe['manifestSHA256']
    assert plan['rootListUnchanged'] and not plan['newRoots']
    assert not plan['discoveryPerformed']
    assert plan['decoderInvoked'] and plan['decoderUsedOnlyForBoundedCapturedLayout']
    assert 1<=plan['selectedCapturedPages']<=4
    assert plan['parentLeafOnlyQualification'] and not plan['wholeParentRoutineEquivalenceClaimed']
    assert all(sha(ROOT/name)==digest for name,digest in plan['evidenceSHA256'].items())
    windows = read(PLAN/'execution-windows.json')
    assert sha(PLAN/'execution-windows.json') == plan['windowsSHA256']
    roots = read(PLAN/'execution-entry-roots.json')
    assert roots == old['executionEntryRoots'] == read(PARENT/'execution-entry-roots.json')
    assert sha(PLAN/'execution-entry-roots.json') == plan['rootListSHA256']
    assert len(windows) <= 512 and sum(len(bytes.fromhex(w['hex'])) for w in windows) <= 2097152
    from jsnow_post_stop_requests import DECODER
    assert sha(original) == old['inputSHA256'] == plan['originalInputSHA256']
    assert sha(DECODER) == old['decoderSHA256'] == plan['decoderSHA256']
    qualification = read(qp)
    core.verify_files(qp.parent, qualification)
    # The inherited qualification is a standalone proof, not a preparation proof.
    assert qualification['status']=='EXACT_PACKED_DOUBLE_INTEGER_CONVERSIONS_MATCH_INTEL_WITH_EXPLICIT_REJECTIONS_NOT_GAMEPLAY'
    inherited_double=old['packedDoubleIntegerExtension']
    assert inherited_double['admittedAddresses']==[0x1417fa18b,0x1417fa197]
    assert inherited_double['source']=='Scripts/jsnow_packed_double_int.py'
    assert inherited_double['sourceSHA256']==qualification['sourceSHA256'][inherited_double['source']]==sha(ROOT/inherited_double['source'])
    assert sha(qp)==plan['qualificationSHA256']==inherited_double['qualificationSHA256']==recipe['emitterQualificationSHA256']
    emitter_proof=read(eqp);core.verify_files(eqp.parent,emitter_proof)
    assert emitter_proof['status']=='EXACT_RIP_UNPACK_MEMORY_EFFECT_MATCHES_INTEL_AND_OWNED_CORE_NOT_GAMEPLAY'
    for helper in ('Scripts/jsnow_unpack_memory.py','Scripts/jsnow_unpack_low_memory.py'):
        assert emitter_proof['sourceSHA256'][helper]==sha(ROOT/helper)
    assert emitter_proof['referenceAddress']=='0x14196aa2f' and emitter_proof['referenceForm']=='0f14154ab50800'
    assert emitter_proof['referenceSites']=={hex(at):form for at,form in SITES.items()}
    assert emitter_proof['supportedDestinationRegisters']==[2,3]
    assert emitter_proof['referenceBodiesIdenticalWithinDestination'] is True
    assert [row['optimization']for row in emitter_proof['checks']]==['O1','O3']
    assert all(row['intelHardwareOracle'] and row['intelCases']==32768 and
               row['sourceAliasCases']==8192 and row['rejections']==65536 and
               row['destinationRegisters']==[2,3]for row in emitter_proof['checks'])
    assert [row['optimization']for row in emitter_proof['coreChecks']]==['O1','O3']
    assert all(row['realCoreCases']==24 and row['destinationRegisters']==[2,3]and
               row['memoryPermissionsAndInstructionGuards']and row['nondefaultFPControlsPreserved']
               for row in emitter_proof['coreChecks'])
    assert emitter_proof['arm64CompilationOnly'] and emitter_proof['artifactSHA256']
    ledger=read(PLAN/'code-provenance.json')
    assert ledger['schema']=='jsnow.actual-unpack-memory-capture/1'
    sites=list(SITES)
    assert ledger['actualStop']==ledger['memoryUnpackAddress']==plan['memoryUnpackAddress']==hex(sites[0])
    assert ledger['memoryUnpackAddresses']==plan['memoryUnpackAddresses']==list(map(hex,sites))
    captured_sites={row['address']:row for row in ledger['memoryUnpackSites']}
    assert set(captured_sites)==set(map(hex,sites))
    captured_instructions={row['address']:row for row in ledger['instructions']}
    for at,form in SITES.items():
        row=captured_sites[hex(at)]
        assert row['bytes']==captured_instructions[hex(at)]['bytes']==form
        assert row['provenReached'] is (at==sites[0])
        assert captured_instructions[hex(at)]['provenReached'] is (at==sites[0])
        assert row['priorUnsupported'] is (at==sites[0])
        assert row['priorUndiscovered'] is (at!=sites[0])
    operand=ledger['memoryOperand']
    assert operand['address']=='0x1419f5f80' and operand['operandWidthBytes']==16
    assert operand['pairedCurrentBytes'] and operand['alignmentBytes']==16
    assert len(bytes.fromhex(operand['bytes']))==16
    assert ledger['instructions'][0]['address']==hex(sites[0])
    assert ledger['instructions'][0]['bytes']=='0f14154ab50800'
    assert ledger['instructions'][0]['provenReached']
    capture=Path(plan['capturePath']).resolve();capture.relative_to(BASE)
    assert out!=capture and capture not in out.parents
    actual=read(capture/'receipt.json');core.verify_files(capture,actual)
    assert actual['stage']=='complete' and 'OBSERVED_NOT_GAMEPLAY'in actual['status']
    assert sha(capture/'receipt.json')==plan['captureReceiptSHA256']
    assert actual['preparedReceiptSHA256']==sha(PARENT/'receipt.json') and actual['manifestSHA256']==recipe['manifestSHA256']
    assert actual['result']['status']==9 and actual['result']['stopAddress']==actual['result']['resumeAddress']==hex(sites[0])
    assert actual['result']['stopTarget']=='0x0' and not actual['result']['interpreterInstructions']
    assert not actual['result']['apiTraceTruncated'] and len(actual['result']['apiTrace'])==34897
    assert actual['apiDispatchDelta']==0 and actual['comparison']['allPriorAPIRecordsCompared']
    assert actual['result']==read(capture/'reentry.stdout')
    admissions=[at-0x140000000 for at in sites if str(at-0x140000000)in old['operations']]
    assert admissions==[0x196aa2f]
    assert all(str(at-0x140000000)not in old['operations']for at in sites[1:])
    reached=old['operations'][str(admissions[0])]
    assert reached['control']=='unsupported' and reached['bytes']==reached['guardExpectedBytes']=='0f14154ab50800'
    assert not reached.get('preparationScopeStop')

    names = ('Scripts/prepare_jsnow_unpack_memory_batch.py','Scripts/plan_jsnow_stopped_unpack_memory.py',
             'Scripts/plan_jsnow_stopped_unpack_memory_v2.py',
             'Scripts/plan_jsnow_stopped_unpack_memory_v2.py',
             'Scripts/jsnow_unpack_memory.py',
             'Scripts/jsnow_unpack_low_memory.py',
             'Scripts/jsnow_packed_double_int.py',
             'Scripts/prepare_jsnow_current_observed_batch.py',
             'Scripts/prepare_jsnow_observed_batch.py',
             'Scripts/plan_jsnow_stopped_initializer.py',
             'Scripts/jsnow_atomic_source_rewrite.py',
             'Scripts/plan_jsnow_current_captured_frontiers.py',
             'Scripts/plan_jsnow_observed_windows.py',
             'Scripts/plan_jsnow_captured_frontiers.py',
             'Scripts/jsnow_inherited_preparation_scope.py', 'Scripts/jsnow_preparation_scope.py',
             'Scripts/jsnow_unsigned_div32.py', 'Scripts/jsnow_packed_float_int.py',
             'Scripts/jsnow_packed_int_float.py', 'Scripts/jsnow_unpack_low.py',
             'Scripts/jsnow_unpack_high.py', 'Scripts/prepare_jsnow_stable_indexed_layout.py',
             'Scripts/prepare_jsnow_compact_state.py',
             'Scripts/compare_jsnow_stable_indexed_progress.py',
             'Scripts/check_jsnow_constructor_batch_model.py',
             'jsnow/Compiler/PartitionPrepared.py', 'jsnow/Compiler/PreparedUnits.py')
    report = dict(status='INCOMPLETE', planningReceiptSHA256=sha(PLAN/'receipt.json'),
        planningPath=str(PLAN),preparationParentPath=str(PARENT),originalInputPath=str(original),
        previousPreparationReceiptSHA256=sha(PARENT/'receipt.json'),
        captureReceiptSHA256=plan['captureReceiptSHA256'],
        parentQualificationSHA256=sha(qp), sourceSHA256={n:sha(ROOT/n) for n in names},
        originalGamePatched=False, runtimeChanged=False, instructionEmittersChanged=True,
        entryRootsChanged=False, emitterScopesChanged=True, exactExistingEmitterNewAddressOnly=False,
        specificNewMemoryUnpackOnly=True, emitterQualificationSHA256=sha(eqp),
        emitterQualificationPath=str(eqp), executionBoundsChanged=False,
        staticInstructionCeilingUnchanged=131072, liveByteAndExecuteGuardsRequired=True,
        actualNewContinuationExecuted=False, newBodiesIndependentlyQualified=False,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False,
        gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False)
    report['minimumWorkingFreeBytes']=3_000_000_000
    report['workingFreeBytesAtPreflight']=shutil.disk_usage(ROOT).free
    assert report['workingFreeBytesAtPreflight']>=report['minimumWorkingFreeBytes'],'Reserve at least 3 GB before regeneration'
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir()
    options = read(PARENT/'options.json')
    assert options['maximum_instructions'] == old['maximumStaticInstructions'] == 131072
    assert options['execution_entry_roots'] == roots
    options['execution_windows'] = windows
    options['execution_window_byte_limit'] = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    for name in ('execution-windows.json', 'execution-entry-roots.json', 'code-provenance.json'):
        subprocess.run(['cp','-pc',PLAN/name,out/name], check=True)
    (out/'options.json').write_text(json.dumps(options, indent=2)+'\n')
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
        install_memory_unpack(pi, frozenset(sites))
        from jsnow_unsigned_div32 import install as install_div32
        previous_special = install_div32(pi, old['unsignedDiv32Extension']['admittedAddresses'])
        assert PreparePE.special_instruction is previous_special
        PreparePE.special_instruction = pi.special_instruction
        original_decode=PreparePE.decode_program
        from jsnow_inherited_preparation_scope import restore
        def preserve_scope(*args,**kwargs):
            decoded=original_decode(*args,**kwargs)
            restored,inherited=restore(decoded,old['operations'])
            assert len(inherited)==10
            state['inheritedExplicitStops']=inherited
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
                    assert op.get('codeWindowRequired') or op.get('codeWindowBoundary') or int(address)in admissions, address
                    if int(address)in admissions:
                        assert op['bytes']==current['bytes']==current['guardExpectedBytes']==SITES[int(address)+0x140000000]
                        assert current.get('control')!='unsupported'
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
        assert all(at-0x140000000 in state['newOperationRVAs']for at in sites[1:])
        for at,form in SITES.items():
            operation=new['operations'][str(at-0x140000000)]
            assert operation['bytes']==operation['guardExpectedBytes']==form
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
        new['packedIntegerFloatSiteExtension']=old['packedIntegerFloatSiteExtension']
        new['packedDoubleIntegerExtension']=old['packedDoubleIntegerExtension']
        new['memoryUnpackExtension']=dict(source='Scripts/jsnow_unpack_memory.py',
            sourceSHA256=sha(ROOT/'Scripts/jsnow_unpack_memory.py'),qualificationSHA256=sha(eqp),
            admittedAddresses=sites,onlyExactCapturedForms=True,
            supportedForms={hex(at):form for at,form in SITES.items()},
            supportedDestinationRegisters=[2,3],
            alignedReadableM128SubsetOnly=True,alignmentBytes=16,operandWidthBytes=16,
            interleavedSourceBytes=8,alignmentExceptionEmulation=False)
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
        assert all(sha(ROOT/n)==d for n,d in plan['evidenceSHA256'].items())
        report.update(status='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),preparedInstructions=new['reachableInstructions'],
            windows=len(windows),capturedBytes=new['executionWindowByteLimit'],
            replacedCoverageStops=[a for a in changed if a not in admissions],
            admittedExistingUnsupportedStops=[a for a in changed if a in admissions],newOperationRVAs=state['newOperationRVAs'],
            priorOriginalGuardsMadeExplicit=made_explicit,priorChangesOnlyWindowDigest=hashes_only,
            changedPriorGroups=changed_groups,unchangedPriorGroups=unchanged_groups,
            newGroups=list(range(len(old_groups),len(state['groups']))),
            graphGrowthKnown=True,addedOperations=len(state['newOperationRVAs']),
            inheritedExplicitStops=state['inheritedExplicitStops'],
            allPriorScalarBodiesByteIdentical=True,originalGraphRecomputedByProductionDecoder=True,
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

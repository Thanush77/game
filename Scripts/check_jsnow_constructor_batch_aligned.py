#!/usr/bin/env python3
"""Independently qualify recutting existing captured bytes around instructions.

No decoder, preparation, compiler, native execution or device is invoked.
The five lengths below are independently determined from their x64 encodings.
"""
import argparse
import copy
from functools import lru_cache
from pathlib import Path
import json
import check_jsnow_constructor_batch_model as core

ROOT, BASE = core.ROOT, core.BASE
read, sha, require = core.read, core.sha, core.require
COMPLETE = {
    0x195dffb: '488905565d4100',
    0x195cffb: '488905e66d4100',
    0x195bffb: '48890566804100',
    0x194dffb: '4c8d051e2c0700',
    0x1804ffd: '48833d8b70780100',
}


def alignment_model(parent, model, alignment, alignment_sha):
    previous, current = parent['manifest'], model['new']
    require(alignment['status'] == 'CONTIGUOUS_LIVE_INSTRUCTION_EXTENTS_PLANNED_FOR_SAFE_REWINDOWING_NOT_EXECUTED', 'alignment-status')
    require(alignment['preparationReceiptSHA256'] == parent['recipeSHA256']
            and alignment['manifestSHA256'] == parent['manifestSHA256'], 'alignment-parent-binding')
    require(alignment['captureReceiptSHA256'] == model['recipe']['captureReceiptSHA256']
            and alignment['decoderSHA256'] == current['decoderSHA256'], 'alignment-capture-decoder-binding')
    require(model['recipe']['instructionWindowAlignmentSHA256'] == alignment_sha, 'alignment-recipe-binding')
    for key in ('newCodeBytesCaptured', 'originalEncryptedBytesSubstituted', 'runtimeChanged',
                'decoderOrEmitterChanged', 'sourceCodePatched', 'nativeExecutionPerformed', 'phoneUsed', 'gameFrameProduced'):
        require(alignment[key] is False, 'alignment-scope:' + key)
    extents = {address: op['length'] for address, op in previous['operations'].items()}
    repairs = alignment['repairedArtificialWindowPrefixes']
    require(len(repairs) == len(COMPLETE) and {v['rva'] for v in repairs} == set(COMPLETE), 'exact-five-artificial-cuts')
    union = core.atomic_union(model['sources'])
    for repair in repairs:
        address = repair['rva']; original = previous['operations'][str(address)]
        expected = COMPLETE[address]; op = current['operations'][str(address)]
        require(original.get('codeWindowBoundary') is True and original['control'] == 'unsupported', 'only-old-boundary-stop')
        require(repair['priorPrefixBytes'] == original['guardExpectedBytes']
                and expected.startswith(original['guardExpectedBytes']), 'boundary-prefix-retained')
        require(repair['completeOriginalLiveBytes'] == expected
                and repair['completeLength'] == len(bytes.fromhex(expected)), 'independent-complete-encoding')
        require(core.span_bytes(union, address, repair['completeLength']).hex() == expected, 'full-instruction-already-captured')
        require(repair['bytesAlreadyCapturedAcrossAdjacentWindows'] is True
                and repair['actualGuestExecutionObserved'] is False, 'alignment-is-not-execution')
        require(op['bytes'] == op['guardExpectedBytes'] == expected
                and op['length'] == repair['completeLength'] and op.get('control') != 'unsupported', 'whole-guarded-instruction')
        require(all(op.get(k) == v for k, v in repair['decodedOperation'].items()), 'existing-decoder-operation-preserved')
        extents[str(address)] = repair['completeLength']
    require(alignment['protectedInstructionExtents'] == extents, 'all-parent-instruction-extents-exact')
    merge = core.validate_merge(model['sources'], {k: {'length': v} for k, v in extents.items()},
                                model['windows'], model['ledgerSHA256'])
    require(model['sources'] == parent['model']['sources'] and model['ledgerSHA256'] == parent['model']['ledgerSHA256'], 'same-captured-source-union-and-ledger')
    require(model['roots'] == parent['model']['roots'] and current['binaryAssets'] == previous['binaryAssets']
            and current['sourceSHA256'] == previous['sourceSHA256'], 'same-roots-assets-compiler')
    semantic = lambda op: {k: v for k, v in op.items() if k != 'codeWindowSHA256'}
    changed = []
    for address, op in previous['operations'].items():
        require(address in current['operations'], 'parent-operation-dropped')
        if semantic(op) != semantic(current['operations'][address]):
            require(int(address) in COMPLETE, 'parent-supported-or-real-unsupported-semantics-changed:' + address)
            changed.append(int(address))
    require(set(changed) == set(COMPLETE), 'only-five-coverage-boundaries-expanded')
    old_functions = parent['model']['newFunctions']; new_functions = model['newFunctions']
    require(all(new_functions.get(name) == body for name, body in old_functions.items()), 'all-parent-scalar-functions-identical')
    digest_only = [address for address, operation in model['old']['operations'].items()
        if operation.get('control') != 'unsupported' and model['new']['operations'][address] != operation
        and semantic(operation) == semantic(model['new']['operations'][address])]
    strengthened = [address for address, operation in model['old']['operations'].items()
        if operation.get('control') != 'unsupported' and 'guardExpectedBytes' not in operation
        and 'guardExpectedBytes' in model['new']['operations'][address]]
    require(model['recipe']['priorOperationChangesOnlyCodeWindowDigest'] == digest_only, 'corrected-digest-only-label')
    require(model['recipe']['priorOriginalByteGuardsMadeExplicitFromMatchingOriginalAndLiveBytes'] == strengthened
            and model['recipe']['strengthenedGuardsListedSeparatelyFromDigestOnlyChanges'] is True,
            'guard-strengthening-separate-from-digest-only-changes')
    return dict(**merge, priorPartialOperationsCompared=len(previous['operations']),
        onlyArtificialBoundaryStopsExpanded=[hex(v) for v in sorted(changed)],
        allPriorScalarBodiesCompared=len(old_functions), newPartialOperations=current['reachableInstructions'],
        actualDigestOnlyChanges=len(digest_only), strengthenedOriginalByteGuards=len(strengthened),
        sameCapturedBytes=True, sameRoots=True, nativeExecutionProven=False)


@lru_cache(maxsize=1)
def load_preparation():
    parent = core.load_preparation()
    qualifier_folder = BASE / 'constructor-batch-model-qualified-v1'
    qualifier = read(qualifier_folder / 'receipt.json'); core.verify_files(qualifier_folder, qualifier)
    require(qualifier['status'] == 'CONSTRUCTOR_CAPTURE_MERGE_STATIC_PROFILE_AND_PREPARED_MODEL_QUALIFIED_NOT_EXECUTED', 'parent-checker-qualified')
    profile = core.load_profile(); profile_proof = core.profile_model(profile)
    folder = BASE / 'gta-constructor-batch-code-v3'
    model = core.load_prepared(folder, profile); proof = core.prepared_model(model)
    alignment_path = BASE / 'constructor-window-alignment-v1.json'
    alignment = read(alignment_path); core.verify_files(BASE, alignment)
    aligned = alignment_model(parent, model, alignment, sha(alignment_path))
    before_path = BASE / 'gta-constructor-dependencies-startup-v1/receipt.json'
    return dict(model=model, parent=parent, alignment=alignment, alignmentSHA256=sha(alignment_path),
        proof=proof, alignmentProof=aligned, profileProof=profile_proof, recipe=model['recipe'],
        manifest=model['new'], before=read(before_path), beforeSHA256=sha(before_path),
        recipeSHA256=sha(folder / 'receipt.json'), manifestSHA256=sha(folder / 'prepared/manifest.json'),
        qualificationSHA256=sha(BASE / 'constructor-static-profile-qualified-v1/receipt.json'))


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--output', type=Path, required=True)
    args = p.parse_args(); out = args.output.resolve(); out.relative_to(BASE)
    out.mkdir(parents=True, exist_ok=False)
    report = dict(status='INCOMPLETE', sourceSHA256={
        name: sha(ROOT / name) for name in ('Scripts/check_jsnow_constructor_batch_aligned.py',
            'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/plan_jsnow_constructor_alignment.py',
            'Scripts/prepare_jsnow_constructor_batch_aligned.py')}, alteredEvidenceRejected=[],
        decoderInvoked=False, nativeBuildInvoked=False, originalGameExecuted=False, phoneUsed=False,
        gameFrameProduced=False)
    try:
        evidence = load_preparation()
        report.update(preparationReceiptSHA256=evidence['recipeSHA256'], alignmentSHA256=evidence['alignmentSHA256'],
                      baseProof=evidence['proof'], alignmentProof=evidence['alignmentProof'])
        changes = {
            'wrongCompleteInstructionByte': lambda m,a: a['repairedArtificialWindowPrefixes'][0].update(completeOriginalLiveBytes='90'),
            'wrongCompleteInstructionLength': lambda m,a: a['repairedArtificialWindowPrefixes'][0].update(completeLength=6),
            'missingProtectedExtent': lambda m,a: a['protectedInstructionExtents'].pop(next(iter(a['protectedInstructionExtents']))),
            'newExecutionClaim': lambda m,a: a.update(nativeExecutionPerformed=True),
            'wrongCaptureBinding': lambda m,a: a.update(captureReceiptSHA256='0'*64),
            'changedPriorRoot': lambda m,a: m['roots'][0].update(rva=0),
            'droppedOriginalOperation': lambda m,a: m['new']['operations'].pop(next(iter(evidence['parent']['manifest']['operations']))),
            'changedOriginalAsset': lambda m,a: m['new']['binaryAssets'].update({'PreparedImage.bin':'0'*64}),
            'unexpandedInstructionPrefix': lambda m,a: m['new']['operations'][str(0x194dffb)].update(length=5),
            'changedFullGuard': lambda m,a: m['new']['operations'][str(0x194dffb)].update(guardExpectedBytes='90'*7),
            'droppedParentScalarBody': lambda m,a: m['newFunctions'].pop(next(iter(evidence['parent']['model']['newFunctions']))),
            'windowProvenanceChanged': lambda m,a: m['windows'][0].update(provenanceSHA256='0'*64),
            'windowByteChanged': lambda m,a: m['windows'][0].update(hex='ff'+m['windows'][0]['hex'][2:]),
            'guardLabelFalselyDigestOnly': lambda m,a: m['recipe']['priorOperationChangesOnlyCodeWindowDigest'].append('4117'),
        }
        for label, change in changes.items():
            model, alignment = copy.deepcopy(evidence['model']), copy.deepcopy(evidence['alignment'])
            change(model, alignment)
            try:
                alignment_model(evidence['parent'], model, alignment, evidence['alignmentSHA256'])
            except (ValueError, KeyError, TypeError, AssertionError) as error:
                report['alteredEvidenceRejected'].append(dict(case=label, reason=type(error).__name__+': '+str(error)))
            else:
                raise AssertionError('Corrupt evidence accepted: '+label)
        report['status'] = 'SAME_CAPTURED_BYTES_REWINDOWED_AROUND_COMPLETE_INSTRUCTIONS_QUALIFIED_NOT_EXECUTED'
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        for name in report['sourceSHA256']:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True, exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],proof=report['alignmentProof'],rejected=len(report['alteredEvidenceRejected']))))


if __name__ == '__main__': main()

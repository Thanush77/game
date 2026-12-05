#!/usr/bin/env python3
"""Qualify two guarded roots and the 276-record comparator without execution."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from compare_jsnow_stream_vtable_progress import compare_prefix, load_preparation, verify_stream_model

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixture(evidence):
    """Synthetic comparison fixture only: never an original GTA replay result."""
    after = copy.deepcopy(evidence['before'])
    after.update(previousStartupReceiptSHA256=evidence['beforeSHA256'],
        preparedReceiptSHA256=evidence['recipeSHA256'], manifestSHA256=evidence['manifestSHA256'],
        streamVtablePreparationReceiptSHA256=evidence['recipeSHA256'],
        preparedDispatchUnchanged=False, compilerUnchanged=True, onlyObservedCodeCoverageChanged=False,
        onlyMissingPlaceholderReplaced=[], onlyNewEntryRootsAdded=evidence['recipe']['onlyNewEntryRootsAdded'],
        existingEntryRootsPreserved=True, priorSupportedOperationsIdentical=True,
        capturedCodeWindowsUnchanged=True, runtimeCSourcesUnchanged=True)
    after.pop('onlyReachedUnsupportedInstructionChanged', None)
    after['result']['nativeInstructions'] += 1
    after['result']['sliceSamples'][-1]['instructions'] = after['result']['nativeInstructions']
    return after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--prior-failure', type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.relative_to(ROOT / 'Reports/local')
    assert not output.exists()
    evidence_folder = output.with_name(output.stem + '-evidence')
    evidence_folder.mkdir(mode=0o700, exist_ok=False)
    names = sorted({str(Path(module.__file__).resolve().relative_to(ROOT))
        for module in list(sys.modules.values()) if getattr(module, '__file__', None)
        and Path(module.__file__).resolve().parent == ROOT / 'Scripts'} |
        {str(Path(__file__).resolve().relative_to(ROOT))})
    report = dict(status='INCOMPLETE', comparisonOnlyFixtureNotNewExecution=True,
        rawEvidenceModified=False, preparePEInvoked=False, nativeBuildInvoked=False, phoneUsed=False,
        sourceSHA256={name: sha(ROOT / name) for name in names}, alteredEvidenceRejected=[])
    if args.prior_failure:
        prior = args.prior_failure.resolve()
        prior.relative_to(ROOT / 'Reports/local')
        failed = read(prior)
        assert failed['status'] == 'INCOMPLETE'
        assert failed['failure'] == 'AssertionError: Altered stream-vtable evidence accepted: record276WrongStack'
        report['priorFailedQualification'] = dict(path=str(prior), sha256=sha(prior),
            checkerSHA256=failed['sourceSHA256']['Scripts/check_jsnow_stream_vtable_comparison.py'],
            correction='Flip the actual stack-slot bit; setting its already-zero value to zero was not an altered input',
            comparatorOrNativeOrPreparationChanged=False)
    for name in names:
        destination = evidence_folder / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT / name).read_bytes())

    def reject(label, call):
        try:
            call()
        except (AssertionError, KeyError, ValueError, TypeError) as error:
            report['alteredEvidenceRejected'].append(dict(label=label,
                reason=type(error).__name__ + ': ' + str(error)))
        else:
            raise AssertionError('Altered stream-vtable evidence accepted: ' + label)

    try:
        evidence = load_preparation()
        before, manifest = evidence['before'], evidence['manifest']
        inputs = [read(BASE / name) for name in (
            'gta-cpuid-startup-v1/receipt.json', 'gta-vm-forwarder-startup-v1/receipt.json',
            'gta-allocation-helper-startup-v1/receipt.json', 'gta-metadata-list-startup-v1/receipt.json',
            'gta-second-pool-startup-v1/receipt.json')]
        after = fixture(evidence)
        original = copy.deepcopy(after)
        report['validComparison'] = compare_prefix(*inputs, before, after, manifest)
        assert after == original
        report['independentPreparationProof'] = evidence['proof']
        mutations = {
            'wrongPreparation': lambda x: x.update(preparedReceiptSHA256='0' * 64),
            'wrongRootPreparationBinding': lambda x: x.update(streamVtablePreparationReceiptSHA256='0' * 64),
            'wrongManifest': lambda x: x.update(manifestSHA256='0' * 64),
            'wrongPreviousCapture': lambda x: x.update(previousStartupReceiptSHA256='0' * 64),
            'compilerChanged': lambda x: x.update(compilerUnchanged=False),
            'runtimeChanged': lambda x: x.update(runtimeCSourcesUnchanged=False),
            'falseCoverageOnlyLabel': lambda x: x.update(onlyObservedCodeCoverageChanged=True),
            'obsoleteRawPlaceholderLabel': lambda x: x.update(onlyMissingPlaceholderReplaced=[str(0x12e6dbc)]),
            'oldRootsNotPreserved': lambda x: x.update(existingEntryRootsPreserved=False),
            'wrongAddedRoot': lambda x: x['onlyNewEntryRootsAdded'][0].update(rva=0x12dfc21),
            'wrongRootProvenance': lambda x: x['onlyNewEntryRootsAdded'][0].update(provenanceSHA256='0' * 64),
            'oldOperationsChanged': lambda x: x.update(priorSupportedOperationsIdentical=False),
            'windowsChanged': lambda x: x.update(capturedCodeWindowsUnchanged=False),
            'falseUnchangedDispatch': lambda x: x.update(preparedDispatchUnchanged=True),
            'skippedOriginalInstructions': lambda x: x.update(originalGuestInstructionsSkipped=1),
            'wrongFirstAPI': lambda x: x['result']['apiTrace'][0].update(raxAfter='0x0'),
            'wrongPriorAllocation': lambda x: x['result']['apiTrace'][264].update(raxAfter='0x0'),
            'wrongPriorCSOutput': lambda x: x['result']['apiTrace'][266]['outputAfter'].update(hex='00' * 40),
            'wrongPriorDecode': lambda x: x['result']['apiTrace'][269]['arguments'].__setitem__(0, '0x0'),
            'wrongPriorEncode': lambda x: x['result']['apiTrace'][272].update(raxAfter='0x0'),
            'missingRecord276': lambda x: x['result']['apiTrace'].pop(),
            'record275Changed': lambda x: x['result']['apiTrace'][274]['arguments'].__setitem__(0, '0x0'),
            'record276WrongName': lambda x: x['result']['apiTrace'][275].update(function='EnterCriticalSection'),
            'record276WrongArgument': lambda x: x['result']['apiTrace'][275]['arguments'].__setitem__(0, '0x0'),
            'record276WrongReturn': lambda x: x['result']['apiTrace'][275].update(raxAfter='0x0'),
            'record276WrongStack': lambda x: x['result']['apiTrace'][275]['stackArgumentSlots'][0].update(
                value=hex(int(x['result']['apiTrace'][275]['stackArgumentSlots'][0]['value'], 16) ^ 1)),
            'noNativeAdvance': lambda x: x['result'].update(nativeInstructions=before['result']['nativeInstructions']),
            'VMProfileChanged': lambda x: x['guestVMProfile'].update(bytes=0x40000000),
            'instructionCeilingChanged': lambda x: x.update(instructionCeiling=x['instructionCeiling'] + 1),
        }
        for label, mutate in mutations.items():
            bad = copy.deepcopy(after)
            mutate(bad)
            reject(label, lambda bad=bad: compare_prefix(*inputs, before, bad, manifest))
        old_address = next(iter(evidence['model']['old']['operations']))
        pure = {
            'oldOperationChanged': lambda x: x['manifest']['operations'][old_address].update(length=99),
            'rootTargetShifted': lambda x: x['roots'][-2].update(rva=0x12dfc21),
            'originalRootRemoved': lambda x: x['roots'].pop(0),
            'rootProvenanceChanged': lambda x: x['roots'][-1].update(provenanceSHA256='0' * 64),
            'rootCountRaised': lambda x: x['manifest']['executionEntryRoots'].append(dict(rva=0, provenanceSHA256='0' * 64)),
            'capturedByteChanged': lambda x: x['windows'][0].update(hex='00'),
            'guardVersionChanged': lambda x: x['manifest'].update(preparedInstructionGuardVersion=1),
            'windowLimitRaised': lambda x: x['manifest'].update(executionWindowByteLimit=262144),
            'runtimeGenerationEnabled': lambda x: x['manifest'].update(runtimeCodeGeneration=True),
            'liveTargetClaimRemoved': lambda x: x['recipe']['targetAdmissionEvidence'].update(liveTargetCaptured=False),
            'originalVtableSlotChanged': lambda x: x.update(descriptorSlotBytes='00' * 8),
            'dependentSlotPretendsLive': lambda x: x['recipe']['staticDependentRootEvidence'].update(originalImageSlotIndependentlyCapturedLive=True),
            'dependentCallPretendsObserved': lambda x: x['recipe']['staticDependentRootEvidence'].update(dependentCallObserved=True),
            'priorOwnerPointerChanged': lambda x: x.update(priorOwnerBytes=bytes(256)),
            'sourceBindingChanged': lambda x: x['currentSourceSHA256'].update({'jsnow/Compiler/PrepareInstructions.py': '0' * 64}),
            'gameAssetChanged': lambda x: x['assetDigests'].__setitem__(next(iter(x['assetDigests'])), '0' * 64),
            'newGuardChanged': lambda x: x['manifest']['operations'][str(0x12dfc20)].update(guardExpectedBytes='90'),
            'newMOVSemanticsChanged': lambda x: x['newFunctions'].__setitem__('block_prepared_12dfc20', 'changed'),
            'compiledMOVChanged': lambda x: x['unitFunctions'].__setitem__('block_prepared_12dfc20', 'changed'),
            'newINCWriteIgnoresPermissions': lambda x: x['manifest']['operations'][str(0x12dfc44)]['special'].__setitem__(0, 'changed'),
            'oldFunctionChanged': lambda x: x['newFunctions'].__setitem__(next(iter(x['oldFunctions'])), 'changed'),
            'compiledProjectedFunctionChanged': lambda x: x['unitFunctions'].__setitem__(x['recipe']['projectionFunctions'][0]['function'], 'changed'),
            'projectionParentChanged': lambda x: x['manifest']['nativeStateProjection'].update(parentReceiptSHA256='0' * 64),
            'unrelatedUnsupportedStopRemoved': lambda x: x['manifest']['unsupportedInstructions'].pop(),
        }
        for label, mutate in pure.items():
            bad = copy.deepcopy(evidence['model'])
            mutate(bad)
            reject(label, lambda bad=bad: verify_stream_model(bad))
        report.update(status='REACHED_STREAM_VTABLE_ROOTS_AND_276_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY',
            captureReceiptSHA256=evidence['beforeSHA256'], preparationReceiptSHA256=evidence['recipeSHA256'],
            manifestSHA256=evidence['manifestSHA256'],
            comparisonOnlyScopeLabels=report['validComparison']['comparisonOnlyScopeLabels'],
            rawNativeAPISamplesAndResultsUnmodified=True)
        assert after == original
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['evidenceSourceSHA256'] = {str(path.relative_to(evidence_folder)): sha(path)
            for path in evidence_folder.rglob('*') if path.is_file()}
        with output.open('x') as destination:
            destination.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], rejected=len(report['alteredEvidenceRejected']))))


if __name__ == '__main__':
    main()

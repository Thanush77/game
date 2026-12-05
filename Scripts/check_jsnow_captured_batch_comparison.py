#!/usr/bin/env python3
"""Qualify the captured-batch proof and strict 274-record comparison; no run."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from compare_jsnow_captured_batch_progress import compare_prefix, load_preparation, verify_batch_model

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve(); output.relative_to(ROOT / 'Reports/local')
    assert not output.exists()
    evidence_folder = output.with_name(output.stem + '-evidence')
    evidence_folder.mkdir(mode=0o700, exist_ok=False)
    source_names = sorted({str(Path(module.__file__).resolve().relative_to(ROOT))
                          for module in list(sys.modules.values()) if getattr(module, '__file__', None)
                          and Path(module.__file__).resolve().parent == ROOT / 'Scripts'} |
                         {str(Path(__file__).resolve().relative_to(ROOT))})
    report = dict(status='INCOMPLETE', comparisonOnlyFixtureNotNewExecution=True,
        rawEvidenceModified=False, preparePEInvoked=False, nativeBuildInvoked=False, phoneUsed=False,
        sourceSHA256={name: sha(ROOT / name) for name in source_names}, alteredEvidenceRejected=[])
    for name in source_names:
        target = evidence_folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())

    def reject(label, call):
        try:
            call()
        except (AssertionError, KeyError, ValueError, TypeError) as error:
            report['alteredEvidenceRejected'].append(dict(label=label, reason=type(error).__name__ + ': ' + str(error)))
        else:
            raise AssertionError('Altered batch evidence accepted: ' + label)

    try:
        evidence = load_preparation()
        before, recipe, manifest = evidence['before'], evidence['recipe'], evidence['manifest']
        inputs = [read(BASE / name) for name in (
            'gta-cpuid-startup-v1/receipt.json', 'gta-vm-forwarder-startup-v1/receipt.json',
            'gta-allocation-helper-startup-v1/receipt.json', 'gta-metadata-list-startup-v1/receipt.json',
            'gta-second-pool-startup-v1/receipt.json')]
        after = copy.deepcopy(before)
        after.update(previousStartupReceiptSHA256=evidence['beforeSHA256'],
            preparedReceiptSHA256=evidence['recipeSHA256'], manifestSHA256=evidence['manifestSHA256'],
            capturedBatchPreparationReceiptSHA256=evidence['recipeSHA256'],
            capturedBatchPriorSemanticsVerified=True, capturedBatchWindowCount=64, capturedBatchBytes=122221,
            preparedDispatchUnchanged=False, onlyObservedCodeCoverageChanged=True,
            priorSupportedOperationsIdentical=True,
            onlyMissingPlaceholderReplaced=copy.deepcopy(recipe['uncoveredStopsReplaced']),
            uncoveredStopsReplaced=copy.deepcopy(recipe['uncoveredStopsReplaced']),
            boundaryStopsExpanded=copy.deepcopy(recipe['boundaryStopsExpanded']))
        after['result']['nativeInstructions'] += 1
        after['result']['sliceSamples'][-1]['instructions'] = after['result']['nativeInstructions']
        original_fixture = copy.deepcopy(after)
        report['validComparison'] = compare_prefix(*inputs, before, after, manifest)
        assert after == original_fixture
        report['independentPreparationProof'] = evidence['proof']
        mutations = {
            'wrongBatchReceipt': lambda x: x.update(capturedBatchPreparationReceiptSHA256='0' * 64),
            'wrongPreparedReceipt': lambda x: x.update(preparedReceiptSHA256='0' * 64),
            'wrongManifestBinding': lambda x: x.update(manifestSHA256='0' * 64),
            'wrongPreviousRun': lambda x: x.update(previousStartupReceiptSHA256='0' * 64),
            'semanticsNotVerified': lambda x: x.update(capturedBatchPriorSemanticsVerified=False),
            'wrongWindowCount': lambda x: x.update(capturedBatchWindowCount=65),
            'wrongByteCount': lambda x: x.update(capturedBatchBytes=122220),
            'obsoleteRawCoverageLabel': lambda x: x.update(onlyMissingPlaceholderReplaced=[str(0x12e6dbc)]),
            'wrongUncoveredList': lambda x: x.update(uncoveredStopsReplaced=[]),
            'wrongBoundaryList': lambda x: x.update(boundaryStopsExpanded=[]),
            'unchangedDispatchClaim': lambda x: x.update(preparedDispatchUnchanged=True),
            'oldSemanticsChanged': lambda x: x.update(priorSupportedOperationsIdentical=False),
            'runtimeChanged': lambda x: x.update(runtimeCSourcesUnchanged=False),
            'compilerChanged': lambda x: x.update(compilerUnchanged=False),
            'skippedGuestCode': lambda x: x.update(originalGuestInstructionsSkipped=1),
            'wrongOldAPI': lambda x: x['result']['apiTrace'][0].update(raxAfter='0x0'),
            'wrongAllocation': lambda x: x['result']['apiTrace'][264].update(raxAfter='0x0'),
            'wrongCriticalOutput': lambda x: x['result']['apiTrace'][266]['outputAfter'].update(hex='00' * 40),
            'missingEstablishedRecord': lambda x: x['result']['apiTrace'].pop(),
            'wrongLateDecode': lambda x: x['result']['apiTrace'][269]['arguments'].__setitem__(0, '0x0'),
            'wrongLateEncode': lambda x: x['result']['apiTrace'][272].update(raxAfter='0x0'),
            'noNativeAdvance': lambda x: x['result'].update(nativeInstructions=before['result']['nativeInstructions']),
            'wrongVMProfile': lambda x: x['guestVMProfile'].update(bytes=0x40000000),
            'changedInstructionCeiling': lambda x: x.update(instructionCeiling=x['instructionCeiling'] + 1),
        }
        for label, mutate in mutations.items():
            bad = copy.deepcopy(after); mutate(bad)
            reject(label, lambda bad=bad: compare_prefix(*inputs, before, bad, manifest))
        bad = copy.deepcopy(after)
        command = next(command for command in bad['commands'] if '-DJN_PREPARED_MAC_STARTUP_VM_2G=1' in command)
        command.remove('-DJN_PREPARED_MAC_STARTUP_VM_2G=1'); command.insert(1, '-DJN_PREPARED_MAC_STARTUP_VM_2G=1')
        reject('profileFlagBeforeCompiler', lambda: compare_prefix(*inputs, before, bad, manifest))
        bad_manifest = copy.deepcopy(manifest)
        first_supported = next(address for address, operation in evidence['model'][1]['operations'].items()
                               if operation.get('control') != 'unsupported')
        bad_manifest['operations'][first_supported]['length'] += 1
        reject('suppliedManifestOldOperationChanged', lambda: compare_prefix(*inputs, before, after, bad_manifest))
        pure_mutations = {
            'preparedOldOperationChanged': lambda x: x[2]['operations'][first_supported].update(length=x[2]['operations'][first_supported]['length'] + 1),
            'preparedOldGuardChanged': lambda x: x[2]['operations'][next(a for a, op in x[1]['operations'].items() if 'guardExpectedBytes' in op)].update(guardExpectedBytes='00'),
            'preparedUncoveredListChanged': lambda x: x[0].update(uncoveredStopsReplaced=[]),
            'preparedBoundaryListChanged': lambda x: x[0].update(boundaryStopsExpanded=[]),
            'preparedGuardPolicyChanged': lambda x: x[2].update(preparedInstructionGuardVersion=1),
            'preparedRuntimeGenerationEnabled': lambda x: x[2].update(runtimeCodeGeneration=True),
            'preparedRootsChanged': lambda x: x[2].update(executionEntryRoots=[]),
            'preparedProjectionCountChanged': lambda x: x[0].update(inheritedProjectedFunctions=2824),
            'preparedProjectedBodyChanged': lambda x: x[7].__setitem__(x[0]['projectionFunctions'][0]['function'], 'changed body'),
            'preparedCompiledProjectedBodyChanged': lambda x: x[8].__setitem__(x[0]['projectionFunctions'][0]['function'], 'changed compiled body'),
            'preparedPlanBytesChanged': lambda x: x[3]['executionWindows'][0].update(hex='00'),
            'preparedCompilerSourceChanged': lambda x: x[2]['sourceSHA256'].update(forged='0' * 64),
        }
        for label, mutate in pure_mutations.items():
            bad = copy.deepcopy(evidence['model']); mutate(bad)
            reject(label, lambda bad=bad: verify_batch_model(*bad))
        report.update(status='CAPTURED_BATCH_AND_274_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY',
            captureReceiptSHA256=evidence['beforeSHA256'], preparationReceiptSHA256=evidence['recipeSHA256'],
            manifestSHA256=evidence['manifestSHA256'], coveragePlanSHA256=recipe['coveragePlanSHA256'],
            comparisonOnlyCoverageLabel='onlyMissingPlaceholderReplaced',
            rawCoverageLabels=dict(uncoveredStopsReplaced=recipe['uncoveredStopsReplaced'],
                                   boundaryStopsExpanded=recipe['boundaryStopsExpanded']),
            rawNativeAPISamplesAndResultsUnmodified=True)
        assert after == original_fixture
        for name, expected in report['sourceSHA256'].items():
            assert sha(ROOT / name) == expected
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['evidenceSourceSHA256'] = {str(path.relative_to(evidence_folder)): sha(path)
            for path in evidence_folder.rglob('*') if path.is_file()}
        with output.open('x') as stream:
            stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], alteredEvidenceRejected=len(report['alteredEvidenceRejected']),
                         preparation=report['independentPreparationProof'])))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""CPU-only altered-evidence qualification of the reached BTR/275-record proof."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from compare_jsnow_memory_btr_progress import compare_prefix, load_preparation, verify_btr_model, RVA, COMPILER

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixture(evidence):
    """An owned comparison input, explicitly not a new original execution."""
    after = copy.deepcopy(evidence['before'])
    after.update(previousStartupReceiptSHA256=evidence['beforeSHA256'],
        preparedReceiptSHA256=evidence['recipeSHA256'], manifestSHA256=evidence['manifestSHA256'],
        memoryBTRQualificationSHA256=evidence['qualificationSHA256'],
        preparedDispatchUnchanged=False, compilerUnchanged=False, onlyObservedCodeCoverageChanged=False,
        onlyMissingPlaceholderReplaced=[], onlyReachedUnsupportedInstructionChanged=[str(RVA)],
        priorSupportedOperationsIdentical=True, capturedCodeWindowsUnchanged=True)
    after['result']['nativeInstructions'] += 1
    after['result']['sliceSamples'][-1]['instructions'] = after['result']['nativeInstructions']
    return after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.relative_to(ROOT / 'Reports/local')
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
            report['alteredEvidenceRejected'].append(dict(label=label,
                reason=type(error).__name__ + ': ' + str(error)))
        else:
            raise AssertionError('Altered BTR evidence accepted: ' + label)

    try:
        evidence = load_preparation()
        before, manifest = evidence['before'], evidence['manifest']
        inputs = [read(BASE / name) for name in (
            'gta-cpuid-startup-v1/receipt.json', 'gta-vm-forwarder-startup-v1/receipt.json',
            'gta-allocation-helper-startup-v1/receipt.json', 'gta-metadata-list-startup-v1/receipt.json',
            'gta-second-pool-startup-v1/receipt.json')]
        after = fixture(evidence)
        original_fixture = copy.deepcopy(after)
        report['validComparison'] = compare_prefix(*inputs, before, after, manifest)
        assert after == original_fixture
        report['independentPreparationProof'] = evidence['proof']
        mutations = {
            'wrongPreparationReceipt': lambda x: x.update(preparedReceiptSHA256='0' * 64),
            'wrongManifest': lambda x: x.update(manifestSHA256='0' * 64),
            'wrongPreviousCapture': lambda x: x.update(previousStartupReceiptSHA256='0' * 64),
            'wrongBTRQualification': lambda x: x.update(memoryBTRQualificationSHA256='0' * 64),
            'falseCompilerUnchangedClaim': lambda x: x.update(compilerUnchanged=True),
            'falseCoverageOnlyClaim': lambda x: x.update(onlyObservedCodeCoverageChanged=True),
            'obsoleteRawPlaceholderLabel': lambda x: x.update(onlyMissingPlaceholderReplaced=[str(0x12e6dbc)]),
            'wrongReachedInstruction': lambda x: x.update(onlyReachedUnsupportedInstructionChanged=[str(RVA + 1)]),
            'oldOperationsNotPreserved': lambda x: x.update(priorSupportedOperationsIdentical=False),
            'windowsChanged': lambda x: x.update(capturedCodeWindowsUnchanged=False),
            'falseUnchangedDispatchClaim': lambda x: x.update(preparedDispatchUnchanged=True),
            'runtimeChanged': lambda x: x.update(runtimeCSourcesUnchanged=False),
            'skippedOriginalInstructions': lambda x: x.update(originalGuestInstructionsSkipped=1),
            'wrongFirstAPI': lambda x: x['result']['apiTrace'][0].update(raxAfter='0x0'),
            'wrongPriorAllocation': lambda x: x['result']['apiTrace'][264].update(raxAfter='0x0'),
            'wrongPriorCriticalOutput': lambda x: x['result']['apiTrace'][266]['outputAfter'].update(hex='00' * 40),
            'wrongPriorDecode': lambda x: x['result']['apiTrace'][269]['arguments'].__setitem__(0, '0x0'),
            'wrongPriorEncode': lambda x: x['result']['apiTrace'][272].update(raxAfter='0x0'),
            'missingRecord275': lambda x: x['result']['apiTrace'].pop(),
            'record275WrongName': lambda x: x['result']['apiTrace'][274].update(function='LeaveCriticalSection'),
            'record275WrongOutput': lambda x: x['result']['apiTrace'][274].update(raxAfter='0x0'),
            'record275WrongArgument': lambda x: x['result']['apiTrace'][274]['arguments'].__setitem__(0, '0x0'),
            'record275WrongStackSlot': lambda x: x['result']['apiTrace'][274]['stackArgumentSlots'][0].update(value='0x0'),
            'noNativeAdvance': lambda x: x['result'].update(nativeInstructions=before['result']['nativeInstructions']),
            'VMProfileChanged': lambda x: x['guestVMProfile'].update(bytes=0x40000000),
            'instructionCeilingChanged': lambda x: x.update(instructionCeiling=x['instructionCeiling'] + 1),
        }
        for label, mutate in mutations.items():
            bad = copy.deepcopy(after)
            mutate(bad)
            reject(label, lambda bad=bad: compare_prefix(*inputs, before, bad, manifest))
        bad = copy.deepcopy(after)
        command = next(command for command in bad['commands'] if '-DJN_PREPARED_MAC_STARTUP_VM_2G=1' in command)
        command.remove('-DJN_PREPARED_MAC_STARTUP_VM_2G=1')
        command.insert(1, '-DJN_PREPARED_MAC_STARTUP_VM_2G=1')
        reject('VMProfileFlagBeforeCompiler', lambda: compare_prefix(*inputs, before, bad, manifest))
        old_address = next(address for address, operation in evidence['model']['old']['operations'].items()
                           if operation.get('control') != 'unsupported')
        bad_manifest = copy.deepcopy(manifest)
        bad_manifest['operations'][old_address]['length'] += 1
        reject('suppliedManifestOldOperationChanged', lambda: compare_prefix(*inputs, before, after, bad_manifest))
        pure_mutations = {
            'oldOperationChanged': lambda x: x['manifest']['operations'][old_address].update(length=99),
            'previousBTSOperationChanged': lambda x: x['manifest']['operations'][str(0x17f870e)]['special'].__setitem__(3,
                '    prepared_write(operand,previous&~UINT64_C(32768),4);'),
            'oldOperationWindowHashChanged': lambda x: x['manifest']['operations'][str(RVA)].update(codeWindowSHA256='0' * 64),
            'BTRGuardChanged': lambda x: x['manifest']['operations'][str(RVA)].update(guardExpectedBytes='0fba711810'),
            'BTRAllowsReadOnlyMemory': lambda x: x['manifest']['operations'][str(RVA)]['special'].__setitem__(0,
                '    uint8_t *operand=jn_prepared_memory(cpu,UINT64_C(24)+cpu->reg[1],4,0);'),
            'BTRClearsWrongBit': lambda x: x['manifest']['operations'][str(RVA)]['special'].__setitem__(3,
                '    prepared_write(operand,previous&~UINT64_C(16384),4);'),
            'BTRFlagsChanged': lambda x: x['manifest']['operations'][str(RVA)]['special'].__setitem__(4,
                '    cpu->flags=0;'),
            'newContinuationGuardChanged': lambda x: x['manifest']['operations'][str(RVA + 5)].update(guardExpectedBytes='482bcb'),
            'guardPolicyChanged': lambda x: x['manifest'].update(preparedInstructionGuardVersion=1),
            'runtimeGenerationEnabled': lambda x: x['manifest'].update(runtimeCodeGeneration=True),
            'rootsChanged': lambda x: x['manifest'].update(executionEntryRoots=[]),
            'capturedByteChanged': lambda x: x['windows'][0].update(hex='00'),
            'windowLimitRaised': lambda x: x['manifest'].update(executionWindowByteLimit=262144),
            'unrelatedCompilerEdit': lambda x: x.update(newCompiler=x['newCompiler'] + '\n# unrelated change\n'),
            'previousBTSCompilerBranchChanged': lambda x: x.update(newCompiler=x['newCompiler'].replace(
                'previous|{C(1<<bit)}', 'previous&~{C(1<<bit)}')),
            'oldCompilerFreezeChanged': lambda x: x.update(oldCompiler=x['oldCompiler'] + '\n'),
            'freezeBoundToWrongCapture': lambda x: x['freeze'].update(priorCaptureSHA256='0' * 64),
            'manifestCompilerBindingChanged': lambda x: x['manifest']['sourceSHA256'].update({COMPILER: '0' * 64}),
            'qualificationBindingChanged': lambda x: x['recipe'].update(instructionQualificationSHA256='0' * 64),
            'qualificationCasesAltered': lambda x: x['qualification']['peCases'][0].update(passed=False),
            'qualificationReadOnlyControlsMissing': lambda x: x['qualification']['hardwareAndPermissionChecks'][0].update(readOnlyRejections=0),
            'qualificationZFPolicyChanged': lambda x: x['qualification'].update(ZFUnchangedRequired=False),
            'projectedBodyChanged': lambda x: x['newFunctions'].__setitem__(x['recipe']['projectionFunctions'][0]['function'], 'changed'),
            'compiledProjectedBodyChanged': lambda x: x['unitFunctions'].__setitem__(x['recipe']['projectionFunctions'][0]['function'], 'changed'),
            'priorNonprojectedBodyChanged': lambda x: x['newFunctions'].__setitem__(next(name for name in x['oldFunctions']
                if name not in {item['function'] for item in x['recipe']['projectionFunctions']}), 'changed'),
            'projectionParentChanged': lambda x: x['manifest']['nativeStateProjection'].update(parentReceiptSHA256='0' * 64),
            'unrelatedUnsupportedStopRemoved': lambda x: x['manifest']['unsupportedInstructions'].pop(),
        }
        for label, mutate in pure_mutations.items():
            bad = copy.deepcopy(evidence['model'])
            mutate(bad)
            reject(label, lambda bad=bad: verify_btr_model(bad))
        assert len(report['alteredEvidenceRejected']) >= 10
        report.update(status='REACHED_MEMORY_BTR_AND_275_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY',
            captureReceiptSHA256=evidence['beforeSHA256'], preparationReceiptSHA256=evidence['recipeSHA256'],
            manifestSHA256=evidence['manifestSHA256'], instructionQualificationSHA256=evidence['qualificationSHA256'],
            compilerBeforeManifestSHA256=evidence['freezeSHA256'],
            comparisonOnlyScopeLabels=report['validComparison']['comparisonOnlyScopeLabels'],
            rawScopeLabels=dict(compilerUnchanged=False, onlyObservedCodeCoverageChanged=False,
                onlyMissingPlaceholderReplaced=[], onlyReachedUnsupportedInstructionChanged=[str(RVA)]),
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

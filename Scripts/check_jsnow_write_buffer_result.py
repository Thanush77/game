#!/usr/bin/env python3
"""Assess original memory-barrier export discovery without claiming callback or worker execution."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text())


def check(path, current=False):
    proof = load(path)
    if proof.get('failure') or proof['status'] == 'INCOMPLETE':
        raise ValueError('Incomplete input ' + str(path))
    for name, digest in proof['sourceSHA256'].items():
        if sha(path.parent / 'sources' / name) != digest or (current and sha(ROOT / name) != digest):
            raise ValueError('Source changed ' + name)
    for name, digest in proof.get('artifactsSHA256', {}).items():
        if sha(path.parent / name) != digest:
            raise ValueError('Artifact changed ' + name)
    for name, digest in proof.get('reusedTranslationObjectsSHA256', {}).items():
        if sha(Path(name)) != digest:
            raise ValueError('Reused object changed ' + name)
    return proof


def observed_name(call):
    value = call['inputString']
    raw = bytes.fromhex(value['hex'])
    if value['unitBytes'] != 1 or not value['terminated'] or value['inaccessible'] or value['truncated'] or value['ordinal'] or raw[-1:] != b'\0':
        raise ValueError('Incomplete actual export name')
    return raw[:-1].decode('ascii')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['prior', 'current', 'module-checks', 'write-buffer-checks', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    old = check(args.prior)
    now = check(args.current, True)
    module = check(args.module_checks, True)
    barrier = check(args.write_buffer_checks, True)
    if module['builtinExportCount'] != 48 or barrier['status'] != 'SERIALIZED_GUEST_PROCESS_WRITE_FENCE_AND_REJECTIONS_VERIFIED_NOT_MULTIPROCESSOR_RENDEZVOUS':
        raise ValueError('Qualified module/serialized-process write fence required')
    if now['builtinModuleChecksReceiptSHA256'] != sha(args.module_checks) or now['writeBufferChecksReceiptSHA256'] != sha(args.write_buffer_checks):
        raise ValueError('Actual replay does not pin these qualifications')
    before, after = old['result'], now['result']
    if load(args.current.parent / 'reentry.log') != after or sha(ROOT / 'Reports/local/gta-readiness/GTA5.exe') != now['gameSHA256'] or old['gameSHA256'] != now['gameSHA256']:
        raise ValueError('Raw result or original executable changed')
    if old['manifestSHA256'] != now['manifestSHA256'] or before['instructionCeiling'] != after['instructionCeiling'] or old['profileDeadlineSeconds'] != now['profileDeadlineSeconds']:
        raise ValueError('Preparation or limits changed')
    if not now['all41NativeBaselineStatesAndAPIsMatch'] or not now['correctedEntryFirstWriteMeaningfulStateMatches'] or before['targetInstructions'] != after['targetInstructions']:
        raise ValueError('Verified original prefix changed')
    if any(now[n] for n in ['gameFilePatched', 'guestCheckpointRestored', 'originalGuestInstructionsSkipped']) or after['interpreterInstructions']:
        raise ValueError('Original execution contract changed')
    trace = after['apiTrace']
    if len(trace) != after['apiCalls'] or len(trace) <= len(before['apiTrace']) or after['apiTraceTruncated'] or any(not call['function'] for call in trace):
        raise ValueError('Incomplete trace or unnamed native invocation needs further investigation')
    bodies={'FlushProcessWriteBuffers','CreateThreadpoolWait','SetThreadpoolWait','WaitForThreadpoolWaitCallbacks','CloseThreadpoolWait','CreateThreadpoolTimer','SetThreadpoolTimer','WaitForThreadpoolTimerCallbacks','CloseThreadpoolTimer','IsThreadpoolTimerSet','SetThreadStackGuarantee','CreateSemaphoreExW','ReleaseSemaphore','WaitForSingleObject','WaitForSingleObjectEx','CloseHandle',
            'FlsAlloc','FlsFree','FlsGetValue','FlsSetValue','InitializeCriticalSectionEx'}
    if any(call['function'] in bodies for call in trace):
        raise ValueError('A newly invoked body requires a separate argument/state assessment')
    for b, c in zip(before['apiTrace'][:-1], trace[:len(before['apiTrace'])-1]):
        if any(b[n] != c[n] for n in ['ip', 'function', 'library', 'handled']) or b.get('inputString') != c.get('inputString'):
            raise ValueError('Earlier API control path changed')
    image = (args.module_checks.parent / 'kernel32-jsnow.dll').read_bytes()
    functions, names, ordinals = struct.unpack_from('<III', image, 0x2000 + 28)
    count = struct.unpack_from('<I', image, 0x2000 + 24)[0]
    exports = {}
    for i in range(count):
        start = struct.unpack_from('<I', image, names + i * 4)[0]
        end = image.index(b'\0', start)
        index = struct.unpack_from('<H', image, ordinals + i * 2)[0]
        rva = struct.unpack_from('<I', image, functions + index * 4)[0]
        exports[image[start:end].decode('ascii')] = 0x76000000 + rva
    handled_lookups = [call for call in trace if call['function'] == 'GetProcAddress' and call['handled']]
    for call in handled_lookups:
        name = observed_name(call)
        if call['arguments'][0] != '0x76000000' or name not in exports or int(call['raxAfter'],16) != exports[name]:
            raise ValueError('An earlier or new handled lookup disagrees with the qualified module')
    passed = trace[len(before['apiTrace'])-1:-1]
    if not passed or passed[0]['ip'] != before['resumeAddress'] or observed_name(passed[0]) != 'FlushProcessWriteBuffers':
        raise ValueError('The actual reached write-fence request did not pass')
    for call in passed:
        name=observed_name(call)
        if call['function'] != 'GetProcAddress' or not call['handled'] or name not in exports or int(call['raxAfter'],16) != exports[name] or call['lastErrorBefore'] != call['lastErrorAfter']:
            raise ValueError('New observed export lookup did not match the qualified module')
    rejected = trace[-1]
    if rejected['function'] != 'GetProcAddress' or rejected['handled'] or after['status'] != 9 or rejected['raxBefore'] != rejected['raxAfter'] or rejected['lastErrorBefore'] != rejected['lastErrorAfter']:
        raise ValueError('Next actual boundary needs a different investigation')
    next_name = observed_name(rejected)
    if next_name in exports:
        raise ValueError('A registered export failed unexpectedly')
    final = after['sliceSamples'][-1]
    output = args.output.resolve()
    output.relative_to(ROOT / 'Reports/local')
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve()
    (output / source.name).write_bytes(source.read_bytes())
    columns=['call','ip','library','function','arguments','handled','raxBefore','raxAfter',
             'lastErrorBefore','lastErrorAfter','lastErrorBeforeReadable','lastErrorAfterReadable',
             'inputString','outputBefore','outputAfter']
    table='\t'.join(columns)+'\n'
    for call in trace:
        table+='\t'.join(json.dumps(call.get(name),ensure_ascii=True,separators=(',',':')) for name in columns)+'\n'
    (output/'actual-api-trace.tsv').write_text(table)
    proof = {
        'status': 'ACTUAL_ORIGINAL_WRITE_FENCE_EXPORT_LOOKUP_PASSES_NEXT_REQUEST_CAPTURED_NOT_FENCE_INVOCATION_OR_GAMEPLAY',
        'assessmentSourceSHA256': sha(source), 'priorReceiptSHA256': sha(args.prior),
        'currentReceiptSHA256': sha(args.current), 'moduleChecksReceiptSHA256': sha(args.module_checks),
        'writeBufferChecksReceiptSHA256': sha(args.write_buffer_checks),
        'actualPassedLookups': passed, 'newlyResolvedExports':[observed_name(call) for call in passed], 'nextActualLookup': rejected, 'nextRequestedExport': next_name,
        'nativeCounter': after['nativeInstructions'], 'nativeCounterDelta': after['nativeInstructions'] - before['nativeInstructions'],
        'postRewriteCounter': now['postEntryNativeInstructions'], 'apiAttempts': after['apiCalls'],
        'handledServices': sum(bool(call['handled']) for call in trace), 'finalPC': after['resumeAddress'], 'finalStatus': after['status'],
        'finalRegisters': final['registers'], 'finalFlags': final['flags'], 'finalStack': final['stackMemory'],
        'finalImageProbes': final['imageProbes'], 'apiTraceTableSHA256':sha(output/'actual-api-trace.tsv'),
        'observerStackArgumentsBeyondFourthCaptured':False,
        'writeFenceAPIActuallyInvokedInGTA':False, 'waitAPIActuallyInvokedInGTA':False, 'timerAPIActuallyInvokedInGTA':False, 'workerThreadActuallyExecuted':False, 'stackGuaranteeAPIActuallyInvokedInGTA': False, 'semaphoreAPIActuallyInvokedInGTA': False, 'flsAPIActuallyInvokedInGTA': False, 'criticalExAPIActuallyInvokedInGTA': False,
        'serializedGuestWriteFenceIndependentlyComponentQualified':True, 'concurrentGuestWorkersQualified':False, 'hostWideIPIPerformed':False, 'workerSchedulerImplemented':False, 'actualReturnMatchesParsedQualifiedModule': True,
        'limitsUnchanged': True, 'windowsStartupOrAPIOracle': False, 'independentLocalCPUCheckPerformed': False,
        'allObservedHandledExportLookupsMatchParsedModule':True, 'handledExportLookupsChecked':len(handled_lookups),
        'startupComplete': False, 'graphicsInitialized': False, 'gameplayQualified': False,
        'phoneRuntimeUsed': False, 'fpsQualified': False, 'longSessionHeatQualified': False,
    }
    (output / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
    print(json.dumps({n: proof[n] for n in ['status', 'nextRequestedExport', 'nativeCounter', 'apiAttempts', 'handledServices']}))


if __name__ == '__main__':
    main()

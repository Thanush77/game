#!/usr/bin/env python3
"""Assess original export-lookup progress without claiming lock invocation."""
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
            raise ValueError('Reused translation object changed ' + name)
    return proof


def observed_name(call):
    value = call['inputString']
    raw = bytes.fromhex(value['hex'])
    if value['unitBytes'] != 1 or not value['terminated'] or value['inaccessible'] or value['truncated'] or value['ordinal'] or raw[-1:] != b'\0':
        raise ValueError('Incomplete actual export name')
    return raw[:-1].decode('ascii')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['prior', 'current', 'module-checks', 'critical-ex-checks', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    old = check(args.prior)
    now = check(args.current, True)
    module = check(args.module_checks, True)
    lock = check(args.critical_ex_checks, True)
    if module['builtinExportCount'] != 32 or lock['status'] != 'NO_DEBUG_SINGLE_THREAD_CRITICAL_EX_STATE_RECURSION_CAPACITY_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY':
        raise ValueError('Qualified current module and lock subset required')
    if now['builtinModuleChecksReceiptSHA256'] != sha(args.module_checks) or now['criticalExChecksReceiptSHA256'] != sha(args.critical_ex_checks):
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
    if len(trace) != after['apiCalls'] or len(trace) < 39 or after['apiTraceTruncated'] or any(not call['function'] for call in trace):
        raise ValueError('Incomplete trace or unnamed native invocation needs further investigation')
    for b, c in zip(before['apiTrace'][:37], trace[:37]):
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
    passed = trace[37]
    if passed['function'] != 'GetProcAddress' or observed_name(passed) != 'InitializeCriticalSectionEx' or passed['ip'] != before['resumeAddress'] or not passed['handled'] or int(passed['raxAfter'], 16) != exports['InitializeCriticalSectionEx'] or passed['lastErrorBefore'] != passed['lastErrorAfter']:
        raise ValueError('Actual lock export lookup did not pass correctly')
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
    proof = {
        'status': 'ACTUAL_ORIGINAL_CRITICAL_EX_EXPORT_LOOKUP_PASSES_NEXT_REQUEST_CAPTURED_NOT_LOCK_INVOCATION_OR_GAMEPLAY',
        'assessmentSourceSHA256': sha(source), 'priorReceiptSHA256': sha(args.prior),
        'currentReceiptSHA256': sha(args.current), 'moduleChecksReceiptSHA256': sha(args.module_checks),
        'criticalExChecksReceiptSHA256': sha(args.critical_ex_checks),
        'actualPassedLookup': passed, 'nextActualLookup': rejected, 'nextRequestedExport': next_name,
        'nativeCounter': after['nativeInstructions'],
        'nativeCounterDelta': after['nativeInstructions'] - before['nativeInstructions'],
        'postRewriteCounter': now['postEntryNativeInstructions'], 'apiAttempts': after['apiCalls'],
        'handledServices': sum(bool(call['handled']) for call in trace),
        'finalPC': after['resumeAddress'], 'finalStatus': after['status'],
        'finalRegisters': final['registers'], 'finalFlags': final['flags'], 'finalStack': final['stackMemory'],
        'criticalExAPIActuallyInvokedInGTA': False, 'flsAPIActuallyInvokedInGTA': False,
        'lockSubsetIndependentlyComponentQualified': True, 'actualReturnMatchesParsedQualifiedModule': True,
        'limitsUnchanged': True, 'windowsStartupOrAPIOracle': False, 'independentLocalCPUCheckPerformed': False,
        'startupComplete': False, 'graphicsInitialized': False, 'gameplayQualified': False,
        'phoneRuntimeUsed': False, 'fpsQualified': False, 'longSessionHeatQualified': False,
    }
    (output / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
    print(json.dumps({n: proof[n] for n in ['status', 'nextRequestedExport', 'nativeCounter', 'apiAttempts', 'handledServices']}))


if __name__ == '__main__':
    main()

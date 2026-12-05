#!/usr/bin/env python3
"""Faster, guarded original-x86 startup diagnosis; no product runtime change.

First qualify block accounting/state against actual scan/first-write/v16 events.
Only a successful, source-bound prefix receipt permits the separate larger run.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation', type=Path, required=True)
    parser.add_argument('--first-write', type=Path, required=True)
    parser.add_argument('--phase-evidence', type=Path, required=True)
    parser.add_argument('--prefix-evidence', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'block-reference'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Sole build/execution lane occupied')
    import unicorn
    package = Path(unicorn.__file__).parent
    observation = args.observation.resolve()
    prepared = observation / 'prepared'
    receipt = json.loads((observation / 'receipt.json').read_text())
    first = json.loads(args.first_write.read_text())
    phase = json.loads(args.phase_evidence.read_text())
    if receipt['status'] != 'ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED' or receipt.get('failure'):
        raise ValueError('Completed original observation required')
    if first['status'] != 'ACTUAL_ORIGINAL_FIRST_IMAGE_REWRITE_MATCHES_QUALIFIED_MODEL_NOT_GAMEPLAY':
        raise ValueError('Actual original first-write observation required')
    if first['baselineReceiptSHA256'] != sha(observation / 'receipt.json'):
        raise ValueError('Different original first-write baseline')
    if phase['status'] != 'RECORDED_POST_SCAN_FRAME_MATCHES_BOUNDED_ORIGINAL_PROCESSING_MODEL_NOT_GAMEPLAY' or phase['observationReceiptSHA256'] != sha(observation / 'receipt.json'):
        raise ValueError('Original phase-work evidence required')
    manifest = json.loads((prepared / 'manifest.json').read_text())
    if sha(prepared / 'manifest.json') != receipt['manifestSHA256']:
        raise ValueError('Original manifest changed')
    for name, digest in {**manifest['translationUnits'], **manifest['binaryAssets']}.items():
        if sha(prepared / name) != digest:
            raise ValueError('Prepared artifact changed: ' + name)
    if manifest['tls']['callbacks']:
        raise ValueError('Unqualified initial TLS callbacks')
    calls = receipt['result']['apiTrace']
    if receipt['result']['apiTraceTruncated'] or calls != first['result']['apiTrace']:
        raise ValueError('Original API outcomes differ')
    for call in calls:
        if call['function'] not in {'GetSystemInfo', 'VirtualQuery', 'VirtualProtect'} or not call['handled']:
            raise ValueError('Unqualified API outcome')
        if not call['lastErrorBeforeReadable'] or not call['lastErrorAfterReadable']:
            raise ValueError('Missing original API state')
    scan = [s for s in receipt['result']['sliceSamples'] if s['ip'] == '0x14354c60c']
    if len(scan) != 1:
        raise ValueError('Actual scan comparison snapshot required')
    events = [scan[0], first['result']['sliceSamples'][-1], receipt['result']['sliceSamples'][-1]]
    names = ['Tests/PreparedStartupBlockReference.c', 'Scripts/check_jsnow_startup_block_reference.py']
    source_hashes = {n: sha(ROOT / n) for n in names}
    library = package / 'lib/libunicorn.2.dylib'
    prefix = None
    if args.prefix_evidence:
        prefix = json.loads(args.prefix_evidence.read_text())
        if prefix.get('failure') or prefix['status'] != 'BLOCK_REFERENCE_MATCHES_THREE_ACTUAL_NATIVE_EVENTS_NOT_WINDOWS_OR_GAMEPLAY':
            raise ValueError('Qualified block-reference prefix required')
        if prefix['sourceSHA256'] != source_hashes or prefix['librarySHA256'] != sha(library) or prefix['observationReceiptSHA256'] != sha(observation / 'receipt.json'):
            raise ValueError('Prefix sources/library/input changed')
        for n, h in prefix['artifactSHA256'].items():
            if sha(args.prefix_evidence.parent / n) != h:
                raise ValueError('Qualified prefix artifact changed')
        # Full-phase lower bound and measured prefix justify this finite
        # diagnostic profile, not an assertion that all startup fits it.
        per_million = prefix['result']['measuredPostScanMillionInstructionsSeconds']
        predicted = prefix['elapsedSeconds'] + per_million * (18000000000 - events[0]['instructions']) / 1000000
        if not per_million > 0 or predicted > 1700:
            raise ValueError('Measured phase does not justify this finite larger observation')
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': source_hashes,
        'observationReceiptSHA256': sha(observation / 'receipt.json'),
        'firstWriteReceiptSHA256': sha(args.first_write), 'phaseEvidenceSHA256': sha(args.phase_evidence),
        'gameSHA256': receipt['gameSHA256'], 'manifestSHA256': receipt['manifestSHA256'],
        'librarySHA256': sha(library), 'engineVersion': unicorn.__version__,
        'headerSHA256': {p.name: sha(p) for p in (package / 'include/unicorn').glob('*.h')},
        'instructionCeiling': 18000000000 if prefix else 1600000000,
        'outerDeadlineSeconds': 2100 if prefix else 200,
        'productRuntimeUnchanged': True, 'originalGuestInstructionsSkipped': 0,
        'originalChecksSkipped': False, 'guestCheckpointRestored': False,
        'independentWindowsLoader': False, 'independentWindowsAPIs': False,
        'originalGameCodeVersionExecuted': False, 'phoneUsed': False, 'gameplayQualified': False,
        'commands': []}
    for name in names:
        target = out / 'sources' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    def u(value):
        return 'UINT64_C(' + str(int(value, 16) if isinstance(value, str) else value) + ')'
    def array(values):
        return '{' + ','.join(u(v) for v in values) + '}'
    def window(value):
        data = bytes.fromhex(value['hex'])
        if value['bytes'] > 384 or (value['readable'] and value['bytes'] != len(data)):
            raise ValueError('Malformed native window')
        return '{' + ','.join([u(value['address']), str(value['bytes']), str(int(value['readable'])),
            '{' + (','.join(map(str, data)) or '0') + '}']) + '}'
    def target(call):
        found = {0x7fff00000000 + e['function'] for e in manifest['imports'].values()
            if e['name'] == call['function'] and e['library'] == call['library']}
        if len(found) != 1:
            raise ValueError('Ambiguous API gateway')
        return found.pop()
    generated = (prepared / 'PreparedProgram.c').read_text()
    match = re.search(r'const JNPreparedSection jn_prepared_sections\[\]=\{(.*?)\};', generated)
    if not match:
        raise ValueError('Sealed section metadata unavailable')
    sections = json.loads('[' + match[1].replace('{', '[').replace('}', ']') + ']')
    config = [f'#define IMAGE_BASE {u(0x140000000)}', f'#define IMAGE_BYTES {manifest["imageBytes"]}',
        f'#define MAPPED_BYTES {(manifest["imageBytes"] + 4095) & ~4095}',
        f'#define ENTRY_ADDRESS {u(0x140000000 + manifest["entryRVA"])}',
        f'#define EVENT_COUNT {len(events)}', f'#define CALL_COUNT {len(calls)}',
        f'#define IMPORT_COUNT {len(manifest["imports"])}', f'#define SECTION_COUNT {len(sections)}',
        f'#define TLS_TEMPLATE {manifest["tls"]["templateRVA"]}', f'#define TLS_BYTES {manifest["tls"]["bytes"]}',
        f'#define TLS_INDEX {manifest["tls"]["indexRVA"]}', f'#define OPERATION_COUNT {len(manifest["operations"])}']
    config += ['static const Section sections[]={' + ','.join('{' + ','.join(map(str, s)) + '}' for s in sections) + '};',
        'static const Import imports[]={' + ','.join('{' + str(rva) + ',' + str(e['function']) + '}' for rva, e in manifest['imports'].items()) + '};',
        'static const Operation operations[]={' + ','.join('{' + ','.join([str(a), str(op['length']), str(int(op.get('control') != 'unsupported' and bool(op['allowed'] or op.get('special'))))]) + '}'
            for a, op in sorted((int(k), v) for k, v in manifest['operations'].items())) + '};']
    config += ['static const Sample events[]={' + ','.join('{' + ','.join([u(s['instructions']), u(s['apiCalls']), u(s['ip']),
        array(s['registers']), str(s['flags']), window(s['stackMemory']), '{' + ','.join(window(w) for w in s['imageProbes']) + '}']) + '}' for s in events) + '};']
    config += ['static const Call calls[]={' + ','.join('{' + ','.join([u(target(c)), u(c['ip']), array(c['arguments']), u(c['raxBefore']),
        u(c['raxAfter']), str(c['lastErrorBefore']), str(c['lastErrorAfter']), str(int(c['function'] == 'VirtualProtect')),
        window(c['outputBefore']), window(c['outputAfter'])]) + '}' for c in calls) + '};']
    (out / 'block-reference-config.h').write_text('\n'.join(config) + '\n')
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW BLOCK REFERENCE sole sequential lane ' + out.name + '\n')
    def run(command, name, timeout):
        command = list(map(str, command))
        proof['commands'].append(command)
        with (out / (name + '.log')).open('w') as stdout, (out / (name + '-progress.log')).open('w') as stderr:
            p = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=timeout)
        p.check_returncode()
        return (out / (name + '.log')).read_text()
    try:
        if prefix:
            executable = args.prefix_evidence.parent / 'block-reference'
            if sha(out / 'block-reference-config.h') != prefix['artifactSHA256']['block-reference-config.h']:
                raise ValueError('Qualified prefix configuration differs')
            proof['prefixReceiptSHA256'] = sha(args.prefix_evidence)
            proof['prefixPredictedSecondsForCap'] = predicted
            proof['reusedExecutableSHA256'] = sha(executable)
        else:
            executable = out / 'block-reference'
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                '-I', package / 'include', '-I', out, ROOT / names[0], library,
                '-Wl,-rpath,' + str(library.parent), '-o', executable], 'build', 90)
            proof['guardFixture'] = json.loads(run([executable, prepared / 'PreparedImage.bin', 'guard-fixture'], 'guard', 10))
            if not proof['guardFixture']['changedBlockStoppedBeforeExecution']:
                raise ValueError('Changed-block stop did not prevent execution')
            proof['unknownAPIFixture'] = json.loads(run([executable, prepared / 'PreparedImage.bin', 'unknown-api-fixture'], 'unknown-api', 10))
            if not proof['unknownAPIFixture']['unknownAPIStoppedBeforeExecution']:
                raise ValueError('Unknown API did not stop before execution')
            proof['negativeAPI'] = json.loads(run([executable, prepared / 'PreparedImage.bin', 'negative-api'], 'negative-api', 10))
            if proof['negativeAPI']['failure'] != 'api-argument-difference' or proof['negativeAPI']['apiRepliesReplayed']:
                raise ValueError('Wrong API expectation was not rejected')
        started = time.monotonic()
        proof['result'] = json.loads(run([executable, prepared / 'PreparedImage.bin', 'reentry' if prefix else 'prefix'],
            'reference', 2100 if prefix else 200))
        proof['elapsedSeconds'] = time.monotonic() - started
        result = proof['result']
        if not result['failure'] and not result['emulatorError'] and not result['engineTimeLimitReached'] and result['prefixMatched']:
            proof['status'] = ('BLOCK_REFERENCE_CAPTURED_CHANGED_CODE_BEFORE_EXECUTION_NOT_GAMEPLAY' if result['changedBlockReached']
                else 'BLOCK_REFERENCE_MATCHES_THREE_ACTUAL_NATIVE_EVENTS_NOT_WINDOWS_OR_GAMEPLAY')
        else:
            proof['status'] = 'BLOCK_REFERENCE_STOPPED_FOR_INVESTIGATION'
        if any(sha(ROOT / n) != h for n, h in source_hashes.items()) or sha(library) != proof['librarySHA256']:
            raise ValueError('Sources/library changed')
        artifacts = ['block-reference-config.h', 'reference.log', 'reference-progress.log']
        if not prefix:
            artifacts += ['block-reference', 'build.log', 'guard.log', 'unknown-api.log', 'negative-api.log']
        proof['artifactSHA256'] = {n: sha(out / n) for n in artifacts}
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        proof['status'] = 'INCOMPLETE'
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW BLOCK REFERENCE DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({k: proof[k] for k in ['status', 'elapsedSeconds', 'result']}))


if __name__ == '__main__':
    main()

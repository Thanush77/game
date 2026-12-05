#!/usr/bin/env python3
"""Check real transition evidence and reject corrupted copies of its snapshots.

No guest execution, trace repair, clock substitution or source receipt mutation.
This validates a diagnostic analyzer, not Windows equivalence or gameplay.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ANALYZER = ROOT / 'Scripts/analyze_jsnow_callback_transition.py'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', type=Path, required=True)
    parser.add_argument('--after', type=Path, required=True)
    parser.add_argument('--prepared', type=Path, required=True)
    parser.add_argument('--transition', required=True,
                        choices=('callback', 'processor', 'topology', 'filesystem', 'dll-search', 'locale', 'comparison', 'date', 'locale-info', 'time', 'user-locale-name'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    before, after, prepared = args.before.resolve(), args.after.resolve(), args.prepared.resolve()
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(exist_ok=False)
    sources = [Path(__file__).resolve(), ANALYZER, before, after, prepared / 'manifest.json']
    sealed = {str(p.relative_to(ROOT)): sha(p) for p in sources}
    record = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
              'sourceSHA256': sealed, 'commands': [], 'negativeCases': [],
              'originalReceiptsModified': False, 'guestExecution': False,
              'independentWindowsOracle': False, 'gameplayQualified': False}

    def save():
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')

    def run(candidate, label):
        destination = out / (label + '-analysis.json')
        command = [sys.executable, str(ANALYZER), '--transition', args.transition,
                   '--before', str(before), '--after', str(candidate), '--prepared', str(prepared),
                   '--output', str(destination)]
        record['commands'].append(command)
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=30)
        (out / (label + '.stdout')).write_text(result.stdout)
        (out / (label + '.stderr')).write_text(result.stderr)
        return result, destination

    save()
    try:
        result, positive = run(after, 'valid')
        if result.returncode != 0 or not positive.exists():
            raise ValueError('Actual unmodified transition must pass before negative checks')
        expected = 'ACTUAL_' + args.transition.upper() + '_LOOKUP_PASSED_AND_CLOCK_DERIVED_TRACE_DIFFERENCES_EXPLAINED_NOT_WINDOWS_OR_GAMEPLAY'
        if json.loads(positive.read_text())['status'] != expected:
            raise ValueError('Unexpected positive analyzer result')
        record['validTransitionSHA256'] = sha(positive)
        actual = json.loads(after.read_text())
        if actual.get('failure') or actual['status'] != 'CURRENT_CALLBACK_BACKEND_ORIGINAL_NATIVE_STARTUP_OBSERVED_FOR_INVESTIGATION_NOT_GAMEPLAY':
            raise ValueError('Completed original receipt required')
        for label in ('clock', 'flags', 'return-stack'):
            candidate = deepcopy(actual)
            if label == 'clock':
                item = candidate['result']['apiTrace'][25]['outputAfter']
                data = bytearray.fromhex(item['hex'])
                data[0] ^= 1
                item['hex'] = data.hex()
            elif label == 'flags':
                candidate['result']['sliceSamples'][-1]['flags'] ^= 1
            else:
                last = candidate['result']['apiTrace'][-1]
                item = candidate['result']['sliceSamples'][-1]['stackMemory']
                offset = int(last['stackPointer'], 16) - int(item['address'], 16)
                data = bytearray.fromhex(item['hex'])
                if offset < 0 or offset + 8 > len(data):
                    raise ValueError('Final stack return not represented in captured snapshot')
                data[offset] ^= 1
                item['hex'] = data.hex()
            path = out / (label + '.json')
            path.write_text(json.dumps(candidate, indent=2) + '\n')
            result, unexpected = run(path, label)
            if result.returncode == 0 or unexpected.exists() or 'AssertionError' not in result.stderr:
                raise ValueError('Corrupted trace was not rejected by semantic assertion: ' + label)
            record['negativeCases'].append({'kind': label, 'returncode': result.returncode,
                                             'semanticAssertionRejected': True, 'candidateSHA256': sha(path)})
            save()
        for name, digest in sealed.items():
            if sha(ROOT / name) != digest:
                raise ValueError('Analysis input changed during checks: ' + name)
        record['status'] = 'ACTUAL_TRANSITION_ACCEPTED_AND_CORRUPT_CLOCK_FLAGS_RETURN_STACK_REJECTED_NOT_WINDOWS_OR_GAMEPLAY'
    except Exception as error:
        record['failure'] = str(error)
        raise
    finally:
        record['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        record['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in sorted(out.rglob('*'))
                                     if p.is_file() and p.name != 'receipt.json'}
        save()
    print(json.dumps({'status': record['status'], 'negativeCases': len(record['negativeCases'])}))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""OFFLINE ONLY: finite media candidates with stable state-hold tails.

No credentials, Telegram client, networking, decoder or evaluated next-state.
Does not launch a pending network task. Generated media is not a checkpoint
until Telegram actually returns coded computed-state output and reuse qualifies.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import secrets
import sys

ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    a = parser.parse_args()
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    path = ROOT / 'jsnow/Runtime/TelegramMediaCheckpointCandidate.py'
    spec = importlib.util.spec_from_file_location('checkpoint_candidate_builder', path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    original = ROOT / 'jsnow/Runtime/TelegramMediaStateProgram.py'
    prior = ROOT / 'Reports/local/jsnow-telegram-compute-20261107/verified-v1/receipt.json'
    expected = json.loads(prior.read_text())['currentSourceSHA256'][str(original.relative_to(ROOT))]
    if sha(original.read_bytes()) != expected:
        raise ValueError('Prior finite-state source changed; investigate first')
    cases = []
    for index in range(3):
        initial = [i % 2 for i in range(8)]
        program = m.CheckpointCandidate(initial)
        units = [program.bootstrap]
        set_bits = reset_bits = None
        if index:
            set_bits = [secrets.randbits(1) for _ in range(8)]
            reset_bits = [secrets.randbits(1) for _ in range(8)]
            set_bits[0], reset_bits[0] = (1, 0) if index == 1 else (1, 1)
            units.extend(program.next_tick(set_bits, reset_bits))
        stable = len(units) - 1
        units.extend(program.hold(90))
        data = m.candidate_mp4(program.parameter_sets, units)
        name = 'literal-hold-control.mp4' if not index else f'state-hold-candidate-{index}.mp4'
        (out / name).write_bytes(data)
        cases.append({'path': name, 'SHA256': sha(data), 'bytes': len(data),
                      'literalInitialState': initial, 'literalSet': set_bits, 'literalReset': reset_bits,
                      'controlOnly': index == 0, 'pictures': len(units),
                      'stableTailFirstSequence': stable, 'requestedStaticPreviewTimeSeconds': stable / 30,
                      'nominalDurationSeconds': len(units) / 30,
                      'holdPictures': 90, 'nextStateEvaluatedByProducer': False,
                      'thumbnailOrCoverSupplied': False})
    record = {'status': 'OFFLINE_CHECKPOINT_CANDIDATES_PREPARED_NOT_SUBMITTED',
              'createdUTC': datetime.now(timezone.utc).isoformat(), 'cases': cases,
              'sourceSHA256': {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in (Path(__file__), path, original)},
              'priorFiniteEvidenceSHA256': sha(prior.read_bytes()),
              'videoPreviewInventoryField': 'document.video_thumbs',
              'requestedVideoPreviewType': 'v', 'networkUsed': False, 'credentialsRead': False,
              'localMediaDecoderInvoked': False, 'phoneUsed': False, 'gamePayloadBytesRead': 0,
              'automaticLiveRetryScheduled': False, 'serverVideoCheckpointRetrieved': False,
              'residentStateQualified': False, 'checkpointReuseQualified': False,
              'gameExecutorEstablished': False, 'fps120Qualified': False}
    (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'status': record['status'], 'candidateFiles': len(cases),
                      'totalInputBytes': sum(v['bytes'] for v in cases), 'networkUsed': False,
                      'checkpointReuseQualified': False}))


if __name__ == '__main__':
    main()

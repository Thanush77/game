#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline bounded coded-byte comparison; never declares remote computation.

Inputs must be small evidence files, not game assets. No account/session read,
pixel decoder, network call, checkpoint compiler/importer or automatic retry.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'Reports/local/jsnow-telegram-compute-20261107'
MODULE = ROOT / 'jsnow/Runtime/TelegramCodedCheckpointInspection.py'
SPEC = importlib.util.spec_from_file_location('coded_checkpoint_inspected', MODULE)
m = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = m
SPEC.loader.exec_module(m)


def read_evidence(path):
    path = path.resolve()
    path.relative_to(EVIDENCE)
    with path.open('rb') as stream:
        data = stream.read(m.MAX_BYTES + 1)
    if not 0 < len(data) <= m.MAX_BYTES:
        raise m.InspectionStop('FILE_BYTE_BOUND')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--video', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(EVIDENCE)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    record = {'status': 'OFFLINE_CODED_BYTES_INSPECTION_STARTED',
              'startedUTC': datetime.now(timezone.utc).isoformat(),
              'networkUsed': False, 'credentialsRead': False,
              'phoneUsed': False, 'gamePayloadBytesRead': 0,
              'pixelsDecoded': False, 'senderEvaluatesNextState': False,
              'serverOriginEstablished': False, 'checkpointImportImplemented': False,
              'checkpointReuseQualified': False, 'E3Complete': False,
              'gameExecutorEstablished': False, 'gameplayQualified': False,
              'fps120Qualified': False, 'longSessionHeatQualified': False,
              'automaticRetryScheduled': False,
              'sourceSHA256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in (Path(__file__), MODULE)}}
    code = 2
    try:
        source = m.inspect_mp4(read_evidence(args.source))
        video = m.inspect_mp4(read_evidence(args.video))
        record['sourceVideo'] = source.summary()
        record['inputVideo'] = video.summary()
        record['comparison'] = m.compare_coded_video(source, video)
        record['status'] = 'OFFLINE_CODED_BYTES_INSPECTED_NO_STATE_QUALIFICATION'
        code = 0
    except (m.InspectionStop, OSError, ValueError) as error:
        record['status'] = 'CODED_BYTES_INSPECTION_STOPPED_NO_STATE_QUALIFICATION'
        record['stopClass'] = type(error).__name__
        if isinstance(error, m.InspectionStop):
            record['stopReason'] = str(error)  # fixed non-sensitive reason codes
    finally:
        record['sourceUnchanged'] = all(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == h
                                        for p, h in record['sourceSHA256'].items())
        record['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({k: record[k] for k in ('status', 'serverOriginEstablished',
                     'checkpointReuseQualified', 'networkUsed')}))
    return code if record['sourceUnchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

#!/usr/bin/env python3
"""Seal original allocation/metadata evidence without promoting startup to gameplay."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from prepare_jsnow_allocation_helper import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
def read(p): return json.loads(Path(p).read_bytes())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--next-preparation', type=Path)
    args = parser.parse_args()
    names = ['gta-allocation-helper-startup-v1/receipt.json', 'allocation-helper-investigation-v1.json',
             'gta-allocation-metadata-code-v1/receipt.json', 'metadata-prefix-comparison-v1.json',
             'gta-allocation-metadata-startup-v1/receipt.json',
             'gta-allocation-metadata-startup-v2/receipt.json', 'allocation-metadata-investigation-v1.json']
    paths = [BASE / n for n in names]
    if args.next_preparation: paths.append(args.next_preparation.resolve() / 'receipt.json')
    records, historical = [], []
    for path in paths:
        record = read(path)
        if record['status'] == 'INCOMPLETE':
            assert path.parent.name == 'gta-allocation-metadata-startup-v1'
            assert not record['commands'] and 'result' not in record
            for name, digest in record['sourceSHA256'].items():
                assert sha(path.parent / 'sources' / name) == digest, name
            for name, digest in record['artifactSHA256'].items():
                assert sha(path.parent / name) == digest, name
        else:
            verify(path.parent, record)
        for name, digest in record['sourceSHA256'].items():
            if sha(ROOT / name) != digest:
                historical.append(dict(receipt=str(path.relative_to(ROOT)), source=name, sha256=digest,
                    resolution='exact failed-attempt source snapshot' if record['status'] == 'INCOMPLETE'
                    else 'exact previously frozen historical source'))
        records.append(dict(path=str(path.relative_to(ROOT)), sha256=sha(path), status=record['status'],
                            sourcesChecked=len(record['sourceSHA256']),
                            artifactsChecked=len(record.get('artifactSHA256', {}))))
    latest_path = BASE / 'gta-allocation-metadata-startup-v2/receipt.json'
    analysis_path = BASE / 'allocation-metadata-investigation-v1.json'
    latest, analysis = read(latest_path), read(analysis_path)
    assert latest['status'] == 'ORIGINAL_GTA_ALLOCATION_METADATA_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert analysis['status'] == 'ACTUAL_GTA_ALL_32767_METADATA_RECORDS_AND_LIST_ENTRY_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256'] == sha(latest_path)
    assert analysis['findings']['nativeBudgetDelta'] == latest['nativeBudgetDelta'] == 688392
    assert analysis['findings']['allMetadataBytesCompared'] == 425971
    assert len(analysis['alteredEvidenceRejected']) == 14
    record = dict(status='ORIGINAL_GTA_ALLOCATION_METADATA_EVIDENCE_SEALED_NOT_GAMEPLAY',
        checkedUTC=datetime.now(timezone.utc).isoformat(), records=records,
        historicalSourceResolutions=historical, latestActualOriginalStop=latest['result']['resumeAddress'],
        latestActualNativeBudgetUnits=latest['result']['nativeInstructions'], latestHandledAPIRecords=239,
        all32767MetadataRecordsChecked=True, nextOriginalListHelperReached=True,
        nextContinuationPreparedNotExecuted=bool(args.next_preparation),
        sourceSHA256={'Scripts/seal_jsnow_metadata_progress.py': sha(Path(__file__))},
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    with args.output.open('x') as out: out.write(json.dumps(record, indent=2) + '\n')
    print(json.dumps(dict(status=record['status'], records=len(records),
                         latestActualOriginalStop=record['latestActualOriginalStop'])))


if __name__ == '__main__': main()

#!/usr/bin/env python3
"""Plan two separately bounded read batches for observed constructor edges."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import PE
from jsnow_btr_provenance import verify


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    assert not args.output.exists()
    inspection_path = BASE / 'constructor-bulk-intake-investigation-v1.json'
    inspection = read(inspection_path)
    verify(BASE, inspection)
    capture_path = BASE / 'gta-constructor-intake-startup-v1/receipt.json'
    capture = read(capture_path)
    verify(capture_path.parent, capture)
    assert inspection['captureReceiptSHA256'] == sha(capture_path)
    assert inspection['findings']['fullLivePointerTableMatchesPreservedOriginal']
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == capture['gameSHA256']
    pe = PE(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    pages = {}
    for gap in inspection['prefixInvestigation']['rankedMissingDirectEdges']:
        page = int(gap['page'], 16)
        assert page == int(gap['target'], 16) & ~4095
        pe.read(int(gap['target'], 16) - pe.base, 1, 5)
        pages.setdefault(page, []).append(gap)
    requests = [dict(address=hex(page), bytes=4096, purpose='original-constructor-direct-edge-page',
                     targets=[g['target'] for g in groups],
                     earliestReferringTableIndex=min(i for g in groups for i in g['referringTableIndices']))
                for page, groups in pages.items()]
    assert len(requests) == 188
    # The denied full pages cross exact PE section tails. Request only their
    # declared readable extents; do not change guest protections or fill gaps.
    tails = []
    for address in (0x1419ad000, 0x1419ae000, 0x1419af000):
        rva = address - pe.base
        section = next(s for s in pe.sections if s['rva'] <= rva < s['rva'] + s['size'])
        count = min(4096, section['rva'] + section['size'] - rva)
        assert 0 < count < 4096 and section['permissions'] & 1
        pe.read(rva, count, 1)
        tails.append(dict(address=hex(address), bytes=count, purpose='exact-readable-original-section-tail',
            originalSection=dict(section), sectionTailOnlyNotPermissionOverride=True))
    assert [r['bytes'] for r in tails] == [3584, 3072, 96]
    requests += tails
    batches = [requests[i:i + 128] for i in range(0, len(requests), 128)]
    assert len(batches) == 2
    assert all(1 <= len(batch) <= 128 and sum(r['bytes'] for r in batch) <= 524288 for batch in batches)
    result = dict(status='ORIGINAL_CONSTRUCTOR_DIRECT_DEPENDENCY_READS_PLANNED_NOT_CAPTURED_OR_PREPARED',
        captureReceiptSHA256=sha(capture_path), inspectionSHA256=sha(inspection_path),
        preparedReceiptSHA256=capture['preparedReceiptSHA256'], manifestSHA256=capture['manifestSHA256'],
        originalGameSHA256=sha(original), directEdgeTargets=809, uniqueDirectEdgePages=188,
        extraSectionTailRequests=3, requestCount=len(requests),
        requestedBytes=sum(r['bytes'] for r in requests), batches=batches,
        boundedRequestsPerBatch=128, boundedBytesPerBatch=524288,
        qualifiedReaderReused=True, existing76Plus116ReadsMustBePreserved=True,
        codeOrOriginalFileChanged=False, runtimeChanged=False, compilerChanged=False,
        guestStateModified=False, executionBoundsChanged=False, codeAdmitted=False,
        nativeExecutionPerformed=False, phoneUsed=False, gameFrameProduced=False,
        sourceSHA256={name: sha(ROOT / name) for name in (
            'Scripts/plan_jsnow_constructor_dependencies.py', 'jsnow/Compiler/PreparePE.py',
            'Scripts/jsnow_btr_provenance.py')})
    with args.output.open('x') as destination:
        destination.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ('status', 'requestCount', 'requestedBytes', 'uniqueDirectEdgePages')}))


if __name__ == '__main__':
    main()

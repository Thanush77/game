#!/usr/bin/env python3
"""Plan bounded read-only constructor intake from actual loop bounds.

The pointer table below is preserved-image evidence, not a live table capture.
Requests are plans only; no code is read from a running guest or admitted here.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import PE
from jsnow_btr_provenance import verify


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture_path = BASE / 'gta-memory-btr-startup-v1/receipt.json'
    capture = read(capture_path)
    verify(capture_path.parent, capture)
    assert capture['status'] == 'ORIGINAL_GTA_MEMORY_BTR_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    prepared = BASE / 'gta-stream-vtable-code-v1'
    recipe = read(prepared / 'receipt.json')
    verify(prepared, recipe)
    manifest = read(prepared / 'prepared/manifest.json')
    assert sha(prepared / 'prepared/manifest.json') == recipe['manifestSHA256']
    assert recipe['captureReceiptSHA256'] == sha(capture_path)
    registers = capture['result']['sliceSamples'][-1]['registers']
    current, end = int(registers[3], 16), int(registers[7], 16)
    assert (current, end) == (0x1419b0ee0, 0x1419c0ac8)
    assert current < end and not ((end - current) % 8) and end - current <= 65536
    loop = ((0x1804fea, '488b03'), (0x1804fed, '4885c0'), (0x1804ff0, '7402'),
            (0x1804ff2, 'ffd0'), (0x1804ff4, '4883c308'), (0x1804ff8, '483bdf'), (0x1804ffb, '72ed'))
    for address, encoding in loop:
        operation = manifest['operations'][str(address)]
        assert operation['bytes'] == operation['guardExpectedBytes'] == encoding
    assert manifest['operations'][str(0x1804ff2)]['control'] == 'indirect-call'
    assert 0x1804fea in manifest['operations'][str(0x1804ffb)]['successors']
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == capture['gameSHA256'] == manifest['inputSHA256']
    pe = PE(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    image = prepared / 'prepared/PreparedImage.bin'
    assert sha(image) == manifest['binaryAssets']['PreparedImage.bin']
    with image.open('rb') as source:
        source.seek(current - pe.base)
        table = source.read(end - current)
    assert len(table) == end - current
    assert pe.read(current - pe.base, len(table), 1) == table
    windows = read(prepared / 'execution-windows.json')
    rows, pages = [], set()
    for index, target in enumerate(struct.unpack('<' + 'Q' * (len(table) // 8), table)):
        if target:
            pe.read(target - pe.base, 1, 5)
            pages.add(target & ~4095)
        covering = [window for window in windows if target and window['rva'] <= target - pe.base <
                    window['rva'] + len(bytes.fromhex(window['hex']))]
        rows.append(dict(index=index, originalImageSlot=hex(current + index * 8),
            originalImageTarget=hex(target), targetInExecutableOriginalImage=bool(target),
            targetHasPreparedOperation=str(target - pe.base) in manifest['operations'] if target else False,
            targetInExistingCapturedWindow=bool(covering), liveSlotIndependentlyCaptured=False))
    # Also request adjacent pages for the small constructor bodies which cross
    # a page boundary. Actual readable data and guards must be verified later.
    code_low, code_high = min(pages), max(pages) + 8192
    code_pages = list(range(code_low, code_high, 4096))
    table_low, table_high = current & ~4095, (end + 4095) & ~4095
    table_pages = list(range(table_low, table_high, 4096))
    requests = [dict(address=hex(address), bytes=4096, purpose='live-constructor-table') for address in table_pages]
    requests += [dict(address=hex(address), bytes=4096, purpose='live-constructor-code-candidates') for address in code_pages]
    report = dict(status='ORIGINAL_CONSTRUCTOR_TABLE_BULK_INTAKE_PLANNED_NOT_CAPTURED_OR_PREPARED',
        captureReceiptSHA256=sha(capture_path), preparationReceiptSHA256=sha(prepared / 'receipt.json'),
        manifestSHA256=sha(prepared / 'prepared/manifest.json'), originalGameSHA256=sha(original),
        preparedImageSHA256=sha(image), originalImageTableSHA256=hashlib.sha256(table).hexdigest(),
        observedLoopCurrentSlot=hex(current), observedLoopEnd=hex(end), tableBytes=len(table),
        originalImageSlots=len(rows), uniqueNonNullTargets=len({row['originalImageTarget'] for row in rows if row['originalImageTarget'] != '0x0'}),
        targetsAlreadyPrepared=sum(row['targetHasPreparedOperation'] for row in rows),
        targetsInsideExistingCapturedWindows=sum(row['targetInExistingCapturedWindow'] for row in rows),
        originalPointerTableComparedWithOriginalFile=True, livePointerTableIndependentlyCaptured=False,
        originalCodeIsNotLiveCodeAndMustNotBeSubstituted=True, constructorTable=rows,
        captureRequests=requests, proposedReadOnlyCaptureBytes=4096 * len(requests),
        proposedReadOnlyCaptureRequests=len(requests), oldObservationRequestsMustBePreserved=True,
        additionalDirectCalleesAndCompleteFunctionExtentsNotEstablished=True,
        nextRequiredEvidence='Confirm the next actual constructor call; qualify bounded post-stop reads of these table/code pages before preparing more targets',
        rawEvidenceModified=False, runtimeChanged=False, compilerChanged=False,
        initialParserArgumentCorrectionEvidenceSHA256=sha(BASE / 'constructor-intake-planner-before-v2/manifest.json'),
        nativeExecutionPerformed=False, codeAdmitted=False, executionBoundsChanged=False,
        originalGamePatched=False, gameFrameProduced=False, phoneUsed=False,
        sourceSHA256={name: sha(ROOT / name) for name in ('Scripts/plan_jsnow_constructor_intake.py',
            'jsnow/Compiler/PreparePE.py', 'Scripts/jsnow_btr_provenance.py')})
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination:
        destination.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'originalImageSlots', 'uniqueNonNullTargets',
        'targetsAlreadyPrepared', 'targetsInsideExistingCapturedWindows', 'proposedReadOnlyCaptureRequests', 'proposedReadOnlyCaptureBytes')}))


if __name__ == '__main__':
    main()

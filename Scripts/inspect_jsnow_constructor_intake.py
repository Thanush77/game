#!/usr/bin/env python3
"""Verify live constructor intake and rank bounded direct-edge evidence gaps.

Static prefix decoding is not game execution or a proof of complete functions.
It stops at the first control edge, denied read, decoder rejection or 64 ops.
Original encrypted file bytes never substitute for missing live code.
"""
import argparse
import collections
import copy
import hashlib
import json
import mmap
from pathlib import Path
import select
import struct
import subprocess
import sys

from compare_jsnow_constructor_intake import ROOT, BASE, compare, load_inputs, read, sha, validate_reads
from jsnow_btr_provenance import verify


def views(plan, result):
    validate_reads(plan, result)
    pages = {}
    for request, record in zip(plan['captureRequests'], result['constructorIntakeAtStop']['windows'], strict=True):
        if record['requestAdmitted'] and record['window']['readable']:
            address = int(request['address'], 16)
            assert not address % 4096 and address not in pages
            pages[address] = bytes.fromhex(record['window']['hex'])
    return pages


def exact_range(pages, address, count):
    assert 0 <= count <= 65536
    result = bytearray()
    while len(result) < count:
        current = address + len(result)
        page = current & ~4095
        assert page in pages, 'Missing or denied live image page: ' + hex(page)
        offset = current - page
        take = min(4096 - offset, count - len(result))
        result += pages[page][offset:offset + take]
    return bytes(result)


def establish(plan, result, image_table, manifest):
    pages = views(plan, result)
    lo, hi = int(plan['observedLoopCurrentSlot'], 16), int(plan['observedLoopEnd'], 16)
    assert (lo, hi, hi - lo) == (0x1419b0ee0, 0x1419c0ac8, 64488)
    assert len(image_table) == hi - lo
    assert hashlib.sha256(image_table).hexdigest() == plan['originalImageTableSHA256']
    actual = exact_range(pages, lo, hi - lo)
    assert actual == image_table, 'Live table differs from preserved original table'
    targets = struct.unpack('<' + 'Q' * (len(actual) // 8), actual)
    assert len(targets) == plan['originalImageSlots'] == plan['uniqueNonNullTargets'] == 8061
    assert len(set(targets)) == len(targets) and all(targets)
    assert len(plan['constructorTable']) == len(targets)
    for index, (target, row) in enumerate(zip(targets, plan['constructorTable'], strict=True)):
        assert row['index'] == index and row['originalImageSlot'] == hex(lo + index * 8)
        assert row['originalImageTarget'] == hex(target)
    final = result['sliceSamples'][-1]
    current = int(final['registers'][3], 16)
    assert current == lo + 8 and final['registers'][7] == hex(hi)
    assert final['registers'][0] == result['stopTarget'] == hex(targets[1]) == '0x14194dfc0'
    assert exact_range(pages, current, 8) == struct.pack('<Q', targets[1])
    assert result['status'] == 6 and result['resumeAddress'] == '0x141804ff2'
    already = [i for i, target in enumerate(targets) if str(target - 0x140000000) in manifest['operations']]
    assert already == [0]
    unavailable = [i for i, target in enumerate(targets) if target & ~4095 not in pages]
    return dict(liveTableStart=hex(lo), liveTableEnd=hex(hi), tableBytes=64488,
        fullLivePointerTableMatchesPreservedOriginal=True,
        liveTableSHA256=hashlib.sha256(actual).hexdigest(), originalConstructorEntries=8061,
        uniqueNonNullTargets=8061, targetEntryBytesActuallyReadable=8061 - len(unavailable),
        targetIndicesOnDeniedOrMissingPages=unavailable,
        currentSlot=hex(current), currentTarget=hex(targets[1]),
        preparedTableIndices=already, remainingUnpreparedTableEntries=8060,
        targetEntryBytesAvailableNotCompleteFunctions=True), targets, pages


def first_edges(targets, pages, manifest, decoder):
    process = subprocess.Popen([str(decoder), '--stream'], text=True, bufsize=1,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    cache, rows = {}, []
    try:
        for index, entry in enumerate(targets):
            address, seen, operations = entry, set(), []
            boundary = None
            for _ in range(64):
                if address in seen:
                    boundary = dict(kind='repeated-address', address=hex(address))
                    break
                seen.add(address)
                page = address & ~4095
                if page not in pages:
                    boundary = dict(kind='uncaptured-page', address=hex(address))
                    break
                available = min(15, 4096 - (address - page))
                if available < 15 and page + 4096 in pages:
                    available = 15
                raw = exact_range(pages, address, available)
                if address not in cache:
                    process.stdin.write((raw + bytes(15 - available)).hex() + '\n')
                    process.stdin.flush()
                    assert select.select([process.stdout], [], [], 5)[0], 'Decoder response timeout'
                    line = process.stdout.readline(8192)
                    assert line.endswith('\n')
                    decoded = json.loads(line)['operations']
                    assert len(decoded) == 1
                    cache[address] = decoded[0]
                op = cache[address]
                length = op['length']
                if not 1 <= length <= available:
                    boundary = dict(kind='incomplete-instruction', address=hex(address))
                    break
                operations.append(dict(address=hex(address), bytes=raw[:length].hex(),
                    decoderAllowed=op['allowed']))
                if not op['allowed']:
                    boundary = dict(kind='decoder-not-allowed', address=hex(address), opcode=op['opcode'])
                    break
                opcode = op['opcode']
                if opcode in (0xe8, 0xe9, 0xeb):
                    target = address + length + op['displacement']
                    boundary = dict(kind='direct-call' if opcode == 0xe8 else 'direct-jump',
                        address=hex(address), target=hex(target),
                        targetHasPreparedOperation=str(target - 0x140000000) in manifest['operations'],
                        targetPageCaptured=target & ~4095 in pages)
                    break
                if opcode in (0xc2, 0xc3):
                    boundary = dict(kind='return', address=hex(address))
                    break
                if (opcode == 0xff and op['alu'] in (2, 3, 4, 5)) or 0x70 <= opcode <= 0x7f or 0x180 <= opcode <= 0x18f:
                    boundary = dict(kind='indirect-or-conditional-edge', address=hex(address), opcode=opcode)
                    break
                address += length
            if boundary is None:
                boundary = dict(kind='64-op-prefix-limit', address=hex(address))
            rows.append(dict(tableIndex=index, entry=hex(entry), originalLivePrefix=operations,
                firstBoundary=boundary, actualCallObserved=index == 0,
                entryReachedAsRejectedCall=index == 1, fullFunctionExtentEstablished=False))
        process.stdin.close()
        assert process.wait(timeout=5) == 0
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        process.stdout.close()
        if not process.stdin.closed:
            process.stdin.close()
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--validation', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    assert not args.output.exists()
    inputs = load_inputs()
    capture = read(args.capture)
    verify(args.capture.parent, capture)
    validation = read(args.validation)
    verify(BASE, validation)
    assert validation['status'] == 'PRESERVED_CONSTRUCTOR_CAPTURE_VALIDATED_AFTER_TIMESTAMP_REPORTING_ERROR_NOT_GAMEPLAY'
    assert validation['captureReceiptSHA256'] == sha(args.capture)
    assert validation['rawNativeOutputSHA256'] == sha(args.capture.parent / 'reentry.stdout')
    assert capture['status'] == validation['originalStatusPreserved'] == 'INCOMPLETE'
    assert capture['failure'] == validation['originalFailurePreserved'] == "KeyError: 'finishedUTC'"
    assert read(args.capture.parent / 'reentry.stdout') == capture['result']
    assert compare(inputs, capture, (args.capture.parent / 'OwnedStartupConsumer.c').read_text()) == validation['comparison']
    manifest = inputs['evidence']['manifest']
    plan, result = inputs['plan'], capture['result']
    image = BASE / 'gta-stream-vtable-code-v1/prepared/PreparedImage.bin'
    assert sha(image) == plan['preparedImageSHA256']
    with image.open('rb') as source:
        source.seek(int(plan['observedLoopCurrentSlot'], 16) - 0x140000000)
        image_table = source.read(plan['tableBytes'])
    finding, targets, pages = establish(plan, result, image_table, manifest)
    rejected = []
    for label, mutate in (
        ('wrongCurrentSlot', lambda x: x['sliceSamples'][-1]['registers'].__setitem__(3, '0x1419b0ef0')),
        ('wrongEnd', lambda x: x['sliceSamples'][-1]['registers'].__setitem__(7, '0x1419c0ac0')),
        ('wrongTarget', lambda x: x.update(stopTarget='0x14194df94')),
        ('missingFirstTablePage', lambda x: x['constructorIntakeAtStop']['windows'][0]['window'].update(readable=False, hex='')),
        ('wrongCurrentCode', lambda x: x['constructorIntakeAtStop']['windows'][17]['window'].update(hex='00' * 4096))):
        bad = copy.deepcopy(result)
        mutate(bad)
        try:
            establish(plan, bad, image_table, manifest)
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError('Corrupt constructor intake admitted: ' + label)
    # Full-table equality, rather than just its first observed 32 slots.
    for index in (0, 1, 31, 1000, 4000, 8060):
        bad = copy.deepcopy(result)
        address = 0x1419b0ee0 + index * 8
        page = address & ~4095
        record = next(w['window'] for w in bad['constructorIntakeAtStop']['windows'] if w['window']['address'] == hex(page))
        raw = bytearray.fromhex(record['hex'])
        raw[address - page] ^= 1
        record['hex'] = raw.hex()
        try:
            establish(plan, bad, image_table, manifest)
        except AssertionError:
            rejected.append('wrongLiveTableEntry' + str(index))
        else:
            raise AssertionError('Corrupt live table entry admitted')
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == manifest['decoderSHA256']
    rows = first_edges(targets, pages, manifest, decoder)
    missing = collections.defaultdict(list)
    for row in rows:
        edge = row['firstBoundary']
        if edge['kind'] in ('direct-call', 'direct-jump') and not edge['targetHasPreparedOperation'] and not edge['targetPageCaptured']:
            missing[edge['target']].append(row['tableIndex'])
    gaps = [dict(target=target, page=hex(int(target, 16) & ~4095),
                 referringTableIndices=indices, referringPrefixes=len(indices)) for target, indices in missing.items()]
    gaps.sort(key=lambda x: (min(x['referringTableIndices']), -x['referringPrefixes']))
    changed_bytes, code_bytes = 0, 0
    with image.open('rb') as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as original:
        for request in plan['captureRequests']:
            if request['purpose'] != 'live-constructor-code-candidates':
                continue
            address = int(request['address'], 16)
            if address not in pages:
                continue
            start = address - 0x140000000
            original_bytes, live = original[start:start + 4096], pages[address]
            assert len(original_bytes) == len(live)
            code_bytes += len(live)
            changed_bytes += sum(a != b for a, b in zip(original_bytes, live))
    sources = dict(capture['sourceSHA256'])
    sources['Scripts/inspect_jsnow_constructor_intake.py'] = sha(__file__)
    report = dict(status='ORIGINAL_LIVE_CONSTRUCTOR_TABLE_AND_CODE_INTAKE_VERIFIED_NOT_NEW_EXECUTION_PROGRESS_OR_GAMEPLAY',
        captureReceiptSHA256=sha(args.capture), validationSHA256=sha(args.validation), intakePlanSHA256=inputs['planSHA256'],
        manifestSHA256=capture['manifestSHA256'], findings=finding,
        codeBytesComparedWithPreservedImage=code_bytes, liveBytesDifferentFromOriginalEncryptedImage=changed_bytes,
        originalEncryptedBytesNeverUsedAsLiveCode=True,
        prefixInvestigation=dict(prefixLimitPerEntry=64, entries=len(rows),
            decodedFirstBoundaryKinds=dict(collections.Counter(row['firstBoundary']['kind'] for row in rows)),
            actualNextInitializerPrefix=rows[1], missingDirectEdgeTargets=len(gaps),
            missingDirectEdgePages=len({g['page'] for g in gaps}),
            rankedMissingDirectEdges=gaps, constructorPrefixes=rows,
            decodedAllowedDoesNotEstablishRuntimeEmitterSupport=True,
            completeFunctionsOrTransitiveCallGraphEstablished=False),
        alteredEvidenceRejected=rejected, sourceSHA256=sources, nativeExecutionPerformed=False,
        rawEvidenceModified=False, runtimeChanged=False, compilerChanged=False, codeAdmitted=False,
        originalGamePatched=False, startupComplete=False, graphicsInitialized=False,
        gameFrameProduced=False, gameplayQualified=False, phoneUsed=False,
        fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    with args.output.open('x') as destination:
        destination.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], tableTargets=len(targets),
        readablePages=len(pages), changedCodeBytes=changed_bytes,
        missingDirectEdgeTargets=len(gaps), missingDirectEdgePages=len({g['page'] for g in gaps}),
        actualNextPrefixBoundary=rows[1]['firstBoundary'], rejected=len(rejected))))


if __name__ == '__main__':
    main()

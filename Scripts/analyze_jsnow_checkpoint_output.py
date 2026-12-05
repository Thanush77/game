#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline oracle for a recorded Telegram coded preview, never a sender.

Only returned media from a consistent collection receipt may reach the decoder.
Local synthetic fixtures exercise this verifier separately. Matching pixels are
not a reusable checkpoint, independent server attestation, or a game executor.
No source-program decode, state import, account access, network or phone work.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import selectors
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'Reports/local/jsnow-telegram-compute-20261107'
FFMPEG = ROOT / 'Reports/local/halo-tools/prefix/bin/ffmpeg'
FROZEN_MANIFEST = 'fda930eaa7f623a54ad3fbb7e52956065a7de085c10bd63202e250af880c07e3'
WIDTH, HEIGHT = 128, 48
Y_BYTES = WIDTH * HEIGHT
FRAME_BYTES = Y_BYTES * 3 // 2
COLLECTOR_SOURCES = {
    'Scripts/probe_jsnow_telegram_checkpoint_output.py',
    'jsnow/Runtime/TelegramMediaCheckpointCandidate.py',
    'Scripts/publish_hallow_saved_catalog.py', 'Scripts/probe_jsnow_telegram_preview.py',
    'jsnow/Runtime/TelegramCodedCheckpointInspection.py'}
PREPARER_SOURCES = {
    'Scripts/prepare_jsnow_checkpoint_experiment.py',
    'jsnow/Runtime/TelegramMediaCheckpointCandidate.py',
    'jsnow/Runtime/TelegramMediaStateProgram.py'}

spec = importlib.util.spec_from_file_location(
    'checkpoint_oracle_container', ROOT / 'jsnow/Runtime/TelegramCodedCheckpointInspection.py')
codec = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = codec
spec.loader.exec_module(codec)


class OracleStop(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise OracleStop(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_bounded(path, limit):
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    require(0 < len(data) <= limit, 'FILE_SIZE_BOUND')
    return data


def child_file(parent, name):
    require(type(name) is str and Path(name).name == name and name not in ('', '.', '..'),
            'ARTIFACT_MUST_BE_A_LOCAL_LEAF')
    path = (parent / name).resolve()
    require(path.parent == parent.resolve() and path.is_file(), 'ARTIFACT_OUTSIDE_RECEIPT_DIRECTORY')
    return path


def expected_layouts(case):
    """Independent literal truth tables; verifier only, never imported by sender."""
    values = [case.get(k) for k in ('literalInitialState', 'literalSet', 'literalReset')]
    require(all(type(v) is list and len(v) == 8 and
                all(type(b) is int and b in (0, 1) for b in v) for v in values),
            'EIGHT_LITERAL_BITS_REQUIRED')
    initial, sets, resets = values
    nor = (1, 0, 0, 0)
    transition = (0, 0, 1, 0, 1, 0, 1, 0)  # previous,SET,RESET; reset wins
    intermediate = [nor[2 * p + s] for p, s in zip(initial, sets)]
    result = [transition[4 * p + 2 * s + r] for p, s, r in zip(initial, sets, resets)]
    layouts = {'bootstrap': initial + [0] * 16,
               'inputs': initial + sets + resets,
               'intermediate': intermediate * 3, 'result': result * 3}
    require(all(layouts['result'] != v for k, v in layouts.items() if k != 'result'),
            'FINAL_STATE_NOT_DISTINGUISHABLE_FROM_EARLIER_STAGE')
    return layouts


def inspect_luma(frame, case):
    require(type(frame) is bytes and len(frame) == Y_BYTES, 'REQUIRE_128_BY_48_NATIVE_LUMA')
    layouts = expected_layouts(case)
    blocks, exact, diagnostic = [], [], []
    for row in range(3):
        for lane in range(8):
            all_values = [frame[y * WIDTH + x] for y in range(row * 16, row * 16 + 16)
                          for x in range(lane * 16, lane * 16 + 16)]
            middle = [frame[y * WIDTH + x] for y in range(row * 16 + 4, row * 16 + 12)
                      for x in range(lane * 16 + 4, lane * 16 + 12)]
            lo, hi = min(all_values), max(all_values)
            bit = lo // 64 if lo == hi and lo in (0, 64) else None
            lower, upper = min(middle), max(middle)
            band = 0 if 0 <= lower <= upper <= 20 else 1 if 40 <= lower <= upper <= 84 else None
            exact.append(bit)
            diagnostic.append(band)
            blocks.append({'row': row, 'lane': lane, 'allPixelMin': lo, 'allPixelMax': hi,
                           'interiorMin': lower, 'interiorMax': upper,
                           'exactBit': bit, 'diagnosticBandBit': band})
    matches = [k for k, v in layouts.items() if v == exact]
    return {'exactStageMatches': matches,
            'exactFinalStatePictureObserved': matches == ['result'],
            'diagnosticBandStageMatches': [k for k, v in layouts.items() if v == diagnostic],
            'diagnosticBandsAreNotMeasuredAVCErrorBounds': True,
            'fullLumaPixelsChecked': Y_BYTES, 'blocks': blocks}


def rbsp(nal):
    """Remove legal byte escaping for prefix inspection/identity, not execution."""
    out = bytearray()
    zeros = 0
    index = 1
    while index < len(nal):
        value = nal[index]
        if zeros >= 2 and value == 3:
            require(index + 1 < len(nal) and nal[index + 1] <= 3, 'INVALID_NAL_ESCAPING')
            index += 1
            zeros = 0
            value = nal[index]
        out.append(value)
        zeros = zeros + 1 if value == 0 else 0
        index += 1
    return bytes(out)


def vcl_identity(nal):
    # Nonzero nal_ref_idc priorities 1,2,3 have the same reference status.
    # Byte equality alone must not admit a re-prioritized source program.
    return nal[0] & 31, bool(nal[0] & 0x60), rbsp(nal)


def check_picture_container(source, returned):
    require((returned.width, returned.height) == (WIDTH, HEIGHT), 'SCALED_LAYOUT_REQUIRES_REVIEW')
    require(not returned.edit_list_present, 'EDIT_MAPPING_REQUIRES_REVIEW')
    require(all(s.pts == s.dts for s in returned.samples), 'REORDERED_TIMING_REQUIRES_REVIEW')
    # Conservative: do not locally execute any copied part of the source program.
    # Different parameter sets cannot make copied source slices eligible here.
    source_vcl = {s.vcl_hash for s in source.samples}
    require(not any(s.vcl_hash in source_vcl for s in returned.samples),
            'SOURCE_CODED_PICTURE_REUSED_NOT_NEW_CHECKPOINT')
    source_nals = {n for s in source.samples for n in s.nals if n[0] & 31 in (1, 5)}
    require(not any(n in source_nals for s in returned.samples for n in s.nals
                    if n[0] & 31 in (1, 5)), 'SOURCE_CODED_PICTURE_REUSED_NOT_NEW_CHECKPOINT')
    source_normalized = {vcl_identity(n) for n in source_nals}
    require(not any(vcl_identity(n) in source_normalized for s in returned.samples for n in s.nals
                    if n[0] & 31 in (1, 5)), 'SOURCE_CODED_PICTURE_REUSED_NOT_NEW_CHECKPOINT')


def check_intra_picture_decode_subset(video):
    """Only reconstructed all-IDR I pictures may be auto-decoded by this oracle.

    Semantic equivalence cannot be disproved by byte hashes. Do not decode
    returned inter-prediction programs until the actual format has been reviewed.
    This restriction excludes the source's P/B arithmetic; it is not an importer
    or full SPS/PPS/reference conformance proof.
    """
    require(tuple(map(len, video.parameter_sets)) == (1, 1), 'PARAMETER_SELECTION_REQUIRES_REVIEW')
    for sample in video.samples:
        require(sample.all_vcl_idr, 'RETURNED_INTER_PREDICTION_REQUIRES_REVIEW_BEFORE_DECODE')
        for nal in sample.nals:
            if nal[0] & 31 != 5:
                continue
            data, cursor = rbsp(nal), 0

            def bit():
                nonlocal cursor
                require(cursor < len(data) * 8, 'TRUNCATED_IDR_SLICE_PREFIX')
                value = (data[cursor // 8] >> (7 - cursor % 8)) & 1
                cursor += 1
                return value

            def ue():
                zeros = 0
                while not bit():
                    zeros += 1
                    require(zeros <= 16, 'IDR_SLICE_PREFIX_BOUND')
                value = 1
                for _ in range(zeros):
                    value = value * 2 + bit()
                return value - 1

            require(ue() < 24, 'IDR_FIRST_MACROBLOCK_BOUND')
            require(ue() in (2, 7), 'IDR_MUST_CONTAIN_I_SLICES')


def validate_record(record, prepared_data):
    """Receipt consistency, not cryptographic attestation by Telegram."""
    require(record.get('status') == 'SERVER_CODED_PREVIEW_RETRIEVED_REUSE_AND_COMPUTATION_UNVERIFIED',
            'NO_RECORDED_CODED_SERVER_OUTPUT')
    require(record.get('preparedReceiptSHA256') == digest(prepared_data) == FROZEN_MANIFEST,
            'FROZEN_MANIFEST_BINDING_MISMATCH')
    require(record.get('rateGate', {}).get('allowedNow') is True and 'stopClass' not in record,
            'COLLECTION_NOT_ADMITTED_OR_STOPPED')
    prepared = json.loads(prepared_data)
    case = prepared['cases'][1]
    require(record.get('selectedCase') == case and record.get('candidateSHA256') == case['SHA256']
            and record.get('candidateBytes') == case['bytes'], 'SELECTED_CASE_BINDING_MISMATCH')
    require(record.get('transmittedCandidateSHA256') == case['SHA256'] and
            record.get('transmittedCandidateBytes') == case['bytes'], 'TRANSMITTED_BYTES_BINDING_MISMATCH')
    for field in ('networkUsed', 'credentialsRead', 'ownerBindingMatched',
                  'protectedInputsUnchanged', 'sourceUnchanged'):
        require(record.get(field) is True, 'COLLECTOR_' + field)
    for field in ('sourceVideoDecodedLocally', 'senderEvaluatesNextState', 'thumbnailOrCoverSupplied',
                  'profileChanged', 'automaticRetryScheduled', 'phoneUsed',
                  'serverCheckpointQualified', 'checkpointReuseQualified', 'gameExecutorEstablished'):
        require(record.get(field) is False, 'COLLECTOR_' + field)
    for field in ('unattachedUploadsCompleted', 'ownUploadMediaRequestsCompleted',
                  'codedPreviewDownloadsCompleted'):
        require(type(record.get(field)) is int and record[field] == 1, 'COLLECTOR_' + field)
    for field in ('messagesSent', 'channelsCreated', 'callsCreatedOrJoined', 'gamePayloadBytesRead'):
        require(type(record.get(field)) is int and record[field] == 0, 'COLLECTOR_' + field)
    times = []
    for key in ('startedUTC', 'candidateUploadStartedUTC', 'candidateUploadCompletedUTC',
                'ownMediaRequestStartedUTC', 'ownMediaResponseReceivedUTC',
                'codedPreviewDownloadStartedUTC', 'codedPreviewDownloadCompletedUTC', 'finishedUTC'):
        try:
            value = datetime.fromisoformat(record[key])
            require(value.tzinfo is not None, 'TIMEZONE_REQUIRED')
        except (KeyError, TypeError, ValueError) as error:
            raise OracleStop('COLLECTION_TIMESTAMP_MISSING_OR_INVALID') from error
        times.append(value)
    require(all(a <= b for a, b in zip(times, times[1:])), 'COLLECTION_TIME_ORDER')
    created = datetime.fromisoformat(prepared['createdUTC'])
    require(created.tzinfo is not None and created <= times[0], 'CONTROLS_MUST_PREDATE_COLLECTION')
    expected_layouts(case)
    return case


def load_record(receipt_path, prepared_path):
    receipt_path.resolve().relative_to(EVIDENCE)
    prepared_path.resolve().relative_to(EVIDENCE)
    record = json.loads(read_bounded(receipt_path, 2_000_000))
    snapshot = child_file(receipt_path.parent, record.get('preparedReceiptSnapshot'))
    prepared_data = read_bounded(snapshot, 65536)
    require(prepared_data == read_bounded(prepared_path / 'receipt.json', 65536),
            'PREPARED_SNAPSHOT_MISMATCH')
    case = validate_record(record, prepared_data)
    for name, expected in record['artifactsSHA256'].items():
        require(digest(read_bounded(child_file(receipt_path.parent, name), 262144)) == expected,
                'COLLECTION_ARTIFACT_HASH_MISMATCH')
    for name in (snapshot.name, record['serverCodedPreview']['path']):
        require(name in record['artifactsSHA256'], 'UNSEALED_COLLECTION_ARTIFACT')
    for hashes, names in ((record['sourceSHA256'], COLLECTOR_SOURCES),
                          (json.loads(prepared_data)['sourceSHA256'], PREPARER_SOURCES)):
        require(type(hashes) is dict and set(hashes) == names, 'SOURCE_INVENTORY_MISMATCH')
        for rel, expected in hashes.items():
            path = (ROOT / rel).resolve()
            path.relative_to(ROOT)
            require(digest(read_bounded(path, 2_000_000)) == expected, 'SOURCE_CHANGED_REVIEW_REQUIRED')
    source_path = child_file(prepared_path, case['path'])
    source_bytes = read_bounded(source_path, 65536)
    require(digest(source_bytes) == case['SHA256'], 'SOURCE_CANDIDATE_HASH_MISMATCH')
    preview = record['serverCodedPreview']
    returned_path = child_file(receipt_path.parent, preview['path'])
    returned_bytes = read_bounded(returned_path, 262144)
    require(digest(returned_bytes) == preview['SHA256'] and len(returned_bytes) == preview['bytes'],
            'RETURNED_VIDEO_HASH_OR_SIZE_MISMATCH')
    require((preview['width'], preview['height']) == (WIDTH, HEIGHT), 'ADVERTISED_LAYOUT_REQUIRES_REVIEW')
    source, returned = codec.inspect_mp4(source_bytes), codec.inspect_mp4(returned_bytes)
    check_picture_container(source, returned)
    check_intra_picture_decode_subset(returned)
    return record, case, returned_bytes, returned


def _decoder_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024, 8 * 1024 * 1024))


def decode_returned(path, out, sample_count):
    """Independent developer oracle, not part of HALLOW or its sender.

    Native yuv420p only: '+' forbids implicit format conversion. No scaling,
    filters, hardware decode, timing synthesis or error recovery is requested.
    Unit tests may call this on clearly labelled *literal synthetic* pictures.
    """
    require(type(sample_count) is int and 0 < sample_count <= 512, 'FRAME_COUNT_BOUND')
    command = [str(FFMPEG), '-hide_banner', '-nostdin', '-n', '-v', 'error', '-xerror',
               '-filter_threads', '1', '-filter_complex_threads', '1', '-noauto_conversion_filters',
               '-max_alloc', '33554432', '-threads', '1', '-hwaccel', 'none',
               '-noautorotate', '-apply_cropping', '0', '-codec_whitelist', 'h264',
               '-err_detect', 'explode', '-enable_er', '0', '-max_pixels', str(Y_BYTES),
               '-protocol_whitelist', 'file,pipe', '-f', 'mov', '-i', str(path)]
    options = ['-map', '0:v:0', '-an', '-sn', '-dn', '-c:v', 'rawvideo', '-threads:v', '1',
               '-pix_fmt', '+yuv420p', '-noautoscale', '-fps_mode', 'passthrough']
    command += options + ['-f', 'rawvideo', 'pipe:1']
    command += options + ['-f', 'framemd5', str(out / 'decoded-frames.md5')]
    (out / 'decoder-command.json').write_text(json.dumps(command, indent=2) + '\n')
    maximum = FRAME_BYTES * sample_count
    result = bytearray()
    with (out / 'decoder.log').open('wb') as errors:
        child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors,
                                 preexec_fn=_decoder_limits)
        try:
            with selectors.DefaultSelector() as ready:
                ready.register(child.stdout, selectors.EVENT_READ)
                deadline = time.monotonic() + 15
                while True:
                    remaining = deadline - time.monotonic()
                    require(remaining > 0, 'DECODER_DEADLINE')
                    require(ready.select(min(remaining, 1)) or child.poll() is not None or
                            time.monotonic() < deadline, 'DECODER_DEADLINE')
                    if not ready.select(0) and child.poll() is None:
                        continue
                    chunk = child.stdout.read1(65536)
                    if not chunk:
                        break
                    result.extend(chunk)
                    require(len(result) <= maximum, 'DECODED_BYTE_BOUND')
                code = child.wait(timeout=max(0.01, deadline - time.monotonic()))
                require(code == 0, 'DECODER_ERROR')
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
            child.stdout.close()
    require(not (out / 'decoder.log').read_bytes().strip(), 'DECODER_REPORTED_ERROR')
    require(len(result) == maximum, 'DECODED_FRAME_COUNT_OR_SIZE')
    checksum_text = read_bounded(out / 'decoded-frames.md5', 262144).decode('ascii')
    require('#dimensions 0: 128x48' in checksum_text.splitlines(), 'DECODED_GEOMETRY_MISMATCH')
    rows = [line for line in checksum_text.splitlines() if line and not line.startswith('#')]
    require(len(rows) == sample_count, 'DECODED_CHECKSUM_COUNT')
    frames = []
    for number, line in enumerate(rows):
        fields = [v.strip() for v in line.split(',')]
        require(len(fields) == 6 and fields[0] == '0' and int(fields[4]) == FRAME_BYTES,
                'DECODED_CHECKSUM_FORMAT')
        frame = bytes(result[number * FRAME_BYTES:(number + 1) * FRAME_BYTES])
        require(hashlib.md5(frame).hexdigest() == fields[5], 'DECODED_BYTES_CHECKSUM_MISMATCH')
        frames.append(frame)
    (out / 'decoded-returned.yuv').write_bytes(result)
    return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--prepared', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    a = parser.parse_args()
    # Reject paths before opening any receipt or artifact.
    a.receipt = a.receipt.resolve()
    a.prepared = a.prepared.resolve()
    a.receipt.relative_to(EVIDENCE)
    a.prepared.relative_to(EVIDENCE)
    out = a.output.resolve()
    out.relative_to(EVIDENCE)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = {'status': 'RETURNED_PICTURE_ORACLE_NOT_COMPLETED',
              'startedUTC': datetime.now(timezone.utc).isoformat(),
              'analyzerSHA256': digest(Path(__file__).read_bytes()),
              'collectionReceiptSHA256': digest(read_bounded(a.receipt, 2_000_000)),
              'collectorReceiptConsistent': False, 'independentServerAttestation': False,
              'networkUsed': False, 'credentialsRead': False, 'phoneUsed': False,
              'senderEvaluatesNextState': False, 'sourceProgramDecoded': False,
              'returnedPicturesDecoded': False, 'exactFinalStatePictureObserved': False,
              'automaticDecodeSubset': 'single-parameter-set all-IDR I pictures only',
              'compressedSampleToDecodedFrameMappingQualified': False,
              'selfContainedComputedPictureEstablished': False,
              'checkpointReuseQualified': False, 'G1Complete': False,
              'gameExecutorEstablished': False, 'gameplayQualified': False, 'fps120Qualified': False}
    try:
        record, case, returned_bytes, video = load_record(a.receipt.resolve(), a.prepared.resolve())
        report['collectorReceiptConsistent'] = True
        # Decode an exact copied snapshot, never a changing collection artifact.
        local = out / 'recorded-returned-preview.mp4'
        local.write_bytes(returned_bytes)
        report['returnedSHA256'] = digest(returned_bytes)
        report['decoderSHA256'] = digest(FFMPEG.read_bytes())
        frames = decode_returned(local, out, len(video.samples))
        report['returnedPicturesDecoded'] = True
        report['framesInDecoderOutputOrder'] = [inspect_luma(f[:Y_BYTES], case) for f in frames]
        report['exactFinalStatePictureObserved'] = any(
            f['exactFinalStatePictureObserved'] for f in report['framesInDecoderOutputOrder'])
        report['status'] = ('EXACT_RESULT_PIXELS_OBSERVED_DEPENDENCIES_AND_REUSE_UNVERIFIED'
                            if report['exactFinalStatePictureObserved'] else
                            'NO_EXACT_RESULT_PIXELS_OBSERVED_REVIEW_RAW_RETURNED_OUTPUT')
    except (OracleStop, codec.InspectionStop, ValueError, KeyError, TypeError, OSError,
            subprocess.TimeoutExpired) as error:
        report['status'] = 'RETURNED_PICTURE_ORACLE_STOPPED_NO_CHECKPOINT_CLAIM'
        report['stopClass'] = type(error).__name__
        report['stopReason'] = str(error)
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactsSHA256'] = {p.name: digest(p.read_bytes()) for p in out.iterdir() if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'exactFinalStatePictureObserved',
                                           'checkpointReuseQualified', 'G1Complete')}))
    return 0 if report['returnedPicturesDecoded'] else 2


if __name__ == '__main__':
    raise SystemExit(main())

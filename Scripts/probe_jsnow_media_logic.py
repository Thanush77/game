#!/usr/bin/env python3
"""Build a bounded valid-video logic candidate and inspect local decoding.

Original bitstream/MP4 writer; no network, account, game or phone operation.
Computed pictures contain inter predictions with zero residual, never answers.
Local decoding is a construction check, not evidence of Telegram execution.
"""

import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess


WIDTH, HEIGHT, FPS = 128, 128, 30
COLS, ROWS = WIDTH // 16, HEIGHT // 16


class Bits:
    def __init__(self):
        self.bits = []

    def put(self, value, count):
        assert 0 <= value < 1 << count
        self.bits.extend((value >> shift) & 1 for shift in range(count - 1, -1, -1))

    def ue(self, value):
        assert value >= 0
        value += 1
        width = value.bit_length()
        self.put(0, width - 1)
        self.put(value, width)

    def se(self, value):
        self.ue(2 * value - 1 if value > 0 else -2 * value)

    def align(self):
        while len(self.bits) % 8:
            self.put(0, 1)

    def raw(self, data):
        assert len(self.bits) % 8 == 0
        for byte in data:
            self.put(byte, 8)

    def finish(self):
        self.put(1, 1)
        self.align()
        return bytes(sum(self.bits[pos + k] << (7 - k) for k in range(8))
                     for pos in range(0, len(self.bits), 8))


def nal(header, bits):
    escaped = bytearray([header])
    zeros = 0
    for byte in bits.finish():
        if zeros >= 2 and byte <= 3:
            escaped.append(3)
            zeros = 0
        escaped.append(byte)
        zeros = zeros + 1 if byte == 0 else 0
    return bytes(escaped)


def parameters():
    s = Bits()
    s.put(77, 8)  # Main profile: B slices, CAVLC.
    s.put(0, 8)
    # Main@3.1 covers the PCM input burst and whole-picture motion distances;
    # small dimensions alone do not justify declaring the lowest codec level.
    s.put(31, 8)
    s.ue(0)  # SPS id
    s.ue(0)  # four frame_num bits
    s.ue(0)  # pic_order_cnt_type
    s.ue(0)  # four POC bits
    s.ue(4)  # bounded reference count
    s.put(0, 1)  # no frame_num gaps
    s.ue(COLS - 1)
    s.ue(ROWS - 1)
    s.put(1, 1)  # progressive frames
    s.put(1, 1)  # direct_8x8_inference_flag
    s.put(0, 1)  # no cropping
    s.put(0, 1)  # no VUI; MP4 supplies presentation timing
    p = Bits()
    p.ue(0)
    p.ue(0)
    p.put(0, 1)  # CAVLC, not CABAC
    p.put(0, 1)  # no bottom POC
    p.ue(0)  # one slice group
    p.ue(0)  # one active L0 reference
    p.ue(0)  # one active L1 reference
    p.put(0, 1)  # P weighting disabled
    p.put(1, 2)  # explicit B bi-prediction
    p.se(0)
    p.se(0)
    p.se(0)
    p.put(1, 1)  # slice-controlled deblocking
    p.put(0, 1)
    p.put(0, 1)
    return nal(0x67, s), nal(0x68, p)


def input_picture(inputs):
    b = Bits()
    b.ue(0)
    b.ue(2)  # I slice
    b.ue(0)
    b.put(0, 4)
    b.ue(0)  # IDR id
    b.put(0, 4)
    b.put(0, 1)
    b.put(0, 1)
    b.se(0)
    b.ue(1)  # deblocking disabled
    for row in range(ROWS):
        for col in range(COLS):
            b.ue(25)  # I_PCM: raw INPUT samples only
            b.align()
            b.raw(bytes([64 * inputs[col][row % 3]]) * 256 + bytes([128]) * 128)
    return [nal(0x65, b)]


def predicted_picture(stage):
    assert stage in (1, 2)
    slices = []
    for mb in range(COLS * ROWS):
        row = mb // COLS
        b = Bits()
        b.ue(mb)
        b.ue(1)  # B slice, one MB per slice: no neighbour MV dependence
        b.ue(0)
        b.put(stage, 4)
        b.put(2 * stage, 4)
        b.put(1, 1)  # direct_spatial_mv_pred_flag
        b.put(0, 1)  # default one active reference per list
        for distance in (1, stage):
            b.put(1, 1)  # explicit reference-list modification
            b.ue(0)  # subtract from current frame_num
            b.ue(distance - 1)
            b.ue(3)  # end modifications
        b.ue(0)  # luma denominator exponent
        b.ue(0)  # chroma denominator exponent
        for _ in range(2):
            b.put(1, 1)
            b.se(-2)  # luma weight
            b.se(64)  # luma offset
            b.put(0, 1)  # default chroma weighting
        b.put(0, 1)  # sliding-window reference marking
        b.se(0)
        b.ue(1)  # disable deblocking
        b.ue(0)  # no skipped MBs
        b.ue(3)  # B_Bi_16x16, no intra/PCM output
        b.se(0)
        b.se(-row * 64)  # L0: A row, or prior reconstructed T row
        b.se(0)
        b.se((stage - row) * 64)  # L1: original B or C row
        b.ue(0)  # coded_block_pattern=0: ZERO residual
        slices.append(nal(0x41, b))  # reference B picture
    return slices


def box(name, data):
    return struct.pack('>I4s', len(data) + 8, name.encode('ascii')) + data


def full(name, data, flags=0):
    return box(name, struct.pack('>I', flags) + data)


def words(*values):
    return struct.pack('>' + 'I' * len(values), *values)


def make_mp4(sps, pps, pictures):
    samples = [b''.join(words(len(n)) + n for n in picture) for picture in pictures]
    ftyp = box('ftyp', b'isom' + words(512) + b'isomiso2avc1mp41')
    mdat = box('mdat', b''.join(samples))
    matrix = words(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
    mvhd = full('mvhd', words(0, 0, FPS, 3, 0x10000) + struct.pack('>HH', 0x100, 0)
                + bytes(8) + matrix + bytes(24) + words(2))
    tkhd = full('tkhd', words(0, 0, 1, 0, 3) + bytes(8) + bytes(8) + matrix
                + words(WIDTH << 16, HEIGHT << 16), flags=7)
    mdhd = full('mdhd', words(0, 0, FPS, 3) + struct.pack('>HH', 0x55c4, 0))
    hdlr = full('hdlr', words(0) + b'vide' + bytes(12) + b'JSNOW logic probe\0')
    avcc = box('avcC', bytes([1]) + sps[1:4] + bytes([255, 225])
               + struct.pack('>H', len(sps)) + sps + bytes([1])
               + struct.pack('>H', len(pps)) + pps)
    compressor = bytes([5]) + b'JSNOW' + bytes(26)
    avc1 = box('avc1', bytes(6) + struct.pack('>H', 1) + bytes(16)
               + struct.pack('>HH', WIDTH, HEIGHT) + words(0x480000, 0x480000, 0)
               + struct.pack('>H', 1) + compressor + struct.pack('>HH', 24, 65535) + avcc)
    stbl = box('stbl', full('stsd', words(1) + avc1)
               + full('stts', words(1, 3, 1)) + full('stsc', words(1, 1, 3, 1))
               + full('stsz', words(0, 3, *map(len, samples)))
               + full('stco', words(1, len(ftyp) + 8)) + full('stss', words(1, 1)))
    dinf = box('dinf', full('dref', words(1) + full('url ', b'', flags=1)))
    minf = box('minf', full('vmhd', bytes(8), flags=1) + dinf + stbl)
    trak = box('trak', tkhd + box('mdia', mdhd + hdlr + minf))
    return ftyp + mdat + box('moov', mvhd + trak)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect_raw(raw, inputs):
    frame_bytes = WIDTH * HEIGHT * 3 // 2
    if len(raw) != 3 * frame_bytes:
        raise ValueError(f'Expected three raw frames; got {len(raw)} bytes')
    measured = []
    for stage in (0, 1, 2):
        luma = raw[stage * frame_bytes:stage * frame_bytes + WIDTH * HEIGHT]
        for row in range(ROWS):
            for col, (a, b, c) in enumerate(inputs):
                expected = inputs[col][row % 3] if stage == 0 else (
                    int(not (a or b)) if stage == 1 else int((a or b) and not c))
                values = {luma[y * WIDTH + x]
                          for y in range(row * 16, (row + 1) * 16)
                          for x in range(col * 16, (col + 1) * 16)}
                if values != {64 * expected}:
                    raise ValueError(f'Stage {stage}, lane {col}, row {row}: '
                                     f'expected {64 * expected}, got {sorted(values)}')
                if row == 0:
                    measured.append({'stage': stage, 'lane': col,
                                     'input': [a, b, c], 'luma': next(iter(values))})
    return measured


def inspect_converted(raw, inputs):
    """Predeclared lossy-output bands; inspect interiors, not block boundaries."""
    frame_bytes = WIDTH * HEIGHT * 3 // 2
    if len(raw) != 3 * frame_bytes:
        raise ValueError('Independent conversion did not retain all three pictures')
    measured = []
    for stage in (0, 1, 2):
        luma = raw[stage * frame_bytes:stage * frame_bytes + WIDTH * HEIGHT]
        for row in range(ROWS):
            for col, (a, b, c) in enumerate(inputs):
                expected = inputs[col][row % 3] if stage == 0 else (
                    int(not (a or b)) if stage == 1 else int((a or b) and not c))
                values = [luma[y * WIDTH + x]
                          for y in range(row * 16 + 4, row * 16 + 12)
                          for x in range(col * 16 + 4, col * 16 + 12)]
                low, high = (44, 84) if expected else (0, 20)
                if min(values) < low or max(values) > high:
                    raise ValueError(f'Independent conversion ambiguous/wrong at '
                                     f'{stage}/{row}/{col}: {min(values)}..{max(values)}')
                measured.append({'stage': stage, 'row': row, 'lane': col,
                                 'minimumLuma': min(values), 'maximumLuma': max(values)})
    return measured


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--ffmpeg', required=True, type=Path)
    parser.add_argument('--ffprobe', type=Path)
    parser.add_argument('--apple-cross-check', action='store_true',
                        help='Use macOS avconvert for an independent HEVC re-encode')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / 'generator.py').write_bytes(Path(__file__).read_bytes())
    ffmpeg = args.ffmpeg.resolve(strict=True)
    sps, pps = parameters()
    program = [predicted_picture(1), predicted_picture(2)]
    program_hash = sha(b''.join(n for picture in program for n in picture))
    triples = [tuple((n >> shift) & 1 for shift in (2, 1, 0)) for n in range(8)]
    permuted = triples.copy()
    random.Random(20261104).shuffle(permuted)
    receipt = {'status': 'LOCAL_CONSTRUCTION_IN_PROGRESS', 'telegramContacted': False,
               'phoneUsed': False, 'gameExecuted': False, 'networkUsed': False,
               'generatorSHA256': sha(Path(__file__).read_bytes()),
               'decoderSHA256': sha(ffmpeg.read_bytes()), 'decoder': str(ffmpeg),
               'circuit': 'T=NOR(A,B); Y=NOR(T,C)', 'programSHA256': program_hash,
               'dimensions': [WIDTH, HEIGHT], 'nominalPlaybackFPS': FPS,
               'playbackFPSIsComputePerformance': False,
               'computedPictures': 'Inter B_Bi_16x16 only, zero residual, no intra/PCM',
               'independentSecondDecoderValidated': False, 'runs': []}
    try:
        for name, inputs in [('all-inputs', triples), ('changed-input-layout', permuted)]:
            pictures = [input_picture(inputs)] + program
            encoded = make_mp4(sps, pps, pictures)
            target = args.output / (name + '.mp4')
            target.write_bytes(encoded)
            raw_path = args.output / (name + '.yuv')
            command = [str(ffmpeg), '-hide_banner', '-loglevel', 'error',
                       '-err_detect', 'explode', '-threads', '1', '-i', str(target),
                       '-map', '0:v:0', '-fps_mode', 'passthrough', '-pix_fmt', 'yuv420p',
                       '-f', 'rawvideo', '-threads', '1', str(raw_path)]
            result = subprocess.run(command, capture_output=True, timeout=20)
            (args.output / (name + '.decode.log')).write_bytes(result.stderr)
            run = {'name': name, 'command': command, 'exitCode': result.returncode,
                   'inputSHA256': sha(encoded), 'encodedBytes': len(encoded),
                   'programSHA256': program_hash, 'inputs': inputs}
            receipt['runs'].append(run)
            if result.returncode != 0 or result.stderr:
                raise ValueError(f'{name}: decoder returned errors; inspect retained log')
            raw = raw_path.read_bytes()
            run['rawSHA256'] = sha(raw)
            run['samples'] = inspect_raw(raw, inputs)
            run['localExactValuesConfirmed'] = True
            if args.apple_cross_check:
                if args.ffprobe is None:
                    raise ValueError('--apple-cross-check requires --ffprobe')
                converted = args.output / (name + '.apple-hevc.mov')
                apple_command = ['/usr/bin/avconvert', '--preset', 'PresetHEVCHighestQuality',
                                 '--source', str(target.resolve()),
                                 '--output', str(converted.resolve()), '--verbose']
                apple = subprocess.run(apple_command, capture_output=True, timeout=45)
                (args.output / (name + '.apple.log')).write_bytes(apple.stdout + apple.stderr)
                independent = {'command': apple_command, 'exitCode': apple.returncode,
                               'bandsDeclaredBeforeConversion': {'zero': [0, 20], 'one': [44, 84]},
                               'sampleArea': 'central 8x8 pixels per 16x16 block'}
                run['independentAppleConversion'] = independent
                if apple.returncode != 0:
                    raise ValueError('Apple conversion failed; retained diagnostic log')
                probe_command = [str(args.ffprobe.resolve(strict=True)), '-v', 'error',
                                 '-show_entries', 'stream=codec_name,width,height',
                                 '-of', 'json', str(converted)]
                probe = subprocess.run(probe_command, capture_output=True, timeout=10)
                (args.output / (name + '.apple.probe.json')).write_bytes(probe.stdout)
                info = json.loads(probe.stdout)
                if probe.returncode != 0 or info.get('streams') != [
                        {'codec_name': 'hevc', 'width': WIDTH, 'height': HEIGHT}]:
                    raise ValueError('Apple output must be a new HEVC stream, not AVC passthrough')
                independent['convertedSHA256'] = sha(converted.read_bytes())
                converted_raw = args.output / (name + '.apple.yuv')
                decode_command = [str(ffmpeg), '-hide_banner', '-loglevel', 'error',
                                  '-err_detect', 'explode', '-threads', '1', '-i', str(converted),
                                  '-map', '0:v:0', '-fps_mode', 'passthrough', '-pix_fmt', 'yuv420p',
                                  '-f', 'rawvideo', '-threads', '1', str(converted_raw)]
                decoded = subprocess.run(decode_command, capture_output=True, timeout=20)
                (args.output / (name + '.apple.decode.log')).write_bytes(decoded.stderr)
                independent['decodeCommand'] = decode_command
                independent['decodeExitCode'] = decoded.returncode
                if decoded.returncode != 0 or decoded.stderr:
                    raise ValueError('Cannot inspect independent conversion')
                independent['samples'] = inspect_converted(converted_raw.read_bytes(), inputs)
        receipt['status'] = 'LOCAL_FFMPEG_COMPOSED_MEDIA_LOGIC_CONFIRMED'
        if args.apple_cross_check:
            receipt['independentSecondDecoderValidated'] = True
            receipt['status'] = 'LOCAL_FFMPEG_AND_APPLE_MEDIA_LOGIC_CONFIRMED'
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        receipt['status'] = 'LOCAL_CONSTRUCTION_NOT_VALIDATED'
        receipt['error'] = str(exc)
    (args.output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'status': receipt['status'], 'receipt': str(args.output / 'receipt.json')}))
    return 0 if receipt['status'] in ('LOCAL_FFMPEG_COMPOSED_MEDIA_LOGIC_CONFIRMED',
                                     'LOCAL_FFMPEG_AND_APPLE_MEDIA_LOGIC_CONFIRMED') else 1


if __name__ == '__main__':
    raise SystemExit(main())

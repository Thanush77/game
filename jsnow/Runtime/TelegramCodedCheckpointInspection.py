# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded MP4/AVC byte inspection, NOT a decoder or checkpoint importer.

Locate coded samples without reconstructing pixels. Detect unchanged source
samples even after container/metadata changes. Neither a sync flag, an IDR NAL,
nor different encoded bytes establish a computed, reusable state checkpoint.
Unknown layouts stop explicitly; no network, account access or game evaluator.
"""
from dataclasses import dataclass
import hashlib
import struct

MAX_BYTES = 262144
MAX_SAMPLES = 512
MAX_BOXES = 2048


class InspectionStop(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise InspectionStop(reason)


def _digest(parts):
    """Length-delimit each exact NAL; independent of avcC length-field width."""
    result = hashlib.sha256()
    for part in parts:
        result.update(struct.pack('>I', len(part)))
        result.update(part)
    return result.hexdigest()


@dataclass(frozen=True)
class _Box:
    kind: bytes
    start: int
    payload: int
    end: int


class _Reader:
    def __init__(self, data):
        _require(type(data) is bytes and 0 < len(data) <= MAX_BYTES, 'FILE_BYTE_BOUND')
        self.data = data
        self.box_count = 0

    def boxes(self, start, end):
        result = []
        while start < end:
            _require(end - start >= 8, 'TRUNCATED_BOX_HEADER')
            size, kind = struct.unpack_from('>I4s', self.data, start)
            header = 8
            if size == 1:
                _require(end - start >= 16, 'TRUNCATED_LARGE_BOX_HEADER')
                size = struct.unpack_from('>Q', self.data, start + 8)[0]
                header = 16
            _require(size != 0, 'OPEN_ENDED_BOX_UNSUPPORTED')
            _require(header <= size <= end - start, 'BOX_OUTSIDE_PARENT')
            self.box_count += 1
            _require(self.box_count <= MAX_BOXES, 'BOX_COUNT_BOUND')
            result.append(_Box(kind, start, start + header, start + size))
            start += size
        return result

    def children(self, box):
        return self.boxes(box.payload, box.end)

    def body(self, box):
        return self.data[box.payload:box.end]


def _one(boxes, kind, optional=False):
    matches = [b for b in boxes if b.kind == kind]
    _require(len(matches) <= 1, 'DUPLICATE_' + kind.decode('ascii'))
    _require(optional or len(matches) == 1, 'MISSING_' + kind.decode('ascii'))
    return matches[0] if matches else None


def _full(reader, box, versions=(0,)):
    body = reader.body(box)
    _require(len(body) >= 4 and body[0] in versions and body[1:4] == bytes(3),
             'FULL_BOX_VERSION_OR_FLAGS')
    return body[0], body[4:]


def _table(reader, box, width, versions=(0,)):
    version, body = _full(reader, box, versions)
    _require(len(body) >= 4, 'TABLE_HEADER_TRUNCATED')
    count = struct.unpack_from('>I', body)[0]
    _require(count <= MAX_SAMPLES and len(body) == 4 + count * width,
             'TABLE_COUNT_OR_SIZE')
    return version, body[4:]


def _avcc(raw):
    _require(7 <= len(raw) <= 16384 and raw[0] == 1, 'AVCC_SIZE_OR_VERSION')
    _require(raw[4] & 0xfc == 0xfc and raw[5] & 0xe0 == 0xe0,
             'AVCC_RESERVED_BITS')
    length_bytes = (raw[4] & 3) + 1
    _require(length_bytes in (1, 2, 4), 'AVCC_NAL_LENGTH_WIDTH')
    position = 6
    sets = []
    count = raw[5] & 31
    for nal_type in (7, 8):
        if nal_type == 8:
            _require(position < len(raw), 'AVCC_MISSING_PPS_COUNT')
            count = raw[position]
            position += 1
        _require(0 < count <= 32, 'AVCC_PARAMETER_COUNT')
        current = []
        for _ in range(count):
            _require(position + 2 <= len(raw), 'AVCC_PARAMETER_LENGTH')
            size = int.from_bytes(raw[position:position + 2], 'big')
            position += 2
            _require(0 < size <= 4096 and position + size <= len(raw), 'AVCC_PARAMETER_BOUND')
            nal = raw[position:position + size]
            _require(nal[0] & 0x80 == 0 and nal[0] & 31 == nal_type, 'AVCC_PARAMETER_TYPE')
            current.append(nal)
            position += size
        sets.append(tuple(current))
    # An importer needs to interpret high-profile extensions, not guess them.
    _require(position == len(raw), 'AVCC_EXTENSION_UNSUPPORTED')
    return length_bytes, tuple(sets)


def _nals(sample, width):
    result = []
    position = 0
    while position < len(sample):
        _require(position + width <= len(sample), 'NAL_LENGTH_TRUNCATED')
        size = int.from_bytes(sample[position:position + width], 'big')
        position += width
        _require(0 < size <= len(sample) - position, 'NAL_OUTSIDE_SAMPLE')
        nal = sample[position:position + size]
        kind = nal[0] & 31
        _require(nal[0] & 0x80 == 0, 'NAL_FORBIDDEN_BIT')
        _require(kind in (1, 5, 6, 9, 10, 11, 12), 'NAL_TYPE_UNSUPPORTED')
        result.append(nal)
        _require(len(result) <= 64, 'NAL_COUNT_BOUND')
        position += size
    _require(any(n[0] & 31 in (1, 5) for n in result), 'NO_SUPPORTED_VCL_NAL')
    return tuple(result)


@dataclass(frozen=True)
class CodedSample:
    offset: int
    raw: bytes
    nals: tuple
    dts: int
    pts: int
    duration: int
    container_sync: bool

    @property
    def vcl_hash(self):
        return _digest(n for n in self.nals if n[0] & 31 in (1, 5))

    @property
    def all_vcl_idr(self):
        return all(n[0] & 31 == 5 for n in self.nals if n[0] & 31 in (1, 5))


@dataclass(frozen=True)
class CodedVideo:
    file_hash: str
    file_bytes: int
    avcc: bytes
    parameter_sets: tuple
    width: int
    height: int
    timescale: int
    duration: int
    edit_list_present: bool
    samples: tuple

    @property
    def parameter_hash(self):
        return _digest(n for group in self.parameter_sets for n in group)

    def summary(self):
        return {
            'fileSHA256': self.file_hash, 'bytes': self.file_bytes,
            'advertisedWidth': self.width, 'advertisedHeight': self.height,
            'timescale': self.timescale, 'mediaDurationTicks': self.duration,
            'movieEditMappingNotInterpreted': self.edit_list_present,
            'avcConfigSHA256': hashlib.sha256(self.avcc).hexdigest(),
            'parameterSetsSHA256': self.parameter_hash,
            'sampleCount': len(self.samples),
            'samples': [
                {'number': i, 'offset': s.offset, 'bytes': len(s.raw),
                 'SHA256': hashlib.sha256(s.raw).hexdigest(), 'VCLSHA256': s.vcl_hash,
                 'NALTypes': [n[0] & 31 for n in s.nals],
                 'DTS': s.dts, 'PTS': s.pts, 'duration': s.duration,
                 'containerClaimsSync': s.container_sync,
                 'allVCLNALsAreIDR': s.all_vcl_idr}
                for i, s in enumerate(self.samples, 1)],
            'pixelsDecoded': False, 'codecConformanceEstablished': False,
            'selfContainedComputedPictureEstablished': False,
            'checkpointImportImplemented': False, 'checkpointReuseQualified': False}


def inspect_mp4(data):
    """Read one nonfragmented, local-data, single-description AVC video track.

    Auxiliary non-video tracks are not decoded or read as media. Timing is in
    track ticks; edit lists, SPS/PPS semantics and slice syntax are not evaluated.
    Exact byte extraction is not codec validation or proof of server execution.
    """
    r = _Reader(data)
    top = r.boxes(0, len(data))
    _one(top, b'ftyp')
    _require(not any(b.kind == b'moof' for b in top), 'FRAGMENTED_MP4_UNSUPPORTED')
    movie = r.children(_one(top, b'moov'))
    _require(not any(b.kind == b'mvex' for b in movie), 'FRAGMENTED_MP4_UNSUPPORTED')
    mdats = [b for b in top if b.kind == b'mdat']
    _require(0 < len(mdats) <= 8, 'MDAT_COUNT_BOUND')
    tracks = [b for b in movie if b.kind == b'trak']
    _require(0 < len(tracks) <= 8, 'TRACK_COUNT_BOUND')
    videos = []
    for track in tracks:
        track_boxes = r.children(track)
        media = r.children(_one(track_boxes, b'mdia'))
        _, handler = _full(r, _one(media, b'hdlr'))
        _require(len(handler) >= 20, 'HANDLER_TRUNCATED')
        if handler[4:8] == b'vide':
            videos.append((track_boxes, media))
    _require(len(videos) == 1, 'REQUIRE_EXACTLY_ONE_VIDEO_TRACK')
    track_boxes, media = videos[0]
    version, header = _full(r, _one(media, b'mdhd'), (0, 1))
    _require(len(header) == (20 if version == 0 else 32), 'MEDIA_HEADER_SIZE')
    offset = 8 if version == 0 else 16
    timescale = struct.unpack_from('>I', header, offset)[0]
    duration = int.from_bytes(header[offset + 4:offset + (8 if version == 0 else 12)], 'big')
    _require(0 < timescale <= 1000000000 and duration > 0, 'MEDIA_TIME_BOUND')
    minf = r.children(_one(media, b'minf'))
    dinf = r.children(_one(minf, b'dinf'))
    _, references = _full(r, _one(dinf, b'dref'))
    _require(len(references) >= 4 and references[:4] == b'\0\0\0\1', 'DATA_REFERENCE_COUNT')
    dref = _one(dinf, b'dref')
    urls = r.boxes(dref.payload + 8, dref.end)
    _require(len(urls) == 1 and urls[0].kind == b'url ' and
             r.body(urls[0]) == b'\0\0\0\1', 'EXTERNAL_DATA_UNSUPPORTED')
    tables = r.children(_one(minf, b'stbl'))
    stsd = _one(tables, b'stsd')
    _, description = _full(r, stsd)
    _require(len(description) >= 4 and description[:4] == b'\0\0\0\1', 'DESCRIPTION_COUNT')
    entries = r.boxes(stsd.payload + 8, stsd.end)
    _require(len(entries) == 1 and entries[0].kind == b'avc1', 'REQUIRE_AVC1_DESCRIPTION')
    entry = entries[0]
    fixed = r.body(entry)
    _require(len(fixed) >= 78 and fixed[6:8] == b'\0\1', 'AVC_ENTRY_OR_DATA_REFERENCE')
    width, height = struct.unpack_from('>HH', fixed, 24)
    _require(0 < width <= 512 and 0 < height <= 512, 'DIMENSION_BOUND')
    extensions = r.boxes(entry.payload + 78, entry.end)
    _require(not any(b.kind == b'sinf' for b in extensions), 'ENCRYPTED_MEDIA_UNSUPPORTED')
    avcc = r.body(_one(extensions, b'avcC'))
    nal_width, parameter_sets = _avcc(avcc)
    _, sizes_body = _full(r, _one(tables, b'stsz'))
    _require(len(sizes_body) >= 8, 'SAMPLE_SIZE_HEADER')
    constant, count = struct.unpack_from('>II', sizes_body)
    _require(0 < count <= MAX_SAMPLES and
             len(sizes_body) == 8 + (0 if constant else 4 * count), 'SAMPLE_SIZE_COUNT')
    sizes = ([constant] * count if constant else
             list(struct.unpack_from('>' + 'I' * count, sizes_body, 8)))
    _require(all(0 < size <= len(data) for size in sizes), 'SAMPLE_SIZE_BOUND')
    offsets32, offsets64 = _one(tables, b'stco', True), _one(tables, b'co64', True)
    _require((offsets32 is None) != (offsets64 is None), 'CHUNK_OFFSET_TABLE_COUNT')
    _, offset_body = _table(r, offsets32 or offsets64, 4 if offsets32 else 8)
    offsets = [v[0] for v in struct.iter_unpack('>I' if offsets32 else '>Q', offset_body)]
    _require(bool(offsets), 'EMPTY_CHUNK_TABLE')
    _, chunk_body = _table(r, _one(tables, b'stsc'), 12)
    chunks = list(struct.iter_unpack('>III', chunk_body))
    _require(bool(chunks) and chunks[0][0] == 1, 'SAMPLE_TO_CHUNK_START')
    _require(all(0 < first <= len(offsets) and 0 < per <= MAX_SAMPLES and desc == 1
                 for first, per, desc in chunks), 'SAMPLE_TO_CHUNK_RANGE')
    _require(all(a[0] < b[0] for a, b in zip(chunks, chunks[1:])), 'SAMPLE_TO_CHUNK_ORDER')
    ranges = []
    mapping = 0
    for number, start in enumerate(offsets, 1):
        if mapping + 1 < len(chunks) and chunks[mapping + 1][0] == number:
            mapping += 1
        per = chunks[mapping][1]
        _require(len(ranges) + per <= count, 'CHUNK_EXCEEDS_SAMPLE_COUNT')
        for size in sizes[len(ranges):len(ranges) + per]:
            _require(any(m.payload <= start and start + size <= m.end for m in mdats),
                     'SAMPLE_OUTSIDE_MDAT')
            ranges.append((start, start + size))
            start += size
    _require(len(ranges) == count, 'CHUNK_SAMPLE_COUNT_MISMATCH')
    ordered = sorted(ranges)
    _require(all(a[1] <= b[0] for a, b in zip(ordered, ordered[1:])), 'OVERLAPPING_SAMPLES')
    _, times_body = _table(r, _one(tables, b'stts'), 8)
    durations = []
    for run, delta in struct.iter_unpack('>II', times_body):
        _require(0 < run <= count - len(durations) and delta > 0, 'TIME_RUN_BOUND')
        durations.extend([delta] * run)
    _require(len(durations) == count and sum(durations) == duration, 'MEDIA_TIME_MISMATCH')
    composition = [0] * count
    ctts = _one(tables, b'ctts', True)
    if ctts:
        version, composition_body = _table(r, ctts, 8, (0, 1))
        composition = []
        for run, delta in struct.iter_unpack('>Ii' if version else '>II', composition_body):
            _require(0 < run <= count - len(composition), 'COMPOSITION_RUN_BOUND')
            composition.extend([delta] * run)
        _require(len(composition) == count, 'COMPOSITION_COUNT_MISMATCH')
    stss = _one(tables, b'stss', True)
    sync = list(range(1, count + 1))
    if stss:
        _, sync_body = _table(r, stss, 4)
        sync = [v[0] for v in struct.iter_unpack('>I', sync_body)]
        _require(all(1 <= v <= count for v in sync) and sync == sorted(set(sync)),
                 'SYNC_TABLE_RANGE_OR_ORDER')
    dts = 0
    samples = []
    for i, ((start, end), delta, cto) in enumerate(zip(ranges, durations, composition), 1):
        sample = data[start:end]
        samples.append(CodedSample(start, sample, _nals(sample, nal_width),
                                   dts, dts + cto, delta, i in sync))
        dts += delta
    return CodedVideo(hashlib.sha256(data).hexdigest(), len(data), avcc, parameter_sets,
                      width, height, timescale, duration,
                      _one(track_boxes, b'edts', True) is not None, tuple(samples))


def compare_coded_video(source, output):
    """Byte-identity filter only. Novel bytes still need a real decode oracle."""
    source_samples = {}
    for i, sample in enumerate(source.samples, 1):
        source_samples.setdefault(sample.vcl_hash, []).append(i)
    same_parameters = source.parameter_sets == output.parameter_sets
    matches = [source_samples.get(s.vcl_hash, []) for s in output.samples]
    bootstrap = source.samples[0]
    return {
        'sameContainerBytes': source.file_hash == output.file_hash,
        'sameSPSPPSBytes': same_parameters,
        'sameOrderedVCLSequence': [s.vcl_hash for s in source.samples] ==
                                  [s.vcl_hash for s in output.samples],
        'allOutputVCLSamplesFoundInSource': all(matches),
        'matchingSourceSampleNumbers': matches,
        'unchangedSourceBootstrapSamples': [
            i for i, s in enumerate(output.samples, 1)
            if same_parameters and s.vcl_hash == bootstrap.vcl_hash],
        'byteNovelIDRSamplesNeedingVerification': [
            i for i, (s, found) in enumerate(zip(output.samples, matches), 1)
            if s.all_vcl_idr and (not found or not same_parameters)],
        'status': 'BYTE_COMPARISON_ONLY_NO_COMPUTED_STATE_OR_REUSE_QUALIFICATION',
        'serverOriginEstablished': False, 'pixelsVerified': False,
        'checkpointImportImplemented': False, 'checkpointReuseQualified': False,
        'gameExecutorEstablished': False}

# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare a file-based checkpoint candidate, not a qualified checkpoint/runtime.

Fresh operands and fixed codec instructions only. The held state is copied by
the decoder; this emitter never evaluates it. A Telegram-generated coded video
preview has NOT yet been retrieved or reused. No network/media decoder here.
"""
import importlib.util
from pathlib import Path
import struct
import sys

_spec = importlib.util.spec_from_file_location(
    '_jsnow_checkpoint_state', Path(__file__).with_name('TelegramMediaStateProgram.py'))
_base = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _base
_spec.loader.exec_module(_base)


class CheckpointCandidate(_base.TelegramMediaStateProgram):
    def hold(self, count):
        """One conforming P-skip picture per copy; no inferred/encoded answer."""
        if self._abandoned:
            raise RuntimeError('Abandoned decoder epoch')
        if type(count) is not int or not 0 <= count <= 94:
            raise ValueError('Bounded hold count required')
        if self._sequence + count > 128:
            raise ValueError('Checkpoint candidate picture budget')
        units = []
        for sequence in range(self._sequence, self._sequence + count):
            b = _base._Bits()
            b.ue(0)
            b.ue(0)  # P slice
            b.ue(0)  # existing unmodified PPS
            b.put(sequence, _base.FRAME_NUMBER_BITS)
            b.put(0, 1)  # default reference count
            b.put(0, 1)  # L0 most recent reconstructed picture
            b.put(0, 1)  # sliding-window marking
            b.se(0)
            b.ue(1)  # deblocking disabled
            b.ue(_base.LANES * _base.ROWS)  # every macroblock skipped/copied
            units.append(_base.AccessUnit(sequence, 'opaque-state-hold', (_base._nal(0x41, b),), (1,)))
        self._sequence += count
        return tuple(units)


def _box(name, data):
    return struct.pack('>I4s', len(data) + 8, name.encode('ascii')) + data


def _words(*values):
    return struct.pack('>' + 'I' * len(values), *values)


def _full(name, data, flags=0):
    return _box(name, _words(flags) + data)


def candidate_mp4(parameter_sets, units):
    """Bounded128x48/30Hz muxing only. No decoded pixels or state lookup."""
    units = tuple(units)
    if not 1 <= len(units) <= 128 or [v.sequence for v in units] != list(range(len(units))):
        raise ValueError('A complete contiguous candidate epoch is required')
    if any(not u.nals or len(u.nals) > 24 or any(type(n) is not bytes or not n for n in u.nals) for u in units):
        raise ValueError('Candidate NAL bounds')
    if any((n[0] & 31) != 5 for n in units[0].nals):
        raise ValueError('Candidate must begin with its literal bootstrap IDR')
    if any((n[0] & 31) == 5 for u in units[1:] for n in u.nals):
        raise ValueError('Unexpected epoch reset')
    sps, pps = parameter_sets
    if not (4 <= len(sps) <= 4096 and 1 <= len(pps) <= 4096):
        raise ValueError('Candidate parameter bounds')
    samples = [u.avcc_sample() for u in units]
    n = len(samples)
    ftyp = _box('ftyp', b'isom' + _words(512) + b'isomiso2avc1mp41')
    mdat = _box('mdat', b''.join(samples))
    matrix = _words(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
    mvhd = _full('mvhd', _words(0, 0, 30, n, 0x10000) + struct.pack('>HH', 0x100, 0) + bytes(8) + matrix + bytes(24) + _words(2))
    tkhd = _full('tkhd', _words(0, 0, 1, 0, n) + bytes(16) + matrix + _words(128 << 16, 48 << 16), 7)
    mdhd = _full('mdhd', _words(0, 0, 30, n) + struct.pack('>HH', 0x55c4, 0))
    hdlr = _full('hdlr', _words(0) + b'vide' + bytes(12) + b'JSNOW checkpoint candidate\0')
    avcc = _box('avcC', bytes((1,)) + sps[1:4] + b'\xff\xe1' + struct.pack('>H', len(sps)) + sps + b'\x01' + struct.pack('>H', len(pps)) + pps)
    avc1 = _box('avc1', bytes(6) + struct.pack('>H', 1) + bytes(16) + struct.pack('>HH', 128, 48) +
                _words(0x480000, 0x480000, 0) + struct.pack('>H', 1) + bytes((5,)) + b'JSNOW' + bytes(26) + struct.pack('>HH', 24, 65535) + avcc)
    stbl = _box('stbl', _full('stsd', _words(1) + avc1) + _full('stts', _words(1, n, 1)) +
                _full('stsc', _words(1, 1, n, 1)) + _full('stsz', _words(0, n, *map(len, samples))) +
                _full('stco', _words(1, len(ftyp) + 8)) + _full('stss', _words(1, 1)))
    dinf = _box('dinf', _full('dref', _words(1) + _full('url ', b'', 1)))
    minf = _box('minf', _full('vmhd', bytes(8), 1) + dinf + stbl)
    result = ftyp + mdat + _box('moov', mvhd + _box('trak', tkhd + _box('mdia', mdhd + hdlr + minf)))
    if len(result) > 65536:
        raise ValueError('Candidate exceeds64KiB')
    return result


def describe_video_previews(document):
    """Redacted inventory, NOT a checkpoint validator or proof of computation."""
    observed = hasattr(document, 'video_thumbs')
    previews = getattr(document, 'video_thumbs', None) or ()
    entries = []
    for item in previews[:8]:
        kind = getattr(item, 'type', None)
        width, height, size = (getattr(item, k, None) for k in ('w', 'h', 'size'))
        eligible = (kind == 'v' and type(width) is int and type(height) is int and
                    type(size) is int and 0 < width <= 512 and 0 < height <= 512 and 0 < size <= 262144)
        entries.append({'kind': type(item).__name__, 'type': kind if kind in ('v', 'p', 'u', 'f') else 'other',
                        'width': width if type(width) is int else None,
                        'height': height if type(height) is int else None,
                        'bytes': size if type(size) is int else None,
                        'eligibleBoundedVideoCandidate': eligible})
    status = ('CODED_PREVIEW_ADVERTISED_NOT_VERIFIED' if any(v['eligibleBoundedVideoCandidate'] for v in entries)
              else 'NO_ELIGIBLE_CODED_PREVIEW' if observed else 'VIDEO_PREVIEW_FIELD_NOT_RECORDED')
    return {'status': status, 'videoPreviewFieldObserved': observed, 'videoPreviewCount': len(previews),
            'previews': entries, 'checkpointRetrieved': False, 'checkpointQualified': False,
            'gameExecutorEstablished': False}

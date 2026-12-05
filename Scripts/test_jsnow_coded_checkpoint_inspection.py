#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent container fixtures; arbitrary slice bytes are NOT codec proofs."""
import importlib.util
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'coded_checkpoint_tested', ROOT / 'jsnow/Runtime/TelegramCodedCheckpointInspection.py')
m = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = m
SPEC.loader.exec_module(m)


def atom(kind, body, large=False):
    return (struct.pack('>I4sQ', 1, kind, len(body) + 16) if large else
            struct.pack('>I4s', len(body) + 8, kind)) + body


def words(*values):
    return struct.pack('>' + 'I' * len(values), *values)


def full(kind, body, version=0):
    return atom(kind, bytes((version, 0, 0, 0)) + body)


def fixture(*, wide=False, nal_width=4, constant=False, sync=True, external=False,
            duplicate_sizes=False, offset_adjust=0, first_chunk=1,
            descriptions=1, timing_count=3, sps_tail=b'\x80', edited=False,
            fragmented=False, novel_idr=False):
    """Three samples, chunks in reverse physical order, two stsc runs.

    This does not use the program emitter/muxer or the inspector to build data.
    NAL bodies deliberately make no H.264 semantics claim.
    """
    a = b'\x65\xa1' if not novel_idr else b'\x65\xf1'
    nal_sets = [(a,), (b'\x41\xb2' + (b'' if constant else b'\xb3'),),
                (b'\x65\xc3' + (b'' if constant else b'\xc4\xc5'),)]
    samples = [b''.join(len(n).to_bytes(nal_width, 'big') + n for n in ns) for ns in nal_sets]
    ftyp = atom(b'ftyp', b'isom' + words(512) + b'isomavc1')
    mdat = atom(b'mdat', samples[2] + samples[0] + samples[1], large=wide)
    base = len(ftyp) + (16 if wide else 8)
    locations = [base + len(samples[2]) + offset_adjust, base]
    sps = b'\x67\x4d\x00\x28' + sps_tail
    pps = b'\x68\x80'
    avcc = (bytes((1, 77, 0, 40, 0xfc | (nal_width - 1), 0xe1)) +
            struct.pack('>H', len(sps)) + sps + b'\x01' + struct.pack('>H', len(pps)) + pps)
    visual = bytearray(78)
    struct.pack_into('>H', visual, 6, 1)
    struct.pack_into('>HH', visual, 24, 128, 48)
    avc = atom(b'avc1', bytes(visual) + atom(b'avcC', avcc))
    size_table = full(b'stsz', words(len(samples[0]) if constant else 0, 3) +
                      (b'' if constant else words(*map(len, samples))))
    offsets = (full(b'co64', words(2) + struct.pack('>QQ', *locations)) if wide else
               full(b'stco', words(2, *locations)))
    tables = (full(b'stsd', words(descriptions) + avc) +
              full(b'stts', words(2, timing_count - 1, 1, 1, 2)) +
              full(b'ctts', words(3) + struct.pack('>IiIiIi', 1, 2, 1, -1, 1, 0), version=1) +
              full(b'stsc', words(2, first_chunk, 2, 1, 2, 1, 1)) + size_table +
              (size_table if duplicate_sizes else b'') + offsets +
              (full(b'stss', words(2, 1, 3)) if sync else b''))
    url = atom(b'url ', (words(0) + b'https://invalid.example/no\0') if external else words(1))
    minf = atom(b'minf', atom(b'dinf', full(b'dref', words(1) + url)) + atom(b'stbl', tables))
    mdhd = full(b'mdhd', words(0, 0, 30, 4) + bytes(4))
    mdia = atom(b'mdia', mdhd + full(b'hdlr', words(0) + b'vide' + bytes(12)) + minf)
    trak = atom(b'trak', (atom(b'edts', b'') if edited else b'') + mdia)
    movie = atom(b'moov', trak + (atom(b'mvex', b'') if fragmented else b''))
    return ftyp + mdat + movie, samples, nal_sets


class InspectionTests(unittest.TestCase):
    def test_multiple_chunks_reverse_physical_order_and_signed_composition(self):
        data, samples, nals = fixture()
        result = m.inspect_mp4(data)
        self.assertEqual([s.raw for s in result.samples], samples)
        self.assertEqual([s.nals for s in result.samples], nals)
        self.assertGreater(result.samples[0].offset, result.samples[2].offset)
        self.assertEqual([s.dts for s in result.samples], [0, 1, 2])
        self.assertEqual([s.pts for s in result.samples], [2, 0, 2])
        self.assertEqual([s.duration for s in result.samples], [1, 1, 2])
        self.assertEqual([s.container_sync for s in result.samples], [True, False, True])
        self.assertEqual([s.all_vcl_idr for s in result.samples], [True, False, True])

    def test_large_box_and_64_bit_offsets(self):
        result = m.inspect_mp4(fixture(wide=True)[0])
        ordinary = m.inspect_mp4(fixture()[0])
        self.assertNotEqual(result.file_hash, ordinary.file_hash)
        self.assertTrue(m.compare_coded_video(ordinary, result)['sameOrderedVCLSequence'])

    def test_nal_width_and_constant_sizes(self):
        source = m.inspect_mp4(fixture(constant=True)[0])
        for width in (1, 2, 4):
            with self.subTest(width=width):
                result = m.inspect_mp4(fixture(nal_width=width, constant=True)[0])
                comparison = m.compare_coded_video(source, result)
                self.assertTrue(comparison['sameSPSPPSBytes'])
                self.assertTrue(comparison['sameOrderedVCLSequence'])
                self.assertEqual(comparison['unchangedSourceBootstrapSamples'], [1])

    def test_absent_sync_table_does_not_turn_p_sample_into_idr(self):
        result = m.inspect_mp4(fixture(sync=False)[0])
        self.assertTrue(all(s.container_sync for s in result.samples))
        self.assertFalse(result.samples[1].all_vcl_idr)
        self.assertFalse(result.summary()['selfContainedComputedPictureEstablished'])

    def test_container_change_and_bootstrap_are_not_computation(self):
        data = fixture()[0]
        source = m.inspect_mp4(data)
        remuxed = m.inspect_mp4(data + atom(b'free', b'new container metadata'))
        result = m.compare_coded_video(source, remuxed)
        self.assertFalse(result['sameContainerBytes'])
        self.assertTrue(result['sameOrderedVCLSequence'])
        self.assertTrue(result['allOutputVCLSamplesFoundInSource'])
        self.assertEqual(result['unchangedSourceBootstrapSamples'], [1])
        self.assertEqual(result['byteNovelIDRSamplesNeedingVerification'], [])
        self.assertFalse(result['checkpointReuseQualified'])

    def test_changed_coded_bytes_or_configuration_never_qualify(self):
        source = m.inspect_mp4(fixture()[0])
        for options in ({'novel_idr': True}, {'sps_tail': b'\x81'}):
            result = m.compare_coded_video(source, m.inspect_mp4(fixture(**options)[0]))
            self.assertIn(1, result['byteNovelIDRSamplesNeedingVerification'])
            self.assertEqual(result['unchangedSourceBootstrapSamples'], [])
            self.assertFalse(result['serverOriginEstablished'])
            self.assertFalse(result['pixelsVerified'])
            self.assertFalse(result['checkpointReuseQualified'])

    def test_edit_list_is_flagged_not_applied_to_track_timestamps(self):
        result = m.inspect_mp4(fixture(edited=True)[0])
        self.assertTrue(result.summary()['movieEditMappingNotInterpreted'])
        self.assertEqual(result.samples[0].pts, 2)

    def test_unavailable_layouts_and_malformed_maps_stop_explicitly(self):
        for options in ({'external': True}, {'fragmented': True}, {'duplicate_sizes': True},
                        {'first_chunk': 2}, {'descriptions': 2}, {'offset_adjust': -20},
                        {'offset_adjust': -1}, {'timing_count': 2}):
            with self.subTest(options=options), self.assertRaises(m.InspectionStop):
                m.inspect_mp4(fixture(**options)[0])

    def test_truncated_and_oversized_inputs(self):
        data = fixture()[0]
        for bad in (b'', bytes(m.MAX_BYTES + 1), data[:-1], data + b'\0',
                    b'\0\0\0\0free', struct.pack('>I4sQ', 1, b'free', 2)):
            with self.subTest(length=len(bad)), self.assertRaises(m.InspectionStop):
                m.inspect_mp4(bad)

    def test_nal_overrun_and_forbidden_bits(self):
        data, samples, _ = fixture()
        offset = data.index(samples[0])
        for replacement in (b'\0\0\0\x7f', b'\0\0\0\0'):
            bad = data[:offset] + replacement + data[offset + 4:]
            with self.assertRaises(m.InspectionStop):
                m.inspect_mp4(bad)
        forbidden = data[:offset + 4] + b'\xe5' + data[offset + 5:]
        with self.assertRaises(m.InspectionStop):
            m.inspect_mp4(forbidden)

    def test_in_band_parameter_sets_do_not_silently_change_configuration(self):
        data, samples, _ = fixture()
        offset = data.index(samples[0]) + 4
        bad = data[:offset] + b'\x67' + data[offset + 1:]
        with self.assertRaisesRegex(m.InspectionStop, 'NAL_TYPE_UNSUPPORTED'):
            m.inspect_mp4(bad)

    def test_large_table_counts_and_inconsistent_sync_map_stop(self):
        data = fixture()[0]
        for kind, field_offset, value in ((b'stsz', 12, 513), (b'stco', 8, 0xffffffff),
                                          (b'stss', 16, 1), (b'stts', 12, 0xffffffff)):
            # Offsets are from the four-byte atom type, not an inspector result.
            at = data.index(kind) + field_offset
            bad = data[:at] + words(value) + data[at + 4:]
            with self.subTest(kind=kind), self.assertRaises(m.InspectionStop):
                m.inspect_mp4(bad)

    def test_unsupported_avcc_extensions_and_encrypted_entry_are_explicit(self):
        data = fixture()[0]
        at = data.index(b'avc1', data.index(b'stsd'))
        encrypted = data[:at] + b'encv' + data[at + 4:]
        with self.assertRaisesRegex(m.InspectionStop, 'REQUIRE_AVC1_DESCRIPTION'):
            m.inspect_mp4(encrypted)
        at = data.index(b'avcC') + 8  # lengthSizeMinusOne after configuration bytes
        invalid_width = data[:at] + b'\xfe' + data[at + 1:]
        with self.assertRaisesRegex(m.InspectionStop, 'AVCC_NAL_LENGTH_WIDTH'):
            m.inspect_mp4(invalid_width)


if __name__ == '__main__':
    unittest.main()

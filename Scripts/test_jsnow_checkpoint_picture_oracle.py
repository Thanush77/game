#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic oracle fixtures only: no decoder, account or remote qualification.

The luma planes below are literal test data, not Telegram responses. Container
fixtures contain arbitrary NAL bodies and establish no codec conformance.
"""
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys
import unittest

from test_jsnow_coded_checkpoint_inspection import fixture, m as container

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'checkpoint_picture_oracle_tested', ROOT / 'Scripts/analyze_jsnow_checkpoint_output.py')
m = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = m
SPEC.loader.exec_module(m)

# All eight combinations of previous state, SET and RESET in lexical order.
# Expected stages are literal independent truth-table answers, not emitter output.
INITIAL = [0, 0, 0, 0, 1, 1, 1, 1]
SET = [0, 0, 1, 1, 0, 0, 1, 1]
RESET = [0, 1, 0, 1, 0, 1, 0, 1]
CASE = {'literalInitialState': INITIAL, 'literalSet': SET, 'literalReset': RESET}
LAYOUTS = {
    'bootstrap': INITIAL + [0] * 16,
    'inputs': INITIAL + SET + RESET,
    'intermediate': [1, 1, 0, 0, 0, 0, 0, 0] * 3,
    'result': [0, 0, 1, 0, 1, 0, 1, 0] * 3,
}


def literal_plane(bits, zero=0, one=64):
    """Lay out 24 literal 16x16 blocks, with no media encoder or decoder."""
    assert len(bits) == 24
    rows = []
    for row in range(3):
        scanline = b''.join(bytes((one if bit else zero,)) * 16
                            for bit in bits[row * 8:(row + 1) * 8])
        rows.extend([scanline] * 16)
    return b''.join(rows)


def synthetic_containers():
    """Distinct arbitrary coded bytes with supported container timing/layout."""
    source = container.inspect_mp4(fixture()[0])
    source = replace(source, samples=tuple(replace(s, pts=s.dts) for s in source.samples))
    returned_samples = []
    for index, sample in enumerate(source.samples):
        nal = bytes((0x65 if index == 0 else 0x41, 0xd0 + index, 0x70 + index))
        returned_samples.append(replace(sample, raw=len(nal).to_bytes(4, 'big') + nal,
                                        nals=(nal,)))
    returned = replace(source, file_hash='f' * 64, samples=tuple(returned_samples))
    return source, returned


class PictureOracleTests(unittest.TestCase):
    def assert_no_remote_qualification(self, result):
        for key in ('serverOriginEstablished', 'serverCheckpointQualified',
                    'checkpointReuseQualified', 'gameExecutorEstablished', 'G1Complete'):
            self.assertFalse(result.get(key, False), key)

    def test_all_eight_transition_combinations_have_independent_expected_layouts(self):
        self.assertEqual(m.expected_layouts(CASE), LAYOUTS)

    def test_each_stage_is_distinguished_and_only_result_is_exact_final(self):
        for stage, layout in LAYOUTS.items():
            with self.subTest(stage=stage):
                observed = m.inspect_luma(literal_plane(layout), CASE)
                self.assertEqual(observed['exactStageMatches'], [stage])
                self.assertEqual(observed['diagnosticBandStageMatches'], [stage])
                self.assertEqual(observed['exactFinalStatePictureObserved'], stage == 'result')
                self.assertEqual(len(observed['blocks']), 24)
                self.assert_no_remote_qualification(observed)

    def test_one_wrong_border_pixel_cannot_hide_outside_diagnostic_interior(self):
        frame = bytearray(literal_plane(LAYOUTS['result']))
        frame[0] = 64  # Outside the 8x8 diagnostic interior of the first block.
        observed = m.inspect_luma(bytes(frame), CASE)
        self.assertEqual(observed['exactStageMatches'], [])
        self.assertFalse(observed['exactFinalStatePictureObserved'])
        self.assertEqual(observed['diagnosticBandStageMatches'], ['result'])
        self.assert_no_remote_qualification(observed)

    def test_one_wrong_interior_pixel_prevents_exact_and_diagnostic_match(self):
        frame = bytearray(literal_plane(LAYOUTS['result']))
        frame[4 * 128 + 4] = 64
        observed = m.inspect_luma(bytes(frame), CASE)
        self.assertEqual(observed['exactStageMatches'], [])
        self.assertEqual(observed['diagnosticBandStageMatches'], [])
        self.assertFalse(observed['exactFinalStatePictureObserved'])

    def test_uncertain_interior_sample_is_not_rounded_to_a_bit(self):
        frame = bytearray(literal_plane(LAYOUTS['result']))
        frame[5 * 128 + 5] = 32
        observed = m.inspect_luma(bytes(frame), CASE)
        self.assertEqual(observed['exactStageMatches'], [])
        self.assertEqual(observed['diagnosticBandStageMatches'], [])
        self.assertFalse(observed['exactFinalStatePictureObserved'])

    def test_correct_first_row_does_not_hide_a_wrong_later_row(self):
        frame = bytearray(literal_plane(LAYOUTS['result']))
        intermediate = literal_plane(LAYOUTS['intermediate'])
        frame[32 * 128:48 * 128] = intermediate[32 * 128:48 * 128]
        observed = m.inspect_luma(bytes(frame), CASE)
        self.assertEqual(observed['exactStageMatches'], [])
        self.assertEqual(observed['diagnosticBandStageMatches'], [])
        self.assertFalse(observed['exactFinalStatePictureObserved'])

    def test_band_consistent_values_are_diagnostic_only(self):
        for zero, one in ((0, 40), (20, 64), (20, 84)):
            with self.subTest(zero=zero, one=one):
                observed = m.inspect_luma(literal_plane(LAYOUTS['result'], zero, one), CASE)
                self.assertEqual(observed['diagnosticBandStageMatches'], ['result'])
                self.assertEqual(observed['exactStageMatches'], [])
                self.assertFalse(observed['exactFinalStatePictureObserved'])
                self.assert_no_remote_qualification(observed)

    def test_values_just_outside_diagnostic_bands_do_not_match(self):
        for zero, one in ((21, 64), (0, 39), (0, 85)):
            with self.subTest(zero=zero, one=one):
                observed = m.inspect_luma(literal_plane(LAYOUTS['result'], zero, one), CASE)
                self.assertEqual(observed['diagnosticBandStageMatches'], [])
                self.assertEqual(observed['exactStageMatches'], [])
                self.assertFalse(observed['exactFinalStatePictureObserved'])

    def test_wrong_luma_byte_lengths_stop(self):
        for length in (0, 128 * 47, 6143, 6145, 6144 * 3 // 2):
            with self.subTest(length=length), self.assertRaises(m.OracleStop):
                m.inspect_luma(bytes(length), CASE)

    def test_result_collision_with_bootstrap_or_intermediate_stops(self):
        cases = (
            {'literalInitialState': [0] * 8, 'literalSet': [0] * 8, 'literalReset': [0] * 8},
            {'literalInitialState': INITIAL, 'literalSet': [1] * 8, 'literalReset': [1] * 8},
        )
        for case in cases:
            with self.subTest(case=case), self.assertRaises(m.OracleStop):
                m.expected_layouts(case)


class PictureContainerTests(unittest.TestCase):
    def test_distinct_supported_container_only_admits_further_verification(self):
        source, returned = synthetic_containers()
        self.assertIsNone(m.check_picture_container(source, returned))

    def test_identical_or_remuxed_source_stops(self):
        source, _ = synthetic_containers()
        remuxed = replace(source, file_hash='a' * 64)
        for returned in (source, remuxed):
            with self.subTest(hash=returned.file_hash), self.assertRaises(m.OracleStop):
                m.check_picture_container(source, returned)

    def test_copied_source_subset_stops(self):
        source, returned = synthetic_containers()
        for index in range(len(source.samples)):
            subset = replace(returned, samples=(source.samples[index],))
            with self.subTest(source_sample=index), self.assertRaises(m.OracleStop):
                m.check_picture_container(source, subset)

    def test_novel_picture_cannot_hide_another_copied_source_sample(self):
        source, returned = synthetic_containers()
        mixed = replace(returned, samples=(returned.samples[0], source.samples[1]))
        with self.assertRaises(m.OracleStop):
            m.check_picture_container(source, mixed)

    def test_changed_sample_grouping_cannot_hide_a_copied_vcl_nal(self):
        source, returned = synthetic_containers()
        nals = returned.samples[0].nals + source.samples[1].nals
        raw = b''.join(len(nal).to_bytes(4, 'big') + nal for nal in nals)
        mixed_sample = replace(returned.samples[0], raw=raw, nals=nals)
        mixed = replace(returned, samples=(mixed_sample,))
        with self.assertRaises(m.OracleStop):
            m.check_picture_container(source, mixed)

    def test_changed_parameters_do_not_excuse_copied_vcl(self):
        source, returned = synthetic_containers()
        other_parameters = container.inspect_mp4(fixture(sps_tail=b'\x81')[0])
        changed = replace(returned, avcc=other_parameters.avcc,
                          parameter_sets=other_parameters.parameter_sets,
                          samples=(source.samples[1],))
        with self.assertRaises(m.OracleStop):
            m.check_picture_container(source, changed)

    def test_changed_reference_priority_does_not_hide_source_slice_payload(self):
        source, returned = synthetic_containers()
        for index, sample in enumerate(source.samples):
            # Change nonzero nal_ref_idc while preserving each slice's RBSP.
            nals = tuple(bytes((0x20 | (nal[0] & 31),)) + nal[1:] for nal in sample.nals)
            raw = b''.join(len(nal).to_bytes(4, 'big') + nal for nal in nals)
            changed_sample = replace(sample, raw=raw, nals=nals)
            changed = replace(returned, samples=(changed_sample,))
            with self.subTest(source_sample=index), self.assertRaises(m.OracleStop):
                m.check_picture_container(source, changed)

    def test_wrong_picture_dimensions_stop(self):
        source, returned = synthetic_containers()
        for width, height in ((64, 48), (128, 24), (512, 512), (48, 128)):
            with self.subTest(width=width, height=height), self.assertRaises(m.OracleStop):
                m.check_picture_container(source, replace(returned, width=width, height=height))

    def test_uninterpreted_edit_list_stops(self):
        source, returned = synthetic_containers()
        with self.assertRaises(m.OracleStop):
            m.check_picture_container(source, replace(returned, edit_list_present=True))

    def test_composition_reordering_stops(self):
        source, returned = synthetic_containers()
        for delta in (-1, 1):
            sample = replace(returned.samples[1], pts=returned.samples[1].dts + delta)
            changed = replace(returned, samples=(returned.samples[0], sample, returned.samples[2]))
            with self.subTest(delta=delta), self.assertRaises(m.OracleStop):
                m.check_picture_container(source, changed)


class IntraDecodeSubsetTests(unittest.TestCase):
    @staticmethod
    def literal_video():
        # Construct a local literal IDR only. This never invokes a decoder.
        from check_jsnow_checkpoint_oracle_decoder import literal_picture
        return container.inspect_mp4(literal_picture([0, 64] * 12))

    @staticmethod
    def with_slice_prefix(video, nal_type, slice_type):
        # Only the fields inspected by the admission gate are encoded here.
        # These malformed replacements are not complete conforming H.264 slices.
        encoded = bin(slice_type + 1)[2:]
        bits = '1' + '0' * (len(encoded) - 1) + encoded + '11'
        bits += '0' * (-len(bits) % 8)
        nal = bytes((0x60 | nal_type,)) + int(bits, 2).to_bytes(len(bits) // 8, 'big')
        sample = replace(video.samples[0], nals=(nal,), raw=len(nal).to_bytes(4, 'big') + nal)
        return replace(video, samples=(sample,))

    def test_single_literal_idr_is_admitted_without_a_decode_or_remote_claim(self):
        self.assertIsNone(m.check_intra_picture_decode_subset(self.literal_video()))

    def test_non_idr_p_and_b_slices_require_review(self):
        video = self.literal_video()
        for slice_type in (0, 1):
            with self.subTest(slice_type=slice_type), self.assertRaises(m.OracleStop):
                m.check_intra_picture_decode_subset(self.with_slice_prefix(video, 1, slice_type))

    def test_idr_nal_type_does_not_excuse_inter_slice_types(self):
        video = self.literal_video()
        for slice_type in (0, 1, 5, 6):
            with self.subTest(slice_type=slice_type), self.assertRaises(m.OracleStop):
                m.check_intra_picture_decode_subset(self.with_slice_prefix(video, 5, slice_type))

    def test_multiple_sequence_or_picture_parameter_sets_require_review(self):
        video = self.literal_video()
        sps, pps = video.parameter_sets
        for parameter_sets in ((sps + sps, pps), (sps, pps + pps)):
            with self.subTest(counts=tuple(map(len, parameter_sets))), self.assertRaises(m.OracleStop):
                m.check_intra_picture_decode_subset(replace(video, parameter_sets=parameter_sets))


if __name__ == '__main__':
    unittest.main()

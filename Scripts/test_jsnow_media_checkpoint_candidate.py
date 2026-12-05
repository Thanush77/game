#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline bounds, syntax and metadata-provenance checks. No Telegram execution."""
from dataclasses import replace
import importlib.util
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('checkpoint_candidate_tested', ROOT / 'jsnow/Runtime/TelegramMediaCheckpointCandidate.py')
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def syntax_bits(nal):
    raw = bytearray()
    zeros = 0
    for value in nal[1:]:
        if zeros >= 2 and value == 3:
            zeros = 0
            continue
        raw.append(value)
        zeros = zeros + 1 if value == 0 else 0
    bits = ''.join(f'{b:08b}' for b in raw)
    pos = 0

    def take(count):
        nonlocal pos
        if pos + count > len(bits):
            raise ValueError('Fixture bit underflow')
        result = int(bits[pos:pos + count], 2)
        pos += count
        return result

    def ue():
        zeros = 0
        while take(1) == 0:
            zeros += 1
        return (1 << zeros) - 1 + (take(zeros) if zeros else 0)

    return take, ue


class CandidateTests(unittest.TestCase):
    def test_hold_has_only_previous_picture_copy(self):
        program = m.CheckpointCandidate([0, 1] * 4)
        holds = program.hold(3)
        self.assertEqual([v.sequence for v in holds], [1, 2, 3])
        for sequence, unit in enumerate(holds, 1):
            take, ue = syntax_bits(unit.nals[0])
            self.assertEqual(unit.nals[0][0], 0x41)
            self.assertEqual([ue(), ue(), ue()], [0, 0, 0])
            self.assertEqual(take(16), sequence)
            self.assertEqual([take(1), take(1), take(1)], [0, 0, 0])
            self.assertEqual(ue(), 0)  # signed zero slice-QP
            self.assertEqual(ue(), 1)  # no deblocking
            self.assertEqual(ue(), 24)  # every macroblock copied; no residual
            self.assertEqual(take(1), 1)  # RBSP trailing stop

    def test_hold_preserves_sequence_for_later_fresh_controls(self):
        program = m.CheckpointCandidate([0] * 8)
        program.next_tick([1] * 8, [0] * 8)
        holds = program.hold(90)
        self.assertEqual((holds[0].sequence, holds[-1].sequence), (4, 93))
        following = program.next_tick([0] * 8, [0] * 8)
        self.assertEqual([v.sequence for v in following], [94, 95, 96])
        self.assertEqual(following[0].reference_distances, (1,))
        # This checks encoded addressing, not the numerical state or execution.

    def test_invalid_and_abandoned_emission_does_not_continue(self):
        program = m.CheckpointCandidate([0] * 8)
        for value in (-1, 95, True, 1.0):
            with self.subTest(value=value), self.assertRaises(ValueError):
                program.hold(value)
        self.assertEqual(program.hold(1)[0].sequence, 1)
        program.abandon()
        with self.assertRaises(RuntimeError):
            program.hold(1)

    def test_mux_contiguity_and_nal_rejection(self):
        program = m.CheckpointCandidate([0] * 8)
        holds = program.hold(3)
        data = m.candidate_mp4(program.parameter_sets, [program.bootstrap, *holds])
        self.assertLessEqual(len(data), 65536)
        self.assertIn(b'avcC', data)
        expected_stts = struct.pack('>I4sIIII', 24, b'stts', 0, 1, 4, 1)
        self.assertIn(expected_stts, data)
        for invalid in ([], [program.bootstrap, holds[1]], [holds[0]],
                        [replace(program.bootstrap, nals=(b'',))],
                        [program.bootstrap, replace(holds[0], nals=program.bootstrap.nals)]):
            with self.assertRaises(ValueError):
                m.candidate_mp4(program.parameter_sets, invalid)

    def test_unrecorded_metadata_is_not_evidence_of_absence(self):
        self.assertEqual(m.describe_video_previews(SimpleNamespace())['status'], 'VIDEO_PREVIEW_FIELD_NOT_RECORDED')
        result = m.describe_video_previews(SimpleNamespace(video_thumbs=None))
        self.assertTrue(result['videoPreviewFieldObserved'])
        self.assertEqual(result['status'], 'NO_ELIGIBLE_CODED_PREVIEW')

    def test_video_advertisement_is_redacted_and_not_a_checkpoint(self):
        items = [SimpleNamespace(type=t, w=128, h=48, size=100, id='secret-id', access_hash='secret-hash')
                 for t in ('v', 'p', 'u', 'f')]
        document = SimpleNamespace(video_thumbs=items, id='secret-document', file_reference=b'secret')
        result = m.describe_video_previews(document)
        self.assertEqual(result['status'], 'CODED_PREVIEW_ADVERTISED_NOT_VERIFIED')
        self.assertEqual([v['eligibleBoundedVideoCandidate'] for v in result['previews']], [True, False, False, False])
        self.assertFalse(result['checkpointRetrieved'])
        self.assertFalse(result['checkpointQualified'])
        self.assertNotIn('secret', str(result))
        bad = SimpleNamespace(video_thumbs=[SimpleNamespace(type='v', w=513, h=48, size=100)])
        self.assertEqual(m.describe_video_previews(bad)['status'], 'NO_ELIGIBLE_CODED_PREVIEW')


if __name__ == '__main__':
    unittest.main()

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import numpy as np
try:
    from capture import controls, check_split_groups
except ImportError:
    controls = check_split_groups = None


def scene(**changes):
    base = dict(active=1, connected=4, map='start', width=320, height=200, time=4.0, steps=330)
    base.update(changes)
    return base


def frame(value):
    return np.full((96, 160, 3), value, np.uint8)


def action(value=0.0):
    a = np.zeros(7, np.float32); a[0] = value; a[6] = .05
    return a


class CaptureTests(unittest.TestCase):
    def test_actual_level_change_is_valid_but_inactive_scene_rejects(self):
        import capture
        check = getattr(capture, 'validate_scene', None)
        self.assertIsNotNone(check, 'collector must recognize active original level changes')
        from types import SimpleNamespace
        valid = dict(active=1, connected=4, map=b'lq_e3m1', width=320, height=200)
        check(SimpleNamespace(**valid))
        for key, bad in [('active', 0), ('connected', 2), ('map', b''), ('width', 0)]:
            invalid = dict(valid); invalid[key] = bad
            with self.assertRaises(ValueError): check(SimpleNamespace(**invalid))

    def test_seeded_actions_and_counterfactual_prefix(self):
        self.assertIsNotNone(controls, 'action capture policy is not implemented')
        np.testing.assert_array_equal(controls(4, 96), controls(4, 96))
        self.assertFalse(np.array_equal(controls(4, 96), controls(5, 96)))
        left, right = controls(900, 96, 'left'), controls(900, 96, 'right')
        np.testing.assert_array_equal(left[:3], right[:3])
        self.assertTrue(np.all(left[3:, 2] < 0))
        self.assertTrue(np.all(right[3:, 2] > 0))
        self.assertTrue(np.all(left[:, 6] == np.float32(.05)))

    def test_reset_groups_cannot_leak_between_splits(self):
        self.assertIsNotNone(check_split_groups, 'split admission is not implemented')
        check_split_groups([{'split': 'train', 'resetGroup': 'a'}, {'split': 'test', 'resetGroup': 'b'}])
        with self.assertRaises(ValueError):
            check_split_groups([{'split': 'train', 'resetGroup': 'a'}, {'split': 'test', 'resetGroup': 'a'}])


class ObservationClassificationTests(unittest.TestCase):
    """Snapshot fields follow the real seed-202 capture at engine steps 1477-1488."""
    def setUp(self):
        import capture
        self.classify = capture.classify_observation

    def test_ordinary_step_continues(self):
        self.assertEqual(self.classify(scene(), scene(time=4.05, steps=336)), 'continue')

    def test_active_level_changes_are_recognized_not_rejected(self):
        before = scene(time=13.608, steps=1478)
        # Observed mid sign-on (the exact v2 failure) and already fully connected (seed 11, lq_e3m1).
        for connected in (0, 1, 2, 3, 4):
            self.assertEqual(self.classify(before, scene(map='lq_e2m1', connected=connected, time=1.325, steps=1482)),
                             'level-change')
        # Same-map reload: the server clock restarts.
        self.assertEqual(self.classify(before, scene(connected=1, time=0.9, steps=1482)), 'level-change')

    def test_inactive_disconnected_and_wrong_geometry_reject(self):
        before = scene()
        bad = [scene(active=0, time=4.05), scene(map='', time=4.05), scene(connected=2, time=4.05),
               scene(connected=0, time=4.05), scene(connected=5, time=4.05),
               scene(width=640, height=400, time=4.05), scene(width=0, time=4.05),
               # Rejected even while a level change is underway.
               scene(map='lq_e2m1', connected=3, time=1.3, width=640, height=400),
               scene(map='lq_e2m1', connected=3, time=1.3, active=0)]
        for current in bad:
            with self.assertRaises(ValueError, msg=str(current)): self.classify(before, current)


class SegmentationTests(unittest.TestCase):
    def setUp(self):
        import capture
        self.split = capture.segment_stream
        self.minimum = capture.MIN_SEGMENT_TRANSITIONS
        self.load_limit = capture.MAX_SIGNON_OBSERVATIONS

    def stream(self, scenes):
        return [(action(i/1000), s, frame(i % 250)) for i, s in enumerate(scenes)]

    def test_without_level_change_one_segment_keeps_every_transition(self):
        scenes = [scene(time=4+.05*(i+1)) for i in range(12)]
        segments, events, dropped = self.split((scene(), frame(255)), self.stream(scenes))
        self.assertEqual((len(segments), events, dropped), (1, [], []))
        s = segments[0]
        self.assertEqual((len(s['frames']), len(s['actions']), s['firstAction']), (13, 12, 0))
        self.assertEqual(s['frames'][0][0, 0, 0], 255)

    def test_level_change_closes_segment_skips_sign_on_and_resumes_in_new_level(self):
        before = [scene(time=4+.05*i) for i in range(1, 11)]                     # actions 0-9
        loading = [scene(map='lq_e2m1', connected=3, time=1.325)]                 # action 10
        after = [scene(map='lq_e2m1', time=1.375+.05*i) for i in range(11)]       # actions 11-21
        segments, events, dropped = self.split((scene(), frame(255)), self.stream(before+loading+after))
        self.assertEqual(dropped, [])
        self.assertEqual([len(s['actions']) for s in segments], [10, 10])
        self.assertEqual([s['map'] for s in segments], ['start', 'lq_e2m1'])
        # The transition action (10) and the first new-level frame's action (11) are not training transitions.
        self.assertEqual(segments[1]['firstAction'], 12)
        np.testing.assert_array_equal(segments[1]['actions'][0], action(12/1000))
        np.testing.assert_array_equal(segments[1]['frames'][0], frame(11))
        self.assertEqual(len(events), 1)
        e = events[0]
        self.assertEqual((e['afterAction'], e['fromMap'], e['toMap'], e['observedSignon'],
                          e['resumedAtAction'], e['skippedSignonObservations']), (10, 'start', 'lq_e2m1', 3, 11, 1))

    def test_fully_connected_new_level_frame_starts_new_segment(self):
        before = [scene(time=4+.05*i) for i in range(1, 10)]
        after = [scene(map='lq_e3m1', time=1.34+.05*i) for i in range(10)]
        segments, events, _ = self.split((scene(), frame(255)), self.stream(before+after))
        self.assertEqual([s['map'] for s in segments], ['start', 'lq_e3m1'])
        self.assertEqual((events[0]['afterAction'], events[0]['resumedAtAction'],
                          events[0]['skippedSignonObservations']), (9, 9, 0))
        self.assertEqual(len(segments[1]['actions']), 9)

    def test_short_segments_are_recorded_not_silently_kept(self):
        before = [scene(time=4+.05*i) for i in range(1, 4)]
        after = [scene(map='lq_e2m1', time=1.3+.05*i) for i in range(10)]
        segments, events, dropped = self.split((scene(), frame(255)), self.stream(before+after))
        self.assertEqual([s['map'] for s in segments], ['lq_e2m1'])
        self.assertEqual(dropped, [{'map': 'start', 'firstAction': 0, 'transitions': 3,
                                    'reason': f'fewer than {self.minimum} transitions'}])

    def test_sign_on_that_never_completes_rejects(self):
        before = [scene(time=4+.05*i) for i in range(1, 10)]
        stuck = [scene(map='lq_e2m1', connected=2, time=1.3)] * (self.load_limit+1)
        with self.assertRaises(ValueError): self.split((scene(), frame(255)), self.stream(before+stuck))

    def test_second_level_change_during_sign_on_rejects(self):
        before = [scene(time=4+.05*i) for i in range(1, 10)]
        bad = [scene(map='lq_e2m1', connected=1, time=1.3), scene(map='lq_e3m1', connected=2, time=1.3)]
        with self.assertRaises(ValueError): self.split((scene(), frame(255)), self.stream(before+bad))

    def test_reset_must_start_fully_connected_on_start_map(self):
        follow = self.stream([scene(time=4+.05*i) for i in range(1, 10)])
        for initial in (scene(map='lq_e2m1'), scene(connected=3), scene(active=0), scene(width=640, height=400)):
            with self.assertRaises(ValueError, msg=str(initial)): self.split((initial, frame(1)), follow)


ENGINE_ROOT = Path('/Users/syedkhaja/game')


@unittest.skipUnless((ENGINE_ROOT/'Reports/local/jsnow-phase0-20261109/native-comparison-v1/native/libjsnow_title.dylib').exists(),
                     'sealed LibreQuake adapter not present')
class RealLevelChangeTests(unittest.TestCase):
    """Replays the exact seed whose v2 capture failed, twice, in fresh processes."""
    def capture(self, directory):
        command = [sys.executable, '-B', str(Path(__file__).with_name('capture.py')), '--child',
                   '--source-root', str(ENGINE_ROOT), '--output', str(directory), '--seed', '202',
                   '--steps', '220', '--branch', 'random']
        subprocess.run(command, check=True, timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return json.loads((directory/'metadata.json').read_text())

    def test_seed_202_level_change_segments_reproducibly(self):
        with tempfile.TemporaryDirectory() as temporary:
            a, b = Path(temporary)/'a', Path(temporary)/'b'
            first, second = self.capture(a), self.capture(b)
            for meta in (first, second):
                self.assertEqual(len(meta['levelChanges']), 1)
                e = meta['levelChanges'][0]
                self.assertEqual((e['afterAction'], e['fromMap'], e['toMap'], e['observedSignon'], e['engineStep']),
                                 (192, 'start', 'lq_e2m1', 3, 1482))
                self.assertEqual([(s['map'], s['firstAction'], s['transitions']) for s in meta['segments']],
                                 [('start', 0, 192), ('lq_e2m1', 194, 26)])
            self.assertEqual(first, second)
            for s in first['segments']:
                with np.load(a/s['path']) as x, np.load(b/s['path']) as y:
                    np.testing.assert_array_equal(x['frames'], y['frames'])
                    np.testing.assert_array_equal(x['actions'], y['actions'])
                self.assertEqual((a/s['snapshots']).read_text(), (b/s['snapshots']).read_text())


if __name__ == '__main__': unittest.main()

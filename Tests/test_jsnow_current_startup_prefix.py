"""Retained actual data validates the added prefix and rejects altered evidence."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'Scripts'))
import jsnow_current_startup_prefix as current


class CurrentStartupPrefixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = ROOT/'Reports/local/jsnow-gta-intake-20261109'
        with (base/'gta-observed-field-clear-startup-v1/reentry.stdout').open() as f:
            cls.raw = json.load(f)
        with (base/'gta-observed-caller-code-v1/prepared/manifest.json').open() as f:
            cls.manifest = json.load(f)

    def test_actual_retained_prefix(self):
        result = current.compare(self.raw, self.raw, self.manifest)
        self.assertTrue(result['allPriorAPIRecordsCompared'])
        self.assertEqual(result['priorAPIRecordsCompared'], 33421)

    def test_incomplete_prefix_rejected(self):
        bad = dict(self.raw, apiTrace=self.raw['apiTrace'][:-1])
        with self.assertRaises(AssertionError):
            current.compare(bad, self.raw, self.manifest)

    def test_truncated_trace_rejected(self):
        with self.assertRaises(AssertionError):
            current.compare(self.raw, dict(self.raw, apiTraceTruncated=True), self.manifest)

    def test_corrupted_new_records_rejected(self):
        changes = (
            (33406, lambda x: x.update(handled=0)),
            (33407, lambda x: x.update(raxAfter='0x0')),
            (33409, lambda x: x.update(raxAfter='0x3001')),
            (33420, lambda x: x.update(raxAfter='0x0')),
            (33420, lambda x: x.update(lastErrorAfter=1)),
            (33420, lambda x: x['outputAfter'].update(hex='00'*40)),
        )
        for index, change in changes:
            with self.subTest(record=index+1):
                trace = self.raw['apiTrace'].copy()
                trace[index] = copy.deepcopy(trace[index])
                change(trace[index])
                with self.assertRaises((AssertionError, ValueError, KeyError, TypeError)):
                    current.compare(self.raw, dict(self.raw, apiTrace=trace), self.manifest)


if __name__ == '__main__':
    unittest.main()

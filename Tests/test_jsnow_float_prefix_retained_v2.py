"""Read-only regressions for the exact float-prefix API extension."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Scripts'))
import audit_jsnow_float_prefix_api_tail as audit
from jsnow_float_prefix_startup_prefix import compare


class FloatPrefixChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads((audit.BASE / 'gta-float-prefix-startup-v1/reentry.stdout').read_bytes())
        cls.manifest = json.loads((audit.BASE / 'gta-observed-float-prefix-code-v1/prepared/manifest.json').read_bytes())

    def test_actual_prefix_and_all_controls(self):
        proof = audit.validate(self.raw, self.manifest)
        self.assertEqual(proof['records'], 273)
        self.assertEqual(proof['semaphoreProof']['events'][-1]['creationSerial'], 2)
        rejected, owned = audit.controls(self.raw, self.manifest)
        self.assertEqual(len(rejected), 28)
        self.assertTrue(owned['unusedSemaphoreStackValuesNotAPIInputs'])

    def test_complete_retained_prefix(self):
        proof = compare(self.raw, self.raw, self.manifest)
        self.assertEqual(proof['priorAPIRecordsCompared'], 34043)

    def test_missing_prefix_rejected(self):
        missing = dict(self.raw, apiTrace=self.raw['apiTrace'][:-1])
        with self.assertRaises(AssertionError):
            compare(missing, self.raw, self.manifest)

    def test_corrupt_semantic_row_rejected(self):
        bad = dict(self.raw, apiTrace=list(self.raw['apiTrace']))
        bad['apiTrace'][audit.SEMAPHORE_INDEX] = copy.deepcopy(bad['apiTrace'][audit.SEMAPHORE_INDEX])
        bad['apiTrace'][audit.SEMAPHORE_INDEX]['raxAfter'] = '0x6200000000010001'
        with self.assertRaises(AssertionError):
            compare(self.raw, bad, self.manifest)


if __name__ == '__main__':
    unittest.main()

"""Reject corrupted or incomplete saved packed-site observations."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Scripts'))
import audit_jsnow_packed_site_api_tail as audit
from jsnow_packed_site_startup_prefix import compare


class PackedSitePrefixChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads((audit.BASE / 'gta-packed-site-startup-v1/reentry.stdout').read_bytes())
        cls.manifest = json.loads((audit.BASE / 'gta-observed-packed-site-code-v1/prepared/manifest.json').read_bytes())

    def test_observed_contract_and_complete_prefix(self):
        proof = audit.validate(self.raw, self.manifest)
        self.assertEqual(proof['records'], 3)
        self.assertEqual(proof['liveFLSAtTail'][1]['value'], 0x72001000)
        self.assertTrue(proof['originalSavedErrorRestorationChecked'])
        self.assertEqual(compare(self.raw, self.raw, self.manifest)['priorAPIRecordsCompared'], 34795)

    def test_false_export_history_rejected(self):
        bad = dict(self.raw, apiTrace=list(self.raw['apiTrace']))
        index = audit.FIRST + 1
        bad['apiTrace'][index] = copy.deepcopy(bad['apiTrace'][index])
        bad['apiTrace'][index]['nativeLookupCall'] = 34
        with self.assertRaises(AssertionError):
            compare(self.raw, bad, self.manifest)

    def test_coherent_but_wrong_saved_error_restore_rejected(self):
        bad = dict(self.raw, apiTrace=list(self.raw['apiTrace']))
        index = audit.END - 1
        bad['apiTrace'][index] = copy.deepcopy(bad['apiTrace'][index])
        bad['apiTrace'][index]['arguments'][0] = '0x1'
        bad['apiTrace'][index]['lastErrorAfter'] = 1
        with self.assertRaises(AssertionError):
            audit.validate(bad, self.manifest)

    def test_missing_history_and_truncation_rejected(self):
        for bad in (dict(self.raw, apiTrace=self.raw['apiTrace'][:-1]),
                    dict(self.raw, apiTraceTruncated=True)):
            with self.assertRaises(AssertionError):
                compare(self.raw, bad, self.manifest)


if __name__ == '__main__':
    unittest.main()

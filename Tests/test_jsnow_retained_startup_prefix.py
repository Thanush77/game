"""Regression checks for the shared reader of the retained real GTA API prefix."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Scripts'))
from jsnow_retained_startup_prefix import compare


class RetainedPrefixChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base=ROOT/'Reports/local/jsnow-gta-intake-20261109'
        cls.raw=json.loads((base/'gta-owner-link-startup-retry-v1/reentry.stdout').read_bytes())
        cls.manifest=json.loads((base/'gta-current-captured-frontiers-code-v3/prepared/manifest.json').read_bytes())

    def test_existing_prefix_is_accepted(self):
        proof=compare(self.raw,self.raw,self.manifest)
        self.assertTrue(proof['allPriorAPIRecordsCompared'])
        self.assertEqual(proof['priorAPIRecordsCompared'],33406)

    def test_corrupt_last_tail_is_rejected(self):
        for field,value in [('handled',0),('target','0x0'),('function','UnqualifiedAPI')]:
            with self.subTest(field=field):
                altered=dict(self.raw,apiTrace=list(self.raw['apiTrace']))
                call=copy.deepcopy(altered['apiTrace'][33105]);altered['apiTrace'][33105]=call
                call[field]=value
                with self.assertRaises((AssertionError,KeyError,ValueError)):
                    compare(self.raw,altered,self.manifest)

    def test_missing_prefix_is_rejected(self):
        altered=dict(self.raw,apiTrace=self.raw['apiTrace'][:-1])
        with self.assertRaises(AssertionError):compare(self.raw,altered,self.manifest)


if __name__=='__main__':unittest.main()

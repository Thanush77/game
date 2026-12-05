"""Read-only checks of the retained allocation-caller API observation."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Scripts'))
import audit_jsnow_allocation_caller_api_tail as audit
from jsnow_allocation_caller_startup_prefix import compare


class AllocationCallerPrefixChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads((audit.BASE / 'gta-allocation-caller-startup-v1/reentry.stdout').read_bytes())
        cls.manifest = json.loads((audit.BASE / 'gta-observed-allocation-caller-code-v1/prepared/manifest.json').read_bytes())

    def test_observed_contracts(self):
        proof = audit.validate(self.raw, self.manifest)
        self.assertEqual(proof['records'], 749)
        self.assertEqual(proof['semaphoreProof']['events'][-1]['creationSerial'], 3)
        self.assertEqual(proof['threadErrorProof']['liveFLSAtTail'][1]['value'], 0x72001000)

    def test_complete_prefix(self):
        self.assertEqual(compare(self.raw, self.raw, self.manifest)['priorAPIRecordsCompared'], 34792)

    def test_false_lookup_and_missing_history_rejected(self):
        bad = dict(self.raw, apiTrace=list(self.raw['apiTrace']))
        bad['apiTrace'][audit.THREAD_FIRST + 1] = copy.deepcopy(bad['apiTrace'][audit.THREAD_FIRST + 1])
        bad['apiTrace'][audit.THREAD_FIRST + 1]['nativeLookupCall'] = 34
        with self.assertRaises(AssertionError):
            audit.validate(bad, self.manifest)
        with self.assertRaises(AssertionError):
            compare(dict(self.raw, apiTrace=self.raw['apiTrace'][:-1]), self.raw, self.manifest)

    def test_unused_thread_inputs_and_DWORD_upper_bits(self):
        own = dict(self.raw, apiTrace=list(self.raw['apiTrace']))
        for index in range(audit.THREAD_FIRST, audit.END):
            own['apiTrace'][index] = copy.deepcopy(own['apiTrace'][index])
            call = own['apiTrace'][index]
            for slot in call['stackArgumentSlots']:
                slot['value'] = '0xdeadbeef'
            call['arguments'][1:] = ['0x1111', '0x2222', '0x3333']
        own['apiTrace'][audit.THREAD_FIRST]['arguments'][0] = '0x4444'
        own['apiTrace'][audit.THREAD_FIRST + 1]['arguments'][0] = '0xabcdef0000000001'
        call = own['apiTrace'][audit.END - 1]
        call['arguments'][0] = '0x1234567800000000'
        call['raxBefore'] = call['raxAfter'] = '0xabcdef'
        self.assertTrue(audit.records(self.raw, own, self.manifest)['unusedRegistersAndStackValuesNotAPIInputs'])


if __name__ == '__main__':
    unittest.main()

"""Regressions against the actual same-stop captures; no original game is run."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Scripts'))
from jsnow_object_dependencies import BASE,read
from jsnow_same_stop_trace import compare


class TraceChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=read(BASE/'gta-object-reset-startup-v2-awake-retry/reentry.stdout')
        cls.after=read(BASE/'gta-object-dependencies-startup-v1/reentry.stdout')

    def altered(self,name,change):
        result=dict(self.after,apiTrace=list(self.after['apiTrace']))
        index=next(i for i,c in enumerate(result['apiTrace'])if c['function']==name)
        result['apiTrace'][index]=copy.deepcopy(result['apiTrace'][index]);change(result['apiTrace'][index])
        return result

    def rejects(self,name,change):
        with self.assertRaises(AssertionError):compare(self.before,self.altered(name,change))

    def test_all_real_records_compare(self):
        self.assertTrue(compare(self.before,self.after)['all27027PriorAPIRecordsCompared'])

    def test_wrong_required_lock_pointer(self):
        self.rejects('EnterCriticalSection',lambda c:c['arguments'].__setitem__(0,'0x0'))

    def test_wrong_heap_result(self):
        self.rejects('HeapSize',lambda c:c.update(raxAfter='0x0'))

    def test_wrong_encoded_result(self):
        self.rejects('EncodePointer',lambda c:c.update(raxAfter='0x0'))

    def test_wrong_decode_argument(self):
        self.rejects('DecodePointer',lambda c:c['arguments'].__setitem__(0,'0x0'))

    def test_wrong_call_address(self):
        self.rejects('GetProcAddress',lambda c:c.update(ip='0x0'))

    def test_wrong_last_error(self):
        self.rejects('HeapSize',lambda c:c.update(lastErrorAfter=1))

    def test_invented_clock_bytes(self):
        self.rejects('QueryPerformanceCounter',lambda c:c['outputAfter'].update(hex='00'*8))

    def test_wrong_clock_output_pointer(self):
        self.rejects('QueryPerformanceCounter',lambda c:c['outputAfter'].update(address='0x0'))

    def test_unhandled_call(self):
        self.rejects('GetACP',lambda c:c.update(handled=0))

    def test_only_real_signature_arguments_are_inputs(self):
        altered=self.altered('DecodePointer',lambda c:c['arguments'].__setitem__(3,'0xdeadbeef'))
        self.assertTrue(compare(self.before,altered)['all27027PriorAPIRecordsCompared'])


if __name__=='__main__':unittest.main()

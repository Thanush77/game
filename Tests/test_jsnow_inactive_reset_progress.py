"""Reject inconsistent real reset/caller evidence; never run or resume the game."""
import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Scripts'))
import inspect_jsnow_inactive_reset_progress as subject


class ResetProgressChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=subject.read(subject.BEFORE/'receipt.json')
        cls.after=subject.read(subject.AFTER/'receipt.json')
        cls.ops=subject.read(subject.PREPARED/'prepared/manifest.json')['operations']

    def altered(self):
        after=copy.copy(self.after);after['result']=copy.copy(after['result'])
        after['result']['sliceSamples']=list(after['result']['sliceSamples'])
        after['result']['sliceSamples'][-1]=copy.deepcopy(after['result']['sliceSamples'][-1])
        return after

    def rejected(self,after,ops=None):
        with self.assertRaises(AssertionError):subject.audit(self.before,after,self.ops if ops is None else ops)

    def test_actual_state_and_45_instruction_path(self):
        self.assertEqual(subject.audit(self.before,self.after,self.ops)['count'],45)

    def test_register_corruption(self):
        r=self.altered();r['result']['sliceSamples'][-1]['registers'][0]='0x0';self.rejected(r)

    def test_flags_corruption(self):
        r=self.altered();r['result']['sliceSamples'][-1]['flags']^=1;self.rejected(r)

    def test_instruction_count_corruption(self):
        r=self.altered();r['result']['nativeInstructions']+=1;self.rejected(r)

    def test_api_count_corruption(self):
        r=self.altered();r['result']['apiCalls']+=1;self.rejected(r)

    def test_object_write_corruption(self):
        r=self.altered();r['result']['terminalImageObservation']=copy.deepcopy(r['result']['terminalImageObservation'])
        for item in r['result']['terminalImageObservation']['windows']:
            if item['window']['address']==r['result']['sliceSamples'][-1]['registers'][1]:
                window=item['window'];data=bytearray.fromhex(window['hex']);data[100]^=1;window['hex']=data.hex()
        self.rejected(r)

    def test_return_token_corruption(self):
        r=self.altered();w=r['result']['sliceSamples'][-1]['stackMemory'];d=bytearray.fromhex(w['hex'])
        at=int(r['result']['sliceSamples'][-1]['registers'][4],16)-int(w['address'],16);d[at]^=1;w['hex']=d.hex();self.rejected(r)

    def test_unprepared_path_rejected(self):
        ops=dict(self.ops);ops[str(0x1512a6)]=dict(ops[str(0x1512a6)],codeWindowRequired=True)
        self.rejected(self.after,ops)

    def test_wrong_branch_bytes_rejected(self):
        ops=dict(self.ops);ops[str(0x19f383)]=dict(ops[str(0x19f383)],bytes='7400',guardExpectedBytes='7400')
        self.rejected(self.after,ops)


if __name__=='__main__':unittest.main()

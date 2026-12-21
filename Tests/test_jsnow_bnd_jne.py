"""Reached canonical F2 JNE rel8, without relaxing any other prefix form."""
from pathlib import Path
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'Tests'),str(ROOT/'jsnow/Compiler')]
from test_jsnow_bnd_jae import fixture,DECODER
from PreparePE import prepare
class BndJnePreparation(unittest.TestCase):
    def build(self, raw):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'owned.exe').write_bytes(fixture(raw))
            return prepare(p/'owned.exe',DECODER,p/'prepared',backend_imports=True,
                partial=True,entry_startup=True,allow_exports=True,maximum_instructions=32)['operations'][0x1000]
    def test_signed_successors(self):
        for displacement in [-3,0,1,0x12,127]:
            with self.subTest(displacement=displacement):
                o=self.build(b'\xf2\x75'+bytes([displacement&255]))
                self.assertEqual(o.get('control'),'inactive-mpx-jne')
                self.assertEqual(o['successors'],[0x1003+displacement,0x1003])
    def test_other_prefixes_remain_stops(self):
        for raw in ['f37512','f07512','66f27512','67f27512','f2f27512','f2487512','65f27512','f20f8512000000']:
            with self.subTest(raw=raw):self.assertEqual(self.build(bytes.fromhex(raw)).get('control'),'unsupported')
if __name__=='__main__':unittest.main()

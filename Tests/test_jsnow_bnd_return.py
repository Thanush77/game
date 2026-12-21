"""Canonical F2 C3 retains checked guest return and inactive-MPX validation."""
from pathlib import Path
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'Tests'), str(ROOT/'jsnow/Compiler')]
from test_jsnow_bnd_jae import fixture, DECODER
from PreparePE import prepare


class BndReturnPreparation(unittest.TestCase):
    def build(self, instruction):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'owned.exe').write_bytes(fixture(instruction))
            return prepare(p/'owned.exe', DECODER, p/'prepared',
                backend_imports=True, partial=True, entry_startup=True,
                allow_exports=True, maximum_instructions=32)

    def test_exact_return_uses_existing_checked_return(self):
        r=self.build(b'\xf2\xc3');op=r['operations'][0x1000]
        self.assertEqual(op.get('control'), 'inactive-mpx-return')
        self.assertEqual(op['successors'], [])

    def test_other_prefixes_and_return_forms_stay_unsupported(self):
        for raw in ['f0f2c3','f2f2c3','66f2c3','67f2c3','65f2c3','48f2c3',
                    'f248c3','f2c20000','f2cb','f2ca0000']:
            with self.subTest(raw=raw):
                self.assertEqual(self.build(bytes.fromhex(raw))['operations'][0x1000].get('control'), 'unsupported')


if __name__=='__main__':unittest.main()

"""Only canonical F2 JAE rel8 is admitted, with explicit inactive MPX state."""
from pathlib import Path
import sys
import struct
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'jsnow/Compiler'), str(ROOT/'Scripts')]
from PreparePE import prepare
from check_jsnow_delay_import_metadata import owned_pe, rva_offset

DECODER = ROOT/'Reports/local/jsnow-library-fls-20261210/decode-pe-restored'


def fixture(instruction=b'\xf2\x73\x17'):
    raw = bytearray(owned_pe(delay=False))
    # This fixture is a process root, not a DLL initialization substitute.
    struct.pack_into('<H', raw, 0x96, 0x22)
    raw[rva_offset(0x1000):rva_offset(0x1000)+0x100] = b'\xc3'*0x100
    raw[rva_offset(0x1000):rva_offset(0x1000)+len(instruction)] = instruction
    return bytes(raw)


class BndJaePreparation(unittest.TestCase):
    def build(self, instruction):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/'owned.dll').write_bytes(fixture(instruction))
            return prepare(p/'owned.dll', DECODER, p/'prepared',
                backend_imports=True, partial=True, entry_startup=True,
                allow_exports=True, maximum_instructions=32)['operations'][0x1000]

    def test_exact_reached_branch_has_two_signed_successors(self):
        for displacement in [-3, 0, 1, 0x17, 0x7f]:
            with self.subTest(displacement=displacement):
                op = self.build(b'\xf2\x73'+bytes([displacement & 255]))
                self.assertEqual(op.get('control'), 'inactive-mpx-jae')
                self.assertEqual(op['successors'], [0x1003+displacement, 0x1003])
                self.assertEqual(op['displacement'], displacement)

    def test_other_prefixes_and_branch_forms_remain_stops(self):
        for raw in ['f37317', 'f07317', '66f27317', '67f27317', 'f2f27317',
                    '48f27317', 'f2487317', '65f27317', 'f27217',
                    'f20f8317000000', 'f2eb17', 'f2e917000000']:
            with self.subTest(raw=raw):
                self.assertEqual(self.build(bytes.fromhex(raw)).get('control'),
                    'unsupported')


if __name__ == '__main__':
    unittest.main()

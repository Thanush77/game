"""Original-style RIP-relative tail jumps use checked runtime dispatch."""
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
from test_jsnow_relocated_roots import fixture, options, DECODER, TARGET
from check_jsnow_delay_import_metadata import rva_offset


def tail_fixture(prefix=b'\x48', displacement=None, target=0x760010d0, positive=False):
    raw = bytearray(fixture())
    # The hidden function tail-calls a real API; DllMain records its result.
    entry = bytes.fromhex('4883ec28ff15f61100004883c428')
    entry += b'\x89\x05'+struct.pack('<i', 0x2280-(0x1000+len(entry)+6))
    entry += bytes.fromhex('b801000000c3')
    raw[rva_offset(0x1000):rva_offset(0x1000)+len(entry)] = entry
    size = len(prefix)+6
    cell = 0x4080 if positive else 0x2240
    if displacement is None:
        displacement = cell-(TARGET+size)
    instruction = prefix+b'\xff\x25'+struct.pack('<i', displacement)
    raw[0x1c00:0x1c00+len(instruction)] = instruction
    struct.pack_into('<Q', raw, 0x1c80 if positive else rva_offset(cell), target)
    return bytes(raw), instruction


def tail_options(raw, instruction):
    config = options(raw)
    config['execution_windows'][0]['hex'] = instruction.hex()
    return config


class RipTailPreparation(unittest.TestCase):
    def prepare_owned(self, prefix=b'\x48', displacement=None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        raw, instruction = tail_fixture(prefix, displacement)
        source = directory/'owned.dll'
        source.write_bytes(raw)
        result = prepare(source, DECODER, directory/'prepared',
            **tail_options(raw, instruction))
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(),
            hashlib.sha256(raw).hexdigest())
        return result['operations'][TARGET]

    def test_reached_non_import_pointer_is_checked_indirect_jump(self):
        op = self.prepare_owned()
        self.assertEqual(op['control'], 'indirect-jump')
        self.assertEqual(op['successors'], [])
        self.assertNotIn('importSlot', op)
        self.assertEqual(op['bytes'][:6], '48ff25')

    def test_positive_displacement_has_same_control_semantics(self):
        self.assertEqual(self.prepare_owned(displacement=0x100)['control'],
            'indirect-jump')

    def test_other_prefixes_are_not_newly_admitted(self):
        for prefix in [b'', b'\xf0', b'\xf3', b'\x66', b'\x67', b'\x65', b'\x49']:
            with self.subTest(prefix=prefix.hex()):
                self.assertEqual(self.prepare_owned(prefix)['control'], 'unsupported')


if __name__ == '__main__':
    unittest.main()

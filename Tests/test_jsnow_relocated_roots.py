"""Owned DLL code coverage survives independently checked data-only placement."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
sys.path.insert(0, str(ROOT / 'Scripts'))
from PreparePE import prepare
from check_jsnow_delay_import_metadata import owned_pe, rva_offset

DECODER = ROOT / 'Reports/local/jsnow-library-fls-20261210/decode-pe-restored'
PREFERRED, LOAD, TARGET = 0x180000000, 0x190000000, 0x4000


def fixture():
    """Own PE headers/bytes, not a game file or compiler-produced oracle."""
    raw = bytearray(owned_pe(delay=False))
    # A separate RX page lets the native test revoke only the indirect target's
    # execution permission, while still reaching it through DllMain.
    raw.extend(bytes(0x200))
    struct.pack_into('<H', raw, 0x86, 3)
    struct.pack_into('<I', raw, 0x98+56, 0x5000)
    section = 0x98+240+2*40
    raw[section:section+8] = b'.target\0'
    struct.pack_into('<IIII', raw, section+8, 0x200, TARGET, 0x200, 0x1c00)
    struct.pack_into('<I', raw, section+36, 0x60000020)
    # DllMain calls a hidden function through a relocated data pointer. It
    # returns TRUE iff that actual function returns seven, including on detach.
    entry = bytes.fromhex('4883ec28ff15f61100004883c42883f8070f94c00fb6c0c3')
    raw[rva_offset(0x1000):rva_offset(0x1000)+len(entry)] = entry
    raw[0x1c00:0x1c06] = bytes.fromhex('b807000000c3')
    struct.pack_into('<Q', raw, rva_offset(0x2200), PREFERRED + TARGET)
    struct.pack_into('<II', raw, 0x98+112+5*8, 0x2300, 12)
    struct.pack_into('<IIHH', raw, rva_offset(0x2300), 0x2000, 12, 0xa200, 0)
    return bytes(raw)


def options(raw):
    proof = hashlib.sha256(raw).hexdigest()
    return dict(backend_imports=True, partial=True, maximum_instructions=64,
        entry_startup=True, allow_exports=True, program_namespace='jn_owned_relocated',
        loaded_module_name='owned-relocated.dll', prepared_load_base=LOAD,
        execution_windows=[dict(rva=TARGET, hex='b807000000c3', provenanceSHA256=proof)],
        execution_entry_roots=[dict(rva=TARGET, provenanceSHA256=proof)])


class RelocatedRoots(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.raw = fixture()
        self.source = self.base / 'owned.dll'
        self.source.write_bytes(self.raw)

    def build(self, **changes):
        config = options(self.raw)
        config.update(changes)
        return prepare(self.source, DECODER, self.base/'prepared', **config)

    def test_actual_relocated_data_pointer_and_original_hidden_code(self):
        result = self.build()
        self.assertEqual(result['preparedImagePlacement']['loadBase'], LOAD)
        self.assertIn(TARGET, result['operations'])
        self.assertEqual(result['operations'][TARGET]['bytes'], 'b807000000')
        self.assertEqual(result['executionEntryRoots'], options(self.raw)['execution_entry_roots'])
        self.assertFalse(result['runtimeCodeGeneration'])
        self.assertFalse(result['interpreterFallbackAvailable'])
        self.assertEqual(result['preparedInstructionGuardVersion'], 2)
        self.assertEqual(self.source.read_bytes(), self.raw)
        self.assertEqual(struct.unpack_from('<Q', self.raw, rva_offset(0x2200))[0], PREFERRED+TARGET)

    def test_missing_root_remains_unprepared(self):
        result = self.build(execution_entry_roots=None, execution_windows=None)
        self.assertNotIn(TARGET, result['operations'])

    def test_changed_executable_window_rejected(self):
        window = dict(options(self.raw)['execution_windows'][0], hex='b808000000c3')
        with self.assertRaisesRegex(ValueError, 'original executable bytes'):
            self.build(execution_windows=[window])

    def test_invalid_roots_and_windows_rejected(self):
        good = options(self.raw)
        cases = [
            dict(execution_entry_roots=[dict(rva=TARGET, provenanceSHA256='bad')]),
            dict(execution_entry_roots=good['execution_entry_roots']*2),
            dict(execution_entry_roots=[dict(good['execution_entry_roots'][0], rva=0x2200)]),
            dict(execution_windows=good['execution_windows']*2),
            dict(execution_windows=None),
            dict(selected_export_roots=['OwnedDelayEntry']),
        ]
        for index, change in enumerate(cases):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.build(**change)

    def test_default_preferred_graph_is_unchanged(self):
        result = self.build(prepared_load_base=None)
        self.assertNotIn('preparedImagePlacement', result)
        self.assertIn(TARGET, result['operations'])
        self.assertEqual(self.source.read_bytes(), self.raw)


if __name__ == '__main__':
    unittest.main()

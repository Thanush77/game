import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Scripts'))
sys.path.insert(0, str(ROOT / 'Tests'))
from inspect_hallow_gta_world_ranges import MissingRange, SourceRanges
from prepare_hallow_gta import DocumentCacheError, Documents
from source_preparation import advance_sources
from test_gameplay_sources import archive_fixture
from run_hallow_gta_source_ranges import validate_ranges


class PreparationTests(unittest.TestCase):
    def sources(self, archives, *, complete=True):
        source = SourceRanges(dict(files=[dict(path=p, size=len(raw)) for p, raw in archives.items()]))
        if complete:
            source.data = {p: [(0, raw)] for p, raw in archives.items()}
        return source

    def test_advances_independent_documents_without_executing_or_reading_locked_payload(self):
        data = archive_fixture([('good.xml', b'<r value="001.25"/>', 'deflate'),
                                ('locked.meta', b'no payload read', 'encrypted'),
                                ('script.ysc', b'not executable', 'stored'),
                                ('bad.xml', b'<bad', 'stored')])
        source = self.sources({'common.rpf': data})
        reads = []
        original = source.read
        def read(path, offset, length):
            reads.append((offset, length)); return original(path, offset, length)
        source.read = read
        result = advance_sources(source, ['common.rpf'], MissingRange)
        self.assertEqual([d['status'] for d in result['definitions']],
                         ['XML_DEFINITION_RETRIEVED', 'ENCRYPTED_PAYLOAD', 'SCRIPT_RUNTIME_REQUIRED', 'INVALID_DEFINITION'])
        locked = result['definitions'][1]
        self.assertTrue(all(o + n <= locked['sourceOffset'] or o >= locked['sourceOffset'] + locked['storedBytes']
                            for o, n in reads))
        self.assertFalse(result['gameRulesReady']); self.assertFalse(result['gameplayQualified'])
        self.assertFalse(result['mountedLoadOrderResolved']); self.assertFalse(result['gameExecuted'])

    def test_partial_ranges_generate_exact_resumable_requests(self):
        data = archive_fixture([('source.xml', b'<r/>', 'stored')])
        source = self.sources({'common.rpf': data}, complete=False)
        for _ in range(8):
            result = advance_sources(source, ['common.rpf'], MissingRange)
            if not result['nextRanges']:
                break
            validate_ranges(result['nextRanges'], source.manifest)
            for r in result['nextRanges']:
                source.data.setdefault(r['path'], []).append((r['offset'], data[r['offset']:r['offset'] + r['length']]))
        else:
            self.fail('Available ranges did not converge')
        self.assertEqual(result['counts'], {'XML_DEFINITION_RETRIEVED': 1})
        self.assertEqual(result['definitions'][0]['document']['rootTag'], 'r')

    def test_protected_update_does_not_select_older_readable_definition(self):
        base = archive_fixture([('handling.meta', b'<base/>', 'stored')])
        names = b'\0common\0handling.meta\0'
        header = struct.pack('<4sIII', b'7FPR', 3, len(names), 0x4e45504f)
        table = struct.pack('<IIII', 0, 0x7fffff00, 1, 1)
        table += struct.pack('<IIII', 1, 0x7fffff00, 2, 1)
        table += struct.pack('<QII', 8 | (1 << 40), 9, 1)
        update = (header + table + names).ljust(512, b'\0') + b'protected'
        source = self.sources({'common.rpf': base, 'update/update.rpf': update})
        result = advance_sources(source, list(source.data), MissingRange)
        self.assertEqual(result['counts'], {'XML_DEFINITION_RETRIEVED': 1, 'ENCRYPTED_PAYLOAD': 1})
        self.assertFalse(result['mountedLoadOrderResolved'])
        conflict, = result['versionConflicts']
        self.assertEqual(conflict['path'], 'common/handling.meta')
        self.assertFalse(conflict['activeDefinitionResolved'])

    def test_protected_directory_is_reported_and_other_sources_still_run(self):
        locked = bytearray(archive_fixture([('locked.xml', b'<r/>', 'stored')]))
        struct.pack_into('<I', locked, 12, 0x0fefffff)
        source = self.sources({'update/update2.rpf': bytes(locked),
                               'x64a.rpf': archive_fixture([('good.xml', b'<ok/>', 'stored')])})
        result = advance_sources(source, list(source.data), MissingRange)
        self.assertEqual([a['status'] for a in result['archives']], ['UNSUPPORTED_DIRECTORY', 'DIRECTORY_READ'])
        self.assertEqual(result['counts'], {'XML_DEFINITION_RETRIEVED': 1})

    def test_nested_archive_payload_addresses_and_archive_bound(self):
        nested = archive_fixture([('inner.xml', b'<inner/>', 'stored')])
        outer = archive_fixture([('inner.rpf', nested, 'stored')])
        source = self.sources({'x64a.rpf': outer})
        deferred = advance_sources(source, ['x64a.rpf'], MissingRange)
        self.assertEqual(deferred['archives'][0]['deferredNested'], ['inner.rpf'])
        self.assertFalse(deferred['definitions'])
        result = advance_sources(source, ['x64a.rpf'], MissingRange, traverse_nested=True)
        self.assertEqual(result['definitions'][0]['archive'], 'x64a.rpf/inner.rpf')
        self.assertEqual(result['definitions'][0]['document']['rootTag'], 'inner')
        self.assertGreater(result['definitions'][0]['sourceOffset'], 512)
        bounded = advance_sources(source, ['x64a.rpf'], MissingRange, maximum_archives=1, traverse_nested=True)
        self.assertEqual(bounded['pendingArchives'], 1)
        self.assertFalse(bounded['gameplayQualified'])

    def test_payload_budget_and_bad_selection_remain_explicit(self):
        source = self.sources({'common.rpf': archive_fixture([('one.xml', b'<r/>', 'stored'),
                                                             ('two.xml', b'<r/>', 'stored')])})
        result = advance_sources(source, ['common.rpf'], MissingRange, maximum_payload_bytes=4)
        self.assertEqual(result['counts'], {'XML_DEFINITION_RETRIEVED': 1, 'TOTAL_PAYLOAD_LIMIT': 1})
        for paths in [[], ['missing.rpf'], ['common.rpf', 'common.rpf']]:
            with self.assertRaises(ValueError):
                advance_sources(source, paths, MissingRange)

    def test_decoded_cache_reuses_verified_document_and_rejects_modified_or_incomplete_result(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Documents(Path(folder), 'a' * 64)
            first = store.decode(b'<r value="001.25"/>')
            second = store.decode(b'<r value="001.25"/>')
            self.assertEqual(first, second)
            self.assertEqual((store.new, store.reused), (1, 1))
            path = Path(folder) / first['file']; path.write_text('{}')
            with self.assertRaisesRegex(DocumentCacheError, 'cache-hash'):
                store.decode(b'<r value="001.25"/>')
            path.unlink()
            with self.assertRaisesRegex(DocumentCacheError, 'cache-incomplete'):
                store.decode(b'<r value="001.25"/>')


class CommandTests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run([sys.executable, str(ROOT / 'Scripts/prepare_hallow_gta.py'), *map(str, args)],
                              cwd=ROOT, capture_output=True, text=True, timeout=30)

    def setup_files(self, folder):
        raw = archive_fixture([('source.xml', b'<r value="original"/>', 'deflate')])
        archive = folder / 'source.rpf'; archive.write_bytes(raw)
        manifest = folder / 'manifest.json'
        manifest.write_text(json.dumps(dict(version=1, game='GTA5', files=[dict(path='common.rpf', size=len(raw))])))
        return archive, manifest, hashlib.sha256(raw).hexdigest()

    def test_one_command_runs_and_resumes_without_a_phone_or_overwriting_pass(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'Reports/local') as temp:
            folder = Path(temp); archive, manifest, digest = self.setup_files(folder)
            workspace = folder / 'work'
            args = ['--manifest', manifest, '--workspace', workspace,
                    '--cached-archive', 'common.rpf', archive, digest]
            first = self.invoke(*args)
            self.assertEqual(first.returncode, 0, first.stderr)
            original = (workspace / 'pass-0001/result.json').read_bytes()
            second = self.invoke('--resume', '--workspace', workspace)
            self.assertEqual(second.returncode, 0, second.stderr)
            result = json.loads((workspace / 'pass-0002/result.json').read_text())
            self.assertEqual(result['counts'], {'XML_DEFINITION_RETRIEVED': 1})
            self.assertEqual(result['reusedDecodedDocuments'], 1)
            self.assertFalse(result['phoneUsed']); self.assertFalse(result['gameplayQualified'])
            self.assertEqual((workspace / 'pass-0001/result.json').read_bytes(), original)
            self.assertEqual(workspace.stat().st_mode & 0o777, 0o700)
            self.assertNotEqual(self.invoke('--resume', '--workspace', workspace,
                                           '--manifest', manifest).returncode, 0)

    def test_wrong_hash_duplicate_manifest_path_symlink_and_new_manifest_are_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'Reports/local') as temp:
            folder = Path(temp); archive, manifest, digest = self.setup_files(folder)
            args = ['--manifest', manifest, '--workspace', folder / 'bad',
                    '--cached-archive', 'common.rpf', archive, '0' * 64]
            self.assertNotEqual(self.invoke(*args).returncode, 0)
            self.assertFalse((folder / 'bad').exists())
            args[-1] = digest
            link = folder / 'link'; link.symlink_to(archive); args[-2] = link
            self.assertNotEqual(self.invoke(*args).returncode, 0)
            args[-2] = archive
            self.assertEqual(self.invoke(*args).returncode, 0)
            value = json.loads(manifest.read_text()); value['game'] = 'different'
            manifest.write_text(json.dumps(value))
            self.assertNotEqual(self.invoke(*args).returncode, 0)
            self.assertFalse((folder / 'bad/pass-0002').exists())
            value['game'] = 'GTA5'; value['files'].append(dict(value['files'][0], path='COMMON.RPF'))
            manifest.write_text(json.dumps(value))
            self.assertNotEqual(self.invoke(*args).returncode, 0)


if __name__ == '__main__':
    unittest.main()

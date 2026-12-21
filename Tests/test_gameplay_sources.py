import hashlib
import importlib.util
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
spec = importlib.util.find_spec('gameplay_sources')
if spec:
    import gameplay_sources as sources
else:
    sources = None


def archive_fixture(files):
    """Owned flat RPF layout, packed independently of the production reader."""
    names = bytearray(b'\0')
    offsets = []
    for name, _, _ in files:
        offsets.append(len(names))
        names.extend(name.encode() + b'\0')
    count = 1 + len(files)
    start = (16 + count * 16 + len(names) + 511) // 512 * 512
    table = bytearray(struct.pack('<IIII', 0, 0x7fffff00, 1, len(files)))
    payload = bytearray()
    for offset, (_, data, mode) in zip(offsets, files):
        packed = data
        if mode == 'deflate':
            encoder = zlib.compressobj(wbits=-15)
            packed = encoder.compress(data) + encoder.flush()
        sector = (start + len(payload)) // 512
        stored = len(packed) if mode == 'deflate' else 0
        value = offset | stored << 16 | sector << 40
        table.extend(struct.pack('<QII', value, len(data), int(mode == 'encrypted')))
        payload.extend(packed)
        payload.extend(b'\0' * (-len(payload) % 512))
    header = struct.pack('<4sIII', b'7FPR', count, len(names), 0x4e45504f)
    out = header + table + names
    return out + bytes(start - len(out)) + payload


class DefinitionTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(sources, 'The gameplay-source reader has not been implemented')

    def test_ordered_definitions_preserve_values_and_source(self):
        raw = b'<Rules unit="source"><Item value="001.2500"/><Item> A &amp; B </Item></Rules>'
        result = sources.parse_definition(raw)
        self.assertEqual(result['sourceSHA256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result['rootTag'], 'Rules')
        self.assertEqual(result['nodes'][0]['attributes'], {'unit': 'source'})
        self.assertEqual(result['nodes'][0]['content'], [1, 2])
        self.assertEqual(result['nodes'][1]['attributes'], {'value': '001.2500'})
        self.assertEqual(result['nodes'][2]['content'], [' A & B '])
        self.assertFalse(result['engineSemanticsImplemented'])

    def test_mixed_content_order_and_utf8_bom(self):
        result = sources.parse_definition(b'\xef\xbb\xbf<r>before<c/>after</r>')
        self.assertEqual(result['nodes'][0]['content'], ['before', 1, 'after'])

    def test_rejects_entities_namespaces_processing_and_non_utf8(self):
        rejected = [b'<!DOCTYPE r [<!ENTITY x "secret">]><r>&x;</r>',
                    b'<!DOCTYPE r SYSTEM "file:///private/not-read"><r/>',
                    b'<r xmlns="urn:unimplemented"/>', b'<r><?action something?></r>',
                    b'<?xml version="1.0" encoding="ISO-8859-1"?><r/>',
                    b'<r>\xff</r>', b'<r>\x01</r>', b'<r>', b'', 'not bytes']
        for raw in rejected:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                sources.parse_definition(raw)

    def test_input_depth_and_element_limits(self):
        for raw in [b' ' * (sources.MAX_XML_BYTES + 1),
                    b'<r>' * (sources.MAX_XML_DEPTH + 1) + b'</r>' * (sources.MAX_XML_DEPTH + 1),
                    b'<r>' + b'<c/>' * sources.MAX_XML_NODES + b'</r>']:
            with self.assertRaises(ValueError):
                sources.parse_definition(raw)


class ArchiveSourceTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(sources, 'The gameplay-source reader has not been implemented')

    def retrieve(self, data, **kwargs):
        reads = []
        def read(offset, size):
            reads.append((offset, size))
            return data[offset:offset + size]
        result = sources.retrieve_archive(read, len(data), hashlib.sha256(data).hexdigest(), **kwargs)
        return result, reads

    def test_plain_definition_and_explicit_encrypted_script_stops(self):
        data = archive_fixture([('handling.meta', b'<Handling><Mass value="1450.0"/></Handling>', 'deflate'),
                                ('locked.meta', b'never read encrypted payload', 'encrypted'),
                                ('missions.ysc', b'not an implemented script VM', 'stored')])
        result, reads = self.retrieve(data)
        entries = result['entries']
        self.assertEqual([e['status'] for e in entries],
                         ['XML_DEFINITION_RETRIEVED', 'ENCRYPTED_PAYLOAD', 'SCRIPT_RUNTIME_REQUIRED'])
        locked = entries[1]
        self.assertTrue(all(o + n <= locked['offset'] or o >= locked['offset'] + locked['storedBytes']
                            for o, n in reads))
        self.assertEqual(result['retrievedDefinitions'], 1)
        self.assertFalse(result['gameRulesReady'])
        self.assertFalse(result['gameplayQualified'])

    def test_plain_pso_definition_dispatches_with_original_identity(self):
        from test_pso_definition import fixture
        pso = fixture([(123, 4, [(44, 7, 0, 0, 0)])], [(123, struct.pack('>f', 1.25))])
        data = archive_fixture([('tuning.ymt', pso, 'deflate')])
        result, _ = self.retrieve(data)
        entry = result['entries'][0]
        self.assertEqual(entry['status'], 'PSO_DEFINITION_RETRIEVED')
        self.assertEqual(entry['definition']['format'], 'PSO')
        self.assertEqual(entry['definition']['sourceSHA256'], hashlib.sha256(pso).hexdigest())
        self.assertEqual(entry['definition']['root']['fields'][0]['value']['value'], 1.25)
        self.assertEqual(result['completePSODefinitions'], 1)
        self.assertFalse(result['gameRulesReady'])

    def test_pso_partial_and_rbf_are_reported_without_claiming_complete_data(self):
        from test_pso_definition import fixture
        pso = fixture([(123, 4, [(44, 255, 0, 0, 0)])], [(123, bytes(4))])
        data = archive_fixture([('partial.ymt', pso, 'stored'), ('other.ymt', b'RBF0xxx', 'stored')])
        result, _ = self.retrieve(data)
        self.assertEqual([e['status'] for e in result['entries']],
                         ['PSO_DEFINITION_PARTIAL', 'BINARY_METADATA_READER_REQUIRED'])
        self.assertEqual(result['partialPSODefinitions'], 1)
        self.assertEqual(result['completePSODefinitions'], 0)
        self.assertFalse(result['gameplayQualified'])

    def test_bad_xml_is_reported_without_discarding_valid_entry(self):
        data = archive_fixture([('bad.meta', b'not XML', 'stored'), ('good.xml', b'<r/>', 'stored')])
        result, _ = self.retrieve(data)
        self.assertEqual([e['status'] for e in result['entries']], ['INVALID_DEFINITION', 'XML_DEFINITION_RETRIEVED'])

    def test_aggregate_limit_stops_before_next_payload_read(self):
        raw = b'<r/>'
        data = archive_fixture([('one.xml', raw, 'stored'), ('two.xml', raw, 'stored')])
        result, reads = self.retrieve(data, maximum_total_bytes=len(raw))
        self.assertEqual([e['status'] for e in result['entries']], ['XML_DEFINITION_RETRIEVED', 'TOTAL_PAYLOAD_LIMIT'])
        second = result['entries'][1]
        self.assertTrue(all(o + n <= second['offset'] or o >= second['offset'] + second['storedBytes']
                            for o, n in reads))

    def test_unsupported_directory_is_explicit_and_invalid_identity_rejects(self):
        data = bytearray(archive_fixture([('one.xml', b'<r/>', 'stored')]))
        struct.pack_into('<I', data, 12, 0x0ffffff9)
        result, _ = self.retrieve(bytes(data))
        self.assertEqual(result['status'], 'ARCHIVE_DIRECTORY_UNAVAILABLE')
        self.assertFalse(result['gameRulesReady'])
        with self.assertRaises(ValueError):
            sources.retrieve_archive(lambda o, n: bytes(data[o:o+n]), len(data), 'not-a-digest')


class RetrieverCommandTests(unittest.TestCase):
    def run_command(self, *args):
        command = ROOT / 'Scripts/retrieve_jsnow_gameplay_sources.py'
        self.assertTrue(command.exists(), 'The gameplay-source command has not been implemented')
        return subprocess.run([sys.executable, str(command), *map(str, args)], cwd=ROOT,
                              capture_output=True, text=True, timeout=30)

    def test_plain_export_hash_private_output_and_no_overwrite(self):
        import json
        with tempfile.TemporaryDirectory(dir=ROOT / 'Reports/local') as folder:
            base = Path(folder)
            source = base / 'owned.xml'
            source.write_bytes(b'<Handling><Mass value="1450.0"/></Handling>')
            output = base / 'result'
            result = self.run_command('--definition', source, '--output', output)
            self.assertEqual(result.returncode, 0, result.stderr)
            receipt = json.loads((output / 'receipt.json').read_text())
            self.assertEqual(receipt['sourceSHA256'], hashlib.sha256(source.read_bytes()).hexdigest())
            self.assertFalse(receipt['gameplayQualified'])
            self.assertTrue(receipt['originalFileUnchanged'])
            self.assertEqual(output.stat().st_mode & 0o777, 0o700)
            before = (output / 'receipt.json').read_bytes()
            second = self.run_command('--definition', source, '--output', output)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual((output / 'receipt.json').read_bytes(), before)

    def test_final_symlink_source_is_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'Reports/local') as folder:
            base = Path(folder)
            source = base / 'owned.xml'
            source.write_bytes(b'<r/>')
            link = base / 'link.xml'
            link.symlink_to(source)
            result = self.run_command('--definition', link, '--output', base / 'result')
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((base / 'result').exists())

    def test_catalog_hash_mismatch_rejects_before_output(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'Reports/local') as folder:
            base = Path(folder)
            source = base / 'owned.xml'
            source.write_bytes(b'<r/>')
            result = self.run_command('--definition', source, '--expected-sha256', '0' * 64,
                                      '--output', base / 'result')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('definition-expected-source-digest', result.stderr)
            self.assertFalse((base / 'result').exists())


if __name__ == '__main__':
    unittest.main()

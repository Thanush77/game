import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Scripts'))
from inspect_hallow_gta_world_ranges import MissingRange, SourceRanges, inspect_sources
from run_hallow_gta_source_ranges import validate_ranges


def fixture(name, payload):
    names = b'\0' + name.encode() + b'\0'
    header = struct.pack('<4sIII', b'7FPR', 2, len(names), 0x4E45504F)
    root = struct.pack('<IIII', 0, 0x7FFFFF00, 1, 1)
    entry = struct.pack('<QII', 1 | (1 << 40), len(payload), 0)
    return (header + root + entry + names).ljust(512, b'\0') + payload


class WorldRangesTests(unittest.TestCase):
    def source(self, data):
        manifest = dict(files=[dict(index=0, path='world.rpf', size=len(data),
            parts=[dict(offset=0, size=len(data), message=20)])])
        s = SourceRanges(manifest)
        return s

    def test_missing_bytes_are_not_zero_filled(self):
        s = self.source(bytes(1024)); s.data['world.rpf'] = [(0, b'AB'), (4, b'EF')]
        with self.assertRaises(MissingRange) as caught:
            s.read('world.rpf', 0, 6)
        self.assertEqual((caught.exception.offset, caught.exception.length), (2, 2))
        s.data['world.rpf'].append((2, b'CD'))
        self.assertEqual(s.read('world.rpf', 0, 6), b'ABCDEF')

    def test_nested_archive_absolute_placement(self):
        nested = fixture('street.ymap', b'owned test placement')
        outer = fixture('level.rpf', nested)
        s = self.source(outer); s.data['world.rpf'] = [(0, outer)]
        result = inspect_sources(s, ['world.rpf'])
        self.assertEqual([r['status'] for r in result['archives']], ['PLAIN_DIRECTORY_READ'] * 2)
        self.assertEqual(result['archives'][1]['offset'], 512)
        placement = result['archives'][1]['placements'][0]
        self.assertEqual((placement['path'], placement['offset']), ('street.ymap', 512))
        self.assertFalse(result['gameplayQualified'])

    def test_plan_reads_only_missing_metadata(self):
        outer = fixture('world.ytyp', bytes(128))
        s = self.source(outer)
        result = inspect_sources(s, ['world.rpf'])
        self.assertEqual(result['nextRanges'][0]['offset'], 0)
        self.assertEqual(result['nextRanges'][0]['length'], len(outer))
        validate_ranges(result['nextRanges'], s.manifest)

    def test_protected_directory_stays_explicit(self):
        data = bytearray(fixture('level.ymap', b'test')); struct.pack_into('<I', data, 12, 0x0FEFFFFF)
        s = self.source(data); s.data['world.rpf'] = [(0, bytes(data))]
        row = inspect_sources(s, ['world.rpf'])['archives'][0]
        self.assertEqual(row['status'], 'UNSUPPORTED_DIRECTORY')
        self.assertEqual(row['reason'], 'rpf7-directory-ng')

    def test_byte_receipt_and_overlapping_conflict(self):
        data = b'abcdefgh'; s = self.source(data)
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp); (folder / 'Ranges').mkdir()
            ranges = [dict(id='a', path='world.rpf', offset=0, length=6), dict(id='b', path='world.rpf', offset=4, length=4)]
            recovered = []
            for r, block in zip(ranges, [b'abcdef', b'ZZgh']):
                (folder / 'Ranges' / (r['id'] + '.bin')).write_bytes(block)
                recovered.append(dict(r, sha256=hashlib.sha256(block).hexdigest()))
            receipt = dict(status='NEW_HALLOW_TELEGRAM_GTA_SOURCE_RANGES_RECOVERED', runID='owned', manifestSHA256='test',
                ranges=ranges, recoveredRanges=recovered)
            device = dict(status='EXISTING_GTA_TELEGRAM_RANGES_RECOVERED_IN_NEW_HALLOW', runID='owned', manifestSHA256='test',
                accountMatchesManifest=True, messagesSent=0, gameExecuted=False, recoveredRanges=recovered)
            (folder / 'receipt.json').write_text(json.dumps(receipt)); (folder / 'device-result.json').write_text(json.dumps(device))
            with self.assertRaisesRegex(ValueError, 'Conflicting'):
                s.add(folder, 'test')
            # A wrong receipt hash must also fail even without overlap.
            recovered[0]['sha256'] = '0' * 64
            (folder / 'receipt.json').write_text(json.dumps(receipt)); (folder / 'device-result.json').write_text(json.dumps(device))
            with self.assertRaisesRegex(ValueError, 'hash differs'):
                self.source(data).add(folder, 'test')

    def test_invalid_request_bounds(self):
        s = self.source(bytes(10))
        for offset, length in [(0, 0), (-1, 2), (9, 2), (True, 1), (0, 8 * 1_048_576 + 1)]:
            with self.assertRaises(ValueError):
                validate_ranges([dict(id='r', path='world.rpf', offset=offset, length=length)], s.manifest)


if __name__ == '__main__':
    unittest.main()

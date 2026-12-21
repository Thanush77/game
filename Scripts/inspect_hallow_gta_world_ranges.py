#!/usr/bin/env python3
"""Inspect original RPF directories from verified bounded HALLOW range receipts.

Missing bytes produce a new read plan, never sparse zero-filled pseudo-content.
Plain, uncompressed nested archives are traversed by default. An explicit option
reuses previously qualified private NG format material from the unchanged owned
executable; it never logs or bundles keys, patches game code or reads scripts.
This supplies scene-input discovery, not gameplay.
"""
import argparse
from collections import Counter, deque
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_archive import Archive, UnsupportedRPF
from run_hallow_gta_source_ranges import MANIFEST, validate_ranges


@dataclass(frozen=True)
class MissingRange(Exception):
    path: str
    offset: int
    length: int


class SourceRanges:
    def __init__(self, manifest, *, ng_material=None):
        self.manifest = manifest
        self.ng_material = ng_material
        self.data = {}
        self.receipts = []

    def add(self, folder, manifest_sha):
        receipt_raw = (folder / 'receipt.json').read_bytes()
        receipt = json.loads(receipt_raw)
        device_raw = (folder / 'device-result.json').read_bytes()
        device = json.loads(device_raw)
        if receipt.get('status') != 'NEW_HALLOW_TELEGRAM_GTA_SOURCE_RANGES_RECOVERED' or device.get('status') != 'EXISTING_GTA_TELEGRAM_RANGES_RECOVERED_IN_NEW_HALLOW':
            raise ValueError('Incomplete source-range receipt')
        if receipt.get('runID') != device.get('runID') or receipt.get('manifestSHA256') != manifest_sha or device.get('manifestSHA256') != manifest_sha or device.get('accountMatchesManifest') is not True or device.get('messagesSent') != 0 or device.get('gameExecuted') is not False:
            raise ValueError('Source receipt binding differs')
        requested = receipt['ranges']; validate_ranges(requested, self.manifest)
        expected = {r['id']: r for r in requested}
        actual = device.get('recoveredRanges', [])
        if len(actual) != len(expected) or len({r['id'] for r in actual}) != len(expected):
            raise ValueError('Range result count differs')
        if receipt.get('recoveredRanges') != actual:
            raise ValueError('Device/host range result differs')
        for r in actual:
            if {k: r.get(k) for k in ('id', 'path', 'offset', 'length')} != expected.get(r['id']):
                raise ValueError('Range source identity differs')
            data = (folder / 'Ranges' / (r['id'] + '.bin')).read_bytes()
            if len(data) != r['length'] or hashlib.sha256(data).hexdigest() != r['sha256']:
                raise ValueError('Source range hash differs')
            rows = self.data.setdefault(r['path'], [])
            for offset, prior in rows:
                low = max(offset, r['offset']); high = min(offset + len(prior), r['offset'] + len(data))
                if low < high and prior[low-offset:high-offset] != data[low-r['offset']:high-r['offset']]:
                    raise ValueError('Conflicting original range overlap')
            rows.append((r['offset'], data))
        self.receipts.append(dict(path=str(folder), receiptSHA256=hashlib.sha256(receipt_raw).hexdigest(),
            deviceReceiptSHA256=hashlib.sha256(device_raw).hexdigest()))

    def read(self, path, offset, length):
        end = offset + length; cursor = offset; pieces = []
        rows = self.data.get(path, [])
        while cursor < end:
            covering = [(o, d) for o, d in rows if o <= cursor < o + len(d)]
            if not covering:
                next_start = min((o for o, _ in rows if o > cursor), default=end)
                raise MissingRange(path, cursor, min(end - cursor, next_start - cursor, 65_536))
            start, data = max(covering, key=lambda row: row[0] + len(row[1]))
            stop = min(start + len(data), end)
            pieces.append(data[cursor-start:stop-start]); cursor = stop
        return b''.join(pieces)


def inspect_sources(source, paths, *, maximum_archives=256, include_nested=None):
    files = {f['path']: f for f in source.manifest['files']}
    pending = deque((path, 0, files[path]['size'], path, 0) for path in paths)
    findings, missing, counts = [], set(), Counter()
    while pending and len(findings) < maximum_archives:
        path, base, size, label, depth = pending.popleft()
        row = dict(path=path, archive=label, offset=base, bytes=size)
        try:
            archive = Archive(lambda off, count: source.read(path, base + off, count), size,
                ng_material=source.ng_material, name=Path(label).name).inspect()
            counts.update(Path(e.name).suffix.lower() for e in archive.entries if e.kind != 'directory')
            row.update(status='SUPPORTED_NG_DIRECTORY_READ' if archive.encoding == 0x0FEFFFFF else 'PLAIN_DIRECTORY_READ',
                encoding=archive.encoding, entries=len(archive.entries), metadataBytes=archive.metadata_bytes,
                extensions=dict(Counter(Path(e.name).suffix.lower() for e in archive.entries if e.kind != 'directory')))
            interesting = [e for e in archive.entries if Path(e.name).suffix.lower() in {'.ymap', '.ytyp'}]
            row['placements'] = [asdict(e) for e in interesting]
            assets = [e for e in archive.entries if Path(e.name).suffix.lower() in {'.ydr', '.ydd', '.ytd', '.ybn'}]
            row['assets'] = [asdict(e) for e in assets[:4096]]
            row['assetIndexTruncated'] = len(assets) > 4096
            row['examples'] = [e.path for e in archive.entries if e.kind != 'directory'][:30]
            for e in archive.entries:
                if e.name.lower().endswith('.rpf') and e.kind == 'binary':
                    if include_nested and e.name not in include_nested:
                        row['nestedSkippedBySelection'] = row.get('nestedSkippedBySelection', 0) + 1
                        continue
                    if e.encrypted or e.compressed or depth >= 5:
                        row.setdefault('unsupportedNested', []).append(dict(path=e.path, encrypted=e.encrypted,
                            compressed=e.compressed, depth=depth))
                    else:
                        pending.append((path, base + e.offset, e.output_bytes, label + '/' + e.path, depth + 1))
        except MissingRange as needed:
            row.update(status='NEEDS_SOURCE_RANGE', needed=asdict(needed)); missing.add(needed)
        except UnsupportedRPF as unsupported:
            row.update(status='UNSUPPORTED_DIRECTORY', reason=str(unsupported), facts=unsupported.facts)
        except (ValueError, UnicodeError) as error:
            row.update(status='REJECTED_DIRECTORY', reason=str(error))
        findings.append(row)
    # Plan only the bytes needed next. Both sides independently enforce limits.
    requests, total = [], 0
    for r in sorted(missing, key=lambda r: (r.path, r.offset, r.length)):
        # One 64 KiB window usually contains header, entries and names, avoiding
        # a phone round trip for each tiny metadata field. Never exceed EOF.
        length = min(max(r.length, 65_536), files[r.path]['size'] - r.offset)
        if len(requests) == 128 or total + length > 32 * 1_048_576:
            break
        rid = 'r-' + hashlib.sha256(f'{r.path}:{r.offset}:{length}'.encode()).hexdigest()[:20]
        requests.append(dict(id=rid, path=r.path, offset=r.offset, length=length)); total += length
    return dict(archives=findings, pendingArchives=len(pending), extensions=dict(counts), nextRanges=requests,
        sourceReceipts=source.receipts, sourceFilesModified=False, gameExecuted=False, gameplayQualified=False,
        formatMaterialProvenance=source.ng_material.provenance if source.ng_material is not None else None)


def load_owned_ng_profile():
    """Reuse the already qualified private format research loader, unchanged.

    Exact owned executable and prior public-reference fingerprints are checked
    by rpf_ng. Material stays in memory; no keys are printed, logged or bundled.
    This reads data archives only and does not patch/launch original game code.
    """
    from rpf_ng import primary_fingerprints, material_from_owned_executable
    from check_jsnow_rpf_ng import EXE_SHA, WRAPPER_SHA
    base = ROOT / 'Reports/local/jsnow-bakery-20261110'
    facts = primary_fingerprints((base / 'rpf-reference-v1/GTAKeys.cs').read_bytes())
    return material_from_owned_executable((ROOT / 'Reports/local/gta-readiness/GTA5.exe').read_bytes(),
        EXE_SHA, 31632176, 28626736, (base / 'ng-reference-v1/magic.dat').read_bytes(), WRAPPER_SHA, facts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=MANIFEST)
    parser.add_argument('--source', type=Path, action='append', default=[])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--archive', action='append', help='Manifest path; default base x64b..v plus update archives')
    parser.add_argument('--include-nested', action='append', help='Read only these exact nested archive basenames')
    parser.add_argument('--owned-ng-profile', action='store_true', help='Use previously qualified private format material from the exact owned executable')
    args = parser.parse_args()
    raw = args.manifest.read_bytes(); manifest = json.loads(raw)
    paths = args.archive or [f['path'] for f in manifest['files'] if
        (len(f['path']) == 8 and f['path'].startswith('x64') and f['path'].endswith('.rpf') and 'b' <= f['path'][3] <= 'v')
        or f['path'] in ('update/update.rpf', 'update/update2.rpf')]
    if not paths or any(p not in {f['path'] for f in manifest['files']} for p in paths):
        raise ValueError('Unknown source archive')
    source = SourceRanges(manifest, ng_material=load_owned_ng_profile() if args.owned_ng_profile else None)
    for folder in args.source:
        source.add(folder, hashlib.sha256(raw).hexdigest())
    result = inspect_sources(source, paths, include_nested=args.include_nested)
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local'); out.mkdir(parents=True, exist_ok=False)
    result['manifestSHA256'] = hashlib.sha256(raw).hexdigest()
    (out / 'inventory.json').write_text(json.dumps(result, indent=2) + '\n')
    (out / 'next-ranges.json').write_text(json.dumps(result['nextRanges'], indent=2) + '\n')
    print(json.dumps(dict(archives=len(result['archives']), statusCounts=dict(Counter(r['status'] for r in result['archives'])),
        nextRanges=len(result['nextRanges']), nextBytes=sum(r['length'] for r in result['nextRanges']),
        placementFiles=sum(len(r.get('placements', [])) for r in result['archives']))))


if __name__ == '__main__':
    main()

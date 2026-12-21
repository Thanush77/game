#!/usr/bin/env python3
"""Decode actual original placement records from bounded HALLOW source reads."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from inspect_hallow_gta_world_ranges import SourceRanges, load_owned_ng_profile
from run_hallow_gta_source_ranges import MANIFEST
from rpf_archive import Archive, require
from rpf_map import placements
from rage_fxc_effect import name_hash


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, action='append', required=True)
    p.add_argument('--inventory', type=Path, required=True)
    p.add_argument('--archive', required=True, help='Exact nested archive basename')
    p.add_argument('--map', action='append', required=True)
    p.add_argument('--owned-ng-profile', action='store_true')
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    raw = MANIFEST.read_bytes(); manifest_sha = hashlib.sha256(raw).hexdigest()
    source = SourceRanges(json.loads(raw), ng_material=load_owned_ng_profile() if args.owned_ng_profile else None)
    for folder in args.source:
        source.add(folder, manifest_sha)
    inventory_raw = args.inventory.read_bytes(); inventory = json.loads(inventory_raw)
    require(inventory.get('manifestSHA256') == manifest_sha, 'placement-inventory-manifest-binding')
    rows = [r for r in inventory['archives'] if Path(r['archive']).name == args.archive]
    require(len(rows) == 1, 'placement-archive-identity')
    row, = rows
    archive = Archive(lambda off, count: source.read(row['path'], row['offset'] + off, count), row['bytes'],
        ng_material=source.ng_material, name=args.archive).inspect()
    candidates = {e.path: e for e in archive.entries if e.name.endswith('.ymap') and e.kind == 'resource'}
    require(len(args.map) == len(set(args.map)) and all(n in candidates for n in args.map), 'placement-map-selection')
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local'); out.mkdir(parents=True, exist_ok=False)
    result = dict(status='INCOMPLETE', manifestSHA256=manifest_sha, sourceReceipts=source.receipts,
        inventorySHA256=hashlib.sha256(inventory_raw).hexdigest(), maps=[], gameExecuted=False, gameplayQualified=False,
        sourceFilesModified=False, formatMaterialProvenance=source.ng_material.provenance if source.ng_material else None)
    # Only exact unique resource-basename hashes are candidates. YTYP asset
    # indirection and dictionary entries are not guessed by this correlation.
    assets = {}
    for indexed in inventory['archives']:
        for asset in indexed.get('assets', []):
            if asset['name'].endswith('.ydr'):
                assets.setdefault(name_hash(asset['name'][:-4]), []).append(dict(archive=indexed['archive'], resource=asset['path']))
    try:
        for name in args.map:
            resource = archive.resource(candidates[name])
            record = placements(resource)
            record['sourceEntry'] = asdict(candidates[name])
            record['resourceSHA256'] = hashlib.sha256(resource.body).hexdigest()
            for entity in record['entities']:
                entity['exactBasenameCandidates'] = assets.get(entity['archetypeHash'], [])
            result['maps'].append(record)
        result['status'] = 'ORIGINAL_GTA_PLACEMENT_RECORDS_DECODED_NOT_GAMEPLAY'
    except BaseException as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        result['sourceSHA256'] = {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in [Path(__file__).resolve(), ROOT / 'jsnow/Bakery/rpf_map.py', ROOT / 'jsnow/Bakery/rpf_archive.py']}
        (out / 'receipt.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(status=result['status'], maps=len(result['maps']), placements=sum(m['placementCount'] for m in result['maps']),
        exactDrawableBasenameCandidates=sum(bool(e['exactBasenameCandidates']) for m in result['maps'] for e in m['entities']))))


if __name__ == '__main__':
    main()

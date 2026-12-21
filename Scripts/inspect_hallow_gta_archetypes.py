#!/usr/bin/env python3
"""Resolve original YMAP archetypes against bounded original YTYP metadata."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'jsnow/Bakery'))
from inspect_hallow_gta_world_ranges import SourceRanges, load_owned_ng_profile
from run_hallow_gta_source_ranges import MANIFEST
from rpf_archive import Archive, require
from rpf_archetype import archetypes
from rage_fxc_effect import name_hash


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', action='append', type=Path, required=True)
    p.add_argument('--inventory', type=Path, required=True)
    p.add_argument('--placements', type=Path, required=True)
    p.add_argument('--metadata-archive', required=True)
    p.add_argument('--block-archive', required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    raw = MANIFEST.read_bytes(); digest = hashlib.sha256(raw).hexdigest()
    source = SourceRanges(json.loads(raw), ng_material=load_owned_ng_profile())
    for folder in a.source:source.add(folder, digest)
    inventory_raw = a.inventory.read_bytes(); inventory = json.loads(inventory_raw)
    placement_raw = a.placements.read_bytes(); placed = json.loads(placement_raw)
    require(inventory.get('manifestSHA256') == placed.get('manifestSHA256') == digest, 'archetype-source-binding')
    require(placed.get('status') == 'ORIGINAL_GTA_PLACEMENT_RECORDS_DECODED_NOT_GAMEPLAY', 'archetype-placement-receipt')
    def row(name):
        selected = [r for r in inventory['archives'] if Path(r['archive']).name == name]
        require(len(selected) == 1, 'archetype-archive-identity')
        return selected[0]
    meta, block = row(a.metadata_archive), row(a.block_archive)
    archive = Archive(lambda off,n:source.read(meta['path'],meta['offset']+off,n),meta['bytes'],
        ng_material=source.ng_material,name=a.metadata_archive).inspect()
    out = a.output.resolve(); out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    result = dict(status='INCOMPLETE',manifestSHA256=digest,sourceReceipts=source.receipts,
        inventorySHA256=hashlib.sha256(inventory_raw).hexdigest(),placementReceiptSHA256=hashlib.sha256(placement_raw).hexdigest(),
        catalogs=[],conflictingArchetypeHashes=[],blockBindings=[],gameplayQualified=False,
        specializedBehaviorSupplied=False,dictionaryInheritanceResolved=False)
    records, conflicts = {}, set()
    try:
        for entry in archive.entries:
            if not entry.name.endswith('.ytyp') or entry.kind != 'resource':continue
            resource = archive.resource(entry); catalog = archetypes(resource)
            catalog['resourceSHA256'] = hashlib.sha256(resource.body).hexdigest()
            result['catalogs'].append(catalog)
            for record in catalog['records']:
                key = record['nameHash']
                candidate = dict(record,sourceResource=entry.path)
                if key in records and records[key]['rawRecordHex'] != record['rawRecordHex']:conflicts.add(key)
                else:records[key] = candidate
        drawable_assets = {name_hash(e['name'][:-4]):e for e in block['assets'] if e['name'].endswith('.ydr')}
        dictionary_assets = {name_hash(e['name'][:-4]):e for e in block['assets'] if e['name'].endswith('.ytd')}
        for asset_hash, asset in drawable_assets.items():
            record = records.get(asset_hash)
            if record is None or asset_hash in conflicts:
                result['blockBindings'].append(dict(resource=asset['path'],archetypeHash=asset_hash,status='MISSING_OR_AMBIGUOUS_ARCHETYPE'))
                continue
            texture = dictionary_assets.get(record['textureDictionaryHash'])
            result['blockBindings'].append(dict(resource=asset['path'],archetypeHash=asset_hash,status='ORIGINAL_ARCHETYPE_FOUND',
                originalAssetMatchesBasename=record['assetNameHash']==asset_hash,record=record,
                textureDictionaryFile=texture['path'] if texture else None))
        placed_hashes = {e['archetypeHash'] for m in placed['maps'] for e in m['entities']}
        result.update(status='ORIGINAL_GTA_ARCHETYPE_BINDINGS_READ_NOT_GAMEPLAY',
            conflictingArchetypeHashes=sorted(conflicts),uniqueBaseArchetypes=len(records),
            specializedArchetypes=sum(len(c['unsupportedArchetypes']) for c in result['catalogs']),
            placedArchetypesFound=sum(h in records and h not in conflicts for h in placed_hashes),
            assetTypeCounts=dict(Counter(r['assetType'] for r in records.values())))
    except BaseException as error:
        result['error']=type(error).__name__+': '+str(error);raise
    finally:
        result['sourceSHA256']={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
            for f in [Path(__file__).resolve(),ROOT/'jsnow/Bakery/rpf_archetype.py',ROOT/'jsnow/Bakery/rpf_map.py']}
        (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['status','uniqueBaseArchetypes','specializedArchetypes','placedArchetypesFound','assetTypeCounts']}))
    print(json.dumps(dict(blockBindings=len(result['blockBindings']),found=sum(r['status']=='ORIGINAL_ARCHETYPE_FOUND' for r in result['blockBindings']),
        textureDictionaries=sorted({r.get('textureDictionaryFile') or str(r.get('record',{}).get('textureDictionaryHash')) for r in result['blockBindings']}))))


if __name__=='__main__':main()

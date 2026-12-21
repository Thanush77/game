#!/usr/bin/env python3
"""Prepare nominal original GTA collision queries from verified cached ranges.

Reads only a selected plain RPF directory and selected unencrypted YBN43
resources. Independent source collision layers stay separate. No game launch,
phone/account access, original-file mutation or Play qualification.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Bakery'))
from inspect_hallow_gta_world_ranges import SourceRanges
from run_hallow_gta_source_ranges import MANIFEST
from rpf_archive import Archive, require
from rpf_collision import collision_shapes, prepare_collision


def sha(raw): return hashlib.sha256(raw).hexdigest()


def write(path, data):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
        f.write(data)
    return dict(file=path.name,bytes=len(data),sha256=sha(data))


def encoded(value): return (json.dumps(value,indent=2,allow_nan=False)+'\n').encode()


def prepare(source, inventory, archive_name, resources, output):
    require(type(archive_name) is str and archive_name, 'collision-archive-name')
    require(resources and len(set(resources))==len(resources)<=128, 'collision-resource-selection')
    rows=[r for r in inventory['archives'] if r['archive']==archive_name
          or Path(r['archive']).name==archive_name]
    require(len(rows)==1, 'collision-archive-identity')
    row=rows[0]
    # No NG material or protected archive path is supplied by this command.
    archive=Archive(lambda o,n:source.read(row['path'],row['offset']+o,n),row['bytes']).inspect()
    entries={e.path:e for e in archive.entries}
    for name in resources:
        require(name in entries and entries[name].kind=='resource' and name.endswith('.ybn')
                and not entries[name].encrypted, 'collision-selected-resource')
    output.mkdir(parents=True,exist_ok=False,mode=0o700)
    result=dict(schema=1,status='PREPARING',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceReceipts=source.receipts,archive=row['archive'],resources=[],
        gameplayQualified=False,physicalResponseImplemented=False,filterSemanticsImplemented=False,
        completeGameArea=False,phoneRun=False,fps120Qualified=False,phone10PercentQualified=False,
        fiveHourHeatQualified=False,sourceFilesModified=False,sourceUnits='metres-Z-up',
        layerSelectionResolved=False)
    try:
        for index,name in enumerate(resources):
            entry=entries[name];resource=archive.resource(entry)
            scene=collision_shapes(resource);payload=prepare_collision(scene)
            prefix=f'collider-{index:04d}'
            result['resources'].append(dict(sourceEntry=asdict(entry),
                resourceSHA256=sha(resource.body),sourceBytes=len(resource.body),
                shapes=len(scene['shapes']),nodes=len(scene['nodes']),
                primitiveKinds=dict(sorted(Counter(s['kind'] for s in scene['shapes']).items())),
                binary=write(output/(prefix+'.bin'),payload),
                metadata=write(output/(prefix+'.json'),encoded(scene))))
        result['status']='ORIGINAL_COLLISION_QUERY_DATA_PREPARED_NOT_GAMEPLAY'
    except Exception as error:
        result.update(status='COLLISION_PREPARATION_STOPPED',error=str(error))
        raise
    finally:
        result['codeSHA256']={p:sha((ROOT/p).read_bytes()) for p in
            ('Scripts/prepare_hallow_gta_collision.py','jsnow/Bakery/rpf_collision.py',
             'jsnow/Bakery/rpf_archive.py','Scripts/inspect_hallow_gta_world_ranges.py',
             'Experiments/ProvingGround/sim/collision_world.h',
             'Experiments/ProvingGround/sim/collision_world.cpp')}
        write(output/'receipt.json',encoded(result))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,default=MANIFEST)
    p.add_argument('--source',type=Path,action='append',required=True)
    p.add_argument('--inventory',type=Path,required=True)
    p.add_argument('--archive',required=True)
    p.add_argument('--resource',action='append',required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    raw=args.manifest.read_bytes();inventory=json.loads(args.inventory.read_bytes())
    require(inventory.get('manifestSHA256')==sha(raw),'collision-manifest-binding')
    source=SourceRanges(json.loads(raw))
    for folder in args.source:source.add(folder,sha(raw))
    output=args.output.resolve();output.relative_to(ROOT/'Reports/local')
    result=prepare(source,inventory,args.archive,args.resource,output)
    # Binding receipt is separate so the prepared result's source contract is
    # equally usable by callers with an already verified in-memory source.
    write(output/'input-binding.json',encoded(dict(manifestSHA256=sha(raw),
        inventorySHA256=sha(args.inventory.read_bytes()))))
    print(json.dumps(dict(status=result['status'],resources=len(result['resources']),
        shapes=sum(r['shapes'] for r in result['resources']),
        bytes=sum(r['binary']['bytes'] for r in result['resources']))))


if __name__=='__main__': main()

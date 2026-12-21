#!/usr/bin/env python3
"""Run the actual generic importer on a source-bound diagnostic GTA subset.

The two-point camera route is an importer fixture, not title navigation. This
does not bake cells, create a Play package or supply original game behavior.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'Experiments/ProvingGround/world'),str(ROOT/'jsnow/Bakery')]
from rpf_archive import require
import scene_bake as S
import numpy as np


def sha(data):return hashlib.sha256(data).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();src=a.source.resolve();raw=(src/'receipt.json').read_bytes();r=json.loads(raw)
    require(r.get('status')=='ORIGINAL_GTA_PLACED_STATIC_SUBSET_EXPORTED_NOT_GAMEPLAY','import-original-subset-status')
    for name,digest in r['outputSHA256'].items():
        path=(src/name).resolve();path.relative_to(src)
        require(sha(path.read_bytes())==digest,'import-original-subset-hash')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    result=dict(status='INCOMPLETE',sourceReceiptSHA256=sha(raw),source=str(src),
        diagnosticCameraRouteOnly=True,completeGameArea=False,gameplayQualified=False,
        bakedCellsProduced=False,playPackageProduced=False,phoneUsed=False)
    try:
        area=out/'diagnostic-input';area.mkdir()
        for name,target in [('area.gltf','placed-static-subset.gltf'),('geometry.bin','geometry.bin'),('textures','textures')]:
            (area/name).symlink_to(src/target)
        g,bufs,_=S.load_gltf(area/'area.gltf')
        # Pick two explicit inspection positions. They carry no assertion of a
        # walkable floor, collision, camera freedom, title rules or game saves.
        node=g['nodes'][g['scenes'][g.get('scene',0)]['nodes'][0]]
        origin=node['translation'];second=[origin[0]+1,origin[1],origin[2]]
        (area/'route.json').write_text(json.dumps(dict(points=[dict(pos=origin,yaw=0),dict(pos=second,yaw=0)]))+'\n')
        S.import_area(area,out/'imported')
        world=json.loads((out/'imported/world.json').read_text())
        with np.load(out/'imported/world.npz',allow_pickle=False) as z:
            parts=[json.loads(str(v)) for v in z['parts']]
            triangles=vertices=textures=0
            for i,part in enumerate(parts):
                v,f,n,uv=(z[f'{prefix}{i}'] for prefix in ('v','f','n','uv'))
                require(v.ndim==2 and v.shape[1]==3 and len(v)==len(n)==len(uv),'import-vertex-shapes')
                require(f.ndim==2 and f.shape[1]==3 and np.all(f>=0) and np.all(f<len(v)), 'import-index-bounds')
                require(all(np.isfinite(arr).all() for arr in (v,n,uv)), 'import-nonfinite-attributes')
                vertices+=len(v);triangles+=len(f)
                if part['mat']['type']=='texture':
                    from PIL import Image
                    with Image.open(part['mat']['image']) as im:im.verify()
                    textures+=1
            require(triangles==world['triangles']==r['triangles'],'import-triangle-total')
            require(textures==len(r['resolvedDiffuseReferences']),'import-material-bindings')
        result.update(status='ORIGINAL_STATIC_SUBSET_IMPORTED_NOT_GAMEPLAY',triangles=triangles,
            vertices=vertices,materialGroups=len(parts),texturedMaterialGroups=textures,
            routePoses=len(world['route']['path']),boundsInches=world['bounds'],
            unresolvedOriginalMaterials=len(r['unresolvedDiffuseReferences']))
    except BaseException as e:
        result['error']=type(e).__name__+': '+str(e);raise
    finally:
        result['sourceSHA256']={str(f.relative_to(ROOT)):sha(f.read_bytes()) for f in [Path(__file__).resolve(),
            ROOT/'Experiments/ProvingGround/world/scene_bake.py',ROOT/'Experiments/JSNOWScene/scene_load.py']}
        result['outputSHA256']={str(f.relative_to(out)):sha(f.read_bytes()) for f in (out/'imported').rglob('*') if f.is_file()}
        (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('status','triangles','materialGroups','texturedMaterialGroups')}))


if __name__=='__main__':main()

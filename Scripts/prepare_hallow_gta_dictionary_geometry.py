#!/usr/bin/env python3
"""Export already recovered, unencrypted drawable dictionaries for inspection.

The inventory and ranges must already exist. This tool does not decrypt files,
start the game, select LODs for a live scene, or reproduce original materials.
"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'jsnow/Bakery'))
from inspect_hallow_gta_world_ranges import SourceRanges
from run_hallow_gta_source_ranges import MANIFEST
from rpf_archive import Entry, Resource, require
from rpf_drawable import meshes
from rpf_material import materials
from rpf_texture import texture_catalog, textures
from rpf_scene_binding import select_texture
from rage_fxc_effect import name_hash
from export_jsnow_gta_static_gltf import gltf_geometry
from prepare_hallow_gta_static_block import entity_transform


def sha(data): return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inventory', type=Path, required=True)
    p.add_argument('--archetypes', type=Path, required=True)
    p.add_argument('--placements', type=Path, required=True)
    p.add_argument('--source', type=Path, action='append', required=True)
    p.add_argument('--archive', required=True)
    p.add_argument('--resource', required=True)
    p.add_argument('--texture-resource', help='Exact original archetype texture dictionary, if recovered')
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    manifest_raw = MANIFEST.read_bytes(); manifest_hash = sha(manifest_raw)
    inventory_raw = a.inventory.read_bytes(); inventory = json.loads(inventory_raw)
    placement_raw = a.placements.read_bytes(); placements = json.loads(placement_raw)
    archetype_raw = a.archetypes.read_bytes(); archetypes = json.loads(archetype_raw)
    require(inventory.get('manifestSHA256') == placements.get('manifestSHA256') ==
            archetypes.get('manifestSHA256') == manifest_hash, 'manifest-binding')
    require(archetypes.get('inventorySHA256') == sha(inventory_raw) and
            archetypes.get('placementReceiptSHA256') == sha(placement_raw), 'derived-receipt-binding')
    rows = [r for r in inventory['archives'] if Path(r['archive']).name == a.archive]
    require(len(rows) == 1, 'archive-identity'); row, = rows
    entries = [e for e in row['assets'] if e['path'] == a.resource]
    require(len(entries) == 1, 'resource-identity'); entry = Entry(**entries[0])
    require(entry.kind == 'resource' and entry.name.endswith('.ydd') and not entry.encrypted and
            16 < entry.stored_bytes <= 64*1024*1024 and 0 < entry.output_bytes <= 64*1024*1024,
            'plain-resource-bounds')
    source = SourceRanges(json.loads(manifest_raw))
    for folder in a.source: source.add(folder, manifest_hash)
    stored = source.read(row['path'], row['offset'] + entry.offset, entry.stored_bytes)
    decoder = zlib.decompressobj(-15)
    body = decoder.decompress(stored[16:], entry.output_bytes+1)
    require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail and
            len(body) == entry.output_bytes, 'resource-deflate-integrity')
    all_meshes = [m for m in meshes(Resource(entry, body)) if m.lod == 0]
    dictionary_hash = name_hash(Path(entry.name).stem)
    conflicts = set(archetypes.get('conflictingArchetypeHashes', []))
    records = {r['nameHash']:r for catalog in archetypes['catalogs'] for r in catalog['records']
               if r['nameHash'] not in conflicts}
    entities = [(m['resource'], e) for m in placements['maps'] for e in m['entities']]
    selected, bindings = [], []
    for mesh in all_meshes:
        matches = [(origin, e) for origin, e in entities if e['archetypeHash'] in records and
                   records[e['archetypeHash']]['assetType'] == 3 and
                   records[e['archetypeHash']]['drawableDictionaryHash'] == dictionary_hash and
                   records[e['archetypeHash']]['assetNameHash'] == mesh.drawable_hash]
        if matches:
            bindings.append(matches); selected.append(mesh)
    require(bool(selected), 'no-placed-dictionary-meshes')
    g, binary = gltf_geometry(selected, 1.0)
    nodes = []
    for i, bound in enumerate(bindings):
        for map_name, entity in bound:
            nodes.append(dict(name=f"{map_name}-entity-{entity['index']}-mesh-{i}",mesh=i,
                **entity_transform(entity), extras={'sourceMap':map_name, 'sourceEntityIndex':entity['index'],
                'sourceArchetypeHash':entity['archetypeHash'], 'sourceLodLevel':entity['lodLevel'],
                'sourceNumChildren':entity['numChildren']}))
    g['nodes'] = nodes; g['scenes'][0]['nodes'] = list(range(len(nodes)))
    g['extras'].update(scenePlacementsKnown=True, originalMaterialsBound=False,
                       lodPolicy='unresolved; do not merge automatically with high-detail scene', gameplayReady=False)
    out = a.output.resolve(); out.relative_to(ROOT/'Reports/local'); out.mkdir(parents=True, exist_ok=False)
    (out/'geometry.bin').write_bytes(binary)
    texture_result = {'requested':a.texture_resource, 'resolved':0, 'unresolved':0, 'dictionarySHA256':None}
    if a.texture_resource:
        pairs = [(r,e) for r in inventory['archives'] for e in r.get('assets', []) if e['name'] == a.texture_resource]
        require(len(pairs)==1, 'texture-dictionary-identity')
        texrow, texentry = pairs[0][0], Entry(**pairs[0][1])
        require(texentry.kind == 'resource' and texentry.name.endswith('.ytd') and not texentry.encrypted and
                16 < texentry.stored_bytes <= 64*1024*1024 and 0 < texentry.output_bytes <= 64*1024*1024,
                'plain-texture-resource-bounds')
        texture_hash = name_hash(Path(texentry.name).stem)
        require(all(records[entity['archetypeHash']]['textureDictionaryHash'] == texture_hash
                    for bound in bindings for _,entity in bound), 'texture-archetype-binding')
        stored_texture = source.read(texrow['path'],texrow['offset']+texentry.offset,texentry.stored_bytes)
        td = zlib.decompressobj(-15); texture_body = td.decompress(stored_texture[16:],texentry.output_bytes+1)
        require(td.eof and not td.unused_data and not td.unconsumed_tail and len(texture_body)==texentry.output_bytes,
                'texture-resource-deflate-integrity')
        texture_result['dictionarySHA256'] = sha(texture_body)
        texresource = Resource(texentry,texture_body); catalog = texture_catalog(texresource)
        groups = {m.shader_group_address:materials(Resource(entry,body),m.shader_group_address) for m in selected}
        requested = {p.texture_name.casefold() for m in selected for p in groups[m.shader_group_address][m.shader_index].parameters
                     if p.name_hash == name_hash('DiffuseSampler') and p.texture_name}
        wanted = {t['name'] for t in catalog if t['name'].casefold() in requested and t['formatID'] in
                  (0x31545844,0x33545844,0x35545844)}
        out.joinpath('textures').mkdir(); available = {}
        from PIL import Image
        for image in textures(texresource,names=wanted):
            encoded = image.dds(); key = sha(encoded); uri = 'textures/'+key+'.png'
            with Image.open(BytesIO(encoded)) as im:
                require(im.size == (image.width,image.height), 'texture-size')
                im.convert('RGBA').save(out/uri)
            item, = [t for t in catalog if t['name'].casefold()==image.name.casefold()]
            item.update(uri=uri,ddsSHA256=key,pngSHA256=sha((out/uri).read_bytes()))
            available[image.name.casefold()] = item
        g['materials'],g['images'],g['textures'] = [],[],[]
        for i,m in enumerate(selected):
            require(m.shader_index < len(groups[m.shader_group_address]), 'drawable-shader-index')
            mat=groups[m.shader_group_address][m.shader_index]
            params=[p for p in mat.parameters if p.name_hash==name_hash('DiffuseSampler') and p.texture_name]
            selected_texture, reason = (None,'original shader needs other material logic')
            if len(params)==1:
                selected_texture,reason=select_texture(params[0],[],catalog)
            item={'name':f'original-shader-{mat.shader_hash:08x}',
                  'extras':{'originalShaderReproduced':False,'diagnosticDiffuseOnly':True,'binding':reason}}
            if selected_texture and selected_texture['name'].casefold() in available:
                image=len(g['images']);g['images'].append({'uri':selected_texture['uri']})
                slot=len(g['textures']);g['textures'].append({'source':image})
                item['pbrMetallicRoughness']={'baseColorTexture':{'index':slot}}
                texture_result['resolved']+=1
            else: texture_result['unresolved']+=1
            g['meshes'][i]['primitives'][0]['material']=len(g['materials']);g['materials'].append(item)
    (out/'placed-dictionary-inspection.gltf').write_text(json.dumps(g,indent=2)+'\n')
    result = {'status':'PLACED_DICTIONARY_GEOMETRY_INSPECTION_NOT_GAMEPLAY','manifestSHA256':manifest_hash,
              'inventorySHA256':sha(inventory_raw),'archetypesSHA256':sha(archetype_raw),
              'placementsSHA256':sha(placement_raw),'sourceReceipts':source.receipts,'resource':entry.name,
              'storedSHA256':sha(stored),'decodedSHA256':sha(body),'meshes':len(selected),'nodes':len(nodes),
              'placements':len({(x['extras']['sourceMap'],x['extras']['sourceEntityIndex']) for x in nodes}),
              'triangles':sum(len(m.indices)//6 for m in selected),'originalMaterialsBound':False,
              'lodSelectionResolved':False,'gameplay':False,'originalGameModified':False,
              'diagnosticDiffuse':texture_result,
              'outputs':{str(f.relative_to(out)):sha(f.read_bytes()) for f in out.rglob('*') if f.is_file()}}
    (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['status','meshes','nodes','placements','triangles']}))


if __name__ == '__main__': main()

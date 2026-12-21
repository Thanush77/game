#!/usr/bin/env python3
"""Assemble an original static GTA block from verified Telegram source ranges.

Output is an inspectable, placed glTF subset plus material/texture provenance.
It has no route or Play package. Shader parity, dynamic actors, collisions and
the original game rules must be supplied before claiming GTA gameplay.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from inspect_hallow_gta_world_ranges import SourceRanges, load_owned_ng_profile
from run_hallow_gta_source_ranges import MANIFEST
from export_jsnow_gta_static_gltf import gltf_geometry
from rage_fxc_effect import name_hash
from rpf_archive import Archive, require
from rpf_drawable import single_drawable_meshes
from rpf_material import materials
from rpf_texture import textures, embedded_textures, texture_catalog
from rpf_archetype import archetypes
from rpf_scene_binding import select_texture, dictionary_chain
from rpf_manifest import hd_texture_bindings
from rpf_txd_parent import texture_parents


def sha(data):
    return hashlib.sha256(data).hexdigest()


def entity_transform(entity):
    """Ordinary CEntityDef: inverse stored quaternion, then Z-up -> glTF Y-up.

    CodeWalker YmapFile.cs blob 9dd0f4ddc886d9bc710b4828c70d7e7e7062c7b1
    lines 1738..1749. MLO instances use a separate convention and are excluded.
    """
    x, y, z, w = entity['storedRotation']
    norm2 = x*x + y*y + z*z + w*w
    require(math.isfinite(norm2) and abs(norm2 - 1) <= 1e-3, 'placement-unit-quaternion')
    scale_xy, scale_z = entity['scaleXY'], entity['scaleZ']
    require(all(math.isfinite(v) and v != 0 for v in (scale_xy, scale_z)), 'placement-scale')
    px, py, pz = entity['position']
    require(all(math.isfinite(v) for v in (px, py, pz)), 'placement-position')
    norm = math.sqrt(norm2)
    return dict(translation=[px, pz, -py], rotation=[-x/norm, -z/norm, y/norm, w/norm], scale=[scale_xy, scale_z, scale_xy])


def json_value(value):
    if isinstance(value, bytes):
        return value.hex()
    raise TypeError(type(value).__name__)


def verified_archetype_bindings(receipt, inventory, source):
    """Re-read the bound original YTYP resources, rather than trusting copied
    record fields in a derived receipt. Conflicting definitions stay errors.
    """
    catalogs = {c['resource']: c for c in receipt['catalogs']}
    require(len(catalogs) == len(receipt['catalogs']) > 0, 'block-archetype-catalog-identity')
    candidates = [row for row in inventory['archives'] if
        {e['path'] for e in row.get('placements', []) if e['name'].endswith('.ytyp')} == set(catalogs)]
    require(len(candidates) == 1, 'block-archetype-archive-identity')
    row, = candidates
    archive = Archive(lambda off,n: source.read(row['path'],row['offset']+off,n), row['bytes'],
        ng_material=source.ng_material, name=Path(row['archive']).name).inspect()
    originals = {}
    for entry in archive.entries:
        if entry.path not in catalogs: continue
        resource = archive.resource(entry)
        require(sha(resource.body) == catalogs[entry.path]['resourceSHA256'], 'block-archetype-resource-hash')
        decoded = archetypes(resource)
        expected = dict(catalogs[entry.path]); del expected['resourceSHA256']
        require(json.loads(json.dumps(decoded)) == expected, 'block-archetype-original-records')
        for record in decoded['records']:
            key = record['nameHash']; candidate = dict(record, sourceResource=entry.path)
            require(key not in originals or originals[key]['rawRecordHex'] == record['rawRecordHex'], 'block-archetype-conflict')
            originals[key] = candidate
    bindings = {}
    for binding in receipt['blockBindings']:
        require(binding['status'] == 'ORIGINAL_ARCHETYPE_FOUND' and binding['resource'] not in bindings,
            'block-archetype-binding-status')
        record = originals.get(binding['archetypeHash'])
        require(record is not None and binding['record'] == record, 'block-archetype-binding-record')
        require(record['assetType'] == 2 and record['drawableDictionaryHash'] == 0 and
            record['assetNameHash'] == name_hash(Path(binding['resource']).stem), 'block-static-drawable-asset-profile')
        require(record['extensionCount'] == 0, 'block-archetype-extension-behavior')
        bindings[binding['resource']] = record
    return bindings


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', action='append', type=Path, required=True)
    p.add_argument('--inventory', type=Path, required=True)
    p.add_argument('--placements', type=Path, required=True)
    p.add_argument('--archetypes', type=Path, required=True)
    p.add_argument('--shared-inventory', type=Path, help='Verified range inventory containing the base gtxd.rpf directory/metadata')
    p.add_argument('--archive', required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    raw = MANIFEST.read_bytes(); manifest_sha = sha(raw)
    source = SourceRanges(json.loads(raw), ng_material=load_owned_ng_profile())
    for folder in args.source:
        source.add(folder, manifest_sha)
    inventory_raw = args.inventory.read_bytes(); inventory = json.loads(inventory_raw)
    placement_raw = args.placements.read_bytes(); placement_receipt = json.loads(placement_raw)
    archetype_raw = args.archetypes.read_bytes(); archetype_receipt = json.loads(archetype_raw)
    require(inventory.get('manifestSHA256') == placement_receipt.get('manifestSHA256') == manifest_sha, 'block-manifest-binding')
    require(placement_receipt.get('status') == 'ORIGINAL_GTA_PLACEMENT_RECORDS_DECODED_NOT_GAMEPLAY', 'block-placement-receipt')
    require(archetype_receipt.get('status') == 'ORIGINAL_GTA_ARCHETYPE_BINDINGS_READ_NOT_GAMEPLAY' and
        archetype_receipt.get('manifestSHA256') == manifest_sha and archetype_receipt.get('inventorySHA256') == sha(inventory_raw) and
        archetype_receipt.get('placementReceiptSHA256') == sha(placement_raw), 'block-archetype-receipt-binding')
    bindings = verified_archetype_bindings(archetype_receipt, inventory, source)
    selected = [r for r in inventory['archives'] if Path(r['archive']).name == args.archive]
    require(len(selected) == 1, 'block-archive-selection'); row, = selected
    archive = Archive(lambda off, count: source.read(row['path'], row['offset'] + off, count), row['bytes'],
        ng_material=source.ng_material, name=args.archive).inspect()
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local'); out.mkdir(parents=True, exist_ok=False)
    result = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        manifestSHA256=manifest_sha, sourceReceipts=source.receipts, placementReceiptSHA256=sha(placement_raw),
        archetypeReceiptSHA256=sha(archetype_raw), resources=[], unsupportedResources=[], textures=[],
        unresolvedDiffuseReferences=[], resolvedDiffuseReferences=[], dictionaryInheritanceResolved=False,
        hdTextureBindingsResolved=False,
        gameExecuted=False, gameplayQualified=False, completeGameArea=False, maxSettingsEquivalent=False,
        collisionBehaviorSupplied=False, titleRulesSupplied=False, sourceFilesModified=False)
    try:
        hd_bindings, parent_bindings, shared_archive = {}, {}, None
        result['hdTextureManifests'] = []
        if args.shared_inventory:
            shared_raw = args.shared_inventory.read_bytes(); shared = json.loads(shared_raw)
            require(shared.get('manifestSHA256') == manifest_sha, 'block-shared-manifest-binding')
            rows = [row for row in shared['archives'] if Path(row['archive']).name == 'gtxd.rpf']
            require(len(rows) == 1, 'block-shared-archive-identity'); shared_row, = rows
            shared_archive = Archive(lambda off,n: source.read(shared_row['path'],shared_row['offset']+off,n),
                shared_row['bytes'], ng_material=source.ng_material, name='gtxd.rpf').inspect()
            entry, = [e for e in shared_archive.entries if e.name == 'gtxd.ymt' and e.kind == 'binary']
            data = shared_archive.binary(entry); decoded = texture_parents(data)
            for child,parent in decoded['parents'].items():
                key = name_hash(child)
                require(key not in parent_bindings, 'block-parent-name-hash-collision')
                parent_bindings[key] = name_hash(parent)
            result['sharedTextureMetadata'] = dict(inventorySHA256=sha(shared_raw),resourceSHA256=sha(data),
                sourceEntry=asdict(entry),parentLinks=len(parent_bindings),baseGameOnly=True)
        for source_archive,label in [(archive,args.archive)]+([(shared_archive,'gtxd.rpf')] if shared_archive else []):
            for entry in source_archive.entries:
                if entry.kind != 'binary' or not entry.name.endswith('.ymf'): continue
                data = source_archive.binary(entry)
                decoded = hd_texture_bindings(data)
                result['hdTextureManifests'].append(dict(resource=label+'/'+entry.path, sourceEntry=asdict(entry),
                    resourceSHA256=sha(data), **decoded))
                for binding in decoded['bindings']:
                    key, value = name_hash(binding['targetAsset']), name_hash(binding['textureDictionary'])
                    require(key not in hd_bindings or hd_bindings[key] == value, 'block-hd-binding-conflict')
                    hd_bindings[key] = value
        records, all_meshes, resource_meshes, material_map, mesh_material_keys = [], [], {}, {}, []
        for entry in archive.entries:
            if entry.kind != 'resource' or not entry.name.endswith('.ydr'):
                continue
            resource = archive.resource(entry)
            try:
                require(entry.path in bindings, 'block-missing-original-archetype')
                meshes = [m for m in single_drawable_meshes(resource) if m.lod == 0]
                require(bool(meshes), 'block-no-high-detail-mesh')
                groups = {group: materials(resource, group) for group in {m.shader_group_address for m in meshes}}
                for mesh in meshes:
                    require(mesh.shader_index < len(groups[mesh.shader_group_address]), 'block-material-index')
                # Exercise conversion before admitting this resource as a unit.
                gltf_geometry(meshes, 1.0)
            except ValueError as error:
                result['unsupportedResources'].append(dict(resource=entry.path, reason=str(error)))
                continue
            start = len(all_meshes); all_meshes.extend(meshes)
            record = bindings[entry.path]
            resource_hash = record['nameHash']
            require(resource_hash not in resource_meshes, 'block-resource-name-hash-collision')
            resource_meshes[resource_hash] = list(range(start, len(all_meshes)))
            # Resource virtual addresses repeat in different YDR files. A
            # material identity must include its source resource, not just VA.
            material_map.update({(entry.path, m.group_address, m.slot): m for group in groups.values() for m in group})
            mesh_material_keys.extend((entry.path, m.shader_group_address, m.shader_index) for m in meshes)
            result['resources'].append(dict(resource=entry.path, sourceEntry=asdict(entry), resourceSHA256=sha(resource.body),
                archetype=record,
                meshes=len(meshes), vertices=sum(m.vertex_count for m in meshes), triangles=sum(len(m.indices)//6 for m in meshes)))
            records.append((entry, resource, groups))
        require(bool(all_meshes), 'block-no-supported-meshes')
        g, binary = gltf_geometry(all_meshes, 1.0)
        (out / 'geometry.bin').write_bytes(binary)
        wanted = {p.texture_name.casefold() for material in material_map.values() for p in material.parameters
                  if p.name_hash == name_hash('DiffuseSampler') and p.texture_name}
        dictionaries = []
        for entry, resource, groups in records:
            pointers = {m.embedded_texture_dictionary for group in groups.values() for m in group} - {0}
            dictionaries.extend((entry.path, resource, pointer) for pointer in pointers)
        dictionaries.extend((e.path, archive.resource(e), None) for e in archive.entries if e.kind == 'resource' and e.name.endswith('.ytd'))
        if shared_archive:
            required = set()
            for record in bindings.values():
                chain = dictionary_chain(record['textureDictionaryHash'],parent_bindings)
                required.update(chain)
                required.update(hd_bindings[h] for h in [record['assetNameHash'],*chain] if h in hd_bindings)
            dictionaries.extend(('gtxd.rpf/'+e.path, shared_archive.resource(e), None) for e in shared_archive.entries
                if e.kind == 'resource' and e.name.endswith('.ytd') and name_hash(Path(e.name).stem) in required)
        texture_dir = out / 'textures'; texture_dir.mkdir()
        available, catalogs = {}, {}
        from PIL import Image, __version__ as pillow_version
        result['pillowVersion'] = pillow_version
        for label, resource, pointer in dictionaries:
            catalog = texture_catalog(resource, pointer)
            selected_names = {t['name'] for t in catalog if t['name'].casefold() in wanted
                and t['formatID'] in (0x31545844, 0x33545844, 0x35545844)}
            candidates = [dict(item, resource=label) for item in catalog]
            catalogs[(label,pointer)] = candidates
            result['textures'].append(dict(resource=label, dictionaryAddress=pointer, catalog=candidates))
            if not selected_names:
                continue
            decoded = textures(resource, names=selected_names) if pointer is None else embedded_textures(resource, pointer, names=selected_names)
            for texture in decoded:
                dds = texture.dds(); key = sha(dds); name = key + '.png'
                dds_path, png_path = texture_dir / (key + '.dds'), texture_dir / name
                if not dds_path.exists():
                    dds_path.write_bytes(dds)
                    with Image.open(BytesIO(dds)) as image:
                        require(image.size == (texture.width, texture.height), 'block-texture-dimensions')
                        image.convert('RGBA').save(png_path)
                candidate, = [item for item in candidates if item['name'].casefold() == texture.name.casefold()]
                candidate.update(uri='textures/' + name, ddsSHA256=key, pngSHA256=sha(png_path.read_bytes()))
                available[key] = candidate
        # Original archetype hashes bind a dictionary. Never promote a matching
        # name from an unrelated resource (or an unbound +hi/+hidr dictionary).
        external = {}
        for (label,pointer), catalog in catalogs.items():
            if pointer is None:
                key = name_hash(Path(label).stem)
                require(key not in external, 'block-dictionary-hash-collision')
                external[key] = catalog
        g['materials'], g['textures'], g['images'] = [], [], []
        slots = {}
        for key, material in material_map.items():
            parameters = [p for p in material.parameters if p.name_hash == name_hash('DiffuseSampler') and p.texture_name]
            original = bindings[key[0]]
            chain = dictionary_chain(original['textureDictionaryHash'],parent_bindings)
            target, reason = None, 'shader needs its original multi-layer/material logic'
            if len(parameters) == 1:
                target, reason = select_texture(parameters[0], catalogs.get((key[0],material.embedded_texture_dictionary), []),
                    external.get(original['textureDictionaryHash'], []), high_detail=[external.get(hd_bindings.get(h), [])
                        for h in [original['assetNameHash'],*chain]],
                    parent_dictionaries=[external.get(h,[]) for h in chain[1:]])
            gltf_material = dict(name=f'original-shader-{material.shader_hash:08x}-slot-{material.slot}',
                extras=dict(sourceResource=key[0], originalShaderHash=material.shader_hash, sourceMaterialAddress=material.address,
                    originalShaderReproduced=False, diagnosticDiffuseOnly=True,
                    sourceArchetypeHash=original['nameHash'], textureDictionaryHash=original['textureDictionaryHash']))
            binding_evidence = dict(sourceResource=key[0], sourceMaterialAddress=material.address,
                shaderHash=material.shader_hash, texture=parameters[0].texture_name if len(parameters)==1 else None,
                textureDictionaryHash=original['textureDictionaryHash'])
            if target is not None and 'uri' in target:
                image = len(g['images']); g['images'].append(dict(uri=target['uri']))
                texture_slot = len(g['textures']); g['textures'].append(dict(source=image))
                gltf_material['pbrMetallicRoughness'] = dict(baseColorTexture=dict(index=texture_slot))
                result['resolvedDiffuseReferences'].append(dict(**binding_evidence, basis=reason,
                    textureResource=target['resource'], ddsSHA256=target['ddsSHA256']))
            else:
                result['unresolvedDiffuseReferences'].append(dict(**binding_evidence,
                    reason='selected texture format not decoded' if target is not None else reason,
                    formatID=target['formatID'] if target is not None else None))
            slots[key] = len(g['materials']); g['materials'].append(gltf_material)
        for key, rendered in zip(mesh_material_keys, g['meshes']):
            rendered['primitives'][0]['material'] = slots[key]
            rendered['extras']['sourceResource'] = key[0]
        nodes = []
        for map_ in placement_receipt['maps']:
            for entity in map_['entities']:
                indices = resource_meshes.get(entity['archetypeHash'], [])
                if not indices:
                    continue
                transform = entity_transform(entity)
                for mesh_index in indices:
                    nodes.append(dict(name=f"{map_['resource']}-entity-{entity['index']}-mesh-{mesh_index}", mesh=mesh_index,
                        **transform, extras=dict(sourceMap=map_['resource'], sourceEntityIndex=entity['index'],
                            sourceArchetypeHash=entity['archetypeHash'], sourceGuid=entity['guid'])))
        require(bool(nodes), 'block-no-matching-placements')
        g['nodes'] = nodes; g['scenes'][0]['nodes'] = list(range(len(nodes)))
        g['extras'].update(scenePlacementsKnown=True, geometryOnly=False, completeGameArea=False,
            originalMaterialsBound=False, materialMode='diagnostic diffuse subset; original shaders not reproduced',
            maxSettingsEquivalent=False, gameplayReady=False)
        (out / 'placed-static-subset.gltf').write_text(json.dumps(g, indent=2) + '\n')
        (out / 'original-materials.json').write_text(json.dumps([dict(sourceResource=key[0], material=asdict(m))
            for key, m in material_map.items()], default=json_value, indent=2) + '\n')
        result.update(status='ORIGINAL_GTA_PLACED_STATIC_SUBSET_EXPORTED_NOT_GAMEPLAY', drawableResources=len(records),
            meshes=len(all_meshes), placedMeshNodes=len(nodes), triangles=sum(len(m.indices)//6 for m in all_meshes),
            decodedDiffuseImages=len(available), boundDiffuseImages=len({r['ddsSHA256'] for r in result['resolvedDiffuseReferences']}),
            unmatchedPlacementEntities=sum(e['archetypeHash'] not in resource_meshes for m in placement_receipt['maps'] for e in m['entities']))
    except BaseException as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        result['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        result['outputSHA256'] = {str(f.relative_to(out)): sha(f.read_bytes()) for f in out.rglob('*') if f.is_file()}
        result['sourceSHA256'] = {str(f.relative_to(ROOT)): sha(f.read_bytes()) for f in [Path(__file__).resolve(),
            ROOT/'jsnow/Bakery/rpf_drawable.py', ROOT/'jsnow/Bakery/rpf_texture.py', ROOT/'Scripts/export_jsnow_gta_static_gltf.py',
            ROOT/'jsnow/Bakery/rpf_archetype.py', ROOT/'jsnow/Bakery/rpf_map.py', ROOT/'jsnow/Bakery/rpf_scene_binding.py',
            ROOT/'jsnow/Bakery/rpf_manifest.py', ROOT/'jsnow/Bakery/rpf_txd_parent.py']}
        (out / 'receipt.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ['status', 'drawableResources', 'meshes', 'placedMeshNodes', 'triangles', 'decodedDiffuseImages']}))


if __name__ == '__main__':
    main()

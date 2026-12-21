#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Export verified, already supported GTA static buffers to glTF for the new baker.

Output is drawable-local geometry. Original materials, instance placements and
gameplay are not supplied by this conversion. There is deliberately no route
or area.gltf, so the folder cannot masquerade as a prepared playable area.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_archive import Archive, require
from rpf_drawable import meshes

def digest(data):
    return hashlib.sha256(data).hexdigest()

def gltf_geometry(source_meshes, source_units_per_metre):
    require(math.isfinite(source_units_per_metre) and source_units_per_metre > 0, 'source-units')
    require(0 < len(source_meshes) <= 4096, 'geometry-mesh-count')
    blob = bytearray()
    g = dict(asset={'version': '2.0', 'generator': 'JSNOW bounded static-buffer bridge'},
             scene=0, scenes=[{'nodes': []}], nodes=[], meshes=[], buffers=[], bufferViews=[], accessors=[],
             extras=dict(geometryOnly=True, scenePlacementsKnown=False, originalMaterialsBound=False, gameplayReady=False,
                         coordinates='Drawable-local Z-up -> glTF +Y-up; (x,y,z) -> (x,z,-y)',
                         sourceUnitsPerMetre=source_units_per_metre))
    def add(raw, component, count, kind, target, **extra):
        blob.extend(b'\0' * ((-len(blob)) % 4)); start = len(blob); blob.extend(raw)
        view = len(g['bufferViews']); g['bufferViews'].append(dict(buffer=0, byteOffset=start, byteLength=len(raw), target=target))
        index = len(g['accessors']); g['accessors'].append(dict(bufferView=view, byteOffset=0,
            componentType=component, count=count, type=kind, **extra)); return index
    for mesh in source_meshes:
        require(mesh.vertex_count > 0 and mesh.vertex_count * mesh.stride == len(mesh.vertices), 'vertex-size')
        require(mesh.indices and len(mesh.indices) % 6 == 0, 'triangle-size')
        require(max(x[0] for x in struct.iter_unpack('<H', mesh.indices)) < mesh.vertex_count, 'index-range')
        fields = {name: (kind, offset, size) for name, kind, offset, size in mesh.attributes}
        require(fields.get('POSITION', (None,))[0] == 'float3', 'position-format')
        attr = {}; zero_normals = 0
        for semantic, output in [('POSITION', 'POSITION'), ('NORMAL', 'NORMAL'), ('TEXCOORD0', 'TEXCOORD_0')]:
            if semantic not in fields:
                continue
            kind, offset, width = fields[semantic]
            components = 2 if semantic == 'TEXCOORD0' else 3
            require(kind == 'float' + str(components) and offset + width <= mesh.stride, 'attribute-format')
            values = [struct.unpack_from('<' + 'f' * components, mesh.vertices, i * mesh.stride + offset) for i in range(mesh.vertex_count)]
            require(all(math.isfinite(v) for row in values for v in row), 'nonfinite-attribute')
            if components == 3:
                values = [(x, z, -y) for x, y, z in values]
            if semantic == 'POSITION':
                values = [tuple(x / source_units_per_metre for x in row) for row in values]
            if semantic == 'NORMAL':
                lengths = [math.sqrt(sum(v*v for v in row)) for row in values]
                zero_normals = sum(n <= 1e-9 for n in lengths)
                if zero_normals:
                    # A glTF normal must have unit length. Geometry remains
                    # usable without a NORMAL accessor; consumers derive face
                    # normals. Retain and report this original shading gap.
                    continue
                values = [tuple(v / n for v in row) for row, n in zip(values, lengths)]
            raw = b''.join(struct.pack('<' + 'f' * components, *row) for row in values)
            bounds = dict(min=[min(row[i] for row in values) for i in range(3)],
                          max=[max(row[i] for row in values) for i in range(3)]) if semantic == 'POSITION' else {}
            attr[output] = add(raw, 5126, len(values), 'VEC' + str(components), 34962, **bounds)
        # Preserve the source colour bytes without asserting an unproven shader
        # interpretation or converting them into the final material's colour.
        if 'COLOR0' in fields:
            kind, offset, width = fields['COLOR0']; require(kind == 'colour' and width == 4, 'colour-format')
            raw = b''.join(mesh.vertices[i*mesh.stride+offset:i*mesh.stride+offset+4] for i in range(mesh.vertex_count))
            attr['_JSNOW_SOURCE_COLOR0'] = add(raw, 5121, mesh.vertex_count, 'VEC4', 34962, normalized=True)
        index = add(mesh.indices, 5123, len(mesh.indices)//2, 'SCALAR', 34963)
        identity = dict(drawableHash=mesh.drawable_hash, lod=mesh.lod, modelSlot=mesh.model_slot,
                        geometrySlot=mesh.geometry_slot, shaderIndex=mesh.shader_index,
                        sourceZeroNormals=zero_normals,
                        normalPolicy='consumer-face-normals-required' if zero_normals else 'source-normal-rotation-and-normalization',
                        sourceVertexSHA256=digest(mesh.vertices), sourceIndexSHA256=digest(mesh.indices))
        slot = len(g['meshes'])
        g['meshes'].append(dict(name=mesh.drawable_name, primitives=[dict(attributes=attr, indices=index, mode=4)], extras=identity))
        g['nodes'].append(dict(name=f'{mesh.drawable_name}-lod{mesh.lod}-{slot}', mesh=slot))
        g['scenes'][0]['nodes'].append(slot)
    g['buffers'] = [dict(uri='geometry.bin', byteLength=len(blob))]
    return g, bytes(blob)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', required=True, type=Path)
    p.add_argument('--expected-sha256', required=True)
    p.add_argument('--resource', default='models/farlods.ydd')
    p.add_argument('--source-units-per-metre', required=True, type=float)
    p.add_argument('--lod', type=int, choices=range(4), default=0)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    require(a.archive.is_file() and not a.archive.is_symlink() and a.archive.stat().st_size <= 64 * 1_048_576, 'bounded-archive-required')
    original = a.archive.read_bytes(); require(digest(original) == a.expected_sha256, 'archive-hash')
    archive = Archive(lambda offset, count: original[offset:offset+count], len(original)); archive.inspect()
    matches = [e for e in archive.entries if e.path == a.resource]
    require(len(matches) == 1 and matches[0].kind == 'resource' and not matches[0].encrypted, 'supported-original-resource-required')
    resource = archive.resource(matches[0]); selected = [m for m in meshes(resource) if m.lod == a.lod]
    g, blob = gltf_geometry(selected, a.source_units_per_metre)
    out = a.output.resolve(); out.relative_to(ROOT / 'Reports/local'); out.mkdir(parents=True, exist_ok=False)
    (out/'geometry.bin').write_bytes(blob); (out/'geometry.gltf').write_text(json.dumps(g, indent=2)+'\n')
    r = dict(status='VERIFIED_ORIGINAL_STATIC_BUFFERS_EXPORTED_NOT_A_GAME_AREA', finishedUTC=datetime.now(timezone.utc).isoformat(),
        archiveSHA256=digest(original), resource=a.resource, resourceSHA256=digest(resource.body),
        meshes=len(selected), triangles=sum(len(m.indices)//6 for m in selected),
        vertices=sum(m.vertex_count for m in selected), sourceUnitsPerMetre=a.source_units_per_metre,
        gameExecuted=False, gameAssetsModified=False, gtaGameplay=False, materialsBound=False, worldPlacementsKnown=False,
        missing=['original world instance placements', 'resolved original materials/textures', 'area route', 'title state/input/audio/save provider'],
        outputSHA256={n:digest((out/n).read_bytes()) for n in ['geometry.bin','geometry.gltf']},
        sourceSHA256={str(q.relative_to(ROOT)):digest(q.read_bytes()) for q in [Path(__file__).resolve(),ROOT/'jsnow/Bakery/rpf_archive.py',ROOT/'jsnow/Bakery/rpf_drawable.py']})
    require(digest(a.archive.read_bytes()) == a.expected_sha256, 'original-changed')
    (out/'receipt.json').write_text(json.dumps(r, indent=2)+'\n')
    print(json.dumps({k:r[k] for k in ['status','meshes','triangles','vertices']}))

if __name__ == '__main__':
    main()

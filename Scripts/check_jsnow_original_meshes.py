#!/usr/bin/env python3
"""Qualify bounded static YDD inputs and retain original mesh buffers privately."""
import argparse
from dataclasses import asdict, replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_archive import Archive, Entry, Resource, verified_source
from rpf_drawable import meshes, Reader, SYSTEM, GRAPHICS
from prepare_jsnow_gta_base_assets import recover_binding


def sha(data): return hashlib.sha256(data).hexdigest()


def fixture(graphics=False):
    body = bytearray(8192)
    def put(at, fmt, *values): struct.pack_into('<' + fmt, body, at, *values)
    put(32, 'QHH', SYSTEM + 64, 1, 1)
    put(48, 'QHH', SYSTEM + 80, 1, 1)
    put(64, 'I', 0x12345678)
    put(80, 'Q', SYSTEM + 128)
    put(128 + 16, 'QQ', SYSTEM + 1500, 0)
    put(128 + 32, '4f', 0, 0, 0, 2)
    put(128 + 48, '3f', -1, 0, 0)
    put(128 + 64, '3f', 1, 1, 0)
    put(128 + 80, 'Q', SYSTEM + 352)
    put(128 + 160, 'QQ', SYSTEM + 352, SYSTEM + 912)
    put(352, 'QHH', SYSTEM + 368, 1, 1)
    put(368, 'Q', SYSTEM + 384)
    put(384 + 8, 'QHH', SYSTEM + 928, 1, 1)
    put(384 + 24, 'QQIHH', SYSTEM + 960, SYSTEM + 940, 0, 255, 1)
    put(928, 'Q', SYSTEM + 480)
    put(940, 'H', 2)
    put(480 + 24, 'Q', SYSTEM + 640)
    put(480 + 56, 'Q', SYSTEM + 768)
    put(480 + 88, 'IIHH', 3, 1, 3, 3)
    put(480 + 112, 'H', 20)
    base, vertex_at, index_at = (GRAPHICS, 64, 256) if graphics else (SYSTEM, 1024, 1200)
    put(480 + 120, 'Q', base + vertex_at)
    put(640 + 8, 'HH', 20, 0)
    put(640 + 16, 'QIIQ', base + vertex_at, 3, 0, base + vertex_at)
    put(640 + 48, 'Q', SYSTEM + 880)
    put(768 + 8, 'IIQ', 3, 0, base + index_at)
    put(880, 'IHBBQ', 65, 20, 0, 2, 6 | (5 << 24))
    body[912:924] = b'owned-mesh\0\0'
    vertices = struct.pack('<15f', -1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, .5, 1)
    indices = struct.pack('<3H', 0, 1, 2)
    physical = 4096 if graphics else 0
    body[physical + vertex_at:physical + vertex_at + len(vertices)] = vertices
    body[physical + index_at:physical + index_at + len(indices)] = indices
    entry = Entry(0, 'owned.ydd', 'resource', system_flags=0xa1000000, graphics_flags=0x51000000)
    return Resource(entry, bytes(body)), vertices, indices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('intake', 'reference', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    files, intake_sha = recover_binding(args.intake)
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False); out.chmod(0o700)
    names = ['Scripts/check_jsnow_original_meshes.py', 'jsnow/Bakery/rpf_drawable.py',
             'jsnow/Bakery/rpf_archive.py', 'Scripts/prepare_jsnow_gta_base_assets.py']
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n:sha((ROOT/n).read_bytes()) for n in names}, intakeReceiptSHA256=intake_sha,
        reference=[], controls=[], resources=[], meshes=[],
        originalArchiveModified=False, referenceCodeExecuted=False, referenceCodeIncorporated=False,
        originalMaterialMeaningQualified=False, gpuDrawIssued=False, gameFrameProduced=False,
        sceneQualified=False, phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False)
    try:
        reference = [('Drawable.cs', '7014ddecbc6ae3db146862a1347135b5643c6908'),
                     ('YddFile.cs', '585757b7a33e3542066392f3b26b1595ce6e5f8f'),
                     ('VertexType.cs', '644b0c98f1a9e9425c2b12218ee182c8fcdb7c7e')]
        for name, blob in reference:
            raw = (args.reference/name).read_bytes()
            assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == blob, name
            report['reference'].append(dict(file=name, gitBlob=blob, sha256=sha(raw),
                repository='dexyfex/CodeWalker', commit='485d56bec00262ed7fa472261cce7bbc6202b96e',
                use='layout reference only; independent Python implementation'))
        good, vertices, indices = fixture()
        for graphics in (False, True):
            source, v, i = fixture(graphics)
            got, = meshes(source)
            assert got.vertices == v and got.indices == i and got.vertex_count == 3 and got.shader_index == 2
            assert got.attributes == (('POSITION','float3',0,12), ('TEXCOORD0','float2',12,8))
            assert got.position_bounds == ((-1.,0.,0.),(1.,1.,0.)) and got.stride == 20
            report['controls'].append('exact independent ' + ('graphics' if graphics else 'system') + ' buffer bytes/layout/indices')
        def mutate(at, fmt, *values):
            changed = bytearray(good.body); struct.pack_into('<'+fmt, changed, at, *values)
            return Resource(good.entry, bytes(changed))
        def reject(source, label):
            try: meshes(source)
            except ValueError as error: report['controls'].append(dict(rejected=label, reason=str(error)))
            else: raise AssertionError('Invalid/unsupported mesh admitted: ' + label)
        for label, at, fmt, values in [
            ('dictionary count mismatch', 40, 'H', (2,)),
            ('dictionary capacity bound', 58, 'H', (4097,)),
            ('drawable pointer overflow', 80, 'Q', (0xfffffffffffffff0,)),
            ('metadata pointer cannot address graphics', 80, 'Q', (GRAPHICS+128,)),
            ('skeleton remains unsupported', 152, 'Q', (SYSTEM+1600,)),
            ('nonfinite bounds', 160, 'f', (float('nan'),)),
            ('unsafe drawable name', 912, 'I', (0x2f616161,)),
            ('extra model list unsupported', 288, 'Q', (SYSTEM+500,)),
            ('spare slots unsupported', 362, 'H', (2,)),
            ('null model', 368, 'Q', (0,)),
            ('geometry counts mismatch', 402, 'H', (2,)),
            ('skeleton binding unsupported', 424, 'I', (0x100,)),
            ('triangle count mismatch', 572, 'I', (2,)),
            ('nontriangular topology', 578, 'H', (4,)),
            ('bone IDs unsupported', 594, 'H', (1,)),
            ('vertex stride mismatch', 648, 'H', (16,)),
            ('vertex count mismatch', 664, 'I', (4,)),
            ('distinct data copies unsupported', 672, 'Q', (SYSTEM+1088,)),
            ('vertex alias mismatch', 600, 'Q', (SYSTEM+1088,)),
            ('declaration count mismatch', 887, 'B', (1,)),
            ('declaration stride mismatch', 884, 'H', (24,)),
            ('unknown component unsupported', 888, 'Q', (15 | (5<<24),)),
            ('compressed position unsupported', 888, 'Q', (1 | (5<<24),)),
            ('index buffer count mismatch', 776, 'I', (6,)),
            ('index outside vertex array', 1200, 'H', (3,)),
            ('nonfinite position', 1024, 'f', (float('inf'),)),
            ('index range crosses segment', 784, 'Q', (SYSTEM+4094,))]:
            reject(mutate(at,fmt,*values),label)
        changed=bytearray(good.body)
        for at in (600,656,672):struct.pack_into('<Q',changed,at,SYSTEM+4090)
        reject(Resource(good.entry,bytes(changed)), 'vertex range crosses segment after consistent aliases')
        assert report['controls'][-1]['reason']=='ydd-pointer-range'
        reader=Reader(good)
        for address,length,system in [(SYSTEM+4094,4,False),(GRAPHICS+4094,4,False),
                (GRAPHICS+64,4,True),(0,0,False),(-1,4,False),(True,4,False),
                (SYSTEM,True,False),(0xffffffffffffffff,4,False)]:
            try:reader.read(address,length,system=system)
            except ValueError:report['controls'].append('explicit segment/integer read rejection '+str((address,length,system)))
            else:raise AssertionError('Invalid resource read admitted')
        reject(Resource(replace(good.entry, graphics_flags=0x61000000),good.body),'different resource version')
        reject(Resource(good.entry, good.body[:-1]), 'truncated resource pages')
        # Distinct valid model slots may alias the same geometry. Their small
        # source footprint must not amplify into an unbounded output list.
        expanded=bytearray(65536+4096);expanded[:4096]=good.body[:4096]
        struct.pack_into('<Q',expanded,128+88,SYSTEM+352)
        struct.pack_into('<QHH',expanded,352,SYSTEM+4096,4096,4096)
        struct.pack_into('<'+'Q'*4096,expanded,4096,*([SYSTEM+384]*4096))
        reject(Resource(replace(good.entry,system_flags=0xa0020003),bytes(expanded)), 'aliased geometry output amplification')
        assert report['controls'][-1]['reason']=='ydd-mesh-count-bound'
        for label, source in [('zero geometry vertex count uses exact buffer count', mutate(576,'H',0)),
                              ('absent first copy uses second', mutate(656,'Q',0)),
                              ('absent second copy uses first', mutate(672,'Q',0)),
                              ('optional direct data pointer zero', mutate(600,'Q',0))]:
            got, = meshes(source); assert got.vertices==vertices and got.indices==indices
            report['controls'].append(label)
        archive_file = next(f for f in files if f['path']=='x64a.rpf')
        with verified_source(args.intake/'Source',archive_file) as read_at:
            archive = Archive(read_at,archive_file['bytes'],name=archive_file['path']).inspect()
            entries = [e for e in archive.entries if e.path.endswith('.ydd')]
            assert len(entries)==3
            for entry in entries:
                resource = archive.resource(entry)
                row = dict(path=entry.path, archiveSHA256=archive_file['sha256'],
                    resourceBodySHA256=sha(resource.body), version=resource.version,
                    systemBytes=resource.system_bytes, graphicsBytes=resource.graphics_bytes)
                report['resources'].append(row)
                try: result=meshes(resource)
                except ValueError as error:
                    row.update(status='EXPLICIT_RESOURCE_STOP',reason=str(error)); continue
                row.update(status='ORIGINAL_STATIC_MESH_BYTES_BOUND_NOT_RENDERED',meshes=len(result))
                for number, mesh in enumerate(result):
                    details=asdict(mesh); del details['vertices'];del details['indices']
                    details.update(resource=entry.path, vertexSHA256=sha(mesh.vertices), indexSHA256=sha(mesh.indices),
                        indexCount=len(mesh.indices)//2, triangleCount=len(mesh.indices)//6)
                    for kind, data in [('vertex',mesh.vertices),('index',mesh.indices)]:
                        file=sha(data)+'.'+kind
                        if not (out/file).exists(): (out/file).write_bytes(data)
                        else: assert (out/file).read_bytes()==data
                        details[kind+'File']=file
                    report['meshes'].append(details)
                if entry.path=='models/skydome.ydd':
                    assert len(result)==1
                    mesh=result[0]
                    assert (mesh.vertex_count,len(mesh.indices)//2,mesh.stride,mesh.declaration_flags)==(469,2784,28,193)
                    assert mesh.attributes==(('POSITION','float3',0,12),('TEXCOORD0','float2',12,8),('TEXCOORD1','float2',20,8))
        assert any(row['resource']=='models/skydome.ydd' for row in report['meshes'])
        assert recover_binding(args.intake)==(files,intake_sha)
        for name,digest in report['sourceSHA256'].items(): assert sha((ROOT/name).read_bytes())==digest,name
        report['status']='ACTUAL_ORIGINAL_STATIC_GTA_MESH_BUFFERS_AND_VERTEX_LAYOUTS_BOUND_NOT_RENDERED'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p.read_bytes()) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],meshes=len(report['meshes']),resources=report['resources'],controls=len(report['controls']))))


if __name__=='__main__':main()

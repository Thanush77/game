"""Authored collision fixtures: coordinates and failures derived from layout.

Breaks caught: dropping primitives, ignoring centres/transforms or material
flags, accepting stale/invalid pointers, and unbounded/cyclic child graphs.
"""
from dataclasses import replace
import importlib.util
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_archive import Entry, Resource

SPEC = importlib.util.find_spec('rpf_collision')
if SPEC:
    from rpf_collision import collision_shapes, prepare_collision

BASE = 0x50000000


def fixture(kind=0, composite=False):
    b = bytearray(4096)
    off = 256 if composite else 0
    if composite:
        b[16] = 10
        struct.pack_into('<6QHH', b, 0x70, BASE+512, BASE+576, BASE+576,
                         0, BASE+656, BASE+656, 1, 1)
        struct.pack_into('<Q', b, 512, BASE+256)
        # Rotate 90 degrees around Z, then translate (10,20,30).
        struct.pack_into('<16f', b, 576, 0,1,0,0, -1,0,0,1, 0,0,1,1, 10,20,30,1)
        struct.pack_into('<II', b, 656, 0x1234, 0x80000000)
    b[off+16] = 8
    struct.pack_into('<f', b, off+0x2c, 0.04)
    struct.pack_into('<Q', b, off+0x88, BASE+2304)
    struct.pack_into('<3f', b, off+0x90, 0.5, 0.25, 2.)
    struct.pack_into('<3f', b, off+0xa0, 1., 2., 3.)
    struct.pack_into('<Q', b, off+0xb0, BASE+2048)
    points = [(0,0,0), (0,4,0), (2,0,0), (0,0,1)]
    for i,p in enumerate(points):
        struct.pack_into('<3h', b, 2048+6*i, *p)
    struct.pack_into('<II', b, off+0xd0, 4, 1)
    struct.pack_into('<Q', b, off+0xf0, BASE+2560)
    struct.pack_into('<Q', b, off+0x118, BASE+2600)
    b[off+0x120] = 1
    struct.pack_into('<II', b, 2560, 0x12345678, 0xabcdef01)
    if kind == 0:
        struct.pack_into('<I6H', b, 2304, 0, 0x8000, 1, 2, 65535, 65535, 65535)
    elif kind == 1:
        struct.pack_into('<HHfII', b, 2304, 1, 0, .75, 0, 0)
    elif kind in (2,4):
        struct.pack_into('<HHfHHI', b, 2304, kind, 0, .75, 3, 0, 0)
    elif kind == 3:
        # Source box's four alternating corners; edges = unit X,Y,Z.
        points = [(0,0,0), (0,4,1), (2,4,0), (2,0,1)]
        for i,p in enumerate(points):
            struct.pack_into('<3h', b, 2048+6*i, *p)
        struct.pack_into('<I4hI', b, 2304, 3, 0,1,2,3,0)
    else:
        b[2304] = kind
    return Resource(Entry(0, 'owned.ybn', 'resource', system_flags=0x21000000,
                          graphics_flags=0xb0000000), bytes(b))


class Availability(unittest.TestCase):
    def test_collision_reader_exists(self):
        self.assertIsNotNone(SPEC, 'Original collision input reader is missing')


@unittest.skipUnless(SPEC, 'reader not implemented')
class CollisionReaderTests(unittest.TestCase):
    def test_triangle_keeps_original_flags_and_material(self):
        scene = collision_shapes(fixture())
        shape, = scene['shapes']
        self.assertEqual(shape['vertices'], ((1.,2.,3.),(1.,3.,3.),(2.,2.,3.)))
        self.assertEqual(shape['vertexFlags'], (True,False,False))
        self.assertEqual(shape['materialHex'], '7856341201efcdab')
        self.assertAlmostEqual(shape['margin'], .04)
        self.assertFalse(scene['gameplayQualified'])

    def test_composite_transform_applies_after_geometry_centre(self):
        scene = collision_shapes(fixture(composite=True))
        shape, = scene['shapes']
        self.assertEqual(shape['vertices'], ((8.,21.,33.),(7.,21.,33.),(8.,22.,33.)))
        self.assertEqual(scene['nodes'][1]['flags1'], (0x1234,0x80000000))
        self.assertEqual(scene['nodes'][1]['flags2'], (0x1234,0x80000000))

    def test_every_primitive_is_retained(self):
        for kind, count in [(0,3),(1,1),(2,2),(3,4),(4,2)]:
            with self.subTest(kind=kind):
                shape, = collision_shapes(fixture(kind))['shapes']
                self.assertEqual((shape['kind'],len(shape['vertices'])), (kind,count))
                self.assertEqual(len(bytes.fromhex(shape['polygonHex'])),16)
                if kind in (1,2,4): self.assertEqual(shape['radius'],.75)

    def test_bad_primitive_index_is_not_silently_dropped(self):
        for kind, offset in [(0,4),(1,2),(2,8),(3,4),(4,8)]:
            r=fixture(kind); b=bytearray(r.body)
            struct.pack_into('<H',b,2304+offset,100)
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError,'index'):
                collision_shapes(Resource(r.entry,bytes(b)))

    def test_rejects_version_truncation_and_wrong_resource(self):
        r=fixture()
        for broken in (Resource(r.entry,r.body[:-1]),
                       Resource(replace(r.entry,graphics_flags=0xc0000000),r.body),
                       Resource(replace(r.entry,name='owned.ydr'),r.body)):
            with self.assertRaises(ValueError): collision_shapes(broken)

    def test_rejects_nonfinite_values_and_radii(self):
        r=fixture(2)
        for off, value in [(0x90,float('nan')),(0xa0,float('inf')),
                           (0x2c,-1.),(2308,-.5),(2308,float('nan'))]:
            b=bytearray(r.body);struct.pack_into('<f',b,off,value)
            with self.subTest(off=off,value=value), self.assertRaises(ValueError):
                collision_shapes(Resource(r.entry,bytes(b)))

    def test_unknown_polygon_and_bound_are_explicit_stops(self):
        for r in (fixture(7),):
            with self.assertRaisesRegex(ValueError,'unsupported'):
                collision_shapes(r)
        r=fixture();b=bytearray(r.body);b[16]=15
        with self.assertRaisesRegex(ValueError,'unsupported'):
            collision_shapes(Resource(r.entry,bytes(b)))

    def test_cycle_pointer_count_and_transform_reject(self):
        r=fixture(composite=True)
        mutations=[(512,'<Q',BASE), (0x70,'<Q',0x60000000),
                   (0xa0,'<H',4097), (0xa2,'<H',0), (576,'<f',2.),
                   (576,'<f',float('nan')), (0x80,'<Q',BASE+4090)]
        for off,fmt,value in mutations:
            b=bytearray(r.body);struct.pack_into(fmt,b,off,value)
            with self.subTest(off=off), self.assertRaises(ValueError):
                collision_shapes(Resource(r.entry,bytes(b)))

    def test_missing_material_and_invalid_geometry_pointer_reject(self):
        r=fixture()
        for off,fmt,value in [(0xf0,'<Q',0),(0x118,'<Q',0),
                              (0xb0,'<Q',BASE+4094),(0xd4,'<I',1000001)]:
            b=bytearray(r.body);struct.pack_into(fmt,b,off,value)
            with self.assertRaises(ValueError):collision_shapes(Resource(r.entry,bytes(b)))

    def test_pack_is_deterministic_and_preserves_shape_identity(self):
        scene=collision_shapes(fixture(3,True))
        a=prepare_collision(scene);b=prepare_collision(scene)
        self.assertEqual(a,b)
        self.assertEqual(a[:8],b'JSCL0001')
        self.assertEqual(struct.unpack_from('<4I',a,8),(1,1,0,0))
        self.assertEqual(struct.unpack_from('<4I',a,24),(3,0,1,0))


if __name__ == '__main__': unittest.main()

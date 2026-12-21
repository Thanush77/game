"""A derived catalog cannot override the re-read original YTYP fields."""
from copy import deepcopy
from dataclasses import replace
import hashlib
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'Scripts'),str(ROOT/'jsnow/Bakery')]
from test_jsnow_archetype import fixture
from rpf_archive import Resource
from rpf_archetype import archetypes
from rage_fxc_effect import name_hash
from prepare_hallow_gta_static_block import verified_archetype_bindings


class ArchetypeBindingTests(unittest.TestCase):
    def fixture(self):
        resource=fixture();body=bytearray(resource.body)
        for offset,value in [(1144,name_hash('owned')),(1156,0),(1168,name_hash('owned'))]:
            struct.pack_into('<I',body,offset,value)
        resource=Resource(replace(resource.entry,path='owned.ytyp'),bytes(body))
        catalog=archetypes(resource);catalog['resourceSHA256']=hashlib.sha256(resource.body).hexdigest()
        record=dict(catalog['records'][0],sourceResource='owned.ytyp')
        receipt=dict(catalogs=[catalog],blockBindings=[dict(status='ORIGINAL_ARCHETYPE_FOUND',resource='owned.ydr',
            archetypeHash=name_hash('owned'),record=record)])
        inventory=dict(archives=[dict(path='owned.rpf',archive='metadata.rpf',offset=0,bytes=2048,
            placements=[dict(name='owned.ytyp',path='owned.ytyp')])])
        archive=Mock();archive.inspect.return_value=archive;archive.entries=[resource.entry];archive.resource.return_value=resource
        return receipt,inventory,SimpleNamespace(read=None,ng_material=None),archive

    def read(self,receipt,inventory,source,archive):
        with patch('prepare_hallow_gta_static_block.Archive',return_value=archive):
            return verified_archetype_bindings(receipt,inventory,source)

    def test_binding_uses_original_name_and_asset_record(self):
        args=self.fixture();binding=self.read(*args)['owned.ydr']
        self.assertEqual(binding['assetNameHash'],name_hash('owned'))
        self.assertEqual(binding['textureDictionaryHash'],222)

    def test_edited_receipt_fields_or_hash_rejected(self):
        for field in ('binding','catalog','hash'):
            r,i,s,a=self.fixture()
            if field=='binding':r['blockBindings'][0]['record']['textureDictionaryHash']=7
            elif field=='catalog':r['catalogs'][0]['records'][0]['textureDictionaryHash']=7
            else:r['catalogs'][0]['resourceSHA256']='0'*64
            with self.assertRaises(ValueError):self.read(r,i,s,a)

    def test_duplicate_or_unbound_resource_rejected(self):
        r,i,s,a=self.fixture();r['blockBindings'].append(deepcopy(r['blockBindings'][0]))
        with self.assertRaisesRegex(ValueError,'binding-status'):self.read(r,i,s,a)
        r,i,s,a=self.fixture();r['blockBindings'][0]['resource']='other.ydr'
        with self.assertRaisesRegex(ValueError,'asset-profile'):self.read(r,i,s,a)


if __name__=='__main__':unittest.main()

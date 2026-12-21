import struct
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Bakery'))
from rpf_manifest import hd_texture_bindings, PACK, HD


def fixture(*, pointer=2, offset=0):
    record=bytearray(132);record[0]=2;record[4:10]=b'owned\0';record[68:77]=b'owned+hi\0'
    root=bytearray(96);struct.pack_into('>IIHHI',root,16,pointer,0,1,1,0)
    psin=b'PSIN'+struct.pack('>I',112+offset+132)+b'pppppppp'+root+bytes(offset)+record
    pmap=b'PMAP'+struct.pack('>IIHH8I',48,1,2,0x7070,PACK,16,0,96,HD,112,0,offset+132)
    # Unused root fields are not read; array schema still occupies its true slot.
    fields=[(256,12,0,0,3260758307),(3031797283,13,0,0,0),(256,12,0,0,HD),(4153080611,13,0,16,2)]
    fields += [(256,12,0,0,0)]*8
    pack=struct.pack('>III',12,96,0)+b''.join(struct.pack('>IBBHI',*f) for f in fields)
    hd=struct.pack('>III',3,132,0)+b''.join(struct.pack('>IBBHI',*f) for f in
        [(110101682,14,0,0,3387532954),(662555360,11,0,4,4194304),(1692217392,11,0,68,4194304)])
    schema=b'PSCH'+struct.pack('>II4I',28+len(pack)+len(hd),2,PACK,28,HD,28+len(pack))+pack+hd
    return bytes(psin+pmap+schema)


class ManifestTests(unittest.TestCase):
    def test_schema_field_ids_agree_with_case_sensitive_primary_names(self):
        # Independent spelling-to-ID check catches decimal transcription errors
        # even if a manually constructed schema fixture repeated the error.
        def jenkins(text):
            value=0
            for byte in text.encode('ascii'):
                value=(value+byte)&0xffffffff;value=(value+(value<<10))&0xffffffff;value^=value>>6
            value=(value+(value<<3))&0xffffffff;value^=value>>11
            return (value+(value<<15))&0xffffffff
        for name,value in [('HDTxdBindingArray',4153080611),('targetAsset',662555360),('HDTxd',1692217392),
                           ('assetType',110101682),('CPackFileMetaData',PACK),('CHDTxdAssetBinding',HD)]:
            self.assertEqual(jenkins(name),value)

    def test_original_word_order_names_and_type(self):
        result=hd_texture_bindings(fixture());record,=result['bindings']
        self.assertEqual((record['assetTypeStorageHex'],record['targetAsset'],record['textureDictionary']),('02000000','owned','owned+hi'))
        self.assertFalse(result['otherManifestBehaviorSupplied'])

    def test_nonzero_in_block_offset(self):
        self.assertEqual(hd_texture_bindings(fixture(pointer=(16<<12)|2,offset=16))['bindings'][0]['targetAsset'],'owned')

    def test_truncation_duplicate_and_invalid_pointer(self):
        for bad in [fixture()[:-1],fixture()+fixture(),fixture(pointer=0),fixture(pointer=3),fixture(pointer=(1<<12)|2)]:
            with self.assertRaises(ValueError):hd_texture_bindings(bad)

    def test_wrong_schema_and_unsafe_name(self):
        data=bytearray(fixture());at=data.index(b'owned\0');data[at:at+6]=b'../xx\0'
        with self.assertRaisesRegex(ValueError,'unsafe-name'):hd_texture_bindings(bytes(data))
        data=bytearray(fixture());at=data.index(b'PSCH');struct.pack_into('>I',data,at+28+4,95)
        with self.assertRaisesRegex(ValueError,'pack-schema'):hd_texture_bindings(bytes(data))

    def test_high_pointer_word_and_count_bound_rejected(self):
        for at,value in [(16+16+4,1),(16+16+8,0xffff0001)]:
            data=bytearray(fixture());struct.pack_into('>I',data,at,value)
            with self.assertRaisesRegex(ValueError,'hd-array'):hd_texture_bindings(bytes(data))


if __name__=='__main__':unittest.main()

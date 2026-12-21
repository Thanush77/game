import struct
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Bakery'))
from rpf_txd_parent import texture_parents


def fixture(links):
    out=bytearray(b'RBF0');descriptors=[]
    def opening(name):
        if name in descriptors:out.extend(bytes([descriptors.index(name),0]))
        else:
            out.extend(bytes([len(descriptors),0])+struct.pack('<h',len(name))+name.encode());descriptors.append(name)
        out.extend(bytes(6))
    opening('CMapParentTxds');opening('txdRelationships')
    for child,parent in links:
        opening('item')
        for name,value in [('parent',parent),('child',child)]:
            opening(name);raw=value.encode()+b'\0';out.extend(b'\xfd\xff'+struct.pack('<i',len(raw))+raw+b'\xff\xff')
        out.extend(b'\xff\xff')
    out.extend(b'\xff\xff\xff\xff');return bytes(out)


class TxdParentTests(unittest.TestCase):
    def test_named_parent_chain_and_shared_descriptor_reuse(self):
        r=texture_parents(fixture([('building','Road'),('road','global')]))
        self.assertEqual(r['parents'],dict(building='road',road='global'))
        self.assertFalse(r['otherRBFBehaviorSupplied'])

    def test_conflict_and_cycle_reject(self):
        for links in [[('a','b'),('a','c')],[('a','a')],[('a','b'),('b','a')]]:
            with self.assertRaises(ValueError):texture_parents(fixture(links))
        self.assertEqual(texture_parents(fixture([('a','b'),('A','B')]))['parents'],{'a':'b'})

    def test_truncated_trailing_and_bad_descriptor_reject(self):
        data=fixture([('a','b')])
        for value in [data[:-1],data+b'junk',data[:4]+b'\x02\x00'+data[6:]]:
            with self.assertRaises(ValueError):texture_parents(value)

    def test_unsafe_name_and_unrecognized_value_kind_reject(self):
        with self.assertRaisesRegex(ValueError,'unsafe-name'):texture_parents(fixture([('../bad','good')]))
        data=bytearray(fixture([('a','b')]));data[5]=0x10
        with self.assertRaisesRegex(ValueError,'descriptor'):texture_parents(bytes(data))


if __name__=='__main__':unittest.main()

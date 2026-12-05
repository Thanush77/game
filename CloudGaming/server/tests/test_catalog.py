# SPDX-License-Identifier: GPL-3.0-or-later
import base64
import copy
import hashlib
import json
import unittest

from hallow_cloud.catalog import CatalogCommit, canonical, select_commits
from hallow_cloud.manifest import ManifestError


def fixture():
    return {"version":1,"game":"FixtureGame","chat":42,"files":[
        {"index":0,"path":"game.exe","size":5,"parts":[
            {"offset":0,"size":2,"message":11*(1<<20)},
            {"offset":2,"size":3,"message":12*(1<<20)}]},
        {"index":1,"path":"données/世界😀.rpf","size":1,"parts":[
            {"offset":0,"size":1,"message":13*(1<<20)}]},
        {"index":2,"path":"empty","size":0,"parts":[]}]}


class CatalogTests(unittest.TestCase):
    def commit(self, raw=None, **kwargs):
        return CatalogCommit.create(json.dumps(fixture() if raw is None else raw).encode(),42,**kwargs)

    def test_roundtrip_exact_references_and_metadata_only(self):
        value=self.commit();parsed=CatalogCommit.read(value.data,42)
        self.assertEqual(value,parsed)
        self.assertEqual(parsed.saved.parts[0].message,11)
        self.assertEqual(parsed.saved.manifest.total,6)
        self.assertEqual(len(parsed.saved.manifest.files),3)
        self.assertNotIn(b"game payload",parsed.data)
        self.assertEqual(value.caption,f"HALLOW-CATALOG v1 {value.upload_id} {value.digest}")

    def test_default_identity_is_idempotent_and_binds_exact_source(self):
        a=self.commit();self.assertEqual(a.data,self.commit().data)
        raw=fixture();raw['files'][0]['parts'][0]['message']=20*(1<<20)
        self.assertNotEqual(a.upload_id,self.commit(raw).upload_id)
        raw=fixture();raw['chat']=43
        with self.assertRaises(ManifestError):self.commit(raw)

    def test_ascii_canonical_includes_surrogate_pairs_and_not_game_bytes(self):
        c=self.commit();self.assertIn(b'\\ud83d\\ude00',c.inventory_bytes)
        self.assertTrue(c.inventory_bytes.isascii())

    def test_pending_or_incomplete_inventory_cannot_be_committed(self):
        raw=fixture();raw['files'][0]['parts'].pop()
        with self.assertRaises(ManifestError):self.commit(raw)

    def test_unknown_schema_and_hashes_are_rejected_not_silently_stripped(self):
        for mutate in [lambda r:r.update(version=2),lambda r:r.update(engine='extra'),
            lambda r:r['files'][0].update(extract=True),
            lambda r:r['files'][0]['parts'][0].update(sha256='a'*64)]:
            raw=fixture();mutate(raw)
            with self.subTest(raw=raw),self.assertRaises(ManifestError):self.commit(raw)

    def test_wrong_account_and_noninteger_identity(self):
        c=self.commit()
        for owner in [43,True,0,-1]:
            with self.subTest(owner=owner),self.assertRaises(ManifestError):CatalogCommit.read(c.data,owner)

    def test_envelope_rejects_unknown_missing_numeric_fields_and_versions(self):
        c=self.commit()
        for mutate in [lambda r:r.update(extra='x'),lambda r:r.pop('owner'),
            lambda r:r.update(owner=42),lambda r:r.update(schema='hallow.saved-catalog.commit/2'),
            lambda r:r.update(upload='A'*32),lambda r:r.update(owner='042')]:
            value=json.loads(c.data);mutate(value)
            with self.assertRaises(ManifestError):CatalogCommit.read(canonical(value),42)

    def test_duplicate_keys_noncanonical_whitespace_and_base64_rejected(self):
        c=self.commit()
        bad=[b'{"owner":"42",'+c.data[1:],b' '+c.data,json.dumps(json.loads(c.data),indent=2).encode()]
        obj=json.loads(c.data);obj['inventory_b64']+='\n';bad.append(canonical(obj))
        for data in bad:
            with self.subTest(size=len(data)),self.assertRaises(ManifestError):CatalogCommit.read(data,42)

    def test_changed_payload_and_hash_are_rejected(self):
        c=self.commit()
        for key in ['inventory_sha256','inventory_b64']:
            obj=json.loads(c.data);obj[key]='a'*64
            with self.assertRaises(ManifestError):CatalogCommit.read(canonical(obj),42)

    def test_valid_hash_cannot_authorize_noncanonical_or_duplicate_inventory(self):
        c=self.commit()
        for raw in [json.dumps(fixture(),indent=2).encode(),b'{"version":1,'+c.inventory_bytes[1:]]:
            obj=json.loads(c.data);obj['inventory_b64']=base64.b64encode(raw).decode();obj['inventory_sha256']=hashlib.sha256(raw).hexdigest()
            with self.assertRaises(ManifestError):CatalogCommit.read(canonical(obj),42)

    def test_invalid_offsets_paths_ids_and_file_aliases_rejected(self):
        for mutate in [lambda r:r['files'][0].update(path='../game.exe'),
            lambda r:r['files'][0]['parts'][0].update(message=11),
            lambda r:r['files'][0]['parts'][0].update(message=(1<<31)*(1<<20)),
            lambda r:r['files'][1].update(path='GAME.EXE'),
            lambda r:r['files'][1].update(index=0),
            lambda r:r['files'][0]['parts'][1].update(offset=1)]:
            raw=fixture();mutate(raw)
            with self.assertRaises(ManifestError):self.commit(raw)

    def test_retries_deduplicate_conflicting_ids_are_excluded_not_merged(self):
        a=self.commit(upload_id='a'*32);raw=fixture();raw['files'][0]['parts'][0]['message']=20*(1<<20)
        b=self.commit(raw,upload_id='a'*32);c=self.commit(upload_id='b'*32)
        selected,conflicts=select_commits([a,a,b,c])
        self.assertEqual(selected,[c]);self.assertEqual(conflicts,1)

    def test_cross_account_selection_rejected(self):
        a=self.commit();raw=fixture();raw['chat']=43
        b=CatalogCommit.create(json.dumps(raw).encode(),43)
        with self.assertRaises(ManifestError):select_commits([a,b])

    def test_metadata_bounds_and_non_utf8_rejected(self):
        for data in [b'',b'\xff',b' '*1_500_001]:
            with self.assertRaises(ManifestError):CatalogCommit.read(data,42)
        raw=fixture();raw['files'][0]['path']='é'*121
        with self.assertRaises(ManifestError):self.commit(raw)
        raw=fixture();raw['files'][0]['path']='bad\ud800.exe'
        with self.assertRaises(ManifestError):self.commit(raw)

    def test_input_object_not_mutated(self):
        raw=fixture();before=copy.deepcopy(raw);self.commit(raw);self.assertEqual(raw,before)


if __name__=='__main__':unittest.main()

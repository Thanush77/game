from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rage_fxc_effect import name_hash
from rpf_scene_binding import select_texture, dictionary_chain


class SceneBindingTests(unittest.TestCase):
    def test_missing_chain_tail_stays_explicit_and_cycles_reject(self):
        self.assertEqual(dictionary_chain(1,{1:2,2:3}),[1,2,3])
        self.assertEqual(dictionary_chain(0,{}),[])
        with self.assertRaisesRegex(ValueError,'cycle'):dictionary_chain(1,{1:2,2:1})

    def parameter(self, address=123):
        return SimpleNamespace(address=address, texture_name='Wall', texture_is_null=False)

    def image(self, address=456, **changes):
        return dict(name='wall', nameHash=name_hash('wall'), address=address, uri='bound.png', **changes)

    def test_actual_embedded_object_precedes_same_named_external_image(self):
        embedded = self.image(address=123)
        target, basis = select_texture(self.parameter(), [embedded], [self.image()])
        self.assertIs(target, embedded)
        self.assertIn('pointer', basis)

    def test_reference_uses_only_bound_dictionary_not_same_named_other_embedded_object(self):
        bound = self.image()
        target, basis = select_texture(self.parameter(), [self.image(address=234)], [bound])
        self.assertIs(target, bound)
        self.assertIn('archetype', basis)
        self.assertIsNone(select_texture(self.parameter(), [self.image(address=234)], [])[0])

    def test_unsupported_selected_image_does_not_fall_through(self):
        embedded = self.image(address=123); del embedded['uri']
        target, _ = select_texture(self.parameter(), [embedded], [self.image()])
        self.assertIs(target, embedded)
        self.assertNotIn('uri', target)

    def test_explicit_hd_hierarchy_replaces_sd_and_keeps_asset_priority(self):
        asset, dictionary = self.image(address=789), self.image(address=888)
        target, basis = select_texture(self.parameter(), [], [self.image()], high_detail=[[asset],[dictionary]])
        self.assertIs(target, asset)
        self.assertIn('manifest', basis)
        target, _ = select_texture(self.parameter(), [], [], high_detail=[[],[dictionary]])
        self.assertIs(target, dictionary)
        with self.assertRaisesRegex(ValueError, 'ambiguous-hd'):
            select_texture(self.parameter(), [], [], high_detail=[[asset,asset]])

    def test_original_parent_order_and_unsupported_child_are_preserved(self):
        child,parent,grandparent=self.image(address=456),self.image(address=789),self.image(address=888)
        target,_=select_texture(self.parameter(),[],[child],parent_dictionaries=[[parent],[grandparent]])
        self.assertIs(target,child)
        target,basis=select_texture(self.parameter(),[],[],parent_dictionaries=[[parent],[grandparent]])
        self.assertIs(target,parent);self.assertIn('parent',basis)
        del child['uri']
        self.assertIs(select_texture(self.parameter(),[],[child],parent_dictionaries=[[parent]])[0],child)

    def test_wrong_pointer_name_or_dictionary_hash_rejected(self):
        embedded = self.image(address=123); embedded['name'] = 'other'
        with self.assertRaisesRegex(ValueError, 'pointer-name'):
            select_texture(self.parameter(), [embedded], [])
        bound = self.image(); bound['nameHash'] ^= 1
        with self.assertRaisesRegex(ValueError, 'name-hash'):
            select_texture(self.parameter(), [], [bound])

    def test_duplicate_or_null_binding_rejected(self):
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            select_texture(self.parameter(), [], [self.image(), self.image()])
        parameter = self.parameter(); parameter.texture_is_null = True
        with self.assertRaisesRegex(ValueError, 'parameter'):
            select_texture(parameter, [], [])


if __name__ == '__main__': unittest.main()

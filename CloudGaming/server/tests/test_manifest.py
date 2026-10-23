# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from pathlib import Path

from hallow_cloud.manifest import ManifestError, clean_path, parse, safe_join
from hallow_cloud.telegram import parse_caption


def manifest(files, version=1):
    return {"version": version, "game": "GTA5", "chat": 7, "files": files}


class ManifestTests(unittest.TestCase):
    def test_reads_hallow_version_1(self):
        parsed = parse(manifest([{"index": 0, "path": "x64a.rpf", "size": 10,
                                  "parts": [{"offset": 0, "size": 6, "message": 11},
                                            {"offset": 6, "size": 4, "message": 12}]}]))
        self.assertEqual(parsed.total, 10)
        self.assertEqual([p.size for p in parsed.files[0].parts], [6, 4])

    def test_rejects_unsafe_paths(self):
        for path in ["../x", "/abs", "C:/x", "a/../b", "con.txt", "a\\..\\b", "x:stream", "a/./b", "a//b",
                     "trailing.", "bad|name", "", ".hallow/prepared.json", ".HALLOW/extracted-state"]:
            with self.subTest(path=path), self.assertRaises(ManifestError):
                clean_path(path)
        self.assertEqual(clean_path("update\\update.rpf"), "update/update.rpf")

    def test_safe_join_stays_inside(self):
        root = Path("/tmp/root")
        self.assertEqual(safe_join(root, "a/b.rpf"), root / "a" / "b.rpf")
        with self.assertRaises(ManifestError):
            safe_join(root, "../escape")

    def test_parts_must_cover_the_file(self):
        cases = [[{"offset": 0, "size": 4}, {"offset": 5, "size": 5}],     # gap
                 [{"offset": 0, "size": 6}, {"offset": 4, "size": 6}],     # overlap
                 [{"offset": 0, "size": 9}],                               # short
                 [{"offset": 0, "size": 0}, {"offset": 0, "size": 10}]]    # empty part
        for parts in cases:
            with self.subTest(parts=parts), self.assertRaises(ManifestError):
                parse(manifest([{"path": "a.rpf", "size": 10, "parts": parts}]))

    def test_rejects_case_insensitive_duplicates_and_bad_hashes(self):
        with self.assertRaises(ManifestError):
            parse(manifest([{"path": "A.rpf", "size": 0}, {"path": "a.RPF", "size": 0}]))
        with self.assertRaises(ManifestError):
            parse(manifest([{"path": "a.rpf", "size": 1, "parts": [{"offset": 0, "size": 1, "sha256": "XYZ"}]}], 2))

    def test_digest_tracks_content(self):
        base = [{"path": "a.rpf", "size": 3, "parts": [{"offset": 0, "size": 3, "message": 1}]}]
        moved = [{"path": "a.rpf", "size": 3, "parts": [{"offset": 0, "size": 3, "message": 99}]}]
        hashed = [{"path": "a.rpf", "size": 3, "parts": [{"offset": 0, "size": 3, "sha256": "a" * 64}]}]
        self.assertEqual(parse(manifest(base)).digest, parse(manifest(moved)).digest)  # message ids differ per chat
        self.assertNotEqual(parse(manifest(base)).digest, parse(manifest(hashed, 2)).digest)

    def test_rejects_file_parent_conflicts_and_windows_game_aliases(self):
        with self.assertRaises(ManifestError):
            parse(manifest([{"path": "UPdate", "size": 0}, {"path": "update/file.rpf", "size": 0}]))
        for game in ("CON", "GTA5."):
            raw = manifest([{"path": "file", "size": 0}]); raw["game"] = game
            with self.subTest(game=game), self.assertRaises(ManifestError): parse(raw)

    def test_caption(self):
        part = parse_caption("PC Games GTA5 update/update.rpf part 2 bytes 1992294400-2000000000")
        self.assertEqual((part.game, part.path, part.start, part.size), ("GTA5", "update/update.rpf", 1992294400,
                                                                         7705600))
        self.assertIsNone(parse_caption("holiday photo"))
        self.assertIsNone(parse_caption("PC Games GTA5 a.rpf part 1 bytes 10-10"))


if __name__ == "__main__":
    unittest.main()

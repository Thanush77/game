# SPDX-License-Identifier: GPL-3.0-or-later
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from hallow_cloud.archives import extract_archive
from hallow_cloud.manifest import ManifestError
from hallow_cloud.verified_io import IntegrityError, NoSpace


class ArchiveTests(unittest.TestCase):
    def test_crc_failure_never_replaces_an_existing_asset(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); archive = root / "bundle.zip"
            original = root / "existing.dat"; original.write_bytes(b"preserve")
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_STORED) as bundle:
                bundle.writestr("existing.dat", b"replacement")
                bundle.writestr("broken.dat", b"UNIQUE_CRC_NEGATIVE_CONTROL")
            encoded = archive.read_bytes().replace(b"UNIQUE_CRC_NEGATIVE_CONTROL", b"XNIQUE_CRC_NEGATIVE_CONTROL", 1)
            archive.write_bytes(encoded)
            with self.assertRaises(IntegrityError): extract_archive(archive, root)
            self.assertEqual(original.read_bytes(), b"preserve")
            self.assertFalse((root / "broken.dat").exists())

    def test_bad_members_leave_existing_game_assets_unchanged(self):
        invalid = ["../escape", ".hallow/prepared.json", "a/../bad", "C:/outside"]
        for name in invalid:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                root = Path(folder); original = root / "existing.dat"; original.write_bytes(b"preserve")
                archive = root / "bundle.zip"
                with zipfile.ZipFile(archive, "w") as bundle:
                    bundle.writestr("existing.dat", b"overwrite"); bundle.writestr(name, b"bad")
                with self.assertRaises((ManifestError, IntegrityError)): extract_archive(archive, root)
                self.assertEqual(original.read_bytes(), b"preserve")

    def test_symlink_alias_file_parent_and_declared_file_conflicts_are_refused(self):
        cases = [["Case.dat", "case.dat"], ["parent", "parent/child"], ["already.rpf"]]
        for names in cases:
            with self.subTest(names=names), tempfile.TemporaryDirectory() as folder:
                root = Path(folder); archive = root / "bundle.zip"
                with zipfile.ZipFile(archive, "w") as bundle:
                    for name in names: bundle.writestr(name, b"bytes")
                with self.assertRaises(IntegrityError): extract_archive(archive, root, {"already.rpf"})
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); archive = root / "link.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                info = zipfile.ZipInfo("link"); info.create_system = 3
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                bundle.writestr(info, "outside")
            with self.assertRaises(IntegrityError): extract_archive(archive, root)

    def test_expanded_disk_budget_is_checked_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); archive = root / "compressed.zip"
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
                bundle.writestr("large.dat", b"X" * 1_000_000)
            usage = type("Usage", (), {"free": 999_999})()
            with mock.patch("hallow_cloud.archives.shutil.disk_usage", return_value=usage), self.assertRaises(NoSpace):
                extract_archive(archive, root)
            self.assertFalse((root / "large.dat").exists())

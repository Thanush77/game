import io
import contextlib
import datetime as dt
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from transfer_game_usb import batches, entries, extract, main, GIB


class TransferTests(unittest.TestCase):
    def archive(self, paths):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            for path in paths:
                archive.writestr(path, b'guest content')
        data.seek(0)
        return zipfile.ZipFile(data)

    def test_bad_paths(self):
        for path in ['../escape', '/absolute', 'a/../../b', 'a\\b', 'a:b', 'a//b', 'a./file']:
            with self.subTest(path=path), self.archive(['game/' + path]) as archive:
                with self.assertRaises(ValueError):
                    entries(archive, 'game/')

    def test_collisions(self):
        for paths in [('a', 'A'), ('a', 'a/b'), ('Dir/a', 'dir/b')]:
            with self.subTest(paths=paths), self.archive(['game/' + p for p in paths]) as archive:
                with self.assertRaises(ValueError):
                    entries(archive, 'game/')

    def test_symlink(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            info = zipfile.ZipInfo('game/link')
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, '../outside')
        data.seek(0)
        with zipfile.ZipFile(data) as archive, self.assertRaises(ValueError):
            entries(archive, 'game/')

    def test_extract_and_batches(self):
        with self.archive(['other/ignored', 'game/a', 'game/sub/b']) as archive:
            selected = entries(archive, 'game/')
            self.assertEqual(len(list(batches(selected, 1))), 2)
            with tempfile.TemporaryDirectory() as directory:
                result = extract(archive, selected, Path(directory))
                self.assertEqual(set(result), {'a', 'sub/b'})
                self.assertEqual((Path(directory) / 'sub/b').read_bytes(), b'guest content')
                self.assertEqual(len(result['a']['sha256']), 64)

    def test_crc_failure(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            archive.writestr('game/a', b'original')
        corrupt = data.getvalue().replace(b'original', b'corrupte')
        with zipfile.ZipFile(io.BytesIO(corrupt)) as archive, tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(zipfile.BadZipFile):
                extract(archive, entries(archive, 'game/'), Path(directory))

    def test_interrupted_copy_resume_and_missing_remote_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'game.zip'
            with zipfile.ZipFile(archive, 'w') as output:
                output.writestr('game/a', b'A' * (1024 ** 2))
                output.writestr('game/b', b'B' * (1024 ** 2))
            remote, copies, markers = {}, [], []
            fail = [True]

            class FakeDevice:
                def __init__(self, args, output):
                    pass

                def call(self, command, **kwargs):
                    if command[:2] == ['copy', 'from']:
                        Path(command[command.index('--destination') + 1]).write_text(json.dumps({
                            'createdAt': dt.datetime.now(dt.timezone.utc).isoformat(),
                            'bundleIdentifier': 'local.PCGameRuntime', 'availableBytes': 10 * GIB}))
                        return {}
                    return {'files': [{'name': 'GTA5/' + name} for name in remote]}

                def copy(self, source, destination):
                    source = Path(source)
                    if source.is_file():
                        markers.append(json.loads(source.read_text())['schemaVersion'])
                        return {}
                    for path in source.rglob('*'):
                        if not path.is_file():
                            continue
                        name = path.relative_to(source).as_posix()
                        copies.append(name)
                        if name == 'b' and fail[0]:
                            fail[0] = False
                            # A real interrupted transfer may leave a partial file.
                            remote[name] = b'partial'
                            raise RuntimeError('USB disconnected')
                        remote[name] = path.read_bytes()
                    return {}

            argv = ['transfer', str(archive), '--prefix', 'game/', '--device', 'test',
                    '--state', str(root / 'state'), '--batch-mib', '1', '--execute']
            with patch('sys.argv', argv), patch('transfer_game_usb.Device', FakeDevice), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(RuntimeError, 'USB disconnected'):
                    main()
                checkpoint = json.loads((root / 'state/checkpoint.json').read_text())
                self.assertEqual(set(checkpoint['files']), {'a'})
                self.assertEqual(markers, [0])
                self.assertEqual(list((root / 'state').glob('stage-*')), [])
                main()
                self.assertEqual(copies, ['a', 'b', 'b'])
                self.assertEqual(markers[-1], 1)
                self.assertEqual(remote['b'], b'B' * (1024 ** 2))
                del remote['a']
                main()
                self.assertEqual(copies[-1], 'a')
                self.assertEqual(len(copies), 4)

    def test_insufficient_storage_never_copies(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'game.zip'
            with zipfile.ZipFile(archive, 'w') as output:
                output.writestr('game/a', b'content')

            class FullDevice:
                def __init__(self, args, output):
                    pass

                def call(self, command, **kwargs):
                    if command[:2] == ['copy', 'from']:
                        Path(command[command.index('--destination') + 1]).write_text(json.dumps({
                            'createdAt': dt.datetime.now(dt.timezone.utc).isoformat(),
                            'bundleIdentifier': 'local.PCGameRuntime', 'availableBytes': 1}))
                        return {}
                    return {'files': []}

                def copy(self, *args):
                    raise AssertionError('Must not copy when storage preflight fails')

            argv = ['transfer', str(archive), '--prefix', 'game/', '--device', 'test',
                    '--state', str(root / 'state'), '--execute']
            with patch('sys.argv', argv), patch('transfer_game_usb.Device', FullDevice), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(ValueError, 'available bytes'):
                    main()
                self.assertFalse((root / 'state/checkpoint.json').exists())


if __name__ == '__main__':
    unittest.main()

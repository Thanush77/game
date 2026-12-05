#!/usr/bin/env python3
"""CRC-checked ZIP -> bounded Mac staging -> resumable iPhone USB transfer.

Uses devicectl's structured results. The app independently SHA-256 checks every
file before importing in place. No archive-supplied program is run on the Mac.
"""
import argparse
from contextlib import ExitStack, closing
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import time
import unicodedata
import zipfile

GIB = 1024 ** 3


def write_json(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.replace(path)


def entries(archive, prefix):
    """Validate the entire selected tree before creating any output."""
    if not prefix.endswith('/'):
        raise ValueError('ZIP prefix must end with /')
    result, names, files = [], {}, set()
    for item in archive.infolist():
        if not item.filename.startswith(prefix) or item.filename == prefix:
            continue
        relative = item.filename[len(prefix):].rstrip('/') if item.is_dir() else item.filename[len(prefix):]
        parts = relative.split('/')
        if any(p in ('', '.', '..') or p.endswith(('.', ' ')) for p in parts) or any(c in relative for c in '\\:\x00'):
            raise ValueError(f'Unsafe ZIP path: {relative!r}')
        mode = item.external_attr >> 16
        kind = stat.S_IFMT(mode)
        if kind not in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG) or item.flag_bits & 1:
            raise ValueError(f'Link, special or encrypted entry: {relative!r}')
        canonical = unicodedata.normalize('NFC', relative).casefold()
        if canonical in names:
            raise ValueError(f'Duplicate/case-colliding ZIP path: {relative!r}')
        names[canonical] = relative
        if not item.is_dir():
            files.add(canonical)
            result.append((relative, item))
    for canonical, relative in names.items():
        parts = canonical.split('/')
        if any('/'.join(parts[:i]) in files for i in range(1, len(parts))):
            raise ValueError(f'File/directory conflict: {relative!r}')
    # Parent spellings must also agree on a case-insensitive filesystem.
    parents = {}
    for relative, _ in result:
        parts = relative.split('/')
        for i in range(1, len(parts) + 1):
            spelling = '/'.join(parts[:i])
            key = unicodedata.normalize('NFC', spelling).casefold()
            if key in parents and parents[key] != spelling:
                raise ValueError(f'Parent case collision: {relative!r}')
            parents[key] = spelling
    if not result or len(result) > 100_000:
        raise ValueError('Empty tree or excessive file count')
    return sorted(result)


def batches(items, limit):
    batch, size = [], 0
    for item in items:
        if batch and size + item[1].file_size > limit:
            yield batch
            batch, size = [], 0
        batch.append(item)
        size += item[1].file_size
    if batch:
        yield batch


def extract(archive, items, root):
    records = {}
    for relative, item in items:
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        digest, count = hashlib.sha256(), 0
        with archive.open(item) as source, destination.open('xb') as output:
            while chunk := source.read(4 * 1024 * 1024):
                count += len(chunk)
                if count > item.file_size:
                    raise ValueError('ZIP entry exceeded declared size')
                digest.update(chunk)
                output.write(chunk)
        if count != item.file_size:
            raise ValueError('ZIP entry size mismatch')
        # ZipFile verifies CRC when EOF is reached above.
        records[relative] = {'path': relative, 'bytes': count, 'sha256': digest.hexdigest()}
    return records


def staged_batches(archive, selected, state_directory, batch_bytes):
    """Overlap one ZIP extraction with one USB copy; retain at most two batches."""
    def stage(batch):
        temporary = tempfile.TemporaryDirectory(prefix='stage-', dir=state_directory)
        try:
            return temporary, extract(archive, batch, Path(temporary.name))
        except BaseException:
            temporary.cleanup()
            raise

    pending = iter(batches(selected, batch_bytes))
    first = next(pending, None)
    if first is None:
        return
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(stage, first)
        try:
            while future is not None:
                current = future
                future = None
                temporary, records = current.result()
                try:
                    following = next(pending, None)
                    if following is not None:
                        future = executor.submit(stage, following)
                    yield temporary.name, records
                finally:
                    temporary.cleanup()
        finally:
            # A failed USB call must clean any successfully prefetched batch.
            if future is not None:
                if not future.cancel():
                    try:
                        temporary, _ = future.result()
                    except BaseException:
                        pass  # stage already removed its failed temporary tree
                    else:
                        temporary.cleanup()


class Device:
    def __init__(self, args, output):
        self.args, self.output = args, output

    def call(self, command, *, timeout=120):
        self.output.unlink(missing_ok=True)
        call = ['xcrun', 'devicectl', 'device', *command,
                '--device', self.args.device, '--domain-type', 'appDataContainer',
                '--domain-identifier', self.args.bundle, '--json-output', str(self.output),
                '--timeout', str(timeout)]
        result = subprocess.run(call, capture_output=True, text=True, timeout=timeout + 15)
        report = json.loads(self.output.read_text()) if self.output.exists() else {}
        if result.returncode or report.get('info', {}).get('outcome') != 'success':
            raise RuntimeError(f'devicectl failed; see {self.output}: {result.stderr[-500:]}')
        return report['result']

    def copy(self, source, destination):
        return self.call(['copy', 'to', '--source', str(source), '--destination', destination], timeout=1800)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--prefix', required=True)
    parser.add_argument('--device')
    parser.add_argument('--bundle', default='local.PCGameRuntime')
    parser.add_argument('--state', type=Path, default=Path('Reports/local/usb-gta-transfer'))
    parser.add_argument('--batch-mib', type=int, default=512)
    parser.add_argument('--execute', action='store_true', help='Actually transfer; default is inspection only')
    parser.add_argument('--recopy', action='append', default=[], help='Re-copy a named entry after device verification failure')
    args = parser.parse_args()
    if not 1 <= args.batch_mib <= 2048:
        parser.error('--batch-mib must be between 1 and 2048')
    with zipfile.ZipFile(args.archive) as archive, ExitStack() as resources:
        selected = entries(archive, args.prefix)
        total = sum(i.file_size for _, i in selected)
        largest = max(i.file_size for _, i in selected)
        print(json.dumps({'files': len(selected), 'expandedBytes': total,
                          'largestFileBytes': largest, 'archiveBytes': args.archive.stat().st_size}), flush=True)
        if not args.execute:
            return
        if not args.device:
            parser.error('--device is required for transfer')
        args.state.mkdir(parents=True, exist_ok=True)
        lock = resources.enter_context((args.state / 'transfer.lock').open('a'))
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fingerprint = hashlib.sha256(json.dumps([
            str(args.archive.resolve()), args.archive.stat().st_size, args.archive.stat().st_mtime_ns,
            args.prefix, args.device, args.bundle,
            [(p, i.file_size, i.CRC, i.compress_size) for p, i in selected]
        ]).encode()).hexdigest()
        checkpoint = args.state / 'checkpoint.json'
        state = json.loads(checkpoint.read_text()) if checkpoint.exists() else {'fingerprint': fingerprint, 'files': {}}
        if state.get('fingerprint') != fingerprint:
            raise ValueError('Checkpoint belongs to a different archive/device. Use a separate state directory.')
        device = Device(args, args.state / 'last-device-operation.json')
        storage_path = args.state / 'storage.json'
        storage_path.unlink(missing_ok=True)
        device.call(['copy', 'from', '--source', 'Documents/transfer-status.json', '--destination', str(storage_path)])
        storage = json.loads(storage_path.read_text())
        age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(storage['createdAt'].replace('Z', '+00:00'))).total_seconds()
        if storage.get('bundleIdentifier') != args.bundle or not 0 <= age <= 600:
            raise ValueError('Relaunch the app with --usb-transfer-session for a fresh storage measurement.')
        inventory = device.call(['info', 'files', '--subdirectory', 'Documents/Incoming'])
        remote = {f['name'][5:] for f in inventory['files'] if f['name'].startswith('GTA5/')}
        if remote and not checkpoint.exists():
            raise ValueError('Destination already has data but no matching checkpoint; refusing to overwrite it.')
        known = {p for p, _ in selected}
        if remote - known:
            raise ValueError('Destination contains files outside this archive; refusing to merge installations.')
        for name in args.recopy:
            if name not in known:
                raise ValueError(f'Unknown --recopy path: {name}')
            state['files'].pop(name, None)
        # Lost/uninstalled phone data must not be skipped because of a Mac checkpoint.
        state['files'] = {p: r for p, r in state['files'].items() if p in remote}
        pending = [(p, i) for p, i in selected if p not in state['files']]
        remaining = sum(i.file_size for _, i in pending)
        if storage.get('availableBytes', 0) < remaining + 4 * GIB:
            raise ValueError(f'iPhone needs {remaining + 4 * GIB:,} available bytes including reserve')
        if shutil.disk_usage(args.state).free < 2 * max(largest, args.batch_mib * 1024 ** 2) + GIB:
            raise ValueError('Mac lacks space for two staging batches plus 1 GiB reserve')
        write_json(checkpoint, state)
        marker = args.state / 'transfer-manifest.json'
        write_json(marker, {'schemaVersion': 0, 'totalBytes': total, 'files': []})
        device.copy(marker, 'Documents/Incoming/transfer-manifest.json')
        started = time.monotonic()
        sent = 0
        with closing(staged_batches(archive, pending, args.state, args.batch_mib * 1024 ** 2)) as prepared:
            for temporary, records in prepared:
                device.copy(temporary, 'Documents/Incoming/GTA5')
                state['files'].update(records)
                write_json(checkpoint, state)
                sent += sum(r['bytes'] for r in records.values())
                completed = sum(r['bytes'] for r in state['files'].values())
                print(json.dumps({'completedBytes': completed, 'totalBytes': total,
                                  'files': len(state['files']), 'bytesPerSecond': round(sent / max(1, time.monotonic() - started))}), flush=True)
        # The completion marker is written last. The app hashes the received files
        # independently; a successful USB API result alone is not an integrity pass.
        manifest = {'schemaVersion': 1, 'totalBytes': total,
                    'files': [state['files'][p] for p, _ in selected]}
        write_json(marker, manifest)
        device.copy(marker, 'Documents/Incoming/transfer-manifest.json')
        print('TRANSFERRED — device SHA-256 verification and import still required', flush=True)


if __name__ == '__main__':
    main()

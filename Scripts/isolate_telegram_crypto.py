#!/usr/bin/env python3
"""Isolate OpenSSL's ARM AES symbols from the existing Wine/GnuTLS archive.

Rewrites Mach-O symbol names and their references, preserving upstream source
and the original combined archive. No credentials, account or device actions.
"""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
AES_NAMES = (
    'aes_v8_ctr32_encrypt_blocks', 'aes_v8_encrypt', 'aes_v8_cbc_encrypt',
    'aes_v8_decrypt', 'aes_v8_set_encrypt_key', 'aes_v8_ecb_encrypt',
    'aes_v8_xts_encrypt', 'aes_v8_set_decrypt_key', 'aes_v8_xts_decrypt',
)
RENAMES = {'_' + name: '_pcgr_td_' + name for name in AES_NAMES}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def symbols(path):
    output = subprocess.check_output(
        ['xcrun', 'nm', '-a', str(path)], text=True, stderr=subprocess.DEVNULL)
    counts = Counter()
    for line in output.splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[-2]) == 1 and parts[-2].isalpha():
            counts[(parts[-2], parts[-1])] += 1
    return counts


def isolate_archive(source, destination):
    source, destination = source.resolve(), destination.resolve()
    if source == destination:
        raise RuntimeError('Preserve the original combined Telegram archive')
    original_hash = sha256(source)
    before = symbols(source)
    for name in RENAMES:
        definitions = sum(count for (kind, symbol), count in before.items()
                          if symbol == name and kind.upper() != 'U')
        if definitions != 1:
            raise RuntimeError('Expected one original AES implementation: ' + name)
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix='telegram-namespace-', suffix='.a', dir=destination.parent)
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        objcopy = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/llvm-objcopy'
        command = [str(objcopy)]
        for old, new in RENAMES.items():
            command.extend(['--redefine-sym', old + '=' + new])
        subprocess.run(command + [str(source), str(temporary)], check=True)
        after = symbols(temporary)
        expected = Counter()
        for (kind, name), count in before.items():
            expected[(kind, RENAMES.get(name, name))] += count
        if expected != after or any(name in RENAMES for _, name in after):
            raise RuntimeError('The isolated archive has unexpected symbol changes')
        if sha256(source) != original_hash:
            raise RuntimeError('The original Telegram archive changed')
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return {
        'archivePath': str(destination.relative_to(ROOT)),
        'archiveSHA256': sha256(destination),
        'archiveBytes': destination.stat().st_size,
        'originalArchivePath': str(source.relative_to(ROOT)),
        'originalArchiveSHA256': original_hash,
        'cryptoSymbolNamespace': RENAMES,
        'cryptoSymbolsVerified': True,
        'physicalCryptoTested': False,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path,
                        default=ROOT / 'Reports/local/telegram-ios-20261004/build.json')
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    if report.get('status') != 'BUILT_NOT_AUTHENTICATED':
        raise RuntimeError('Build the Telegram archive first')
    source = ROOT / report.get('originalArchivePath', report['archivePath'])
    expected_hash = report.get('originalArchiveSHA256', report['archiveSHA256'])
    if sha256(source) != expected_hash:
        raise RuntimeError('The original archive differs from its build report')
    report.update(isolate_archive(source, source.with_name('libPCGRTelegramNamespaced.a')))
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print('Telegram crypto symbols isolated and verified; original archive preserved.')

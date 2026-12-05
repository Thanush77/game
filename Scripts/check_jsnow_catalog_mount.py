#!/usr/bin/env python3
"""Mount cached owned catalog metadata into the real native namespace, no cloud read."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    catalog = json.loads(args.catalog.read_text())
    assert catalog['version'] == 1 and 0 < len(catalog['files']) <= 2048
    directories = {'c:\\game', 'c:\\saves'}
    files = [];seen = set();indexes = set()
    for file in catalog['files']:
        parts = file['path'].split('/')
        assert all(p and p not in ('.', '..') and '\\' not in p and ':' not in p for p in parts)
        absolute = 'c:\\game\\' + '\\'.join(parts)
        encoded = absolute.encode('ascii')
        assert len(encoded) < 260 and absolute.lower() not in seen and file['index'] not in indexes
        assert 0 <= file['index'] <= 0xffffffff and 0 <= file['size'] < (1 << 63)
        seen.add(absolute.lower());indexes.add(file['index'])
        for n in range(1, len(parts)):
            directories.add('c:\\game\\' + '\\'.join(parts[:n]).lower())
        files.append((file['index'], file['size'], encoded))
    assert 1 + len(directories) + len(files) <= 2048
    body = b'JNFM1\0\0\0' + struct.pack('<II', len(directories), len(files))
    for path in sorted(directories, key=lambda p: (p.count('\\'), p)):
        value = path.encode('ascii');body += struct.pack('<H', len(value)) + value
    for index, size, path in files:
        body += struct.pack('<IQH', index, size, len(path)) + path
    out = args.output.resolve();out.relative_to(ROOT / 'Reports/local');out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_catalog_mount.py', 'Tests/PreparedCatalogMountChecks.c',
             'jsnow/Windows/PreparedFiles.h', 'jsnow/Windows/PreparedFiles.inc']
    proof = {'status': 'INCOMPLETE', 'privateInputSHA256': sha(args.catalog),
             'sourceSHA256': {n: sha(ROOT / n) for n in names}, 'commands': [],
             'phoneUsed': False, 'liveTelegram': False, 'contentIdentityVerified': False,
             'gameplayQualified': False, 'accountOrRemoteReferencesPrinted': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW CACHED CATALOG MOUNT sole sequential lane ' + out.name + '\n')
    try:
        data = out / 'mount-metadata.bin';data.write_bytes(body)
        binary = out / 'mount-check'
        command = ['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                   '-fno-sanitize-recover=undefined', ROOT / 'Tests/PreparedCatalogMountChecks.c', '-o', binary]
        proof['commands'].append(list(map(str, command)))
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        (out / 'build.log').write_text(result.stdout + result.stderr);result.check_returncode()
        result = subprocess.run([binary, data], cwd=ROOT, capture_output=True, text=True, timeout=30)
        (out / 'run.log').write_text(result.stdout + result.stderr);result.check_returncode()
        proof['result'] = json.loads(result.stdout)
        assert proof['result']['filesMounted'] == len(files) and proof['result']['gamePayloadBytesFetched'] == 0
        assert all(sha(ROOT / n) == digest for n, digest in proof['sourceSHA256'].items())
        proof['status'] = 'ACTUAL_CACHED_GTA_CATALOG_MOUNTED_IN_NATIVE_NAMESPACE_NOT_PAYLOAD_OR_LIVE_GAMEPLAY'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['artifactsSHA256'] = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW CACHED CATALOG MOUNT DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], **proof['result']}))


if __name__ == '__main__':
    main()

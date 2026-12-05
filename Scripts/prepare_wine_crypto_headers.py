#!/usr/bin/env python3
"""Prepare the pinned GnuTLS public headers and audit bundled iOS archives.

The archives are vendored upstream binaries, not a local source-build claim.
Every archive must match the pinned Git blob and every member must target iOS
ARM64. Public header substitutions match GnuTLS 3.8.9's POSIX/iovec ABI.
"""
from pathlib import Path
import hashlib
import json
import re
import struct
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'ThirdParty/downloads/madeira'
OUT = ROOT / 'ThirdParty/build/wine-crypto-headers'
PIN = '8c050d03f4d89096e1e2e2c8bb44479fffd86619'

def sha(data):
    return hashlib.sha256(data).hexdigest()

if subprocess.check_output(['git', '-C', str(SRC), 'rev-parse', 'HEAD'], text=True).strip() != PIN:
    raise SystemExit('Unexpected Madeira pin.')
archive = SRC / 'build/gnutls-ios/src/gnutls-3.8.9.tar.xz'
if sha(archive.read_bytes()) != '69e113d802d1670c4d5ac1b99040b1f2d5c7c05daec5003813c049b5184820ed':
    raise SystemExit('GnuTLS source archive digest mismatch.')
headers = OUT / 'include/gnutls'
headers.mkdir(parents=True, exist_ok=True)
replacements = {'VERSION': '3.8.9', 'MAJOR_VERSION': '3', 'MINOR_VERSION': '8',
                'PATCH_VERSION': '9', 'NUMBER_VERSION': '0x030809',
                'DEFINE_IOVEC_T': 'typedef struct iovec giovec_t;'}
with tarfile.open(archive, mode='r|xz') as tf:
    for member in tf:
        prefix = 'gnutls-3.8.9/lib/includes/gnutls/'
        if not member.isfile() or not member.name.startswith(prefix):
            continue
        name = member.name[len(prefix):]
        if '/' in name or name in ('.', '..') or not name.endswith(('.h', '.h.in')):
            continue
        content = tf.extractfile(member).read().decode()
        if name.endswith('.in'):
            for key, value in replacements.items():
                content = content.replace('@' + key + '@', value)
            if re.search(r'@[A-Z_]+@', content):
                raise SystemExit('Unhandled GnuTLS header substitution: ' + name)
            name = name[:-3]
        (headers / name).write_text(content)

def audit_archive(data):
    if not data.startswith(b'!<arch>\n'):
        raise ValueError('Not an ar archive')
    offset = 8
    members = 0
    versions = set()
    while offset < len(data):
        header = data[offset:offset + 60]
        if len(header) != 60 or header[58:60] != b'`\n':
            raise ValueError('Malformed ar member')
        name = header[:16].decode().strip()
        size = int(header[48:58])
        body = data[offset + 60:offset + 60 + size]
        if len(body) != size:
            raise ValueError('Truncated archive member')
        if name.startswith('#1/'):
            length = int(name[3:])
            name, body = body[:length].rstrip(b'\0').decode(), body[length:]
        if not name.startswith('__.SYMDEF'):
            magic, cpu, _, kind, ncmds, cmdbytes, _, _ = struct.unpack_from('<8I', body)
            if magic != 0xfeedfacf or cpu != 0x100000c or kind != 1:
                raise ValueError('Non-ARM64 Mach-O object: ' + name)
            pos, platform = 32, None
            for _ in range(ncmds):
                cmd, length = struct.unpack_from('<II', body, pos)
                if length < 8 or pos + length > len(body):
                    raise ValueError('Invalid Mach-O command')
                if cmd == 0x32:
                    platform, minimum, sdk, _ = struct.unpack_from('<4I', body, pos + 8)
                    versions.add((minimum, sdk))
                elif cmd == 0x25:  # LC_VERSION_MIN_IPHONEOS
                    platform = 2
                pos += length
            if platform != 2 or pos != 32 + cmdbytes:
                raise ValueError('Archive member is not an iOS device object: ' + name)
            members += 1
        offset += 60 + size + (size & 1)
    if not members:
        raise ValueError('Empty archive')
    return members, sorted(versions)

libraries = []
for name in ['libgnutls.a', 'libnettle.a', 'libhogweed.a', 'libgmp.a']:
    relative = 'app/Madeira/' + name
    path = SRC / relative
    data = path.read_bytes()
    committed = subprocess.check_output(['git', '-C', str(SRC), 'show', 'HEAD:' + relative])
    if data != committed:
        raise SystemExit('Vendored archive differs from pin: ' + name)
    members, versions = audit_archive(data)
    libraries.append(dict(path=str(path.relative_to(ROOT)), sha256=sha(data),
                          objectCount=members, platform='iOS ARM64', versions=versions,
                          locallyBuilt=False, matchesPinnedGitBlob=True))
record = dict(status='HEADERS_PREPARED_ARCHIVES_AUDITED', candidateCommit=PIN,
              sourceArchiveSHA256=sha(archive.read_bytes()),
              headerSubstitutions=replacements, libraries=libraries,
              headers={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in sorted(headers.glob('*.h'))},
              runtimeTested=False)
(ROOT / 'Reports/wine-crypto-dependencies.json').write_text(json.dumps(record, indent=2) + '\n')
print('GnuTLS public headers prepared; four pinned iOS ARM64 archives audited.')

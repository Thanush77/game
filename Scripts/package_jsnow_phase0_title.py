#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage the verified native title's data for the existing HALLOW uploader.

No Telegram connection, game change, downloaded native code, or phone action.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CONTENT = [('id1/pak0.pak', 94_730_968, '08018cb7fc66908881dbae75fbf691125d3f3524fcfddc5c579e8e8877d46382'),
           ('id1/pak1.pak', 100_635_264, '0123a39fe034a93cc69ff033f1f707a49d1f64c91833368d38d9a0c70892fe54')]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576), b''): h.update(chunk)
    return h.hexdigest()


def canonical(value):
    # Swift JSONEncoder escapes slashes by default.
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).replace('/', '\\/').encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--content', type=Path, required=True)
    parser.add_argument('--native-build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.content = args.content.resolve(); args.native_build = args.native_build.resolve()
    build = json.loads((args.native_build/'receipt.json').read_bytes())
    if build['status'] != 'NATIVE_GAME_HOST_COMPILED_AND_LINKED_FOR_ARM64_IOS_NOT_DEPLOYED':
        raise ValueError('Verified prelinked native runtime required')
    if sha(build['archive']) != build['archiveSHA256']:
        raise ValueError('Native runtime archive changed')
    for name, digest in build['sourceSHA256'].items():
        if sha(ROOT/name) != digest: raise ValueError('Native host source changed')
    for name, size, digest in CONTENT:
        original = args.content/Path(name).name
        if original.is_symlink() or original.stat().st_size != size or sha(original) != digest:
            raise ValueError('Original title content changed: '+name)
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    upload = out/'LibreQuake'; (upload/'id1').mkdir(parents=True)
    source = ROOT/'ThirdParty/downloads/jsnow-phase0-tyrquake/tyrquake-67db338ff4d27fdbcead61d4e54938d758ae62cb'
    notices = [source/'LICENSE.txt', ROOT/'ThirdParty/NOTICES.md']
    notices += sorted(p for p in (args.content/'docs').rglob('*') if p.is_file() and
                      'branding' not in p.relative_to(args.content/'docs').parts)
    if not any(p.name == 'README-IMPORTANT-LICENCE-INFO' for p in notices):
        raise ValueError('Original title license notices required')
    license_bytes = b'JSNOW native LibreQuake package. Original asset/game/source notices follow.\n'
    for path in notices:
        if path.is_symlink(): raise ValueError('Unexpected notice link')
        license_bytes += ('\n\n===== '+str(path.relative_to(ROOT))+' =====\n').encode()+path.read_bytes()+b'\n'
    if len(license_bytes) > 2_097_152: raise ValueError('Notice bound exceeded')
    (upload/'LICENSES.txt').write_bytes(license_bytes)
    files = [dict(path=n, size=s, sha256=h) for n, s, h in CONTENT]
    files.append(dict(path='LICENSES.txt', size=len(license_bytes), sha256=sha(upload/'LICENSES.txt')))
    manifest = dict(schema='jsnow.prepared-title/1', title='librequake-full-0.09-beta',
                    runtime='jsnow-librequake-native-v1', target='ios-arm64-native-v1',
                    programSHA256='edf885511f739ed0c7948762de4864fe9a429fe0f812dbd0082d5dcd5b4ab78b', files=files)
    (upload/'jsnow-prepared-title-v1.json').write_bytes(canonical(manifest))
    for name, size, digest in CONTENT:
        subprocess.run(['cp', '-c', str(args.content/Path(name).name), str(upload/name)], check=True)
        if (upload/name).stat().st_size != size or sha(upload/name) != digest: raise ValueError('Staged content changed')
    tracked = [Path(__file__).resolve(), ROOT/'CloudGaming/gameStream/HallowPreparedTitle.swift', *notices]
    receipt = dict(status='VERIFIED_NATIVE_TITLE_DATA_STAGED_NOT_UPLOADED', recordedUTC=datetime.now(timezone.utc).isoformat(),
                   uploadFolder=str(upload), manifest=manifest,
                   filesSHA256={str(p.relative_to(upload)):sha(p) for p in upload.rglob('*') if p.is_file()},
                   sourcesSHA256={str(p.relative_to(ROOT)):sha(p) for p in tracked},
                   nativeArchiveSHA256=build['archiveSHA256'], nativeBuildReceiptSHA256=sha(args.native_build/'receipt.json'),
                   telegramContacted=False, phoneUsed=False, runtimeCodeDownloaded=False,
                   phase0Complete=False, aaaGameplayQualified=False)
    (out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps(dict(status=receipt['status'], uploadFolder=str(upload))))


if __name__ == '__main__': main()

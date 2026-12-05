#!/usr/bin/env python3
"""Inventory prior prepared/captured coverage without compiling or running GTA.

This is a duplicate-work audit, not a qualification of every historical package.
Large manifests are searched read-only for the selected exact operation keys;
the inspected nodes, file identities and window-file hashes are retained.
"""
import argparse
import hashlib
import json
import mmap
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
TARGET = 0x13a8e68
EXPECTED = bytes.fromhex('4883610c00c3')


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def identity(path):
    s = path.stat()
    return dict(size=s.st_size, mtimeNS=s.st_mtime_ns, inode=s.st_ino)


def operation(mapped, rva):
    key = ('"' + str(rva) + '": {').encode()
    i = mapped.find(key)
    if i < 0:
        return None
    start = i + len(key) - 1
    # An operation is small. Reject instead of silently truncating a large node.
    obj, end = json.JSONDecoder().raw_decode(mapped[start:start + 16384].decode())
    assert end < 16384
    assert mapped.find(key, start + end) < 0, 'Ambiguous operation key'
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    assert not out.exists(), 'Use a fresh audit file'
    started = time.time()
    manifests = []
    for path in sorted(BASE.glob('*/prepared/manifest.json')):
        before = identity(path)
        if before['size'] == 0:
            manifests.append(dict(path=str(path.relative_to(ROOT)), identity=before,
                                  first=None, ret=None,
                                  exactCurrentGuardedBodySupported=False,
                                  skippedReason='EMPTY_INCOMPLETE_MANIFEST'))
            continue
        with path.open('rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
            first = operation(mapped, TARGET)
            ret = operation(mapped, TARGET + 5)
        assert before == identity(path), str(path)
        supported = bool(first and first.get('control') != 'unsupported'
                         and first.get('bytes') == EXPECTED[:5].hex()
                         and first.get('guardExpectedBytes') == EXPECTED[:5].hex()
                         and ret and ret.get('control') == 'return'
                         and ret.get('bytes') == EXPECTED[5:].hex())
        manifests.append(dict(path=str(path.relative_to(ROOT)), identity=before,
                              first=first, ret=ret,
                              exactCurrentGuardedBodySupported=supported))
    window_sets = []
    for path in sorted(BASE.glob('*/execution-windows.json')):
        before = identity(path)
        windows = json.loads(path.read_text())
        assert isinstance(windows, list), str(path)
        matches = []
        for w in windows:
            assert isinstance(w, dict) and 'hex' in w, str(path)
            start = w.get('rva', w.get('address'))
            assert start is not None, str(path)
            if isinstance(start, str):
                start = int(start, 0)
            if 'rva' not in w:
                assert start >= 0x140000000, str(path)
                start -= 0x140000000
            raw = bytes.fromhex(w['hex'])
            if start <= TARGET and TARGET + len(EXPECTED) <= start + len(raw):
                body = raw[TARGET - start:TARGET - start + len(EXPECTED)]
                matches.append(dict(rva=start, bytes=len(raw),
                                    windowSHA256=hashlib.sha256(raw).hexdigest(),
                                    selectedHex=body.hex(), exact=body == EXPECTED))
        digest = sha(path)
        assert before == identity(path), str(path)
        window_sets.append(dict(path=str(path.relative_to(ROOT)), identity=before,
                                sha256=digest, matches=matches))
    report = dict(
        schema='jsnow.existing-selected-coverage-audit/1',
        status='EXISTING_PREPARED_AND_CAPTURED_SELECTED_BODY_INVENTORIED_NOT_GAMEPLAY',
        sourceSHA256=sha(Path(__file__).resolve()),
        startedEpoch=started, finishedEpoch=time.time(),
        targetAddress=hex(0x140000000 + TARGET), targetRVA=hex(TARGET),
        exactBodyHex=EXPECTED.hex(),
        manifestsScanned=len(manifests), windowSetsScanned=len(window_sets),
        matchingSupportedPreparations=[m['path'] for m in manifests
                                       if m['exactCurrentGuardedBodySupported']],
        matchingCapturedWindowSets=[w['path'] for w in window_sets
                                    if any(m['exact'] for m in w['matches'])],
        inventoryNotWholePackageQualification=True,
        manifestWholeFileHashesClaimed=False,
        guestExecuted=False, compilerInvoked=False, runtimeChanged=False,
        phoneUsed=False, gameFrameProduced=False,
        manifests=manifests, windowSets=window_sets)
    out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k:v for k,v in report.items()
                      if k not in ('manifests', 'windowSets')}, indent=2))


if __name__ == '__main__':
    main()

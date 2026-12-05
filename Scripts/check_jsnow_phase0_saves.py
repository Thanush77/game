#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise legacy and rejected save comments in the actual native game core."""
import argparse
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from run_jsnow_phase0_mac import ASSETS, ROOT, Snapshot


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def child(args):
    out = args.output.resolve()
    lib = C.CDLL(str(args.title_run.resolve()/'libjsnow_title.dylib'))
    lib.jn_title_open.argtypes = [C.c_char_p, C.c_char_p, C.c_uint]
    lib.jn_title_command.argtypes = [C.c_char_p]
    lib.jn_title_step.argtypes = [C.c_uint16, C.c_int16, C.c_int16, C.c_int16, C.c_int16]
    lib.jn_title_snapshot.argtypes = [C.POINTER(Snapshot)]
    lib.jn_title_error.restype = C.c_char_p
    checks = []
    # The pinned core deliberately makes Sys_Printf a no-op. Diagnostics live
    # in its bounded on-screen console, not stderr. Read the actual retained
    # console buffer using console.h's verified ABI, without modifying it.
    class Console(C.Structure):
        _fields_ = [('text', C.c_void_p), ('current', C.c_int), ('x', C.c_int), ('display', C.c_int)]

    def console_text():
        console = C.POINTER(Console).in_dll(lib, 'con').contents
        if not console.text:
            raise ValueError('Original engine console missing')
        return bytes(c & 127 for c in C.string_at(console.text, 16384)).decode('ascii')
    saved = json.loads((args.title_run/'gameplay-baseline.json').read_text())
    expected = next(s for s in saved['snapshots'] if s['label'] == 'saved')

    def check(code):
        if code != 0:
            raise ValueError((lib.jn_title_error() or b'Native title error').decode())

    def advance(n):
        for _ in range(n):
            check(lib.jn_title_step(0, 0, 0, 0, 0))

    def snapshot():
        value = Snapshot()
        check(lib.jn_title_snapshot(C.byref(value)))
        return value

    saves = out/'saves'
    directory = saves/'id1'
    directory.mkdir(parents=True)
    original = (args.title_run/'saves'/saved['savePath']).read_bytes()
    lines = original.splitlines(keepends=True)
    if len(lines) < 20 or sha(args.title_run/'saves'/saved['savePath']) != saved['saveSHA256']:
        raise ValueError('Verified original engine save required')
    (directory/'legacy.sav').write_bytes(lines[0]+b'An old comment with several spaces\n'+b''.join(lines[2:]))
    (directory/'long_comment.sav').write_bytes(lines[0]+b'x'*32768+b'\n'+b''.join(lines[2:]))
    (directory/'missing_newline.sav').write_bytes(lines[0]+b'An incomplete comment')
    check(lib.jn_title_open(os.fsencode(args.content.resolve()/'pak0.pak'), os.fsencode(saves), 120))
    check(lib.jn_title_command(b'stopdemo\nmap start'))
    advance(180)
    check(lib.jn_title_command(b'load legacy'))
    advance(8)
    restored = snapshot()
    if (restored.map.decode() != expected['map'] or not restored.active or restored.connected != 4 or
            sum((a-b)**2 for a,b in zip(restored.origin, expected['origin']))**0.5 > 3):
        raise ValueError('Legacy spaced comment did not restore the original game state')
    checks.append('legacy spaced comment restores actual map and player state')
    for name in ('long_comment', 'missing_newline'):
        before = snapshot()
        before_diagnostics = console_text().count('Malformed save comment line')
        check(lib.jn_title_command(('load '+name).encode()))
        advance(1)
        after = snapshot()
        console = console_text()
        (out/(name+'-console.txt')).write_text(console)
        if console.count('Malformed save comment line') != before_diagnostics + 1:
            raise ValueError('Explicit on-screen save rejection missing: '+name)
        if (before.map != after.map or not after.active or after.connected != 4 or
                after.server_time < before.server_time or after.server_time-before.server_time > .1 or
                sum((a-b)**2 for a,b in zip(before.origin, after.origin))**0.5 > 3):
            raise ValueError('Rejected save altered the running map: '+name)
        checks.append(name+' leaves current game active without loading corrupt state')
    if original != (args.title_run/'saves'/saved['savePath']).read_bytes():
        raise ValueError('Source save changed')
    check(lib.jn_title_close())
    (out/'observations.json').write_text(json.dumps({'checks': checks, 'map': restored.map.decode(),
                                                  'restoredOrigin': list(restored.origin)}, indent=2)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('title-run', 'content', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--child', action='store_true')
    args = parser.parse_args()
    if args.child:
        child(args)
        return
    run = args.title_run.resolve()
    proof = json.loads((run/'receipt.json').read_text())
    if not proof.get('gameExecuted') or proof['librarySHA256'] != sha(run/'libjsnow_title.dylib'):
        raise ValueError('Verified actual native title run required')
    for name, digest in proof['sourceSHA256'].items():
        if sha(ROOT/name) != digest:
            raise ValueError('Title host source changed')
    for name, digest in ASSETS.items():
        if sha(args.content/name) != digest:
            raise ValueError('Original content changed')
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, str(Path(__file__).resolve()), '--child', '--title-run', str(run),
               '--content', str(args.content.resolve()), '--output', str(out)]
    with (out/'run.stdout').open('w') as stdout, (out/'run.stderr').open('w') as stderr:
        subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=30, check=True)
    observations = json.loads((out/'observations.json').read_text())
    receipt = {'status': 'ACTUAL_NATIVE_GAME_LEGACY_AND_REJECTED_SAVE_COMMENTS_VERIFIED',
               'command': command, **observations, 'phoneUsed': False, 'fps120Qualified': False,
               'titleRunReceiptSHA256': sha(run/'receipt.json'),
               'diagnosticsSource': 'Actual bounded game console; upstream Sys_Printf is intentionally empty',
               'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in
                               [Path(__file__).resolve(), ROOT/'Scripts/run_jsnow_phase0_mac.py']}}
    (out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({'status': receipt['status'], 'checks': len(observations['checks'])}))


if __name__ == '__main__':
    main()

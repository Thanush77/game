#!/usr/bin/env python3
"""Run shared-world save checks, without device access or Telegram credentials.

Serial build only. Claim the repository build lane before invoking this runner.
All generated inputs, logs and outputs belong to the supplied fresh directory.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    out = args.output.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    os.umask(0o077)
    records = []
    def run(name, command):
        log = out / (name + '.log')
        with log.open('w') as f:
            result = subprocess.run(list(map(str, command)), cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=300)
        records.append(dict(name=name, command=list(map(str, command)), exitCode=result.returncode,
                            log=str(log), logSHA256=hashlib.sha256(log.read_bytes()).hexdigest()))
        print(f'{name}: exit {result.returncode}', flush=True)
        if result.returncode:
            print(log.read_text(errors='replace')[-5000:]); raise RuntimeError(name + ' failed')
        print(log.read_text(errors='replace')[-1200:], end='', flush=True)
    try:
        source = ROOT / 'Experiments/JSNOWCells/Sources'
        sim = ROOT / 'Experiments/ProvingGround/sim'
        combined = out / 'combined.cpp'
        combined.write_bytes((sim/'pg_sim.cpp').read_bytes()+b'\n'+(sim/'ow_sim.cpp').read_bytes())
        flags = ['clang++','-std=c++17','-O1','-g','-ffp-contract=off','-fsanitize=address,undefined','-fno-omit-frame-pointer','-I'+str(sim)]
        run('native-build',flags+[combined,ROOT/'Tests/OWCheckpointTests.cpp','-o',out/'checkpoint-tests'])
        run('native-run',[out/'checkpoint-tests',out/'state.ows'])
        run('manual-build',flags+[combined,ROOT/'Tests/OWManualInputTests.cpp','-o',out/'manual-tests'])
        run('manual-run',[out/'manual-tests'])
        part = (source/'Surface.swift').read_text().split('struct SaveGame: Codable {',1)[1].split('// MARK: - MetalFX:',1)[0]
        part = 'struct SaveGame: Codable {'+part
        folder = 'static var folder: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("saves", isDirectory: true) }'
        assert part.count(folder)==1
        part = part.replace(folder,'static var folder: URL { URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true) }')
        checks = (ROOT/'Tests/HallowSaveStoreChecks.swift').read_text().replace('// INSERT_SAVE_STORE_SOURCE',part)
        (out/'SaveChecks.swift').write_text(checks)
        run('save-build',['xcrun','swiftc',out/'SaveChecks.swift','-o',out/'save-tests'])
        store=out/'saves';store.mkdir(mode=0o700)
        run('save-run',[out/'save-tests',store,out/'state.ows'])
        app=(source/'App.swift').read_text()
        def section(start,end):
            return app.split(start,1)[1].split(end,1)[0]
        save='    private func saveFree'+section('    private func saveFree','    /// Walking in a surface-light level:')
        exit_method='    func exit()'+section('    func exit()','    func attach(')
        callback='    private var freeSaveCallbacks:'+section('    private var freeSaveCallbacks:','\n')
        session=(ROOT/'Tests/HallowSaveSessionChecks.swift').read_text().replace('// INSERT_SAVE_STORE_SOURCE',part).replace('// INSERT_SAVE_FREE_METHOD',save.replace('private func saveFree','func saveFree')).replace('// INSERT_EXIT_METHOD',exit_method).replace('    // INSERT_CALLBACK_TYPE',callback)
        (out/'SessionChecks.swift').write_text(session)
        run('session-build',['xcrun','swiftc',out/'SessionChecks.swift','-o',out/'session-tests'])
        session_store=out/'session-saves';session_store.mkdir(mode=0o700)
        run('session-run',[out/'session-tests',session_store,out/'state.ows'])
        # Actual native simulation and production Swift owner queue, on Mac.
        run('queue-native-build',['clang++','-std=c++17','-O1','-ffp-contract=off','-I'+str(sim),'-c',combined,'-o',out/'rules.o'])
        part=(source/'OpenWorld.swift').read_text().split('/// The day and the weather',1)[0]
        (out/'QueueChecks.swift').write_text((ROOT/'Tests/HallowWorldQueueChecks.swift').read_text().replace('// INSERT_OPEN_WORLD_SOURCE',part))
        run('queue-build',['xcrun','swiftc','-import-objc-header',sim/'pg_sim.h',out/'QueueChecks.swift',out/'rules.o','-Xlinker','-lc++','-o',out/'queue-tests'])
        fixture=out/'queue-fixture';fixture.mkdir(mode=0o700)
        tri=[-4000,-4000,0,4000,-4000,0,4000,4000,0,-4000,-4000,0,4000,4000,0,-4000,4000,0]
        road=[-1000,-1000,0,0,-1000,0,1000,-1000,0,1000,0,0,1000,1000,0,0,1000,0,-1000,1000,0,-1000,0,0]
        (fixture/'mesh.bin').write_bytes(struct.pack('<18f',*tri))
        scalars=[-4000,-4000,200,-10000,0,0,0,2000,2000,-1000,-1000,0,0,0]
        (fixture/'openworld.rules').write_bytes(b'OWR1'+struct.pack('<8i',2,41,41,0,0,8,0,7)+struct.pack('<'+str(14+18+41*41+24)+'f',*(scalars+tri+[0]*(41*41)+road)))
        (fixture/'extras.json').write_text('{"sunTravels":[0.52,0.42,-0.74]}')
        run('queue-run',[out/'queue-tests',fixture])
        status='PASS'
    except (Exception, KeyboardInterrupt) as exc:
        status='FAILED';print(str(exc),file=sys.stderr)
    sources=['Experiments/ProvingGround/sim/ow_sim.cpp','Experiments/ProvingGround/sim/pg_sim.h',
             'Experiments/JSNOWCells/Sources/OpenWorld.swift','Experiments/JSNOWCells/Sources/Surface.swift',
             'Experiments/JSNOWCells/Sources/App.swift','Experiments/JSNOWCells/assemble_sources.py',
             'Tests/OWCheckpointTests.cpp','Tests/HallowSaveStoreChecks.swift','Tests/HallowWorldQueueChecks.swift','Tests/HallowSaveSessionChecks.swift',
             'Tests/run_hallow_world_checkpoint_checks.py']
    (out/'result.json').write_text(json.dumps(dict(status=status,checks=records,sourceSHA256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in sources},
            originalGTAGameplay=False,phoneRun=False,performanceQualified=False),indent=2)+'\n')
    return 0 if status=='PASS' else 1

if __name__=='__main__':
    raise SystemExit(main())

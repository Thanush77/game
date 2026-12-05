#!/usr/bin/env python3
"""Sequential native correctness/ARM64 compilation checks, not phone performance."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PRIOR = ROOT / 'Reports/local/jsnow-world-20261108/input-worker-v2'
SOURCES = [
    'jsnow/World/SharedWorld.swift', 'jsnow/World/WorldCPUUsage.swift',
    'jsnow/World/WorldInputWorker.swift', 'jsnow/Tests/SharedWorldChecks.swift',
    'jsnow/Tests/WorldReuseChecks.swift', 'jsnow/Tests/WorldInputWorkerChecks.swift',
    'CloudGaming/gameStream/HallowWorldInputBridge.swift',
    'PCGameRuntime/Core/Input/XInputState.swift', 'PCGameRuntime/Core/Input/GTAKeyboardControls.swift',
    'PCGameRuntime/App/ControllerMonitor.swift', 'PCGameRuntime/App/TouchControllerOverlay.swift',
    'Scripts/check_jsnow_pure_reuse.py',
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    receipt = {'status': 'INCOMPLETE', 'commands': [], 'sources': {}, 'checks': {},
               'phoneUsed': False, 'telegramUsed': False, 'gameFilesRead': False,
               'gameplayQualified': False, 'fps120Qualified': False,
               'phone10PercentQualified': False, 'fiveHourHeatQualified': False}
    pipeline = ROOT / 'Reports/local/wine-pipeline.log'
    lane = False

    def run(label, command, timeout=180):
        command = list(map(str, command))
        receipt['commands'].append({'label': label, 'command': command})
        with (out / (label + '.stdout')).open('wb') as stdout, (out / (label + '.stderr')).open('wb') as stderr:
            process = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=timeout)
        if process.returncode:
            raise RuntimeError(f'{label} failed with exit {process.returncode}; see retained logs')
        return (out / (label + '.stdout')).read_bytes()

    try:
        active = subprocess.run(['ps', '-axo', 'pid=,comm='], capture_output=True, text=True, check=True)
        builders = {'xcodebuild', 'swiftc', 'swift-frontend', 'clang', 'clang++', 'make', 'gmake', 'cmake', 'ninja', 'llc'}
        conflicts = [line.strip() for line in active.stdout.splitlines()
                     if len(line.split(None, 1)) == 2 and Path(line.split(None, 1)[1]).name in builders]
        if conflicts:
            raise RuntimeError('Build lane occupied: ' + repr(conflicts))
        receipt['pipelineBefore'] = pipeline.read_text().splitlines()[-8:]
        with pipeline.open('a') as log:
            log.write(f'\nJSNOW PURE REUSE sole sequential lane {out.name}; Swift -j1 correctness and ARM64 compilation\n')
        lane = True
        for relative in SOURCES:
            data = (ROOT / relative).read_bytes()
            target = out / 'sources' / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            receipt['sources'][relative] = {'sha256': digest(data), 'snapshot': str(target.relative_to(out))}
        frozen = out / 'sources'
        common = ['xcrun', 'swiftc', '-swift-version', '5', '-warnings-as-errors', '-Onone', '-g', '-sanitize=address', '-j', '1']
        shared = frozen / 'jsnow/World/SharedWorld.swift'
        run('reuse-build', common + [shared, frozen / 'jsnow/Tests/WorldReuseChecks.swift', '-o', out / 'reuse-checks'])
        receipt['checks']['reuse'] = json.loads(run('reuse-checks', [out / 'reuse-checks']))

        # Reuse the sealed earlier compilation recipes, with every source frozen
        # into this fresh output. Do not reuse its previously built binaries.
        (out / 'macos-core').mkdir()
        (out / 'ios-core').mkdir()
        sdk = run('ios-sdk', ['xcrun', '--sdk', 'iphoneos', '--show-sdk-path']).decode().strip()
        recipes = json.loads((PRIOR / 'commands.json').read_text())
        required = ['runtime-core-mac', 'worker-mac-build', 'shared-world-regression-build',
                    'runtime-core-ios', 'actual-input-ios-enabled']
        selected = {row['label']: row['command'] for row in recipes if row['label'] in required}
        if set(selected) != set(required):
            raise RuntimeError('Missing required prior compile recipe')
        for label in required:
            command = [str(frozen / item) if item in SOURCES else item.replace(str(PRIOR), str(out))
                       for item in selected[label]]
            if command[:2] != ['xcrun', 'swiftc']:
                raise RuntimeError('Unexpected compiler recipe')
            if '-sdk' in command:
                command[command.index('-sdk') + 1] = sdk
            run(label, command)
            if label == 'worker-mac-build':
                receipt['checks']['worker'] = json.loads(run('worker-checks', [out / 'world-input-checks']))
            elif label == 'shared-world-regression-build':
                receipt['checks']['existing'] = json.loads(run('existing-checks', [out / 'shared-world-regression-checks']))

        # Independently compare a legacy-format checkpoint with the sealed prior
        # implementation. Pure declarations must not change ordinary-module saves.
        old_receipt = json.loads((PRIOR / 'receipt.json').read_text())
        record = old_receipt['sources']['jsnow/World/SharedWorld.swift']
        old_bytes = (PRIOR / record['snapshot']).read_bytes()
        if digest(old_bytes) != record['sha256']:
            raise RuntimeError('Prior source snapshot hash mismatch')
        legacy = out / 'legacy-SharedWorld.swift'
        legacy.write_bytes(old_bytes)
        fixture = out / 'LegacyCheckpoint.swift'
        fixture.write_text('''import Foundation
@main struct LegacyCheckpoint {
    static func main() throws {
        let module = WorldModule(identifier: "ordinary", reads: ["value"], writes: ["value"], after: []) { state, _ in
            WorldProposal(writes: ["value": .integer(try state.integer("value") + 1)])
        }
        let world = try SharedWorld(schema: ["value": "i64"], initial: ["value": .integer(4)],
            modules: [module], programHash: String(repeating: "d", count: 64))
        _ = try world.step(WorldInput(sequence: 1, controls: [:]))
        FileHandle.standardOutput.write(try world.checkpoint())
    }
}
''')
        for label, source in [('legacy', legacy), ('current', shared)]:
            run(label + '-build', common + [source, fixture, '-o', out / (label + '-checkpoint')])
            run(label + '-checkpoint', [out / (label + '-checkpoint')])
        if (out / 'legacy-checkpoint.stdout').read_bytes() != (out / 'current-checkpoint.stdout').read_bytes():
            raise RuntimeError('Legacy checkpoint compatibility changed')
        receipt['legacyCheckpointBytesEqual'] = True
        receipt['iosObject'] = run('ios-object', ['file', out / 'actual-input-enabled-arm64.o']).decode().strip()
        receipt['sourcesMatchCurrent'] = all(digest((ROOT / name).read_bytes()) == record['sha256']
                                             for name, record in receipt['sources'].items())
        if not receipt['sourcesMatchCurrent']:
            raise RuntimeError('Sources changed during verification')
        receipt['status'] = 'PURE_REUSE_CORRECTNESS_AND_ARM64_INPUT_COMPILE_NOT_GAMEPLAY_OR_PHONE_BUDGET'
    except Exception as error:
        receipt['error'] = str(error)
        raise
    finally:
        receipt['artifactsSHA256'] = {str(path.relative_to(out)): digest(path.read_bytes())
                                      for path in out.rglob('*') if path.is_file() and path.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
        if lane:
            with pipeline.open('a') as log:
                log.write(f"JSNOW PURE REUSE DONE {receipt['status']} {out.name}; lane released\n")
        print(json.dumps({'status': receipt['status'], 'receipt': str(out / 'receipt.json')}))


if __name__ == '__main__':
    main()

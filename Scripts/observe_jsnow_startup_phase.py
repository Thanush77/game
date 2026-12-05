#!/usr/bin/env python3
"""Observe the first actual original image rewrite, using the sealed v16 host.

Same instruction/time bounds, original startup from entry, and unmodified runtime.
Only the diagnostic stop and read-only watch addresses differ. Not a new build,
checkpoint restore, complete processing phase, phone deployment or gameplay.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import struct
import subprocess
import time

from analyze_jsnow_startup_phase import round_model, sha

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation', type=Path, required=True)
    parser.add_argument('--analysis', type=Path, required=True)
    parser.add_argument('--fixtures', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    folder = args.observation.resolve()
    old = json.loads((folder / 'receipt.json').read_text())
    analysis = json.loads(args.analysis.read_text())
    fixtures = json.loads(args.fixtures.read_text())
    if old['status'] != 'ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED' or old.get('failure'):
        raise ValueError('Completed original baseline required')
    if analysis['status'] != 'RECORDED_POST_SCAN_FRAME_MATCHES_BOUNDED_ORIGINAL_PROCESSING_MODEL_NOT_GAMEPLAY':
        raise ValueError('Qualified phase analysis required')
    if fixtures['status'] != 'ORIGINAL_POST_SCAN_FUNCTIONS_MATCH_MODELS_AND_NATIVE_WITH_ACCESS_REJECTIONS_NOT_GAMEPLAY':
        raise ValueError('Qualified original-function fixture evidence required')
    if any(r['observationReceiptSHA256'] != sha(folder / 'receipt.json') for r in [analysis, fixtures]):
        raise ValueError('Evidence baseline differs')
    for name, digest in fixtures['artifactSHA256'].items():
        if sha(args.fixtures.parent / name) != digest:
            raise ValueError('Fixture artifact changed')
    host = folder / 'owned-startup'
    if sha(host) != old['hostSHA256'] or sha(folder / 'prepared/manifest.json') != old['manifestSHA256']:
        raise ValueError('Observed host/preparation changed')
    manifest = json.loads((folder / 'prepared/manifest.json').read_text())
    for name, digest in {**manifest['translationUnits'], **manifest['binaryAssets']}.items():
        if sha(folder / 'prepared' / name) != digest:
            raise ValueError('Prepared artifact changed')
    for name, digest in old['sourceSHA256'].items():
        if sha(folder / 'sources' / name) != digest or sha(ROOT / name) != digest:
            raise ValueError('Original observation sources changed: ' + name)
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Sole native lane occupied')
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    sources = ['Scripts/observe_jsnow_startup_phase.py', 'Scripts/analyze_jsnow_startup_phase.py']
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
        'sourceSHA256': {n: sha(ROOT / n) for n in sources},
        'baselineReceiptSHA256': sha(folder / 'receipt.json'), 'analysisSHA256': sha(args.analysis),
        'fixturesReceiptSHA256': sha(args.fixtures), 'hostSHA256': sha(host), 'gameSHA256': old['gameSHA256'],
        'baselineHost': str(host.relative_to(ROOT)), 'sameRuntimeAndCompiler': True,
        'freshBuild': False, 'originalStartupFromEntry': True, 'guestCheckpointRestored': False,
        'instructionCeiling': 1600000000, 'outerDeadlineSeconds': 600, 'internalDeadlineSeconds': 585,
        'targetRVA': '0x3761ced', 'watchRVA': '0x1000', 'postTargetInstructionAllowance': 0,
        'startupAdvancedBeyondV16': False, 'startupComplete': False, 'graphicsInitialized': False,
        'gameplayQualified': False, 'phoneUsed': False, 'fpsQualified': False, 'longSessionHeatQualified': False}
    for n in sources:
        target = out / 'sources' / n
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / n).read_bytes())
    for source, name in [(folder / 'receipt.json', 'baseline-receipt.json'), (args.analysis, 'phase-analysis.json'),
                         (args.fixtures, 'fixture-receipt.json')]:
        (out / name).write_bytes(source.read_bytes())
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW ACTUAL FIRST REWRITE sole native lane ' + out.name + '\n')
    command = [str(host), 'GTA5.exe', '1600000000', str(0x1000), str(0x3761ced), '585', '0']
    proof['command'] = command
    try:
        started = time.monotonic()
        with (out / 'startup.log').open('w') as stdout, (out / 'startup-progress.log').open('w') as stderr:
            completed = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=600)
        proof['elapsedSeconds'] = time.monotonic() - started
        completed.check_returncode()
        result = json.loads((out / 'startup.log').read_text())
        proof['result'] = result
        if result['interpreterInstructions'] or result['apiTraceTruncated'] or result['apiTrace'] != old['result']['apiTrace']:
            raise ValueError('API/instruction scope differs')
        def without_watch(sample):
            return {**sample, 'imageProbes': sample['imageProbes'][:7]}
        if [without_watch(s) for s in result['sliceSamples'][:8]] != [without_watch(s) for s in old['result']['sliceSamples'][:8]]:
            raise ValueError('Initial recorded states changed')
        if result['observationWallLimitReached'] or not result['observationTargetReached'] or result['resumeAddress'] != '0x143761ced':
            raise ValueError('First writer return was not reached within existing bounds')
        if result['status'] != 5 or result['nativeInstructions'] > 1600000000:
            raise ValueError('Unexpected execution boundary')
        image = (folder / 'prepared/PreparedImage.bin').read_bytes()
        key = struct.unpack_from('<4I', image, 0x369d801)
        left, right = struct.unpack_from('<2I', image, 0x3bd5830)
        accumulator = 0
        for _ in range(64):
            left, right, accumulator = round_model(left, right, accumulator, key)
        expected = bytes(a ^ b for a, b in zip(image[0x1000:0x1008], struct.pack('<2I', left, right)))
        watch = result['sliceSamples'][-1]['imageProbes'][7]
        if not watch['readable'] or watch['address'] != '0x140001000':
            raise ValueError('Actual first-write bytes not captured')
        actual = bytes.fromhex(watch['hex'])
        if actual != expected + image[0x1008:0x1020] or actual[:8] == image[0x1000:0x1008]:
            raise ValueError('Actual original write does not match separate model')
        proof['firstRewrite'] = {'address': watch['address'], 'bytes': 8,
            'original': image[0x1000:0x1008].hex(), 'actual': actual[:8].hex(),
            'separateModel': expected.hex(), 'next24BytesUnchanged': True,
            'originalWriterReturned': True, 'newlyWrittenBytesExecuted': False}
        if sha(host) != proof['hostSHA256'] or any(sha(ROOT / n) != h for n, h in old['sourceSHA256'].items()):
            raise ValueError('Original host/source changed during observation')
        proof['status'] = 'ACTUAL_ORIGINAL_FIRST_IMAGE_REWRITE_MATCHES_QUALIFIED_MODEL_NOT_GAMEPLAY'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        proof['logsSHA256'] = {n: sha(out / n) for n in ['startup.log', 'startup-progress.log'] if (out / n).exists()}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW ACTUAL FIRST REWRITE DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({k: proof[k] for k in ['status', 'elapsedSeconds', 'firstRewrite']}))


if __name__ == '__main__':
    main()

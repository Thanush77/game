#!/usr/bin/env python3
"""Compare a small actual re-entry window with an independent unsigned model."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--observation', type=Path, required=True)
    p.add_argument('--reentry', type=Path, required=True)
    p.add_argument('--fixtures', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--window-bytes', type=int, default=64,
        help='Bounded diagnostic view, 32..4096 bytes; uncaptured bytes remain model candidates')
    p.add_argument('--target-rva', type=lambda v: int(v, 0), default=0x382abbb,
        help='Candidate code RVA; the separately captured re-entry bytes remain the anchor')
    a = p.parse_args()
    if not 32 <= a.window_bytes <= 4096:
        p.error('--window-bytes must be between 32 and 4096')
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    if any(Path(s.strip()).name in busy for s in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Sole build/execution lane occupied')
    prior = json.loads((a.observation / 'receipt.json').read_text())
    actual = json.loads(a.reentry.read_text())
    fixtures = json.loads(a.fixtures.read_text())
    if actual.get('failure') or actual['status'] != 'ACTUAL_ORIGINAL_NATIVE_REWRITE_REACHED_CHANGED_CODE_GUARD_NOT_GAMEPLAY':
        raise ValueError('Actual complete original native re-entry evidence required')
    if actual['observationReceiptSHA256'] != sha(a.observation / 'receipt.json') or actual['gameSHA256'] != prior['gameSHA256']:
        raise ValueError('Different original input/baseline')
    if fixtures['status'] != 'ORIGINAL_POST_SCAN_FUNCTIONS_MATCH_MODELS_AND_NATIVE_WITH_ACCESS_REJECTIONS_NOT_GAMEPLAY':
        raise ValueError('Qualified original arithmetic fixtures required')
    prepared = a.observation / 'prepared'
    manifest = json.loads((prepared / 'manifest.json').read_text())
    if sha(prepared / 'manifest.json') != prior['manifestSHA256'] or sha(prepared / 'PreparedImage.bin') != manifest['binaryAssets']['PreparedImage.bin']:
        raise ValueError('Original prepared image changed')
    watch = actual['capturedReentry']
    anchor = int(watch['address'], 16) - 0x140000000
    target = a.target_rva
    if not watch['readable'] or watch['bytes'] != 32 or len(bytes.fromhex(watch['hex'])) != 32 or anchor != 0x382abbb:
        raise ValueError('Expected actual code-entry window required')
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['Tests/PreparedStartupRewriteModel.c', 'Scripts/check_jsnow_rewrite_model.py']
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in names},
        'originalObservationReceiptSHA256': sha(a.observation / 'receipt.json'), 'nativeReentryReceiptSHA256': sha(a.reentry),
        'fixtureReceiptSHA256': sha(a.fixtures), 'gameSHA256': prior['gameSHA256'],
        'guestStateInjected': False, 'wholeImageExported': False, 'gameplayQualified': False, 'phoneUsed': False, 'commands': []}
    for name in names:
        copy = out / 'sources' / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes((ROOT / name).read_bytes())
    vectors = [((0, 0, 0, 0), (0, 0), 1), ((0xffffffff,) * 4, (0xffffffff,) * 2, 1),
        ((0x80000000, 0x7fffffff, 1, 0xffffffff), (0x80000000, 0x7fffffff), 1),
        ((0x12345678, 0x9abcdef0, 0xabcdef01, 0x10203040), (0x13579bdf, 0x2468ace0), 1),
        ((1, 2, 3, 4), (0xffffffff, 0), 2), ((0x1234, 0x5678, 0x9abc, 0xdef0), (0xcafebabe, 0xdeadbeef), 355)]
    def array(values):
        return '{' + ','.join('UINT32_C(' + str(v) + ')' for v in values) + '}'
    if target < 0 or target + a.window_bytes > manifest['imageBytes']:
        raise ValueError('Window exceeds original image')
    config = [f'#define IMAGE_BYTES {manifest["imageBytes"]}', f'#define TARGET_RVA {target}', f'#define ANCHOR_RVA {anchor}',
        f'#define WINDOW_BYTES {a.window_bytes}', '#define VECTOR_COUNT 6',
        'typedef struct {uint32_t key[4],seed[2],calls,expected[2];} Vector;', 'static const Vector vectors[]={']
    for (key, seed, calls), case in zip(vectors, fixtures['cases'][:6]):
        raw = bytes.fromhex(case['finalState'])
        expected = [int.from_bytes(raw[i:i+4], 'little') for i in [0, 4]]
        config.append('{' + ','.join([array(key), array(seed), str(calls), array(expected)]) + '},')
    config.append('};')
    (out / 'rewrite-model-config.h').write_text('\n'.join(config) + '\n')
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW REENTRY WINDOW MODEL sole sequential lane ' + out.name + '\n')
    def run(command, name, timeout=60):
        command = list(map(str, command))
        proof['commands'].append(command)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (out / (name + '.log')).write_text(result.stdout + result.stderr)
        result.check_returncode()
        return result.stdout
    try:
        exe = out / 'rewrite-model'
        run(['xcrun', 'clang', '-std=c11', '-O3', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=undefined',
            '-I', out, out / 'sources/Tests/PreparedStartupRewriteModel.c', '-o', exe], 'build')
        proof['result'] = json.loads(run([exe, prepared / 'PreparedImage.bin'], 'model'))
        predicted = bytes.fromhex(proof['result']['modelWindow'])
        if bytes.fromhex(proof['result']['anchorWindow']).hex() != watch['hex']:
            raise ValueError('Actual code-entry bytes do not match separate model')
        proof['actual32BytesMatch'] = True
        proof['actualCapturedAnchorBytes'] = 32
        proof['actualCapturedBytesInTargetWindow'] = 32 if target == anchor else 0
        proof['additionalModelCandidateBytes'] = a.window_bytes - proof['actualCapturedBytesInTargetWindow']
        proof['modelCandidatesAreNotActualExecutionEvidence'] = True
        proof['status'] = 'ACTUAL_NATIVE_REENTRY_WINDOW_MATCHES_INDEPENDENT_RANGE_ARITHMETIC_MODEL_NOT_GAMEPLAY'
        proof['artifactsSHA256'] = {n: sha(out / n) for n in ['rewrite-model-config.h', 'rewrite-model', 'build.log', 'model.log']}
        if any(sha(ROOT / n) != h for n, h in proof['sourceSHA256'].items()):
            raise ValueError('Model sources changed')
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        proof['status'] = 'INCOMPLETE'
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW REENTRY WINDOW MODEL DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({k: proof[k] for k in ['status', 'actual32BytesMatch']}))


if __name__ == '__main__':
    main()

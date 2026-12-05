#!/usr/bin/env python3
"""Qualify exact compiler-bound code versions without changing loaded PE data."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import PE, prepare


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--decoder', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    if any(Path(s.strip()).name in busy for s in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Build/execution lane occupied')
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['jsnow/Compiler/PreparePE.py', 'jsnow/Windows/PreparedPE.c', 'jsnow/Windows/PreparedPE.h',
        'jsnow/Windows/PreparedAddressSpace.h', 'jsnow/Windows/PreparedCallbacks.h',
        'jsnow/Windows/PreparedImageLifecycle.inc','jsnow/Windows/PreparedImageNamespace.inc','jsnow/Windows/PreparedSimpleCallbacks.inc',
        'Tests/Fixtures/JsnowCodeVersion.c', 'Tests/PreparedWin32ServiceChecks.c',
        'Tests/PreparedMemoryProtectionChecks.c', 'Scripts/check_jsnow_code_versions.py',
        'jsnow/Windows/PreparedWin32.c', 'jsnow/Windows/PreparedWin32.h',
        'jsnow/Windows/PreparedGDI.c', 'jsnow/Windows/PreparedGDI.h', 'jsnow/Windows/PreparedText.m']
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in names},
        'decoderSHA256': sha(args.decoder), 'commands': [], 'cases': [], 'phoneUsed': False,
        'gameplayQualified': False, 'originalGameUsed': False, 'runtimeJITAdded': False}
    for name in names:
        target = out / 'sources' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW EXACT CODE VERSIONS sole sequential lane ' + out.name + '\n')
    def run(command, name, timeout=90):
        command = list(map(str, command))
        proof['commands'].append(command)
        r = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (out / (name + '.log')).write_text(r.stdout + r.stderr)
        r.check_returncode()
        return r.stdout
    try:
        flags = ['-std=c11', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-I', ROOT / 'jsnow/Windows']
        services = [ROOT / 'jsnow/Windows' / n for n in ['PreparedPE.c', 'PreparedWin32.c', 'PreparedGDI.c', 'PreparedText.m']]
        frameworks = ['-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread']
        guards = out / 'legacy-guards'
        run(['xcrun', 'clang', *flags, ROOT / 'Tests/PreparedMemoryProtectionChecks.c', services[0], '-o', guards], 'legacy-guards-build')
        proof['legacyGuards'] = json.loads(run([guards], 'legacy-guards'))
        if not proof['legacyGuards']['staleCodeRejected'] or not proof['legacyGuards']['nxEnforced']:
            raise ValueError('Legacy guards changed')
        compiler = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        cases = [('matching', [], 'b809000000', 0), ('matching-rx', ['-DJN_VERSION_RX=1'], 'b809000000', 0),
            ('wrong-memory', ['-DJN_VERSION_WRONG=1'], 'b809000000', 10),
            ('clean-old-memory', ['-DJN_VERSION_UNCHANGED=1'], 'b809000000', 10),
            ('nx', ['-DJN_VERSION_NX=1'], 'b809000000', 3),
            ('wrong-translation', [], 'b808000000', 10), ('legacy-translation', [], None, 10),
            ('incomplete-window', [], 'b8', 9),
            ('uncovered-new-edge', ['-DJN_VERSION_NEW_EDGE=1'], 'e90b000000', 10),
            ('covered-new-edge', ['-DJN_VERSION_NEW_EDGE=1'], 'e90b000000', 0)]
        input_for_rejection = None
        for name, defines, candidate, status in cases:
            pe = out / (name + '.exe')
            run([compiler, '-O0', '-fno-builtin', '-nostdlib', '-Wl,--entry,VersionMain', '-Wl,--subsystem,console',
                '-Wl,--no-insert-timestamp', *defines, ROOT / 'Tests/Fixtures/JsnowCodeVersion.c', '-lkernel32', '-o', pe], name + '-pe')
            original = pe.read_bytes()
            image = PE(original, backend_imports=True)
            matches = [i for i in range(len(image.image)) if image.image[i:i+6] == b'\xb8\x07\0\0\0\xc3']
            if len(matches) != 1:
                raise ValueError('Unambiguous owned function required')
            rva = matches[0]
            windows = [] if candidate is None else [{'rva': rva, 'hex': candidate, 'provenanceSHA256': sha(ROOT / 'Tests/Fixtures/JsnowCodeVersion.c')}]
            if name == 'covered-new-edge':
                windows.append({'rva': rva+16, 'hex': 'b809000000c3', 'provenanceSHA256': sha(ROOT / 'Tests/Fixtures/JsnowCodeVersion.c')})
            folder = out / (name + '-prepared')
            manifest = prepare(pe, args.decoder.resolve(), folder, backend_imports=True, partial=True, execution_windows=windows)
            text = (folder / 'PreparedProgram.c').read_text()
            expected_guard = bool(windows)
            if manifest['preparedInstructionGuardVersion'] != (2 if expected_guard else 1):
                raise ValueError('Guard ABI does not bind code-version feature')
            if expected_guard and 'jn_prepared_instruction_guard_expected(' not in text:
                raise ValueError('Code version missing expected-byte guard')
            if pe.read_bytes() != original or 'const uint8_t jn_prepared_image[]={' not in text:
                raise ValueError('Original PE data changed')
            # Reconstruct the generated initial image declaration, independently
            # of the execution-only window: it must retain original bytes.
            import re
            declaration = re.search(r'const uint8_t jn_prepared_image\[\]=\{(.*?)\};', text, re.S)
            embedded = bytes(int(v) for v in declaration.group(1).split(',') if v.strip())
            if embedded != bytes(image.image):
                raise ValueError('Code candidate was injected into loaded image')
            if name == 'incomplete-window' and not manifest['operations'][rva]['codeWindowBoundary']:
                raise ValueError('Incomplete window did not remain an explicit stop')
            if name == 'uncovered-new-edge' and not manifest['operations'][rva+16].get('codeWindowRequired'):
                raise ValueError('Unknown new edge was decoded as original code')
            binary = out / (name + '-native')
            run(['xcrun', 'clang', *flags, folder / 'PreparedProgram.c', *services,
                 ROOT / 'Tests/PreparedWin32ServiceChecks.c', *frameworks, '-o', binary], name + '-build')
            result = json.loads(run([binary], name + '-run'))
            if result['status'] != status or result['interpreterInstructions'] or result['missingFunction']:
                raise ValueError('Unexpected exact-version result: ' + name + ': ' + str(result))
            if status == 0 and (not result['exited'] or result['exitCode']):
                raise ValueError('Owned changed function did not return its real result')
            if status and result['exited']:
                raise ValueError('Rejected version executed through exit')
            proof['cases'].append({'name': name, 'inputSHA256': sha(pe), 'manifestSHA256': sha(folder / 'manifest.json'),
                'initialImagePreserved': True, **result})
            input_for_rejection = pe
        rejected = 0
        bad = [{'rva': rva, 'hex': '', 'provenanceSHA256': '0' * 64},
               {'rva': rva, 'hex': '90', 'provenanceSHA256': 'x'},
               {'rva': -1, 'hex': '90', 'provenanceSHA256': '0' * 64}]
        for i, window in enumerate(bad):
            try:
                prepare(input_for_rejection, args.decoder.resolve(), out / ('bad-' + str(i)), backend_imports=True, partial=True, execution_windows=[window])
            except ValueError:
                rejected += 1
            else:
                raise ValueError('Malformed code window accepted')
        good = {'rva': rva, 'hex': '90', 'provenanceSHA256': '0' * 64}
        try:
            prepare(input_for_rejection, args.decoder.resolve(), out / 'overlap', backend_imports=True, partial=True, execution_windows=[good, good])
        except ValueError:
            rejected += 1
        else:
            raise ValueError('Overlapping code windows accepted')
        proof['malformedWindowsRejected'] = rejected
        if any(sha(ROOT / n) != digest for n, digest in proof['sourceSHA256'].items()):
            raise ValueError('Code-version sources changed')
        proof['status'] = 'EXACT_CODE_VERSION_EXECUTION_AND_REJECTIONS_VERIFIED_WITH_ORIGINAL_INITIAL_IMAGE_NOT_GAMEPLAY'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        proof['status'] = 'INCOMPLETE'
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW EXACT CODE VERSIONS DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'cases': len(proof['cases']), 'malformedWindowsRejected': proof['malformedWindowsRejected']}))


if __name__ == '__main__':
    main()

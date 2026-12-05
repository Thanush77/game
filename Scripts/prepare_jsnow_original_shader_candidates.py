#!/usr/bin/env python3
"""Compile eligible original GTA programs with the sealed offline iOS compiler.

Private research path with explicit encrypted NG reference. A compiled program
is not a linked game pipeline, rendered scene, visual equivalence or Play grant.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_ng import primary_fingerprints, material_from_owned_executable
from rpf_archive import Archive, verified_source
from rage_fxc import shader_prefix
from shader_baker import library_valid, reflection_valid
from prepare_jsnow_gta_base_assets import recover_binding


def sha(data): return hashlib.sha256(data).hexdigest()
def read(p): return json.loads(Path(p).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('intake', 'originals', 'format-reference', 'ng-reference', 'prefix-proof',
                 'feature-proof', 'compiler', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'ld', 'xcodebuild', 'make', 'cmake', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    files, intake_sha = recover_binding(args.intake)
    prefix = read(args.prefix_proof); features = read(args.feature_proof)
    assert prefix['status'] == 'ACTUAL_GTA_FXC_SHADER_PREFIX_NAMES_SLOTS_AND_DXBC_RANGES_VERIFIED_NOT_TRANSLATED'
    assert prefix['intakeReceiptSHA256'] == intake_sha and features['fxcReceiptSHA256'] == sha(args.prefix_proof.read_bytes())
    assert features['currentWrapperSHA256'] == sha((ROOT / 'jsnow/Bakery/ShaderBake.cpp').read_bytes())
    for n, digest in prefix['sourceSHA256'].items(): assert sha((ROOT / n).read_bytes()) == digest, n
    compiler = args.compiler.resolve(strict=True); built = read(compiler.parent / 'receipt.json')
    assert built['binarySHA256'][compiler.name] == sha(compiler.read_bytes()) and compiler.name == 'shader-bake-ios'
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local'); out.mkdir(parents=True, exist_ok=False); out.chmod(0o700)
    names = ['Scripts/prepare_jsnow_original_shader_candidates.py', 'jsnow/Bakery/ShaderBake.cpp',
             'jsnow/Bakery/rage_fxc.py', 'jsnow/Bakery/rpf_archive.py', 'jsnow/Bakery/rpf_ng.py',
             'jsnow/Bakery/shader_baker.py', 'Scripts/prepare_jsnow_gta_base_assets.py']
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n: sha((ROOT / n).read_bytes()) for n in names},
        intakeReceiptSHA256=intake_sha, prefixReceiptSHA256=sha(args.prefix_proof.read_bytes()),
        featureAnalysisSHA256=sha(args.feature_proof.read_bytes()), compilerReceiptSHA256=sha((compiler.parent / 'receipt.json').read_bytes()),
        compilerSHA256=sha(compiler.read_bytes()), externalEncryptedResearchReferenceUsed=True,
        plaintextMaterialWritten=False, decryptedShaderFilesWritten=True, appBundled=False,
        commercialDistributionQualified=False, commands=[], candidates=[], bindings=[],
        actualGamePipelineLinked=False, graphicsInitialized=False, gameFrameProduced=False,
        gameplayQualified=False, phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    lane.open('a').write('\nJSNOW original GTA shader candidates sole offline LLVM lane ' + out.name + '\n')
    try:
        profile = material_from_owned_executable((args.originals / 'GTA5.exe').read_bytes(),
            'e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7', 31632176, 28626736,
            (args.ng_reference / 'magic.dat').read_bytes(), 'dc35981f822e892ced3aa81d31e7a96927d573ee28f67417592b5afeaf330832',
            primary_fingerprints((args.format_reference / 'GTAKeys.cs').read_bytes()))
        common = next(f for f in files if f['path'] == 'common.rpf'); done = {}
        eligible = features['eligibleForCompilerAttempt']; assert len(eligible) <= 16
        with verified_source(args.intake / 'Source', common) as read_at:
            archive = Archive(read_at, common['bytes'], name='common.rpf', ng_material=profile).inspect()
            for selected in eligible:
                entry = next(e for e in archive.entries if e.path == selected['fxc'])
                data = archive.binary(entry); expected = next(r for r in prefix['originals'] if r['path'] == entry.path)
                assert sha(data) == expected['decodedSHA256']
                program = next(s for s in shader_prefix(data).shaders if (s.stage, s.slot, s.name) ==
                               (selected['stage'], selected['slot'], selected['name']))
                assert sha(program.bytecode) == selected['sha256'] and len(program.bytecode) == selected['bytes']
                report['bindings'].append(dict(selected, archiveSHA256=common['sha256'], fxcSHA256=sha(data),
                                               parentOffset=program.offset, variables=program.variables, buffers=program.buffers))
                if selected['sha256'] in done: continue
                target = out / selected['sha256']; target.mkdir()
                source, library = target / 'source.dxbc', target / 'shader.metallib'
                source.write_bytes(program.bytecode)
                command = [str(compiler), str(source), str(library)]; report['commands'].append(command)
                process = subprocess.run(command, capture_output=True, timeout=120)
                (target / 'compiler.stdout').write_bytes(process.stdout); (target / 'compiler.stderr').write_bytes(process.stderr)
                candidate = dict(programSHA256=selected['sha256'], compilerExit=process.returncode,
                                 originalStage=program.stage, originalModel=program.model,
                                 runtimeBindingQualified=False, visualEquivalenceQualified=False)
                if process.returncode == 0:
                    reflection = json.loads(process.stdout); reflection_valid(reflection)
                    encoded = library.read_bytes(); library_valid(encoded)
                    assert len(encoded) == reflection['bytes'] and reflection['stage'] == program.stage
                    candidate.update(status='ORIGINAL_PROGRAM_COMPILED_TO_IOS_METAL_NOT_RENDERED',
                                     reflection=reflection, outputBytes=len(encoded), outputSHA256=sha(encoded))
                else:
                    assert not library.exists()
                    candidate['status'] = 'ORIGINAL_PROGRAM_REQUIRES_COMPILER_FEATURE_OR_BINDING_RECIPE'
                assert source.read_bytes() == program.bytecode
                done[selected['sha256']] = candidate; report['candidates'].append(candidate)
                print(json.dumps(candidate), flush=True)
        assert recover_binding(args.intake) == (files, intake_sha)
        assert all(sha((ROOT / n).read_bytes()) == h for n, h in report['sourceSHA256'].items())
        report['status'] = ('ACTUAL_ORIGINAL_GTA_IOS_SHADER_CANDIDATES_COMPILED_NOT_GAMEPLAY' if report['candidates'] and
            all(c['compilerExit'] == 0 for c in report['candidates']) else 'ACTUAL_ORIGINAL_GTA_SHADER_COMPILER_BOUNDARIES_RECORDED_NOT_GAMEPLAY')
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p.read_bytes()) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        lane.open('a').write('JSNOW original GTA shader candidates DONE ' + report['status'] + ' lane released\n')
    print(report['status'])


if __name__ == '__main__': main()

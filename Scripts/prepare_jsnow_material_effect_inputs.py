#!/usr/bin/env python3
"""Bind the original draw stages required by recovered grass and sky materials.

No shader substitution, key export, pipeline equivalence or game readiness.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_ng import primary_fingerprints, material_from_owned_executable
from rpf_archive import Archive, verified_source
from rage_fxc_effect import effect_records
from prepare_jsnow_gta_base_assets import recover_binding


def sha(data): return hashlib.sha256(data).hexdigest()
def read(path): return json.loads(Path(path).read_bytes())


def tokens(data):
    """Structural token inventory, not execution or opcode qualification."""
    chunks, opcodes, declarations = [], Counter(), []
    for index in range(struct.unpack_from('<I', data, 28)[0]):
        at = struct.unpack_from('<I', data, 32 + 4 * index)[0]
        kind, length = struct.unpack_from('<4sI', data, at)
        raw = data[at + 8:at + 8 + length]
        chunks.append(dict(kind=kind.decode('ascii'), bytes=length, sha256=sha(raw)))
        if kind not in (b'SHDR', b'SHEX'): continue
        words = struct.unpack('<' + 'I' * (length // 4), raw)
        assert words[1] == len(words)
        pos = 2
        while pos < len(words):
            token = words[pos]
            opcode, size = token & 2047, (token >> 24) & 127
            if opcode == 53:  # CUSTOMDATA has its length in the second word.
                assert pos + 1 < len(words)
                size = words[pos + 1]
            assert 1 <= size <= len(words) - pos
            opcodes[opcode] += 1
            if 88 <= opcode <= 106:
                declarations.append(dict(opcode=opcode, tokenOffset=pos, words=list(words[pos:pos + size])))
            pos += size
    return dict(chunks=chunks, opcodes=dict(sorted(opcodes.items())), declarations=declarations,
                semanticsIndependentlyQualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('intake', 'originals', 'format-reference', 'ng-reference', 'effects', 'families', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    files, intake_sha = recover_binding(args.intake)
    effects = read(args.effects)
    assert effects['status'] == 'ACTUAL_ORIGINAL_GTA_EFFECT_RECORDS_AND_TECHNIQUE_PROGRAM_LINKS_PARSED_NOT_RENDERED'
    assert effects['intakeReceiptSHA256'] == intake_sha
    for name, digest in effects['sourceSHA256'].items(): assert sha((ROOT / name).read_bytes()) == digest, name
    families = read(args.families)
    assert families['status'] == 'ORIGINAL_STATIC_MATERIAL_SHADER_IDENTITIES_AND_KNOWN_CONSTANT_SPANS_BOUND_DYNAMIC_INPUTS_EXPLICIT_NOT_RENDERED'
    assert families['intakeReceiptSHA256'] == intake_sha
    for name,digest in families['sourceSHA256'].items(): assert sha((ROOT/name).read_bytes()) == digest,name
    paths = [row['originalPath'] for row in families['otherOriginalShadersRequired']]
    assert set(paths) == {'shaders/win32_40_final/grass.fxc','shaders/win32_40_final/sky_system.fxc'}
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    out.chmod(0o700)
    names = {str(Path(__file__).resolve().relative_to(ROOT)), *effects['sourceSHA256']}
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        intakeReceiptSHA256=intake_sha, effectsReceiptSHA256=sha(args.effects.read_bytes()),
        familyBindingReceiptSHA256=sha(args.families.read_bytes()), parserQualificationReusedNotRerun=True,
        sourceSHA256={name:sha((ROOT/name).read_bytes()) for name in sorted(names)},
        externalEncryptedResearchReferenceUsed=True, plaintextMaterialWritten=False,
        decryptedShaderFilesWritten=True, commercialDistributionQualified=False, appBundled=False,
        gameFrameProduced=False, completePipelineQualified=False, phoneUsed=False, programs=[], passes=[],
        originalEffects=[],unsupportedPasses=[],actualRuntimeTechniqueSelectionQualified=False)
    try:
        profile = material_from_owned_executable((args.originals/'GTA5.exe').read_bytes(),
            'e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7', 31632176, 28626736,
            (args.ng_reference/'magic.dat').read_bytes(),
            'dc35981f822e892ced3aa81d31e7a96927d573ee28f67417592b5afeaf330832',
            primary_fingerprints((args.format_reference/'GTAKeys.cs').read_bytes()))
        common = next(row for row in files if row['path'] == 'common.rpf')
        done = set()
        with verified_source(args.intake/'Source', common) as read_at:
            archive = Archive(read_at, common['bytes'], name='common.rpf', ng_material=profile).inspect()
            for path in sorted(paths):
                raw = archive.binary(next(entry for entry in archive.entries if entry.path == path))
                assert common['sha256'] == next(row for row in families['originalShaderFamilies'] if row['originalPath']==path)['archiveSHA256']
                parsed = effect_records(raw)
                report['originalEffects'].append(dict(path=path,fxcSHA256=sha(raw),
                    originalProgramSlots=len(parsed.prefix.shaders),techniques=parsed.techniques))
                for draw in parsed.techniques:
                    for index, passed in enumerate(draw['passes']):
                        active = [b for b in passed['bindings'] if b]
                        if {b['stage'] for b in active} != {'vertex','pixel'}:
                            report['unsupportedPasses'].append(dict(fxc=path,technique=draw['name'],
                                passIndex=index,bindings=active,reason='not-a-paired-VS-PS-candidate'))
                            continue
                        report['passes'].append(dict(fxc=path, fxcSHA256=sha(raw), technique=draw['name'], passIndex=index,
                            bindings=active, bufferGroups=parsed.buffer_groups, variableGroups=parsed.variable_groups,
                            rawStatePairs=passed['raw_state_pairs'], renderStateMeaningQualified=False))
                        for binding in active:
                            shader = next(s for s in parsed.prefix.shaders if (s.stage,s.slot) == (binding['stage'],binding['slot']))
                            assert shader.offset == binding['offset'] and sha(shader.bytecode) == binding['sha256']
                            assert len(shader.bytecode) == binding['bytes'] and shader.name == binding['name']
                            if binding['sha256'] in done: continue
                            file = binding['sha256'] + '.dxbc'
                            (out/file).write_bytes(shader.bytecode)
                            report['programs'].append(dict(**binding, file=file, variables=shader.variables,
                                buffers=shader.buffers, tokenInventory=tokens(shader.bytecode)))
                            done.add(binding['sha256'])
        assert 1<=len(report['passes'])<=256 and 1<=len(report['programs'])<=256
        assert recover_binding(args.intake) == (files, intake_sha)
        for name, digest in report['sourceSHA256'].items(): assert sha((ROOT/name).read_bytes()) == digest, name
        report['status'] = 'ACTUAL_GTA_ORIGINAL_DRAW_PROGRAM_INPUTS_BOUND_NOT_COMPILED_OR_RENDERED'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)):sha(p.read_bytes()) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(status=report['status'], programs=len(report['programs']), originalPasses=len(report['passes']))))


if __name__ == '__main__': main()

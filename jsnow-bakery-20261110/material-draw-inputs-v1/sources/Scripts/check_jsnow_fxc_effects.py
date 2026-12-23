#!/usr/bin/env python3
"""Validate effect-record boundaries and bind actual owned technique programs.

Structural original data only; raw render-state/layout meaning remains unknown.
Explicit private educational NG reference, never published or app-bundled.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rage_fxc_effect import effect_records, name_hash
from rpf_ng import primary_fingerprints, material_from_owned_executable
from rpf_archive import Archive, verified_source
from prepare_jsnow_gta_base_assets import recover_binding
from check_jsnow_fxc_prefix import fixture as prefix_fixture, text


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def fixture():
    prefix = prefix_fixture()[:-5]
    buffer = struct.pack('<I6H', 64, 0, 1, 2, 3, 4, 5) + text('OwnedBuffer')
    variable = bytes([5, 1, 0, 0]) + text('OwnedValue') + text('') + bytes(4)
    variable += struct.pack('<I', name_hash('OwnedBuffer'))
    variable += bytes([3])
    variable += text('Integer') + bytes([0]) + bytes.fromhex('ffffffff')
    variable += text('FloatBits') + bytes([1]) + bytes.fromhex('0100c07f')
    variable += text('Text') + bytes([2]) + text('original')
    variable += bytes([2]) + bytes.fromhex('0000803f00000080')
    trailer = bytes([1]) + buffer + bytes([1]) + variable + bytes([0, 0, 1])
    trailer += text('OwnedDraw') + bytes([1]) + bytes([1] * 6) + bytes([1]) + struct.pack('<II', 3, 7)
    return prefix + trailer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['intake', 'originals', 'format-reference', 'ng-reference', 'prefix-proof', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    files, intake_sha = recover_binding(args.intake)
    prefix = read(args.prefix_proof)
    assert prefix['status'] == 'ACTUAL_GTA_FXC_SHADER_PREFIX_NAMES_SLOTS_AND_DXBC_RANGES_VERIFIED_NOT_TRANSLATED'
    assert prefix['intakeReceiptSHA256'] == intake_sha
    for name, digest in prefix['sourceSHA256'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    out.chmod(0o700)
    names = ['Scripts/check_jsnow_fxc_effects.py', 'jsnow/Bakery/rage_fxc_effect.py',
             'Scripts/check_jsnow_fxc_prefix.py', 'jsnow/Bakery/rage_fxc.py', 'jsnow/Bakery/rpf_ng.py',
             'jsnow/Bakery/rpf_archive.py', 'Scripts/prepare_jsnow_gta_base_assets.py']
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={name: sha((ROOT / name).read_bytes()) for name in names},
        intakeReceiptSHA256=intake_sha, prefixReceiptSHA256=sha(args.prefix_proof.read_bytes()),
        primaryFormatReference=prefix['primaryFormatReference'], controls=[], originals=[],
        externalEncryptedResearchReferenceUsed=True, plaintextMaterialWritten=False,
        encryptedReferenceSHA256=sha((args.ng_reference / 'magic.dat').read_bytes()),
        completeShaderSemanticsValidated=False, variableLayoutsValidated=False, renderStateSemanticsValidated=False,
        materialBindingsQualified=False, gameFrameProduced=False, phoneUsed=False, gameExecuted=False,
        appBundled=False, commercialDistributionQualified=False, gameplayQualified=False)

    def rejected(data, label):
        try:
            effect_records(data)
        except ValueError:
            report['controls'].append(label)
        else:
            raise AssertionError('Admitted ' + label)

    try:
        own = fixture()
        effect = effect_records(own)
        buffer = effect.buffer_groups[0][0]
        assert buffer['name'] == 'OwnedBuffer' and buffer['size'] == 64 and buffer['slots'] == tuple(range(6))
        value = effect.variable_groups[0][0]
        assert value['buffer_name'] == 'OwnedBuffer' and value['raw_default_values_hex'] == '0000803f00000080'
        assert value['parameters'] == (('Integer', 0, 'ffffffff'), ('FloatBits', 1, '0100c07f'), ('Text', 2, 'original'))
        report['controls'].append('independent raw cbuffer/variable fields and exact numeric bit patterns')
        technique = effect.techniques[0]
        assert technique['name'] == 'OwnedDraw' and len(technique['passes']) == 1
        passed = technique['passes'][0]
        assert passed['raw_state_pairs'] == ((3, 7),) and passed['indices'] == (1,) * 6
        for shader, binding in zip(effect.prefix.shaders, passed['bindings']):
            assert binding['stage'] == shader.stage and binding['slot'] == shader.slot == 1
            assert binding['name'] == shader.name and binding['sha256'] == sha(shader.bytecode)
        report['controls'].append('six actual stage slots resolve to exact contained original program ranges')
        assert name_hash('OwnedBuffer') == name_hash('OWNEDBUFFER')
        report['controls'].append('ASCII buffer-name case folding')
        for length in range(len(own)):
            try:
                effect_records(own[:length])
            except ValueError:
                pass
            else:
                raise AssertionError('Admitted truncated effect at ' + str(length))
        report['allTruncatedFixtureLengthsRejected'] = len(own)
        rejected(own + b'\0', 'unparsed effect tail')
        bad = bytearray(own)
        bad[passed['offset']] = 2
        rejected(bytes(bad), 'out-of-range vertex-program slot')
        bad = bytearray(own)
        bad[buffer['offset']:buffer['offset'] + 4] = struct.pack('<I', 65537)
        rejected(bytes(bad), 'oversized cbuffer profile')
        needle = text('Integer') + bytes([0]) + bytes.fromhex('ffffffff')
        rejected(own.replace(needle, text('Integer') + bytes([9]) + bytes.fromhex('ffffffff'), 1), 'unknown variable parameter encoding')
        bad = bytearray(own)
        bad[value['offset_in_file'] + 4 + len(text('OwnedValue')) + len(text('')) + 2] = 1
        rejected(bytes(bad), 'nonzero reserved variable field')
        no_stage = bytearray(own)
        no_stage[passed['offset']:passed['offset'] + 6] = bytes(6)
        assert effect_records(bytes(no_stage)).techniques[0]['passes'][0]['bindings'] == (None,) * 6
        report['controls'].append('zero program slots stay explicitly unbound')
        executable = (args.originals / 'GTA5.exe').read_bytes()
        profile = material_from_owned_executable(executable,
            'e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7', 31632176, 28626736,
            (args.ng_reference / 'magic.dat').read_bytes(),
            'dc35981f822e892ced3aa81d31e7a96927d573ee28f67417592b5afeaf330832',
            primary_fingerprints((args.format_reference / 'GTAKeys.cs').read_bytes()))
        common = next(file for file in files if file['path'] == 'common.rpf')
        for original in prefix['originals']:
            with verified_source(args.intake / 'Source', common) as read_at:
                archive = Archive(read_at, common['bytes'], name=common['path'], ng_material=profile).inspect()
                entry = next(entry for entry in archive.entries if entry.path == original['path'])
                raw = archive.binary(entry)
            assert sha(raw) == original['decodedSHA256']
            parsed = effect_records(raw)
            assert parsed.prefix.trailer_offset == original['opaqueTrailerOffset']
            assert parsed.trailer_sha256 == original['opaqueTrailerSHA256']
            report['originals'].append(dict(path=original['path'], originalSHA256=sha(raw), archiveSHA256=common['sha256'],
                shaderPrograms=len(parsed.prefix.shaders), trailerSHA256=parsed.trailer_sha256,
                bufferGroups=parsed.buffer_groups, variableGroups=parsed.variable_groups,
                techniques=parsed.techniques, allWrapperBytesStructurallyConsumed=True))
        assert recover_binding(args.intake) == (files, intake_sha)
        assert all(sha((ROOT / name).read_bytes()) == digest for name, digest in report['sourceSHA256'].items())
        report['status'] = 'ACTUAL_ORIGINAL_GTA_EFFECT_RECORDS_AND_TECHNIQUE_PROGRAM_LINKS_PARSED_NOT_RENDERED'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ['status', 'controls', 'allTruncatedFixtureLengthsRejected']}))


if __name__ == '__main__':
    main()

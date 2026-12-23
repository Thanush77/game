#!/usr/bin/env python3
"""Qualify shader-group boundaries and inspect four actual owned FXC inputs.

Explicit educational NG material is memory-only. Neither shader translation,
material/technique validation, game execution nor commercial data rights follow.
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
from rage_fxc import shader_prefix
from rpf_ng import primary_fingerprints, material_from_owned_executable
from rpf_archive import Archive, verified_source
from prepare_jsnow_gta_base_assets import recover_binding


def sha(data): return hashlib.sha256(data).hexdigest()


def text(value):
    raw = value.encode('ascii')
    return bytes([len(raw) + 1]) + raw + b'\0'


def dxbc(stage):
    # An independent literal standard container: one SHDR, version/count/RET.
    program = struct.pack('<III', (stage << 16) | 0x50, 3, (1 << 24) | 62)
    chunk = b'SHDR' + struct.pack('<I', len(program)) + program
    return b'DXBC' + bytes(16) + struct.pack('<IIII', 1, 36 + len(chunk), 1, 36) + chunk


def fixture():
    result = b'rgxe' + struct.pack('<I', 81) + bytes([1]) + text('owned_parameter') + bytes(1) + struct.pack('<I', 7)
    for stage, token_stage in enumerate((1, 0, 5, 4, 2, 3)):
        result += (bytes([0]) if stage == 5 else b'') + bytes([2]) + text('NULL') + bytes(6)
        result += (bytes([0]) if stage == 4 else b'') + text('Owned' + str(stage))
        result += bytes([1]) + text('input') + bytes([1]) + text('buffer') + struct.pack('<H', stage)
        if stage == 4: result += bytes(1)
        code = dxbc(token_stage)
        result += struct.pack('<I', len(code)) + code
        if stage in (0, 1, 4): result += bytes([5, 0])
    return result + bytes(5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('intake', 'originals', 'format-reference', 'ng-reference', 'fxc-reference', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    files, intake_sha = recover_binding(args.intake)
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local'); out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_fxc_prefix.py', 'Scripts/prepare_jsnow_gta_base_assets.py',
             'jsnow/Bakery/rage_fxc.py', 'jsnow/Bakery/rpf_archive.py', 'jsnow/Bakery/rpf_ng.py']
    reference = json.loads((args.fxc_reference / 'receipt.json').read_bytes())
    assert reference['sha256'] == sha((args.fxc_reference / 'FxcFile.cs').read_bytes())
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
                  sourceSHA256={n: sha((ROOT / n).read_bytes()) for n in names},
                  intakeReceiptSHA256=intake_sha, primaryFormatReference=reference,
                  externalEncryptedResearchReferenceUsed=True, plaintextMaterialWritten=False,
                  encryptedReferenceSHA256=sha((args.ng_reference / 'magic.dat').read_bytes()),
                  appBundled=False, commercialDistributionQualified=False,
                  completeFxcValidated=False, dxbcChecksumsValidated=False,
                  shaderProgramsTranslated=False, gameFrameProduced=False,
                  gameExecuted=False, gameplayQualified=False, phoneUsedForThisStage=False,
                  controls=[], originals=[])

    def check(ok, label):
        assert ok, label
        report['controls'].append(label)

    def rejected(data, label):
        try: shader_prefix(data)
        except ValueError: report['controls'].append(label)
        else: raise AssertionError(label)

    try:
        own = fixture(); parsed = shader_prefix(own)
        check(len(parsed.shaders) == 6 and parsed.preset_parameters == (('owned_parameter', 7),), 'independent six-stage fixture')
        for i, s in enumerate(parsed.shaders):
            check(s.slot == 1 and s.name == 'Owned' + str(i) and s.bytecode == dxbc((1, 0, 5, 4, 2, 3)[i])
                  and own[s.offset:s.offset + len(s.bytecode)] == s.bytecode
                  and s.variables == ('input',) and s.buffers == (('buffer', i),) and s.model == (5, 0),
                  'exact original slot/name/buffer/program range ' + str(i))
        check(parsed.trailer_bytes == 5 and parsed.trailer_offset == len(own) - 5, 'trailer explicitly separate')
        truncations = 0
        for i in range(len(own)):
            try: shader_prefix(own[:i])
            except ValueError: truncations += 1
            else: raise AssertionError('truncated prefix admitted at ' + str(i))
        report['allTruncatedFixtureLengthsRejected'] = truncations
        bad = bytearray(own); bad[:4] = b'fake'; rejected(bytes(bad), 'wrong wrapper signature')
        first = parsed.shaders[0]
        for label, offset, value in [('wrong stage', 44, 0x50), ('wrong total', 24, len(first.bytecode) - 1),
                                      ('overlapping header offset', 32, 0), ('wrong token count', 48, 2),
                                      ('reserved model bits', 44, 0x150)]:
            bad = bytearray(own); struct.pack_into('<I', bad, first.offset + offset, value)
            rejected(bytes(bad), label)
        bad = bytearray(own); bad[first.offset - 4:first.offset] = struct.pack('<I', 4 * 1048576 + 1)
        rejected(bytes(bad), 'oversize contained shader')
        bad = bytearray(own); bad[first.offset + len(first.bytecode)] = 4
        rejected(bytes(bad), 'wrapper/shader model disagreement')
        bad = bytearray(own); bad[10 + len('owned_parameter')] = 1
        rejected(bytes(bad), 'missing string terminator')
        exe = (args.originals / 'GTA5.exe').read_bytes()
        profile = material_from_owned_executable(exe,
            'e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7', 31632176, 28626736,
            (args.ng_reference / 'magic.dat').read_bytes(),
            'dc35981f822e892ced3aa81d31e7a96927d573ee28f67417592b5afeaf330832',
            primary_fingerprints((args.format_reference / 'GTAKeys.cs').read_bytes()))
        common = next(f for f in files if f['path'] == 'common.rpf')
        with verified_source(args.intake / 'Source', common) as read_at:
            archive = Archive(read_at, common['bytes'], name=common['path'], ng_material=profile).inspect()
            for name in ('clearcs', 'water', 'default', 'normal'):
                path = 'shaders/win32_40_final/' + name + '.fxc'
                entry = next(e for e in archive.entries if e.path == path)
                raw = archive.binary(entry); prefix = shader_prefix(raw)
                shaders = [dict(stage=s.stage, slot=s.slot, name=s.name, variables=s.variables, buffers=s.buffers,
                                parentOffset=s.offset, bytes=len(s.bytecode), sha256=sha(s.bytecode), model=s.model)
                           for s in prefix.shaders]
                report['originals'].append(dict(path=path, entry=entry.index, archiveSHA256=common['sha256'],
                    decodedBytes=len(raw), decodedSHA256=sha(raw), vertexType=prefix.vertex_type,
                    presetParameters=prefix.preset_parameters, shaders=shaders,
                    shaderCounts=dict(Counter(s.stage for s in prefix.shaders)),
                    opaqueTrailerOffset=prefix.trailer_offset, opaqueTrailerBytes=prefix.trailer_bytes,
                    opaqueTrailerSHA256=sha(raw[prefix.trailer_offset:])))
                print(json.dumps(dict(path=path, shaders=len(shaders), opaqueTrailerBytes=prefix.trailer_bytes)), flush=True)
        recover_binding(args.intake)
        check(all(sha((ROOT / n).read_bytes()) == h for n, h in report['sourceSHA256'].items()), 'sources remain bound')
        report['status'] = 'ACTUAL_GTA_FXC_SHADER_PREFIX_NAMES_SLOTS_AND_DXBC_RANGES_VERIFIED_NOT_TRANSLATED'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], controls=len(report['controls']),
                          actualShaders=sum(len(r['shaders']) for r in report['originals']))))


if __name__ == '__main__': main()

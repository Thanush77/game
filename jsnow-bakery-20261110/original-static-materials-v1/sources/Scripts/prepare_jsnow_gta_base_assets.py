#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Inspect live-recovered GTA base archives and bake selected original textures.

This is a private, offline Mac preparation stage. The input must be the actual
HALLOW asset-recovery receipt, not a fabricated upload job. No account identity,
remote acknowledgement, material binding, game scene or Play state is invented.
Unsupported entries remain in the inventory. Original files are opened read-only.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_archive import Archive, verified_source, signature, require, OPEN
from rpf_texture import textures
import dds_texture
from auto_baker import astc_valid, bounded_blob

EXPECTED = ('common.rpf', 'x64a.rpf')
SELECTED = {('textures/rope.ytd', name) for name in ('rope', 'steel_cable', 'rope_n', 'steel_cable_n')}
SELECTED.add(('textures/water.ytd', 'waterclear'))


def sha(data): return hashlib.sha256(data).hexdigest()
def stamp(): return datetime.now(timezone.utc).isoformat()


def recover_binding(intake):
    """Bind this stage to the completed live result without asserting old hashes."""
    raw = (intake / 'receipt.json').read_bytes()
    receipt = json.loads(raw)
    require(receipt['status'] == 'CURRENT_TELEGRAM_GTA_ASSETS_RECOVERED_AND_BOUND_FOR_MAC_PREPARATION_NOT_GAMEPLAY',
            'completed-live-asset-recovery-required')
    require(receipt['liveTelegram'] is True and receipt['phoneUsed'] is True
            and receipt['existingAccountPreserved'] is True and receipt['gameAssetsPatched'] is False
            and receipt['originalMetadataModified'] is False and receipt['gameExecuted'] is False,
            'original-live-recovery-scope')
    for name in ('device-status.json', 'Source/bake-input.json'):
        require(sha((intake / name).read_bytes()) == receipt['artifactSHA256'][name], 'recovery-metadata-hash')
    device = json.loads((intake / 'device-status.json').read_bytes())
    packet = json.loads((intake / 'Source/bake-input.json').read_bytes())
    require(device['status'] == 'ACTUAL_TELEGRAM_GTA_ASSET_INPUT_RECOVERED_NOT_GAMEPLAY'
            and device['runID'] == receipt['runID'] and device['buildID'] == receipt['buildID']
            and device['manifestSHA256'] == receipt['manifestSHA256']
            and device['injectedTelegramReplies'] is False and not device['requests'].get('sendMessage', 0),
            'live-device-binding')
    require(packet['preexistingContentChecksums'] is False and packet['canPlay'] is False
            and packet['gameExecuted'] is False, 'legacy-input-not-prequalified')
    files = [{k: item[k] for k in ('path', 'bytes', 'sha256')} for item in packet['files']]
    require(tuple(item['path'] for item in files) == EXPECTED
            and files == receipt['files'] == device['assetFiles'], 'selected-original-file-binding')
    require(sum(item['bytes'] for item in files) <= 128 * 1048576, 'selected-input-bound')
    for item in files:
        require(type(item['bytes']) is int and 16 <= item['bytes'] <= 64 * 1048576
                and receipt['artifactSHA256']['Source/' + item['path']] == item['sha256'], 'original-artifact-binding')
        # verified_source also rejects links, changed FD identities and short reads.
        with verified_source(intake / 'Source', item):
            pass
    return files, sha(raw)


def encode_texture(dds, target, tool, decoder):
    target.mkdir()
    (target / 'source.dds').write_bytes(dds)
    info = dds_texture.parse(dds)
    outputs, commands = [], []
    deadline = time.monotonic() + 120

    def run(cmd, label):
        remaining = deadline - time.monotonic()
        require(remaining > 0, 'selected-texture-deadline')
        commands.append(list(map(str, cmd)))
        result = subprocess.run(list(map(str, cmd)), capture_output=True, timeout=remaining)
        (target / (label + '.stdout')).write_bytes(result.stdout)
        (target / (label + '.stderr')).write_bytes(result.stderr)
        require(result.returncode == 0, 'selected-texture-tool-failed-' + label)

    for meta in info['levels']:
        level, width, height = meta['level'], meta['width'], meta['height']
        blocks, raw, png = target / 'source.blocks', target / 'source.rgba', target / 'source.png'
        blocks.write_bytes(dds[meta['offset']:meta['offset'] + meta['bytes']])
        run([decoder, info['format'], str(width), str(height), blocks, raw], f'mip-{level:03d}-decode')
        rgba = bounded_blob(raw, 4096 * 4096 * 4)
        require(len(rgba) == width * height * 4, 'decoded-original-pixel-count')
        png.write_bytes(dds_texture.rgba_png(rgba, width, height))
        for profile, mode in (('linear', '-cl'), ('srgb', '-cs')):
            output = target / f'mip-{level:03d}-{profile}.astc'
            run([tool, mode, png, output, '4x4', '-thorough', '-j', '1'], output.stem)
            encoded = bounded_blob(output, 16777232)
            astc_valid(encoded, width, height)
            outputs.append(dict(path=output.name, bytes=len(encoded), sha256=sha(encoded), level=level,
                                width=width, height=height, profile=profile, decodedRGBASHA256=sha(rgba)))
        blocks.unlink(); raw.unlink(); png.unlink()
    return dict(dds=info, outputs=outputs, commands=commands,
                materialProfileBindingQualified=False, visualEquivalenceQualified=False,
                textureCompressionLossless=False, wholeGamePrepared=False, canPlay=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('intake', 'output', 'tool', 'decoder'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    intake = args.intake.resolve(strict=True)
    files, receipt_sha = recover_binding(intake)
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False); out.chmod(0o700)
    tool, decoder = args.tool.resolve(strict=True), args.decoder.resolve(strict=True)
    source_names = ['Scripts/prepare_jsnow_gta_base_assets.py', 'jsnow/Bakery/rpf_archive.py',
                    'jsnow/Bakery/rpf_texture.py', 'jsnow/Bakery/dds_texture.py', 'jsnow/Bakery/auto_baker.py']
    report = dict(status='INCOMPLETE', startedUTC=stamp(), intakeReceiptSHA256=receipt_sha,
                  sourceSHA256={name: sha((ROOT / name).read_bytes()) for name in source_names},
                  toolSHA256=sha(tool.read_bytes()), decoderSHA256=sha(decoder.read_bytes()),
                  inputFiles=files, archives=[], selectedTextures=[],
                  offlinePreparation=True, externalResearchMaterialUsed=False,
                  gameAssetsPatched=False, telegramPublication=False, phoneUsedForThisStage=False,
                  gameExecuted=False, startupComplete=False, graphicsInitialized=False,
                  gameplayQualified=False, fps120Qualified=False, phone10PercentQualified=False,
                  fiveHourHeatQualified=False, wholeGamePrepared=False, canPlay=False)
    selected = []
    try:
        for file in files:
            with verified_source(intake / 'Source', file) as read_at:
                archive = Archive(read_at, file['bytes'], name=file['path']).inspect()
                require(archive.encoding in (0, OPEN), 'base-archive-plain-directory-required')
                row = dict(file=file['path'], sha256=file['sha256'], entries=[asdict(e) for e in archive.entries],
                           kinds=dict(Counter(e.kind for e in archive.entries)),
                           extensions=dict(Counter(Path(e.path).suffix for e in archive.entries if e.kind != 'directory')),
                           resources=[], supportedTextureCount=0, unsupportedTextureResources=[])
                for entry in archive.entries:
                    if not entry.name.endswith('.ytd') or entry.kind != 'resource':
                        continue
                    resource_record = dict(entry=entry.index, path=entry.path)
                    try:
                        resource = archive.resource(entry)
                        resource_record.update(decodedBytes=len(resource.body), decodedSHA256=sha(resource.body),
                                               version=resource.version, systemBytes=resource.system_bytes,
                                               graphicsBytes=resource.graphics_bytes)
                        texs = textures(resource)
                    except ValueError as error:
                        # Keep this entry's exact stop; do not infer corruption or
                        # silently approve an unsupported resource as prepared.
                        resource_record.update(status='UNPREPARED', reason=str(error))
                        row['unsupportedTextureResources'].append(dict(entry=entry.index, path=entry.path, reason=str(error)))
                    else:
                        resource_record.update(status='TEXTURE_INPUTS_DECODED_NOT_MATERIALS', textures=[])
                        row['supportedTextureCount'] += len(texs)
                        for index, texture in enumerate(texs):
                            dds = texture.dds()
                            item = dict(index=index, name=texture.name, nameHash=texture.name_hash,
                                        format=texture.format, width=texture.width, height=texture.height,
                                        mips=texture.mip_count, blocksSHA256=sha(texture.blocks), ddsSHA256=sha(dds))
                            resource_record['textures'].append(item)
                            if (entry.path, texture.name) in SELECTED:
                                require(file['path'] == 'x64a.rpf', 'selected-texture-parent')
                                selected.append((dict(item, archive=file['path'], archiveSHA256=file['sha256'],
                                                      entry=entry.index, originalPath=entry.path,
                                                      resourceSHA256=sha(resource.body)), dds))
                    row['resources'].append(resource_record)
                report['archives'].append(row)
                print(json.dumps(dict(archive=file['path'], entries=len(archive.entries),
                                      supportedTextures=row['supportedTextureCount'],
                                      explicitTextureStops=len(row['unsupportedTextureResources']))), flush=True)
        require(len(selected) == len(SELECTED) and len({(m['originalPath'], m['name']) for m, _ in selected}) == len(SELECTED),
                'exact-five-selected-original-textures-required')
        (out / 'textures').mkdir()
        for item, dds in selected:
            target = out / 'textures' / f"{item['entry']:06d}-{item['index']:04d}"
            candidate = encode_texture(dds, target, tool, decoder)
            candidate.update(derivedFrom=item)
            (target / 'candidate.json').write_text(json.dumps(candidate, indent=2) + '\n')
            report['selectedTextures'].append(dict(derivedFrom=item, artifact=str(target.relative_to(out) / 'candidate.json'),
                                                  outputCount=len(candidate['outputs'])))
            print(json.dumps(dict(texture=item['name'], mips=item['mips'], astcCandidates=len(candidate['outputs']))), flush=True)
        # Full original input identities must still hold after every derived output.
        files_after, sha_after = recover_binding(intake)
        require(files_after == files and sha_after == receipt_sha, 'original-recovery-changed-during-preparation')
        report['status'] = 'ACTUAL_TELEGRAM_GTA_BASE_ASSETS_INDEXED_SELECTED_TEXTURES_BAKED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = stamp()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p.read_bytes()) for p in out.rglob('*')
                                    if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], selectedTextures=len(report['selectedTextures']))))


if __name__ == '__main__':
    main()

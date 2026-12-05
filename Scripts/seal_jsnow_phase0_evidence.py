#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bind the real offline-native title evidence to current sources and originals."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
PROOF = ROOT/'Reports/local/jsnow-phase0-20261109'
TITLE = ROOT/'ThirdParty/downloads/jsnow-phase0-tyrquake'
PDF = ROOT/'Experiments/JSNOW Engine — Invention Plan.pdf'
PDF_SHA = '0598dd66f781f1b92eedcb5be2dc94d857c2420173752d5bd69559d53658946e'


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for data in iter(lambda: stream.read(1048576), b''):
            digest.update(data)
    return digest.hexdigest()


def relative(path):
    return str(Path(path).resolve().relative_to(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    frozen = output.with_name(output.stem+'-sources')
    if output.exists() or frozen.exists():
        raise ValueError('Fresh evidence output required')
    if sha(PDF) != PDF_SHA:
        raise ValueError('Selected invention PDF changed')
    provenance_path = TITLE/'provenance.json'
    provenance = json.loads(provenance_path.read_text())
    for name, expected in provenance['filesSHA256'].items():
        if sha(TITLE/name) != expected:
            raise ValueError('Original extracted input changed: '+name)
    for package in provenance['packages']:
        if sha(TITLE/package['name']) != package['sha256']:
            raise ValueError('Original archive changed')

    stages = {
        'mac-source': ROOT/'ThirdParty/build/jsnow-phase0-core-mac-v1',
        'mac-compatible': ROOT/'ThirdParty/build/jsnow-phase0-core-mac-v10',
        'mac-native': ROOT/'ThirdParty/build/jsnow-phase0-native-mac-v1',
        'ios-source': ROOT/'ThirdParty/build/jsnow-phase0-core-ios-v1',
        'ios-compatible': ROOT/'ThirdParty/build/jsnow-phase0-core-ios-v2',
        'ios-native': ROOT/'ThirdParty/build/jsnow-phase0-native-ios-v1',
        'ios-host': ROOT/'ThirdParty/build/jsnow-phase0-host-ios-v1',
        'comparison': PROOF/'native-comparison-v1',
        'baseline-run': PROOF/'native-comparison-v1/baseline',
        'native-run': PROOF/'native-comparison-v1/native',
        'compatibility-checks': PROOF/'compatibility-checks-v1',
        'bake-checks': PROOF/'bake-checks-v1',
        'save-checks': PROOF/'save-checks-v2',
    }
    receipts = {}
    artifacts = {}
    source_bindings = {}
    for label, folder in stages.items():
        path = folder/'receipt.json'
        receipt = json.loads(path.read_text())
        if receipt['status'] == 'INCOMPLETE' or receipt.get('failure'):
            raise ValueError('Incomplete evidence: '+label)
        for name, expected in receipt.get('sourceSHA256', {}).items():
            if sha(ROOT/name) != expected:
                raise ValueError('Source binding changed: '+name)
            source_bindings[name] = expected
        for file_key, hash_key in [('library', 'librarySHA256'), ('archive', 'archiveSHA256')]:
            if file_key in receipt:
                if sha(receipt[file_key]) != receipt[hash_key]:
                    raise ValueError('Compiled artifact changed: '+label)
                artifacts[relative(receipt[file_key])] = receipt[hash_key]
        if label in ('baseline-run', 'native-run'):
            library = folder/'libjsnow_title.dylib'
            if sha(library) != receipt['librarySHA256']:
                raise ValueError('Observed game binary changed')
            artifacts[relative(library)] = receipt['librarySHA256']
            if sha(folder/'gameplay-baseline.json') != receipt['gameplayBaselineSHA256']:
                raise ValueError('Observed game state changed')
        receipts[label] = {'path': relative(path), 'sha256': sha(path), 'status': receipt['status']}

    # Validate parent/child bindings, not just each receipt independently.
    for label, field, parent in [
        ('mac-compatible', 'baseReceiptSHA256', 'mac-source'),
        ('ios-compatible', 'baseReceiptSHA256', 'ios-source'),
        ('mac-native', 'baseReceiptSHA256', 'mac-source'),
        ('mac-native', 'compatReceiptSHA256', 'mac-compatible'),
        ('ios-native', 'baseReceiptSHA256', 'ios-source'),
        ('ios-native', 'compatReceiptSHA256', 'ios-compatible'),
        ('ios-host', 'coreReceiptSHA256', 'ios-native'),
        ('baseline-run', 'coreReceiptSHA256', 'mac-compatible'),
        ('native-run', 'coreReceiptSHA256', 'mac-native'),
        ('save-checks', 'titleRunReceiptSHA256', 'native-run'),
    ]:
        receipt = json.loads((ROOT/receipts[label]['path']).read_text())
        if receipt[field] != receipts[parent]['sha256']:
            raise ValueError('Evidence chain changed: '+label)

    comparison = json.loads((stages['comparison']/'receipt.json').read_text())
    for name, expected in comparison['receiptSHA256'].items():
        if sha(ROOT/name) != expected:
            raise ValueError('Comparison child receipt changed')
    runs = {label: json.loads((stages[label]/'gameplay-baseline.json').read_text())
            for label in ('baseline-run', 'native-run')}
    for left, right in zip(runs['baseline-run']['snapshots'], runs['native-run']['snapshots']):
        if any(left[field] != right[field] for field in comparison['matchedFields']):
            raise ValueError('Observed state comparison changed')
        for label, snapshot in [('baseline-run', left), ('native-run', right)]:
            pixels = stages[label]/(snapshot['label']+'.rgb565')
            if sha(pixels) != snapshot['frameSHA256']:
                raise ValueError('Actual captured pixels changed')
        if (stages['baseline-run']/(left['label']+'.rgb565')).read_bytes() != (stages['native-run']/(right['label']+'.rgb565')).read_bytes():
            raise ValueError('Raw captured pixels differ')
    saves = []
    for label, run in runs.items():
        save = stages[label]/'saves'/run['savePath']
        if sha(save) != run['saveSHA256']:
            raise ValueError('Observed save changed')
        saves.append(save.read_bytes())
    if saves[0] != saves[1]:
        raise ValueError('Original game save bytes differ')

    project = [Path(__file__).resolve(), ROOT/'Docs/JSNOW-PHASE0-NATIVE-GAME.md',
               ROOT/'Docs/JSNOW-MAC-BAKERY.md', ROOT/'Docs/AGENT-COORDINATION.md',
               ROOT/'ThirdParty/NOTICES.md', ROOT/'jsnow/Bakery/README.md',
               ROOT/'Tests/JSNOWPhase0CompatibilityChecks.c',
               *sorted((ROOT/'jsnow/Phase0').glob('*'))]
    project += [ROOT/name for name in source_bindings if name.startswith('Scripts/')]
    frozen.mkdir(parents=True)
    frozen_sources = {}
    for path in sorted(set(project)):
        if not path.is_file():
            continue
        destination = frozen/relative(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
        digest = sha(path)
        if sha(destination) != digest:
            raise ValueError('Source copy changed')
        frozen_sources[relative(path)] = {'sha256': digest, 'frozenPath': relative(destination)}

    # Bind receipts/logs/captures while leaving large original assets in place.
    for folder in stages.values():
        for path in folder.iterdir():
            if path.is_file() and path.suffix in ('.json', '.stdout', '.stderr', '.png', '.rgb565', '.txt'):
                artifacts[relative(path)] = sha(path)
    artifacts[relative(provenance_path)] = sha(provenance_path)
    license_context = PROOF/'release-gamecode-license-header.txt'
    artifacts[relative(license_context)] = sha(license_context)
    report = {
        'version': 1, 'status': 'ACTUAL_NATIVE_TITLE_PREPARATION_AND_OBSERVED_MAC_BEHAVIOR_SEALED_NOT_PHONE_PHASE0',
        'createdUTC': datetime.now(timezone.utc).isoformat(), 'pdfSHA256': PDF_SHA,
        'title': 'LibreQuake v0.09-beta full', 'sourceRevision': provenance['sourceRevision'],
        'verifiedOriginalFiles': len(provenance['filesSHA256']), 'receipts': receipts,
        'sourceBindingsSHA256': source_bindings, 'frozenProjectSources': frozen_sources,
        'artifactSHA256': artifacts, 'matchedCapturedFramebuffers': len(comparison['matchedSnapshots']),
        'originalSaveBytesMatch': True, 'nativeStatementsObserved': comparison['nativeGameplayStatements'],
        'macNativeGameObserved': True, 'arm64IOSCompiledAndLinked': True,
        'originalAssetsUnchanged': True, 'phoneUsed': False, 'liveTelegram': False,
        'phase0Complete': False, 'universalPCCompatibility': False, 'aaaGameplayQualified': False,
        'fps120Qualified': False, 'maxSettingsQualified': False,
        'tenPercentChipPowerQualified': False, 'fiveHourHeatQualified': False,
        'renderer': 'actual upstream CPU software rasterizer; 320x200 observed baseline',
        'scope': 'One native preparation and bounded actual-title scenario, not all paths/levels/performance',
        'next': 'HALLOW native title view/audio/input/session integration; signed code delivery; private Telegram title/save intake; measured physical presentation',
    }
    output.write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
    print(json.dumps({'status': report['status'], 'originalFiles': report['verifiedOriginalFiles'],
                      'frozenSources': len(frozen_sources), 'artifacts': len(artifacts)}))


if __name__ == '__main__':
    main()

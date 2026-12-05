#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Seal current native-player preparation while retaining the signing boundary."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
PROOF=ROOT/'Reports/local/jsnow-phase0-player-20261109'
PDF=ROOT/'Experiments/JSNOW Engine — Invention Plan.pdf'
PDF_SHA='0598dd66f781f1b92eedcb5be2dc94d857c2420173752d5bd69559d53658946e'


def sha(path):
    value=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for part in iter(lambda:stream.read(1048576),b''):value.update(part)
    return value.hexdigest()


def rel(path):return str(Path(path).resolve().relative_to(ROOT))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();output=args.output.resolve();frozen=output.with_name(output.stem+'-sources')
    if output.exists() or frozen.exists():raise ValueError('Fresh evidence destination required')
    if sha(PDF)!=PDF_SHA:raise ValueError('Selected PDF changed')
    stages={'compiled':PROOF/'ios-player-v4','mac-display':PROOF/'mac-display-v1','audio':PROOF/'audio-checks-v1'}
    records={};bindings={};artifacts={}
    for label,folder in stages.items():
        receipt=json.loads((folder/'receipt.json').read_text())
        if receipt['status']=='INCOMPLETE' or receipt.get('failure'):raise ValueError('Incomplete current stage: '+label)
        for name,digest in receipt['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Source binding differs: '+name)
            bindings[name]=digest
        records[label]={'path':rel(folder/'receipt.json'),'sha256':sha(folder/'receipt.json'),'status':receipt['status']}
        for path in folder.iterdir():
            if path.is_file() and path.suffix in ('.json','.stdout','.stderr','.bgra8','.air','.metallib'):
                artifacts[rel(path)]=sha(path)
    compiled=json.loads((stages['compiled']/'receipt.json').read_text());app=Path(compiled['app'])
    if sha(app/'NativePlayer')!=compiled['unsignedExecutableSHA256']:raise ValueError('Compiled player differs')
    if sha(app/'display.metallib')!=compiled['displayLibrarySHA256']:raise ValueError('Prepared shader differs')
    for name,digest in compiled['originalAssetSHA256'].items():
        if sha(app/'Title/id1'/name)!=digest:raise ValueError('Bundled original game differs')
    host=ROOT/'ThirdParty/build/jsnow-phase0-host-ios-v1/receipt.json'
    if sha(host)!=compiled['coreReceiptSHA256']:raise ValueError('Native host receipt differs')
    h=json.loads(host.read_text())
    if sha(h['archive'])!=compiled['nativeArchiveSHA256'] or compiled['nativeArchiveSHA256']!=h['archiveSHA256']:
        raise ValueError('Prepared native game archive differs')
    artifacts[rel(host)]=sha(host);artifacts[rel(h['archive'])]=h['archiveSHA256']
    artifacts[rel(app/'NativePlayer')]=compiled['unsignedExecutableSHA256']
    artifacts[rel(app/'display.metallib')]=compiled['displayLibrarySHA256']
    artifacts[rel(app/'Info.plist')]=sha(app/'Info.plist')

    mac=stages['mac-display'];m=json.loads((mac/'receipt.json').read_text())
    original_frame=ROOT/'Reports/local/jsnow-phase0-20261109/native-comparison-v1/native/turned.rgb565'
    if sha(original_frame)!=m['frameSHA256'] or m['result']['inputSHA256']!=m['frameSHA256']:
        raise ValueError('Actual original game frame identity differs')
    if sha(mac/'gpu.json.bgra8')!=m['result']['gpuOutputSHA256']:raise ValueError('Actual GPU readback differs')
    if sha(mac/'GameDisplayCheck.app/Contents/MacOS/GameDisplayCheck')!=m['binarySHA256']:
        raise ValueError('Mac GPU checker differs')
    artifacts[rel(original_frame)]=sha(original_frame)
    artifacts[rel(mac/'GameDisplayCheck.app/Contents/MacOS/GameDisplayCheck')]=m['binarySHA256']
    audio=stages['audio'];artifacts[rel(audio/'checks')]=sha(audio/'checks')
    # Preserve the real signing failure, but never qualify its old/draft sources.
    failed=PROOF/'ios-player-v2'
    diagnostic=(failed/'profile.stdout').read_text()
    if 'No Accounts' not in diagnostic or 'expired' not in diagnostic:raise ValueError('Actual signing boundary evidence missing')
    for name in ('receipt.json','profile.stdout','profile.stderr'):
        artifacts[rel(failed/name)]=sha(failed/name)

    files={ROOT/name for name in bindings if name.startswith('jsnow/') or name.startswith('Scripts/') or name.startswith('Tests/')}
    files.update([Path(__file__).resolve(),ROOT/'Scripts/sign_jsnow_phase0_player.py',ROOT/'Scripts/run_jsnow_phase0_player_device.py',
                  ROOT/'Docs/JSNOW-PHASE0-PLAYER.md',ROOT/'Docs/JSNOW-PHASE0-NATIVE-GAME.md',
                  ROOT/'Docs/JSNOW-MAC-BAKERY.md',ROOT/'Docs/AGENT-COORDINATION.md',ROOT/'ThirdParty/NOTICES.md'])
    frozen.mkdir(parents=True);copies={}
    for path in sorted(files):
        destination=frozen/rel(path);destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,destination)
        if sha(destination)!=sha(path):raise ValueError('Source copy differs')
        copies[rel(path)]={'sha256':sha(path),'frozenPath':rel(destination)}
    evidence={
        'version':1,'status':'NATIVE_PLAYER_COMPILED_AND_REAL_MAC_GPU_PIXELS_VERIFIED_IPHONE_SIGNING_BLOCKED',
        'createdUTC':datetime.now(timezone.utc).isoformat(),'pdfSHA256':PDF_SHA,'stages':records,
        'sourceBindingsSHA256':bindings,'frozenProjectSources':copies,'artifactSHA256':artifacts,
        'currentCompiledBundleBytes':compiled['appBytes'],'gpuCheckedPixels':m['result']['checkedPixels'],
        'gpuMaximumChannelDifference':m['result']['maximumChannelDifference'],'gpuDevice':m['result']['device'],
        'iphoneAvailableInDiscovery':True,'phonePlayerInstalled':False,'phoneGameExecuted':False,
        'liveTelegram':False,'phase0Complete':False,'fps120Qualified':False,'aaaGameplayQualified':False,
        'tenPercentChipPowerQualified':False,'fiveHourHeatQualified':False,
        'requiredUserAction':'Sign in to the existing Apple account in Xcode Settings Accounts; existing test provisioning returned No Accounts and an expired profile',
        'nextCommands':['Scripts/sign_jsnow_phase0_player.py --build Reports/local/jsnow-phase0-player-20261109/ios-player-v4 --output FRESH_SIGNED_DIRECTORY',
                        'Scripts/run_jsnow_phase0_player_device.py --build FRESH_SIGNED_DIRECTORY --output FRESH_DEVICE_DIRECTORY'],
    }
    output.write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'status':evidence['status'],'frozenSources':len(copies),'artifacts':len(artifacts),'appBytes':compiled['appBytes']}))


if __name__=='__main__':main()

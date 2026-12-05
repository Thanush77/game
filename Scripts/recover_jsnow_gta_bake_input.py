#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Recover selected original Telegram GTA inputs for one-time Mac preparation.

Uses the existing HALLOW account on the paired phone. No new login, bot,
external host, game patch, whole-game download or game-execution claim.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
DEVICE = '00008150-0011394A0E61401C'
BUNDLE = 'local.PCGameRuntime'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as source:
        for part in iter(lambda:source.read(1048576),b''):h.update(part)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['build','compiled-build','manifest','output']:parser.add_argument('--'+name,type=Path,required=True)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--assets',action='store_true',help='Recover actual common.rpf and x64a.rpf for offline asset preparation')
    selection.add_argument('--middleware',action='store_true',help='Recover the current private bink2w64.dll for the reached middleware boundary')
    args = parser.parse_args()
    selected = ['bink2w64.dll'] if args.middleware else ['common.rpf','x64a.rpf'] if args.assets else ['GTA5.exe','PlayGTAV.exe']
    device_status = ('ACTUAL_TELEGRAM_GTA_MIDDLEWARE_INPUT_RECOVERED_NOT_GAMEPLAY' if args.middleware else
                     'ACTUAL_TELEGRAM_GTA_ASSET_INPUT_RECOVERED_NOT_GAMEPLAY' if args.assets else
                     'ACTUAL_TELEGRAM_GTA_BAKER_INPUT_RECOVERED_NOT_GAMEPLAY')
    inspection_name = 'middleware-requirements.json' if args.middleware else 'archive-inspection.json' if args.assets else 'code-requirements.json'
    signed = json.loads((args.build/'receipt.json').read_bytes())
    compiled = json.loads((args.compiled_build/'receipt.json').read_bytes())
    if signed['status'] != 'SIGNED_UNIFIED_NATIVE_TITLE_HALLOW_READY_NOT_INSTALLED':raise ValueError('Signed main app required')
    if compiled['status'] != 'PASS_UNSIGNED_UNIFIED_HALLOW_BUILD_ONLY' or signed['buildReceiptSHA256'] != sha(args.compiled_build/'receipt.json'):
        raise ValueError('Different compiled build')
    for name,digest in {**compiled['sourceSHA256'],**compiled['dependencySHA256']}.items():
        if sha(ROOT/name) != digest:raise ValueError('Compiled input changed: '+name)
    app = Path(signed['app']);info = plistlib.loads((app/'Info.plist').read_bytes())
    if info['CFBundleIdentifier'] != BUNDLE or sha(app/info['CFBundleExecutable']) != signed['signedExecutableSHA256']:
        raise ValueError('Signed main app changed')
    if datetime.fromisoformat(signed['profileExpirationUTC']).replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc):
        raise ValueError('Signing profile expired')
    out = args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    run_id = 'gta-'+uuid.uuid4().hex
    receipt = dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),runID=run_id,
        buildID=signed['buildID'],signedBuildReceiptSHA256=sha(args.build/'receipt.json'),
        manifestSHA256=sha(args.manifest),sourceSHA256={str(Path(__file__).resolve().relative_to(ROOT)):sha(Path(__file__).resolve())},
        commands=[],liveTelegram=False,phoneUsed=False,appInstalled=False,gameExecuted=False,gameplayQualified=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    def run(arguments,label,timeout=20,required=True):
        command = ['xcrun','devicectl','--quiet','--timeout',str(timeout),'--json-output',str(out/(label+'.json')),*map(str,arguments)]
        receipt['commands'].append(command)
        result = subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=timeout+10)
        (out/(label+'.stderr')).write_text(result.stderr)
        if required and result.returncode:raise ValueError('Phone command failed: '+label)
        return result
    def copy(source,target,label,required=True):
        target.parent.mkdir(parents=True,exist_ok=True)
        return run(['device','copy','from','--device',DEVICE,'--domain-type','appDataContainer','--domain-identifier',BUNDLE,
                    '--source',source,'--destination',target],label,60,required)
    try:
        run(['device','info','lockState','--device',DEVICE],'lock')
        receipt['phoneUsed'] = True
        if json.loads((out/'lock.json').read_bytes()).get('result',{}).get('passcodeRequired') is not False:
            raise ValueError('Connected unlocked iPhone required')
        run(['device','install','app','--device',DEVICE,app],'install',100)
        receipt['appInstalled'] = True
        mode = '--jsnow-gta-middleware-input' if args.middleware else '--jsnow-gta-asset-input' if args.assets else '--jsnow-gta-bake-input'
        run(['device','process','launch','--device',DEVICE,'--terminate-existing',BUNDLE,'--',mode,'--run-id',run_id],'launch',25)
        print('HALLOW is recovering current GTA '+('middleware' if args.middleware else 'assets' if args.assets else 'code')+' through the existing Telegram account.',flush=True)
        deadline = time.monotonic()+600;last=None;status=None
        for index in range(120):
            target = out/('observed-'+str(index)+'.json')
            copied = copy('Documents/HallowPreparedChecks/'+run_id+'/status.json',target,'observe-'+str(index),False)
            if copied.returncode==0:
                status = json.loads(target.read_bytes())
                if status['runID'] != run_id or status['buildID'] != signed['buildID']:raise ValueError('Stale phone result')
                summary = {k:status.get(k) for k in ['stage','recoveringFile','recoveredFileBytes','status']}
                if summary != last:print(json.dumps(summary),flush=True);last=summary
                if status['status']=='INCOMPLETE':raise ValueError('Device stage failed: '+str(status.get('failure')))
                if status['status']==device_status:break
            if time.monotonic()>deadline:raise TimeoutError('Bounded GTA recovery deadline')
            time.sleep(5)
        if status is None or status['stage']!='complete' or status['status']!=device_status:raise ValueError('No complete GTA recovery receipt')
        (out/'device-status.json').write_text(json.dumps(status,indent=2)+'\n')
        if status['manifestSHA256'] != receipt['manifestSHA256']:raise ValueError('GTA manifest changed')
        if status.get('requests',{}).get('sendMessage',0) or status['injectedTelegramReplies']:raise ValueError('Recovery must be read-only real TDLib')
        for index,name in enumerate(['Source/'+name for name in selected]+['Source/bake-input.json',inspection_name]):
            copy('Documents/HallowPreparedChecks/'+run_id+'/'+name,out/name,'collect-'+str(index))
        packet = json.loads((out/'Source/bake-input.json').read_bytes())
        if packet['preexistingContentChecksums'] or packet['gameExecuted'] or packet['canPlay']:raise ValueError('Wrong legacy/gameplay scope')
        actual = []
        if [f['path']for f in packet['files']] != selected:raise ValueError('Unexpected selected input set')
        for file in packet['files']:
            path = out/'Source'/file['path']
            if path.stat().st_size != file['bytes'] or sha(path) != file['sha256']:raise ValueError('Baker input differs from actual phone bytes')
            actual.append({k:file[k] for k in ['path','bytes','sha256']})
        if actual != status['middlewareFiles' if args.middleware else 'assetFiles' if args.assets else 'codeFiles']:raise ValueError('Exported current input differs from live receipt')
        cached = ROOT/'Reports/local/gta-readiness/GTA5.exe'
        receipt.update(status=('CURRENT_TELEGRAM_GTA_MIDDLEWARE_RECOVERED_AND_BOUND_FOR_MAC_PREPARATION_NOT_GAMEPLAY' if args.middleware else
                               'CURRENT_TELEGRAM_GTA_ASSETS_RECOVERED_AND_BOUND_FOR_MAC_PREPARATION_NOT_GAMEPLAY' if args.assets else
                               'CURRENT_TELEGRAM_GTA_CODE_RECOVERED_AND_BOUND_FOR_MAC_PREPARATION_NOT_GAMEPLAY'),
            liveTelegram=True,files=actual,metadataPartsResolved=status['metadataPartsResolved'],
            cachedOriginalExecutableMatchesCurrentTelegram=sha(cached)==sha(out/'Source/GTA5.exe') if not (args.assets or args.middleware) and cached.exists() else False,
            existingAccountPreserved=True,gameAssetsPatched=False,originalMetadataModified=False)
        print(json.dumps({k:receipt[k] for k in ['status','metadataPartsResolved','cachedOriginalExecutableMatchesCurrentTelegram']}),flush=True)
    except BaseException as error:
        receipt['failure'] = type(error).__name__+': '+str(error);raise
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        receipt['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':main()

#!/usr/bin/env python3
"""Compile/test the native Play coordinator with explicit local protocol fixtures."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import shlex
import subprocess
import build_hallow_gamestream as core
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'CloudGaming/gameStream'
FILES=['HallowCloudAPI.swift','HallowCloudPlaySession.swift','HallowCloudUpload.swift','HallowSavedCatalog.swift','HallowGamePreparation.swift','HallowVerifiedGameSource.swift','HallowRemoteGamePreparation.swift','remote_preparation_probe.swift','HallowGameStreamControl.swift','HallowGameStreamHTTP.swift','HallowPairCrypto.c','HallowPairCrypto.h','HallowExistingTelegram.swift','existing_telegram_probe.swift','cloud_play_probe.swift','cloud_library_probe.swift','cloud_upload_probe.swift','cloud_catalog_library_probe.swift']
MODEL=ROOT/'Reports/local/webkit-memory-20261014/game 2/jsnow/ios/JsnowPlayer/HaloCloudLibrary.swift'
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--existing-upload-metadata',type=Path,help='Read only the saved upload JSON, never game files or Telegram')
    a=p.parse_args()
    processes=core.output(['ps','-Ao','comm']).splitlines()
    if any(Path(x.strip()).name in {'xcodebuild','swift-frontend','swiftc','clang','cmake','make','ld'} for x in processes): raise SystemExit('Build lane occupied')
    inputs={str(f.relative_to(ROOT)):core.sha(f) for f in [*[SOURCE/n for n in FILES],MODEL,SOURCE/'test_cloud_http.py',ROOT/'CloudGaming/server/hallow_cloud/__main__.py',Path(__file__).resolve()]}
    folder=a.output.resolve();folder.mkdir(parents=True,exist_ok=False)
    receipt={'status':'INCOMPLETE','date':datetime.now(timezone.utc).isoformat(),'sourceSHA256':inputs,'commands':[],'phoneUsed':False,'liveService':False}
    with (ROOT/'Reports/local/wine-pipeline.log').open('a') as log:log.write('\nHALLOW CLOUD PLAY '+receipt['date']+' sole sequential C/Swift jobs2 '+folder.name+'\n')
    def run(command,name,timeout=180):
        receipt['commands'].append(list(map(str,command)))
        receipt['activeStage']=name
        with (folder/name).open('w') as log:subprocess.run(list(map(str,command)),cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=timeout)
        receipt['completedStage']=name
    try:
        flags=shlex.split(core.output(['pkg-config','--cflags','libcrypto']))
        libs=shlex.split(core.output(['pkg-config','--libs','libcrypto']))
        run(['xcrun','clang','-O2','-Wall','-Wextra','-Werror',*flags,'-I',SOURCE,'-c',SOURCE/'HallowPairCrypto.c','-o',folder/'crypto.o'],'crypto-build.log')
        swift=[SOURCE/n for n in FILES if n.endswith('.swift')]
        # Protocol/model assertions are not timing benchmarks. Avoid expensive
        # optimization on the constrained engineering Mac. Compile one module
        # to avoid repeatedly loading the full fixture in per-file frontends.
        # The native application is independently built in Release mode.
        run(['xcrun','swiftc','-Onone','-whole-module-optimization','-j','2','-swift-version','5','-parse-as-library','-num-threads','2',
             '-D','HALLOW_GAMESTREAM','-D','JSNOW_TDLIB','-D','HALLOW_CLOUD_MODEL_TEST',
             '-import-objc-header',SOURCE/'HallowPairCrypto.h',*swift,MODEL,folder/'crypto.o',*libs,'-o',folder/'cloud-play-probe'],'swift-build.log')
        run([folder/'cloud-play-probe'],'probe.json',timeout=30)
        receipt['fixture']=json.loads((folder/'probe.json').read_text())
        receipt['fixture']['catalogRecoveryWithoutService']=True
        receipt['fixture']['catalogPublishWithoutExecutorAndIdempotentRetry']=True
        receipt['fixture']['catalogLateAccountSwitchDiscarded']=True
        receipt['fixture']['existingSessionBridgeAndCacheRoot']=True
        receipt['fixture']['automaticVerifiedSourcePreparation']=True
        receipt['fixture']['persistedInspectionAvoidsPayloadRepeat']=True
        receipt['fixture']['interruptedInspectionCannotStayPreparingOrPublishStaleReport']=True
        if a.existing_upload_metadata:
            metadata=a.existing_upload_metadata.resolve()
            before=core.sha(metadata)
            run([folder/'cloud-play-probe','--upload-metadata',metadata],'existing-upload-metadata.json')
            receipt['existingUploadMetadata']=json.loads((folder/'existing-upload-metadata.json').read_text())
            receipt['existingUploadMetadata']['inputSHA256']=before
            if core.sha(metadata)!=before:raise RuntimeError('Original upload metadata changed')
        spec=importlib.util.spec_from_file_location('hallow_cloud_http_fixture',SOURCE/'test_cloud_http.py')
        fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
        receipt['httpsFixture']=fixture.run(folder/'cloud-play-probe',folder)
        if any(core.sha(ROOT/n)!=h for n,h in inputs.items()):raise RuntimeError('Sources changed during checks')
        receipt['binarySHA256']=core.sha(folder/'cloud-play-probe');receipt['status']='PASS'
    except Exception as error:
        receipt['failure']={'stage':receipt.get('activeStage'),'type':type(error).__name__,
                            'returncode':getattr(error,'returncode',None),
                            'timeoutSeconds':getattr(error,'timeout',None)}
        raise
    finally:
        receipt['completedUTC']=datetime.now(timezone.utc).isoformat()
        (folder/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with (ROOT/'Reports/local/wine-pipeline.log').open('a') as log:log.write('HALLOW CLOUD PLAY DONE '+receipt['status']+' '+folder.name+' lane released\n')
    print(json.dumps({'status':receipt['status'],'receipt':str(folder/'receipt.json')}))
if __name__=='__main__':main()

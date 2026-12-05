#!/usr/bin/env python3
"""Type-check the actual unified HALLOW upload/library/account sources for iOS.

Uses real production Swift sources and C bridge declarations; no test types,
signing, app installation, account connection, game or server execution.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from build_hallow_unified_app import SWIFT

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    busy={'clang','clang++','swiftc','swift-frontend','xcodebuild','make','cmake','ld'}
    if any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise SystemExit('Build lane occupied')
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    stream=ROOT/'CloudGaming/gameStream'
    sources=[*[stream/name for name in SWIFT],stream/'HallowSavedCatalog.swift']
    sources += [ROOT/'PCGameRuntime/App'/name for name in ['PCGameRuntimeApp.swift','HallowUnifiedLibrary.swift','HallowUploadView.swift','TelegramDownloadsModel.swift','TelegramDownloadsView.swift']]
    sources += [ROOT/'PCGameRuntime/Core/Networking'/name for name in ['TelegramRangeReader.swift','TelegramFileState.swift','TelegramDownloadExport.swift']]
    sources += [ROOT/'Reports/local/webkit-memory-20261014/game 2/jsnow/ios/JsnowPlayer'/name for name in ['HaloCloudLibrary.swift','HaloCloudPlayView.swift']]
    tracked=sources+sorted(stream.glob('*.h'))+[ROOT/'RuntimeDeviceProbe/TelegramClientBridge.h',Path(__file__).resolve(),ROOT/'Scripts/build_hallow_unified_app.py']
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in tracked}
    receipt={'status':'INCOMPLETE','sourceSHA256':hashes,'commands':[],
             'phoneUsed':False,'telegramContacted':False,'gameExecuted':False,'appInstalled':False,'functionalTestsRun':False}
    for path in tracked:
        target=out/'sources'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes())
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:log.write('\nHALLOW PREPARATION IOS '+datetime.now(timezone.utc).isoformat()+' sole Swift typecheck jobs1 '+out.name+'\n')
    try:
        sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
        command=['xcrun','swiftc','-typecheck','-parse-as-library','-j','1','-num-threads','1','-swift-version','5',
                 '-target','arm64-apple-ios17.0','-sdk',sdk,'-D','HALLOW_GAMESTREAM','-D','JSNOW_TDLIB','-D','PC_HALLOW_UNIFIED_MAIN',
                 '-import-objc-header',stream/'HallowUnifiedBridge.h',
                 '-Xcc','-I'+str(ROOT/'ThirdParty/downloads/moonlight-common-c-421bd74/src'),*sources]
        receipt['commands'].append(list(map(str,command)))
        with (out/'typecheck.log').open('w') as log:
            subprocess.run(list(map(str,command)),cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
        if any(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest for name,digest in hashes.items()):
            raise RuntimeError('Source changed during typecheck')
        receipt['status']='ACTUAL_UNIFIED_IOS_SOURCES_TYPECHECKED_NOT_INSTALLED'
    finally:
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as log:log.write('HALLOW PREPARATION IOS DONE '+receipt['status']+' lane released\n')
    print(receipt['status'])


if __name__=='__main__':main()

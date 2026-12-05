#!/usr/bin/env python3
"""Qualify owned held-session save continuation without a live account/game."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    with Path(path).open('rb')as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(ROOT/'Reports/local')
    protected=ROOT/'Reports/local/jsnow-gta-intake-20261109'
    assert out!=protected and protected not in out.parents
    assert not out.exists()
    lane=ROOT/'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy={'swiftc','swift-frontend','xcodebuild','clang','clang++','make','cmake','ld','owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in
                   subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    sources=[ROOT/'CloudGaming/gameStream'/name for name in
             ('HallowSavedCatalog.swift','HallowNativeUpload.swift','HallowNativeSaves.swift','HallowGamePreparation.swift')]
    probe=ROOT/'CloudGaming/gameStream/save_continuation_probe.swift'
    hook=ROOT/'PCGameRuntime/App/HallowPreparedLibrary.swift'
    tracked=[*sources,probe,hook,Path(__file__).resolve()]
    receipt=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={str(path.relative_to(ROOT)):sha(path)for path in tracked},commands=[],
        liveTelegram=False,phoneUsed=False,gameExecuted=False,heldPlayerExecuted=False,
        uiHookSourceBound=True,uiHookBuilt=False)
    out.mkdir()

    def run(command,label,timeout=300):
        command=list(map(str,command));receipt['commands'].append(command)
        with (out/(label+'.stdout')).open('w')as output,(out/(label+'.stderr')).open('w')as error:
            subprocess.run(command,cwd=ROOT,stdout=output,stderr=error,check=True,timeout=timeout)
        return (out/(label+'.stdout')).read_text()

    with lane.open('a')as log:log.write('\nHALLOW held save continuation sole Swift lane '+out.name+'\n')
    try:
        for source in tracked:
            target=out/'sources'/source.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(source.read_bytes())
        flags=['-swift-version','5','-j','1','-num-threads','1','-parse-as-library','-warnings-as-errors']
        staged=[out/'sources'/source.relative_to(ROOT)for source in sources]
        staged_probe=out/'sources'/probe.relative_to(ROOT)
        run(['xcrun','swiftc','-Onone','-sanitize=address',*flags,*staged,staged_probe,
             '-o',out/'save-continuation-probe'],'host-build')
        controls=json.loads(run([out/'save-continuation-probe'],'host-checks',90))
        assert controls['status']=='OWNED_HELD_SAVE_CONTINUATION_CONTRACTS_CHECKED_NOT_GAMEPLAY'
        assert controls['checkCount']==len(controls['checks'])==18
        assert controls['rejectedCount']==len(controls['rejectedControls'])==14
        assert not any(controls[key]for key in ('liveTelegram','phoneUsed','gameExecuted','heldPlayerExecuted'))
        receipt['controls']=controls
        declaration=staged_probe.read_text().split('protocol HaloCloudTelegramRequesting {',1)[1].split('\n}',1)[0]
        types=out/'ExistingTypes.swift';types.write_text('import Foundation\nprotocol HaloCloudTelegramRequesting {'+declaration+'\n}\n')
        sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
        run(['xcrun','swiftc','-O',*flags,'-target','arm64-apple-ios18.0','-sdk',sdk,
             '-module-name','HallowSaveContinuation','-emit-library','-static',*staged,types,
             '-o',out/'libHallowSaveContinuation.a'],'ios-build')
        assert all(sha(ROOT/name)==digest for name,digest in receipt['sourceSHA256'].items())
        receipt.update(status='OWNED_SAVE_CONTINUATION_AND_IOS_MODULE_CHECKED_NOT_GAMEPLAY',
            completedUTC=datetime.now(timezone.utc).isoformat())
    except BaseException as error:
        receipt['failure']=type(error).__name__+': '+str(error)
        raise
    finally:
        receipt['artifactSHA256']={str(path.relative_to(out)):sha(path)for path in out.rglob('*')if path.is_file()and path.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a')as log:log.write('HALLOW held save continuation DONE '+receipt['status']+' lane released\n')
    print(json.dumps(dict(status=receipt['status'],checks=controls['checkCount'],rejections=controls['rejectedCount'])))


if __name__=='__main__':main()

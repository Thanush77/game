#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check owned legacy baker input, byte preservation and rejection; build for iOS."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    busy = {'swiftc','swift-frontend','xcodebuild','clang','clang++','make','cmake','ld'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()):
        raise ValueError('Build lane occupied')
    out = args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names = ['CloudGaming/gameStream/HallowSavedCatalog.swift','CloudGaming/gameStream/HallowLegacyBakeInput.swift',
             'CloudGaming/gameStream/legacy_bake_input_probe.swift',str(Path(__file__).resolve().relative_to(ROOT))]
    receipt = dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),commands=[],
                   sourceSHA256={n:sha(ROOT/n) for n in names},liveTelegram=False,phoneUsed=False,gameExecuted=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:log.write('\nJSNOW LEGACY BAKE INPUT sole Swift ASan/iOS lane '+out.name+'\n')
    def run(command,label,timeout=300):
        command = list(map(str,command));receipt['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as o,(out/(label+'.stderr')).open('w') as e:
            subprocess.run(command,cwd=ROOT,stdout=o,stderr=e,check=True,timeout=timeout)
        return (out/(label+'.stdout')).read_text()
    try:
        for name in names:
            target = out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
        common = ['xcrun','swiftc','-whole-module-optimization','-j','1','-num-threads','1','-swift-version','5','-parse-as-library']
        sources = [out/'sources'/n for n in names[:3]]
        run([*common,'-Onone','-sanitize=address',*sources,'-o',out/'checks'],'host-build')
        checks = json.loads(run([out/'checks'],'controls',60));assert checks['tests']>=21
        receipt['controls'] = checks
        sdk = run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run([*common,'-O','-target','arm64-apple-ios18.0','-sdk',sdk,'-module-name','HallowLegacyBakeInput',
             '-emit-library','-static',*sources[:2],'-o',out/'libHallowLegacyBakeInput.a'],'ios-build')
        assert all(sha(ROOT/n)==h for n,h in receipt['sourceSHA256'].items())
        receipt['archiveSHA256'] = sha(out/'libHallowLegacyBakeInput.a')
        receipt['status'] = 'LEGACY_BAKER_INPUT_BYTES_AND_REJECTIONS_VERIFIED_WITH_ARM64_IOS_COMPILATION'
    except BaseException as error:
        receipt['failure'] = type(error).__name__+': '+str(error);raise
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        receipt['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as log:log.write('JSNOW LEGACY BAKE INPUT DONE '+receipt['status']+' lane released\n')
    print(json.dumps(dict(status=receipt['status'],cases=checks['tests'])))


if __name__=='__main__':main()

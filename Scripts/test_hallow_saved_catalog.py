#!/usr/bin/env python3
"""Offline catalog codec/foreground protocol qualification; never connects Telegram."""
from __future__ import annotations
import argparse
import base64
import copy
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'CloudGaming/gameStream'
sys.path.insert(0,str(ROOT/'CloudGaming/server'))
from hallow_cloud.catalog import CatalogCommit,canonical


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--existing-upload-metadata',type=Path)
    args=parser.parse_args()
    comm=subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()
    if any(Path(v.strip()).name in {'xcodebuild','swiftc','swift-frontend','clang','clang++','make','cmake','ld'} for v in comm):raise SystemExit('Build lane occupied')
    sources=[SOURCE/'HallowSavedCatalog.swift',SOURCE/'catalog_probe.swift',ROOT/'CloudGaming/server/hallow_cloud/catalog.py',ROOT/'CloudGaming/server/tests/test_catalog.py',Path(__file__).resolve()]
    output=args.output.resolve();output.mkdir(parents=True,exist_ok=False)
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in sources},
        'commands':[],'telegramContacted':False,'phoneUsed':False,'gameBytesRead':0,'gameExecuted':False,'gameplayQualified':False}
    pipeline=ROOT/'Reports/local/wine-pipeline.log'
    with pipeline.open('a') as f:f.write('\nHALLOW SAVED CATALOG '+receipt['startedUTC']+' sole sequential Python/Swift threads2 '+output.name+'\n')
    def run(command,log,timeout=120,cwd=ROOT):
        receipt['commands'].append(list(map(str,command)))
        with (output/log).open('w') as f:subprocess.run(list(map(str,command)),cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)
    try:
        run([sys.executable,'-m','unittest','discover','-s','tests','-p','test_catalog.py','-v'],'python.log',cwd=ROOT/'CloudGaming/server')
        binary=output/'catalog-probe'
        run(['xcrun','swiftc','-O','-swift-version','5','-parse-as-library','-num-threads','2',
            SOURCE/'HallowSavedCatalog.swift',SOURCE/'catalog_probe.swift','-o',binary],'swift-build.log')
        run([binary],'swift-controls.json',30)
        receipt['swiftControls']=json.loads((output/'swift-controls.json').read_text())
        if receipt['swiftControls']['status']!='PASS_CATALOG_CONTROLS_ONLY':raise RuntimeError('Native catalog controls not passing')
        # ASCII, Unicode/surrogates/line separators, Int64 owner and max file index.
        basic={'version':1,'chat':42,'game':'FixtureGame','files':[{'index':0,'path':'game.exe','size':2,'parts':[{'offset':0,'size':2,'message':11*(1<<20)}]}]}
        variants=[basic]
        unicode=copy.deepcopy(basic);unicode['files'][0]['path']='données/世界😀\u2028\x7f.rpf';variants.append(unicode)
        big=copy.deepcopy(basic);big['chat']=(1<<63)-1;big['files'][0]['index']=(1<<32)-1;variants.append(big)
        empty=copy.deepcopy(basic);empty['files'].append({'index':1,'path':'empty','size':0,'parts':[]});variants.append(empty)
        vectors=[]
        for raw in variants:
            data=json.dumps(raw).encode();commit=CatalogCommit.create(data,raw['chat'])
            vectors.append({'owner':raw['chat'],'inventory_b64':base64.b64encode(data).decode(),'commit_b64':base64.b64encode(commit.data).decode()})
        interop=output/'interop';interop.mkdir();(interop/'python-vectors.json').write_text(json.dumps(vectors))
        run([binary,'--vectors',interop],'interop.json')
        returned=json.loads((interop/'swift-vectors.json').read_text())
        for result in returned:
            commit=CatalogCommit.read(base64.b64decode(result['commit_b64']),result['owner'])
            if commit.digest!=result['digest']:raise RuntimeError('Cross-language digest mismatch')
        receipt['crossLanguageVectors']=len(returned)
        if args.existing_upload_metadata:
            metadata=args.existing_upload_metadata.resolve();before=sha(metadata)
            run([binary,metadata],'existing-upload-offline.json')
            receipt['existingUploadOffline']=json.loads((output/'existing-upload-offline.json').read_text())
            receipt['existingUploadInputSHA256']=before
            if sha(metadata)!=before:raise RuntimeError('Existing upload metadata changed')
        if any(sha(ROOT/p)!=digest for p,digest in receipt['sourceSHA256'].items()):raise RuntimeError('Sources changed during checks')
        receipt['binarySHA256']=sha(binary);receipt['status']='PASS_OFFLINE_CATALOG_COMPONENTS'
    except Exception as error:
        receipt['error']=str(error)
        for name in ['python.log','swift-build.log','swift-controls.json','interop.json']:
            p=output/name
            if p.exists():print(name+'\n'+'\n'.join(p.read_text(errors='replace').splitlines()[-30:]))
        raise
    finally:
        receipt['completedUTC']=datetime.now(timezone.utc).isoformat()
        (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with pipeline.open('a') as f:f.write('HALLOW SAVED CATALOG DONE '+receipt['status']+' '+output.name+' lane released\n')
    print(json.dumps({'status':receipt['status'],'nativeControls':receipt['swiftControls']['tests'],
        'crossLanguageVectors':receipt['crossLanguageVectors'],'receipt':str(output/'receipt.json')},indent=2))

if __name__=='__main__':main()

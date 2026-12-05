#!/usr/bin/env python3
"""Validate paired original GTA VS/PS libraries on the Mac Metal driver.

Interface/pipeline candidate only. No original game draw or image is produced.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('libraries','inputs','layouts','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    busy={'make','cmake','clang','clang++','ld','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()),'Sole build/run lane occupied'
    compiled,original,layout=read(a.libraries/'receipt.json'),read(a.inputs),read(a.layouts)
    assert compiled['status']=='ACTUAL_ORIGINAL_GTA_DRAW_STAGES_COMPILED_AND_RESOURCE_REGISTERS_CHECKED_NOT_RENDERED'
    assert compiled['inputsReceiptSHA256']==sha(a.inputs) and compiled['layoutReceiptSHA256']==sha(a.layouts)
    for folder,record in ((a.libraries,compiled),(a.inputs.parent,original),(a.layouts.parent,layout)):
        for name,digest in record.get('artifactSHA256',{}).items():assert sha(folder/name)==digest,name
        for name,digest in record['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    app=out/'OriginalDrawPipelineProof.app';app.mkdir()
    sources=['Scripts/check_jsnow_material_draw_pipelines.py','jsnow/Bakery/ShaderMaterialPipelineProof.mm']
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n:sha(ROOT/n) for n in sources},librariesReceiptSHA256=sha(a.libraries/'receipt.json'),
        inputsReceiptSHA256=sha(a.inputs),layoutsReceiptSHA256=sha(a.layouts),commands=[],
        gameDrawIssued=False,gameFrameProduced=False,originalRenderStatesQualified=False,phoneUsed=False,gameplayQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW ORIGINAL DRAW PIPELINE sole Mac build/driver lane '+out.name+'\n')
    def run(cmd,label):
        cmd=list(map(str,cmd));report['commands'].append(cmd)
        process=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
        (out/(label+'.stdout')).write_bytes(process.stdout);(out/(label+'.stderr')).write_bytes(process.stderr)
        process.check_returncode()
    try:
        exe=app/'OriginalDrawPipelineProof'
        run(['xcrun','clang++','-std=c++20','-target','x86_64-apple-macos14.0','-O2','-fobjc-arc','-fblocks',
            '-Wall','-Wextra','-Werror',ROOT/'jsnow/Bakery/ShaderMaterialPipelineProof.mm',
            '-framework','AppKit','-framework','Metal','-framework','Foundation','-o',exe],'build')
        (app/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier='local.JsnowMaterialDrawPipelines',
            CFBundleExecutable=exe.name,CFBundleName='JSNOW Original Draw Pipeline Proof',CFBundlePackageType='APPL',
            CFBundleVersion='1',CFBundleShortVersionString='1.0',LSMinimumSystemVersion='14.0',LSUIElement=True)))
        run(['codesign','--force','--sign','-','--timestamp=none',app],'sign')
        dest=out/'driver.json'
        run(['open','-n',app,'--args','--libraries',a.libraries.resolve(),'--inputs',a.inputs.resolve(),
             '--layouts',a.layouts.resolve(),'--output',dest],'launch')
        deadline=time.monotonic()+30
        while not dest.exists() and time.monotonic()<deadline:time.sleep(0.25)
        assert dest.exists(),'No bounded Mac driver report'
        driver=read(dest);report['driverResult']=driver
        assert not driver['gameDrawIssued'] and not driver['gameFrameProduced'] and not driver['phoneUsed']
        report['status']=('ORIGINAL_GTA_DRAW_STAGE_INTERFACES_ACCEPTED_BY_MAC_METAL_DRIVER_NOT_RENDERED' if driver['passed']
            else 'ORIGINAL_GTA_DRAW_PIPELINE_DRIVER_BOUNDARIES_RETAINED_NOT_RENDERED')
        for name,digest in report['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW ORIGINAL DRAW PIPELINE DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],pipelines=len(report.get('driverResult',{}).get('pipelines',[])),passed=sum(bool(p['passed']) for p in report.get('driverResult',{}).get('pipelines',[])))))


if __name__=='__main__':main()

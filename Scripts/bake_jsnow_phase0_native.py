#!/usr/bin/env python3
"""Bake the complete selected title's QuakeC gameplay into native code offline."""
import argparse
from datetime import datetime,timezone
import hashlib,json,subprocess
from pathlib import Path
import jsnow_qc_bake

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('base-build','compat-build','pak','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();base=a.base_build.resolve();compat=a.compat_build.resolve()
    old=json.loads((base/'receipt.json').read_text());fixed=json.loads((compat/'receipt.json').read_text())
    for folder,receipt in [(base,old),(compat,fixed)]:
        if receipt['status']!='PHASE0_NATIVE_SOURCE_CORE_BUILT_NOT_GAMEPLAY':raise ValueError('Verified native input build required')
        for n,h in receipt['sourceSHA256'].items():
            if sha(ROOT/n)!=h:raise ValueError('Build source changed: '+n)
        if sha(folder/'libjsnow_phase0.a')!=receipt['librarySHA256']:raise ValueError('Build archive changed')
    if old['target']!=fixed['target'] or old['revision']!=fixed['revision']:raise ValueError('Native build target mismatch')
    active=subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()
    if any(Path(n.strip()).name in {'make','cmake','clang','clang++','swiftc','swift-frontend','xcodebuild','ld'} for n in active):raise ValueError('Build lane occupied')
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);overlay=out/'overlays';overlay.mkdir();objects=out/'objects';objects.mkdir()
    source=ROOT/'ThirdParty/downloads/jsnow-phase0-tyrquake'/('tyrquake-'+old['revision'])
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'target':old['target'],'revision':old['revision'],
             'sourceSHA256':dict(fixed['sourceSHA256']),'baseReceiptSHA256':sha(base/'receipt.json'),'compatReceiptSHA256':sha(compat/'receipt.json'),
             'pakSHA256':sha(a.pak),'commands':[],'phoneUsed':False,'gameExecuted':False,'phase0Complete':False}
    for path in [Path(__file__).resolve(),ROOT/'Scripts/jsnow_qc_bake.py']:
        receipt['sourceSHA256'][str(path.relative_to(ROOT))]=sha(path)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW NATIVE GAMEPLAY BAKE sole sequential lane '+out.name+'\n')
    def run(command,label,cwd=ROOT):
        command=list(map(str,command));receipt['commands'].append(command)
        (out/'progress.json').write_text(json.dumps({'stage':label}))
        with (out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=cwd,stdout=so,stderr=se,timeout=180,check=True)
    try:
        generated,metadata=jsnow_qc_bake.generate(a.pak,source,overlay)
        run(['xcrun','ar','-x',compat/'libjsnow_phase0.a'],'extract',objects)
        for name,text in generated.items():
            unit=overlay/name;unit.write_text(text)
            candidates=[c for c in old['commands'] if '-c' in c and Path(c[c.index('-c')+1]).name==name]
            if len(candidates)!=1:raise ValueError('Original compilation command missing')
            command=candidates[0].copy();member=Path(command[command.index('-o')+1]).name
            if not (objects/member).is_file():raise ValueError('Native archive member missing')
            command[command.index('-c')+1]=str(unit);command[command.index('-o')+1]=str(objects/member)
            command[command.index('-MF')+1]=str(overlay/(name+'.d'))
            command[command.index('-O2')]='-O1' # Bound compile cost of the complete generated program.
            command[2:2]=['-I'+str(source/'common')]
            run(command,name)
        library=out/'libjsnow_phase0.a';run(['xcrun','libtool','-static','-o',library,*sorted(objects.glob('*.o'))],'archive')
        for path in overlay.iterdir():
            if path.suffix in ('.c','.inc','.json'):
                receipt['sourceSHA256'][str(path.relative_to(ROOT))]=sha(path)
        receipt.update(status='PHASE0_NATIVE_SOURCE_CORE_BUILT_NOT_GAMEPLAY',library=str(library),librarySHA256=sha(library),
                       gameLogic='baked-native-gameplay-blocks',gameplayBake=metadata,
                       runtimeOpcodeDecoding=False,runtimeCodeGeneration=False,
                       originalGameDataChanged=False,unitCount=len(list(objects.glob('*.o'))))
        if sha(a.pak)!=receipt['pakSHA256']:raise ValueError('Original PAK changed during preparation')
    except BaseException as e:receipt['failure']=type(e).__name__+': '+str(e);raise
    finally:
        receipt['finishedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW NATIVE GAMEPLAY BAKE DONE '+receipt['status']+' lane released\n')
    print(json.dumps({'status':receipt['status'],'nativeStatements':metadata['statementCount'],'target':old['target']}))


if __name__=='__main__':main()

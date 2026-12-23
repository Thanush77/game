#!/usr/bin/env python3
"""Sequential local verification. No signing/install, account or game access."""
import argparse,hashlib,json,os,re,signal,subprocess
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REPO=next(p for p in ROOT.parents if (p/'CloudGaming/gameStream').is_dir())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if any(Path(s.strip()).name in {'xcodebuild','swift-frontend','swiftc','clang','cmake','make','ld'}
           for s in subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()):raise SystemExit('Build lane occupied')
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    sources=[*ROOT.glob('ios/*.swift'),*ROOT.glob('halo_stream/*.py'),*ROOT.glob('Tools/*.py'),*ROOT.glob('Tools/*.swift'),
        *ROOT.glob('Tests/*'),ROOT/'Package.swift',ROOT/'ios/Info.plist',ROOT/'test_halo.py',ROOT/'test_protocol_hardened.py',ROOT/'bench.py',ROOT/'protocol_vectors.json']
    inputs={str(f.relative_to(ROOT)):sha(f) for f in sources}
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':inputs,'checks':{},
        'signed':False,'installed':False,'phoneUsed':False,'liveGame':False,'gameplayQualified':False,'commands':[]}
    python=ROOT/'.venv/bin/python';pipeline=REPO/'Reports/local/wine-pipeline.log'
    def run(command,name,timeout=120,allowed=(0,)):
        command=list(map(str,command));receipt['commands'].append(command)
        with (out/name).open('w') as log:
            proc=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            try:code=proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
                raise
        if code not in allowed:raise RuntimeError(f'{name} failed with exit code {code}')
        return code
    with pipeline.open('a') as log:log.write('\nHALO RELEASE FINAL '+datetime.now(timezone.utc).isoformat()+' sole sequential builds jobs2\n')
    try:
        run([python,'-m','unittest','test_halo','test_protocol_hardened','-v'],'python-tests.log')
        count=int(re.search(r'Ran (\d+) tests',(out/'python-tests.log').read_text())[1])
        receipt['checks']['python']={'status':'PASS','tests':count};print({'pythonTests':count},flush=True)
        run(['xcrun','swift','test','--package-path',ROOT,'--scratch-path',ROOT/'verification/swift-build','--jobs','2'],'swift-tests.log',180)
        counts=re.findall(r'Executed (\d+) tests',(out/'swift-tests.log').read_text())
        receipt['checks']['swift']={'status':'PASS','tests':max(map(int,counts))};print({'swiftTests':max(map(int,counts))},flush=True)
        prior=json.loads((ROOT/'verification/corpus-receipt.json').read_text())
        for name in ['ios/HaloProtocol.swift','ios/HaloReassembler.swift','Tools/wire_probe.swift','Tools/make_wire_corpus.py']:
            if sha(ROOT/name)!=prior['sourceSHA256'][name]:raise RuntimeError('Native corpus compiler/generator input changed')
        if prior['status']!='PASS' or sha(ROOT/'verification/wire-probe-asan')!=prior['binarySHA256'] or sha(ROOT/'verification/packet-corpus.json')!=prior['corpusSHA256']:raise RuntimeError('Native corpus evidence changed')
        receipt['checks']['nativeASanCorpus']={'status':'PASS','verifiedReuseOf':'verification/corpus-receipt.json',
            'cases':prior['corpusGeneration']['cases'],'packets':prior['corpusGeneration']['packets'],
            'scope':'Actual compiled assembler/generator source and artifact hashes unchanged; earlier run retained'}
        run([python,ROOT/'Tools/make_media_fixture.py',out/'media-fixture.json'],'media-fixture-generation.log')
        run(['xcrun','swiftc','-parse-as-library','-swift-version','5','-O','-num-threads','2','-target','x86_64-apple-macos14.0',
             ROOT/'ios/HaloProtocol.swift',ROOT/'ios/HaloVideoDecoder.swift',ROOT/'Tools/receiver_probe.swift','-o',out/'receiver-probe'],'decoder-build.log',180)
        run([out/'receiver-probe',out/'media-fixture.json'],'decoder-results.json',60,allowed=(0,2))
        receipt['checks']['macHardwareDecoder']=json.loads((out/'decoder-results.json').read_text());print({'macHardwareDecoder':receipt['checks']['macHardwareDecoder']['status']},flush=True)
        run([python,ROOT/'Tools/build_ios.py','--output',out/'ios-app'],'ios-builder.log',660)
        receipt['checks']['iosBuild']=json.loads((out/'ios-app/receipt.json').read_text());print({'iosBuild':receipt['checks']['iosBuild']['status']},flush=True)
        run([python,'bench.py','--frames','600','--case','3','--out',out/'codec-loss.json'],'codec-loss.log',120)
        trial=json.loads((out/'codec-loss.json').read_text())[0]
        valid='error' not in trial and trial.get('link',{}).get('send_blocked')==0
        passed=valid and trial.get('delivery_pct',0)>=95 and trial.get('decode_errors')==0 and trial.get('reassembly',{}).get('fragments_repaired',0)>0
        receipt['checks']['syntheticLossRegression']={'status':'PASS' if passed else 'UNQUALIFIED','validUnblockedRun':valid,'result':trial}
        receipt['changedInputs']=[n for n,h in inputs.items() if sha(ROOT/n)!=h]
        if receipt['changedInputs']:raise RuntimeError('Sources changed during verification')
        receipt['status']='PASS_COMPONENTS' if passed and receipt['checks']['macHardwareDecoder']['status']=='PASS' else 'PARTIAL'
    except Exception as error:
        receipt['error']=str(error);raise
    finally:
        receipt['completedUTC']=datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with pipeline.open('a') as log:log.write('HALO RELEASE FINAL DONE '+receipt['status']+' lane released\n')
    print(json.dumps({'status':receipt['status'],'receipt':str(out/'receipt.json'),'gameplayQualified':False}))
if __name__=='__main__':main()

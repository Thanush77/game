#!/usr/bin/env python3
"""Inspect the actual reverse-conversion request and its literal pointer stores."""
import argparse,copy,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def analyze(record,manifest):
    assert record['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and not record.get('failure')
    r=record['result'];assert r['status']==9 and not r['apiTraceTruncated'] and r['resumeAddress']=='0x141812b38'
    call=r['apiTrace'][-1]
    assert call['call']==133 and call['function']=='WideCharToMultiByte' and call['handled']==0
    assert call['arguments']==['0x4e4','0x0','0x7000f420','0x100']
    assert [v['value']for v in call['stackArgumentSlots']]==['0x7000fa60','0x100']
    assert all(v['readable']and not v['overflow']for v in call['stackArgumentSlots'])
    assert call['lastErrorBefore']==call['lastErrorAfter']==0 and call['raxBefore']==call['raxAfter']
    literal={0x1812afe:'33c9',0x1812b00:'85c0',0x1812b02:'743c',0x1812b04:'8b4570',
        0x1812b07:'33d2',0x1812b09:'48894c2438',0x1812b0e:'448bce',0x1812b11:'4c8bc3',
        0x1812b14:'48894c2430',0x1812b19:'85c0',0x1812b1b:'750b',0x1812b1d:'894c2428',
        0x1812b21:'48894c2420',0x1812b26:'eb0d',0x1812b28:'89442428',0x1812b2c:'488b4568',
        0x1812b30:'4889442420',0x1812b35:'418bce',0x1812b38:'ff155e1a0c00'}
    ops={int(k):v for k,v in manifest['operations'].items()}
    for address,encoding in literal.items():assert ops[address]['bytes']==ops[address]['guardExpectedBytes']==encoding
    entry,target,end=0x18128bc,0x1812b38,0x1812b8c
    graph={}
    for address,o in ops.items():
        if not entry<=address<end:continue
        control=o.get('control')
        successors=[address+o['length']]if control in {'call','indirect-call'}else o.get('successors',[])
        graph[address]={n for n in successors if entry<=n<end}
    reached=set();todo=[entry]
    while todo:
        n=todo.pop()
        if n in reached:continue
        assert n in graph;reached.add(n);todo.extend(graph[n])
    assert target in reached
    parents={n:{p for p in reached if n in graph[p]}for n in reached}
    dom={n:({entry}if n==entry else set(reached))for n in reached}
    while True:
        new={n:({entry}if n==entry else {n}|set.intersection(*(dom[p]for p in parents[n])))for n in reached}
        if new==dom:break
        dom=new
    required={0x1812afe,0x1812b07,0x1812b09,0x1812b14}
    assert required<=dom[target]
    rsp=int(call['stackPointer'],16);assert rsp==0x7000f3c8
    return dict(status='ACTUAL_REVERSE_CALL_WITH_CONDITIONAL_LITERAL_POINTER_PROOF_NOT_GAMEPLAY',
        actualFirstSixArguments=call['arguments']+[v['value']for v in call['stackArgumentSlots']],
        inferredOptionalPointerWords=[dict(position=7,address=hex(rsp+56),value='0x0'),dict(position=8,address=hex(rsp+64),value='0x0')],
        optionalWordsSeparatelyCaptured=False,
        inferenceCondition='Execution follows the observed caller function entry and prepared intraprocedural control flow; calls return to their fallthroughs',
        zeroStoresDominateReachedCall=True,literalInstructionCount=len(literal),intraproceduralNodes=len(reached),
        source512BytesSeparatelyCaptured=False,independentWindowsOracle=False,gameplayQualified=False)
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    capture=BASE/'gta-default-locale-startup-v1/receipt.json';r=read(capture)
    prep=BASE/'gta-case-map-code-v1';m=read(prep/'prepared/manifest.json')
    assert sha(prep/'receipt.json')==r['preparedReceiptSHA256'] and sha(prep/'prepared/manifest.json')==r['manifestSHA256']
    for n,h in r['artifactSHA256'].items():assert sha(capture.parent/n)==h,n
    proof=analyze(r,m);rejected=[]
    for kind in ['changedStore','changedFlags','changedCapacity','inventedHandling']:
        rr,mm=copy.deepcopy(r),copy.deepcopy(m)
        if kind=='changedStore':mm['operations'][str(0x1812b14)]['bytes']='90'
        elif kind=='changedFlags':rr['result']['apiTrace'][-1]['arguments'][1]='0x400'
        elif kind=='changedCapacity':rr['result']['apiTrace'][-1]['stackArgumentSlots'][1]['value']='0xff'
        else:rr['result']['apiTrace'][-1]['handled']=1
        try:analyze(rr,mm)
        except AssertionError:rejected.append(kind)
        else:raise AssertionError('Changed evidence accepted: '+kind)
    proof.update(captureReceiptSHA256=sha(capture),manifestSHA256=sha(prep/'prepared/manifest.json'),
        inspectorSHA256=sha(Path(__file__)),changedEvidenceRejected=rejected)
    with a.output.open('x')as f:f.write(json.dumps(proof,indent=2)+'\n')
    print(json.dumps(proof))
if __name__=='__main__':main()

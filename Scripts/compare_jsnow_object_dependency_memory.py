#!/usr/bin/env python3
"""Explain same-stop snapshots using captured clock values and original cookie arithmetic."""
import argparse
import json
from pathlib import Path
from jsnow_object_dependencies import ROOT,BASE,PRIOR,read,sha
from analyze_jsnow_callback_transition import inspect as cookie_arithmetic
from inspect_jsnow_original_boundary_v9 import memory_views


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE);assert not out.exists()
    folder=BASE/'gta-object-dependencies-startup-v1'
    before,after=read(PRIOR/'receipt.json'),read(folder/'receipt.json')
    validation=read(BASE/'object-dependency-capture-validation-v1.json')
    assert validation['captureReceiptSHA256']==sha(folder/'receipt.json')
    assert validation['comparison']['all27027PriorAPIRecordsCompared']
    a,b=before['result'],after['result']
    manifest=read(BASE/'gta-object-reset-code-v2/prepared/manifest.json')
    proofs=[]
    for record in (before,after):
        view=dict(record,result=dict(record['result'],apiTrace=record['result']['apiTrace'][:62]))
        proofs.append(cookie_arithmetic(view,manifest['operations']))
    cookies=[int(x['cookie'],16)for x in proofs]
    clock_pairs={}
    for old,new in zip(a['apiTrace'],b['apiTrace'],strict=True):
        if old['function'] in ('QueryPerformanceCounter','GetSystemTimeAsFileTime'):
            clock_pairs[(old['outputAfter']['hex'],new['outputAfter']['hex'])]=old['call']
    same=0;explained=[]
    def compare_window(path,x,y):
        nonlocal same
        assert {k:v for k,v in x.items()if k!='hex'}=={k:v for k,v in y.items()if k!='hex'}
        if x==y:same+=1;return
        left,right=bytes.fromhex(x['hex']),bytes.fromhex(y['hex'])
        offsets=sorted({(i//8)*8 for i,(u,v)in enumerate(zip(left,right,strict=True))if u!=v})
        for offset in offsets:
            u,v=left[offset:offset+8],right[offset:offset+8];assert len(u)==len(v)==8
            pair=(u.hex(),v.hex());words=list(map(lambda z:int.from_bytes(z,'little'),(u,v)))
            evidence=dict(path=path,address=hex(int(x['address'],16)+offset),beforeHex=u.hex(),afterHex=v.hex())
            if pair in clock_pairs:evidence.update(kind='actualClockOutput',call=clock_pairs[pair])
            elif words==cookies:evidence.update(kind='originalDerivedCookie')
            else:
                stack=words[0]^cookies[0]
                assert words[1]^cookies[1]==stack and 0x70000000<=stack<=0x70010000,(path,offset)
                evidence.update(kind='cookieXorGuestStackValue',decodedValue=hex(stack),specificFrameLifetimeNotInferred=True)
            explained.append(evidence)
    left,right=dict(memory_views(a)),dict(memory_views(b))
    for path,x in left.items():
        if path.startswith(('result.apiTrace','result.sliceSamples')):continue
        compare_window(path,x,right[path])
    assert len(a['sliceSamples'])==len(b['sliceSamples'])==37
    for i,(x,y)in enumerate(zip(a['sliceSamples'],b['sliceSamples'],strict=True)):
        assert {k:v for k,v in x.items()if k!='stackMemory'}=={k:v for k,v in y.items()if k!='stackMemory'}
        compare_window('result.sliceSamples['+str(i)+'].stackMemory',x['stackMemory'],y['stackMemory'])
    for window,cookie in zip((a['textCookieWitnessesAtStop'][0],b['textCookieWitnessesAtStop'][0]),cookies,strict=True):
        assert int.from_bytes(bytes.fromhex(window['hex']),'little')==cookie
    result=dict(status='ALL_RETAINED_SAME_STOP_SNAPSHOTS_COMPARED_WITH_EXPLAINED_CLOCK_COOKIE_WORDS_NOT_GAMEPLAY',
        previousReceiptSHA256=sha(PRIOR/'receipt.json'),captureReceiptSHA256=sha(folder/'receipt.json'),
        validationSHA256=sha(BASE/'object-dependency-capture-validation-v1.json'),
        sourceSHA256={n:sha(ROOT/n)for n in ('Scripts/compare_jsnow_object_dependency_memory.py',
            'Scripts/analyze_jsnow_callback_transition.py','Scripts/inspect_jsnow_original_boundary_v9.py')},
        representativeRegisterFlagsXMMAndAddressSnapshotsCompared=37,identicalReadableWindows=same,
        explainedChangedWords=explained,originalCookieArithmetic=proofs,rawEvidenceModified=False,
        newExecutionProgress=False,wholeWindowsOracle=False,gameFrameProduced=False)
    out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k]for k in ('status','representativeRegisterFlagsXMMAndAddressSnapshotsCompared','identicalReadableWindows')}))


if __name__=='__main__':main()

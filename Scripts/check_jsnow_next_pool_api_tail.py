#!/usr/bin/env python3
"""Audit any new critical-section records before replaying another pool boundary.

This never implements an API or treats extra diagnostic registers as inputs.
It rejects a new API signature until that actual signature is independently read.
"""
import argparse,copy,json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-code-band-startup-v1'


def records(left,right,manifest):
    assert len(left)==len(right)>0
    for calls in (left,right):
        for index,c in enumerate(calls):
            assert c['call']==25796+index and c['library']=='kernel32.dll'
            assert c['function']=='InitializeCriticalSectionAndSpinCount' and c['nameSource']=='import' and c['handled']==1
            assert c['ip']=='0x1412ddda5' and c['arguments'][1]=='0x3e8' and int(c['arguments'][0],16)>0
            op=manifest['operations'][str(int(c['ip'],16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes']and manifest['imports'][str(op['importSlot'])]['name']==c['function']
            assert c['raxAfter']=='0x1'
            assert c['lastErrorBeforeReadable']and c['lastErrorAfterReadable']and c['lastErrorBefore']==c['lastErrorAfter']==0
            for key in ('outputBefore','outputAfter'):
                w=c[key];assert w['address']==c['arguments'][0] and w['readable']and w['bytes']==40
                assert w['hex']==('00'*40 if key=='outputBefore'else 'ff'*12+'00'*28)
            assert [s['position']for s in c['stackArgumentSlots']]==[5,6]
            for s in c['stackArgumentSlots']:
                assert s['readable']and not s['overflow']and int(s['address'],16)==int(c['stackPointer'],16)+8*s['position']
    for a,b in zip(left,right,strict=True):
        assert set(a)==set(b)and a['arguments'][:2]==b['arguments'][:2]
        for k in set(a)-{'arguments','stackArgumentSlots','raxBefore'}:assert a[k]==b[k],(a['call'],k)
    return dict(recordsCompared=len(left),requiredArgumentsCompared=2,returnedObjectBytesCompared=40,
        unusedRegistersAndStackValuesNotAPIInputs=True,retainedSingleProcessorCriticalSectionModel=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    r=dict(status='INCOMPLETE',sourceSHA256={'Scripts/check_jsnow_next_pool_api_tail.py':sha(__file__)},alteredEvidenceRejected=[])
    try:
        old=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,old)
        assert old['status']=='ORIGINAL_GTA_CODE_BAND_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
        assert old['comparison']['all25795PriorAPIRecordsCompared']
        assert old['result']==read(CAPTURE/'reentry.stdout')
        parent=read(BASE/'gta-code-band-capture-v1/receipt.json')
        assert old['compiledRuntimeSourceSHA256']==parent['compiledRuntimeSourceSHA256']
        manifest=read(BASE/'gta-code-band-code-v1/prepared/manifest.json')
        tail=old['result']['apiTrace'][25795:];assert tail
        r.update(captureReceiptSHA256=sha(CAPTURE/'receipt.json'),actualTail=tail,proof=records(tail,tail,manifest),
            totalPriorRecords=25795+len(tail),compiledRuntimeSourceSHA256=old['compiledRuntimeSourceSHA256'])
        edits={
            'spin':lambda c:c['arguments'].__setitem__(1,'0x0'),
            'object-output':lambda c:c['arguments'].__setitem__(0,'0x1'),
            'function':lambda c:c.update(function='Unknown'),
            'unhandled':lambda c:c.update(handled=0),
            'return':lambda c:c.update(raxAfter='0x0'),
            'object-bytes':lambda c:c['outputAfter'].update(hex='00'*40),
            'before-bytes':lambda c:c['outputBefore'].update(hex='ff'*40),
            'stack-address':lambda c:c['stackArgumentSlots'][0].update(address='0x0'),
            'source':lambda c:c.update(nameSource='unknown'),
            'call-address':lambda c:c.update(ip='0x140000000'),
        }
        for label,mutate in edits.items():
            bad=copy.deepcopy(tail);mutate(bad[0])
            try:records(tail,bad,manifest)
            except(AssertionError,ValueError,KeyError,TypeError):r['alteredEvidenceRejected'].append(label)
            else:raise AssertionError('Altered tail accepted: '+label)
        r.update(status='NEXT_POOL_PREFIX_NEW_CRITICAL_SECTION_RECORDS_QUALIFIED_NOT_GAMEPLAY',newAPIImplemented=False,gameplay=False)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'qualifier-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],proof=r['proof'],totalPriorRecords=r['totalPriorRecords'])))

if __name__=='__main__':main()

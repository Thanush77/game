#!/usr/bin/env python3
"""Evaluate the measured 49-byte preparation extension on a frozen candidate.

Does not mutate the active compiler or execute the original game.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from prepare_jsnow_memory_divide import verify

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();draft=BASE/'code-window-capacity-design-v1';design=read(draft/'design.json')
    source=ROOT/'jsnow/Compiler/PreparePE.py';candidate=draft/'PreparePE.candidate.py'
    assert sha(source)==design['currentSourceSHA256'] and sha(candidate)==design['candidateSHA256']
    ns={'__file__':str(source),'__name__':'jsnow_captured_capacity_candidate'}
    exec(compile(candidate.read_bytes(),str(candidate),'exec'),ns)
    prepare=ns['prepare']
    parent=BASE/'gta-memory-divide-code-v2';recipe=read(parent/'receipt.json');verify(parent,recipe)
    old=read(parent/'prepared/manifest.json')
    capture_path=BASE/'gta-adjacent-constructors-startup-v1/receipt.json';capture=read(capture_path)
    assert recipe['captureReceiptSHA256']==sha(capture_path)
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['inputSHA256']
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder)==old['decoderSHA256']
    windows=read(parent/'execution-windows.json');roots=read(parent/'execution-entry-roots.json')
    view=capture['result']['terminalImageObservation']['windows'][0]['window']
    code=bytes.fromhex(view['hex'])[:371]
    assert code[:322]==bytes.fromhex(windows[-1]['hex']) and code[-5:].hex()=='e965ffffff'
    windows[-1]={**windows[-1],'hex':code.hex()}
    assert sum(len(bytes.fromhex(w['hex']))for w in windows)==65585
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        designSHA256=sha(draft/'design.json'),candidateSHA256=sha(candidate),activeCompilerSHA256=sha(source),
        priorPreparationSHA256=sha(parent/'receipt.json'),captureSHA256=sha(capture_path),controls=[],
        sourceSHA256={'Scripts/check_jsnow_code_window_capacity.py':sha(Path(__file__))},
        currentSourcesChanged=False,gameExecuted=False,phoneUsed=False,executionBoundsChanged=False)
    def perform(folder,limit=None,views=None):
        options={}if limit is None else{'execution_window_byte_limit':limit}
        return prepare(original,decoder,folder,backend_imports=True,partial=True,maximum_instructions=65536,
            large_image=True,entry_startup=True,execution_windows=windows if views is None else views,
            execution_entry_roots=roots,**options)
    def rejects(name,limit,needle,views=None):
        folder=out/name
        try:perform(folder,limit,views)
        except ValueError as e:
            assert needle in str(e) and not folder.exists(),(name,str(e))
            r['controls'].append(dict(case=name,rejection=str(e)))
        else:raise AssertionError('Unsafe capacity admitted: '+name)
    try:
        for name,limit in (('default',None),('one-byte-short',65584)):
            rejects(name,limit,'Code windows exceed preparation bound')
        for name,limit in (('zero',0),('negative',-1),('too-large',262145),('boolean',True),('string','65585')):
            rejects(name,limit,'Bounded code-window byte limit required')
        rejects('too-many-windows',65585,'At most64 bounded code windows required',windows+windows[:5])
        bad=[dict(v)for v in windows];bad[-1]['hex']='90'*4097
        rejects('too-large-window',65585,'Bounded code window/provenance required',bad)
        bad=[dict(v)for v in windows];bad[-1]['rva']=bad[0]['rva']
        rejects('overlap',65585,'Overlapping code windows',bad)
        bad=[dict(v)for v in windows];bad[-1]['provenanceSHA256']='not-a-hash'
        rejects('bad-provenance',65585,'Bounded code window/provenance required',bad)
        new=perform(out/'prepared',65585)
        assert new['executionWindowByteLimit']==65585 and len(new['executionCodeWindows'])==60
        assert new['binaryAssets']==old['binaryAssets'] and new['executionEntryRoots']==old['executionEntryRoots']
        changed=[];hash_only=[]
        for n,op in old['operations'].items():
            current=new['operations'][int(n)]
            if current==op:continue
            old_semantic={k:v for k,v in op.items()if k!='codeWindowSHA256'}
            new_semantic={k:v for k,v in current.items()if k!='codeWindowSHA256'}
            if old_semantic==new_semantic:
                assert 0x12e3ce4<=int(n)<0x12e3e26;hash_only.append(n);continue
            assert op['control']=='unsupported' and op['codeWindowRequired']
            assert 0x12e3e26<=int(n)<0x12e3e57 and current.get('control')!='unsupported'
            offset=int(n)-0x12e3ce4
            assert current['bytes']==current['guardExpectedBytes']==code[offset:offset+current['length']].hex()
            changed.append(n)
        assert set(changed)=={str(0x12e3e26),str(0x12e3e39)}
        assert not new['runtimeCodeGeneration']
        r.update(status='EXPLICIT_49_BYTE_CAPTURE_EXTENSION_CANDIDATE_PREPARES_ORIGINAL_HELPER_NOT_EXECUTED',
            capturedBytes=65585,windows=60,newlyCoveredStops=changed,
            earlierOperationsChangedOnlyWindowDigest=len(hash_only),earlierOperationSemanticsUnchanged=True,
            priorBinaryAssetsAndEntryRootsUnchanged=True,preparedInstructions=new['reachableInstructions'],
            nextOriginalCallee='0x1412dde88',nextOriginalCalleeCovered=False)
        assert sha(source)==design['currentSourceSHA256']
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ('status','capturedBytes','preparedInstructions','newlyCoveredStops')}))

if __name__=='__main__':main()

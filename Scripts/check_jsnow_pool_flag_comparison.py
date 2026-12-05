#!/usr/bin/env python3
"""Reject altered coverage labels and all274 established record changes."""
import argparse,copy,hashlib,json
from pathlib import Path
from compare_jsnow_pool_flag_progress import compare_prefix
from jsnow_profile_provenance import verify
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    capture=BASE/'gta-vm-profile-startup-v2/receipt.json';before=read(capture);verify(capture.parent,before)
    recipe_path=BASE/'gta-pool-flag-code-v1/receipt.json';recipe=read(recipe_path);verify(recipe_path.parent,recipe)
    m=read(recipe_path.parent/'prepared/manifest.json')
    inputs=[read(BASE/n)for n in ('gta-cpuid-startup-v1/receipt.json','gta-vm-forwarder-startup-v1/receipt.json',
        'gta-allocation-helper-startup-v1/receipt.json','gta-metadata-list-startup-v1/receipt.json','gta-second-pool-startup-v1/receipt.json')]
    after=copy.deepcopy(before);after.update(preparedDispatchUnchanged=False,onlyObservedCodeCoverageChanged=True,
        priorSupportedOperationsIdentical=True,onlyMissingPlaceholderReplaced=[str(0x12e6dbc)])
    after['result']['nativeInstructions']+=9;after['result']['sliceSamples'][-1]['instructions']=after['result']['nativeInstructions']
    valid=compare_prefix(*inputs,before,after,m);rejected=[]
    labels=('wrongCoverage','oldOperationChanged','wrongPlaceholder','runtimeChanged','skippedCode','wrongOldAPI',
        'wrongAllocation','wrongProfile','wrongFlagPosition','missingLastCall','wrongLastDecode','wrongLastEncode','wrongCriticalOutput')
    for label in labels:
        bad=copy.deepcopy(after);r=bad['result'];t=r['apiTrace']
        if label=='wrongCoverage':bad['preparedDispatchUnchanged']=True
        elif label=='oldOperationChanged':bad['priorSupportedOperationsIdentical']=False
        elif label=='wrongPlaceholder':bad['onlyMissingPlaceholderReplaced']=[]
        elif label=='runtimeChanged':bad['runtimeCSourcesUnchanged']=False
        elif label=='skippedCode':bad['originalGuestInstructionsSkipped']=1
        elif label=='wrongOldAPI':t[0]['raxAfter']='0x0'
        elif label=='wrongAllocation':t[264]['raxAfter']='0x0'
        elif label=='wrongProfile':bad['guestVMProfile']['bytes']+=1
        elif label=='wrongFlagPosition':
            c=next(c for c in bad['commands']if '-DJN_PREPARED_MAC_STARTUP_VM_2G=1'in c);c.remove('-DJN_PREPARED_MAC_STARTUP_VM_2G=1');c.insert(1,'-DJN_PREPARED_MAC_STARTUP_VM_2G=1')
        elif label=='missingLastCall':t.pop()
        elif label=='wrongLastDecode':t[269]['arguments'][0]='0x0'
        elif label=='wrongLastEncode':t[272]['raxAfter']='0x0'
        else:t[266]['outputAfter']['hex']='00'*40
        try:compare_prefix(*inputs,before,bad,m)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Altered flag-prefix evidence accepted: '+label)
    r=dict(status='CAPTURED_FLAG_COVERAGE_AND_274_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture),preparationReceiptSHA256=sha(recipe_path),comparisonOnlyFixtureNotNewExecution=True,
        validComparison=valid,alteredEvidenceRejected=rejected,rawEvidenceModified=False,
        sourceSHA256={n:sha(ROOT/n)for n in ('Scripts/check_jsnow_pool_flag_comparison.py','Scripts/compare_jsnow_pool_flag_progress.py')})
    with a.output.open('x')as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],alteredEvidenceRejected=len(rejected))))
if __name__=='__main__':main()

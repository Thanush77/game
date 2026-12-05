#!/usr/bin/env python3
"""Verify a bounded original scan reached its comparison with the actual total."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',type=Path,required=True)
    parser.add_argument('--observation',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    baseline=args.baseline.resolve();folder=args.observation.resolve()
    r=json.loads((folder/'receipt.json').read_text());b=json.loads((baseline/'receipt.json').read_text())
    if r['status']!='ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED' or r.get('failure'):raise ValueError('Complete actual observation required')
    for receipt,directory in [(r,folder),(b,baseline)]:
        for name,digest in receipt['sourceSHA256'].items():
            if sha(directory/'sources'/name)!=digest:raise ValueError('Archived source changed: '+name)
        if sha(directory/'prepared/manifest.json')!=receipt['manifestSHA256']:raise ValueError('Manifest changed')
        manifest=json.loads((directory/'prepared/manifest.json').read_text())
        for name,digest in {**manifest['translationUnits'],**manifest['binaryAssets']}.items():
            if sha(directory/'prepared'/name)!=digest:raise ValueError('Prepared artifact changed: '+name)
        for name,key in [('owned-startup','hostSHA256'),('libOwnedStartup-ios.a','iosArchiveSHA256')]:
            if sha(directory/name)!=receipt[key]:raise ValueError('Binary changed')
    x=r['result'];old=b['result'];justification=r['longerObservationJustification']
    for file,key in [('scan-work-evidence.json','scanEvidenceSHA256'),('native-reader-proof.json','readerProofSHA256')]:
        if sha(folder/file)!=justification[key]:raise ValueError('Work evidence changed')
    work=json.loads((folder/'scan-work-evidence.json').read_text())
    if x['interpreterInstructions'] or x['apiTraceTruncated'] or x['apiTrace'][:len(old['apiTrace'])]!=old['apiTrace']:raise ValueError('Initial API/instruction scope changed')
    if x['sliceSamples'][:8]!=old['sliceSamples'][:8]:raise ValueError('Initial recorded states differ')
    if {n:h for n,h in r['sourceSHA256'].items() if n.startswith('jsnow/')}!={n:h for n,h in b['sourceSHA256'].items() if n.startswith('jsnow/')}:raise ValueError('Runtime/compiler sources changed')
    if not 420<=r['startupProcessDeadlineSeconds']<=900 or x['nativeInstructions']>x['instructionCeiling'] or x['instructionCeiling']!=1600000000:raise ValueError('Diagnostic bounds differ')
    found=[s for s in x['sliceSamples'] if s['ip']=='0x14354c60c' and s['instructions']==x.get('targetInstructions')]
    target=x['observationTargetReached'] and len(found)==1
    final=found[0] if target else x['sliceSamples'][-1];watch=final['imageProbes'][7]
    if not watch['readable'] or watch['address']!='0x143bc39b2':raise ValueError('Actual accumulator watch missing')
    actual=int.from_bytes(bytes.fromhex(watch['hex'])[:4],'little')
    wanted=int(work['offlineWholeScan']['sum'],16);comparison=int(work['offlineWholeScan']['originalComparisonValue'],16)
    last=x['sliceSamples'][-1];frame=int(last['registers'][5],16);window=last['stackMemory']
    memory=bytes.fromhex(window['hex']);first=int(window['address'],16)
    def frame_value(offset,bytes_):
        start=frame+offset-first
        if not window['readable'] or start<0 or start+bytes_>len(memory):return None
        return int.from_bytes(memory[start:start+bytes_],'little')
    next_state={'instruction':last['ip'],'meaning':'CMP EAX,EDX' if last['ip']=='0x1431ff6a5' else 'Requires further inspection',
        'eax':last['registers'][0],'edx':last['registers'][2],
        'frameLoopCounter':frame_value(0x24,4),'frameLoopLimit':frame_value(0x10,4),
        'firstDataPointer':hex(frame_value(0,8) or 0),'secondDataPointer':hex(frame_value(8,8) or 0),
        'largerProcessingPurposeVerified':False}
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    (out/'analyzer.py').write_bytes(Path(__file__).read_bytes())
    evidence={'status':'ORIGINAL_GTA_SCAN_REACHED_COMPARISON_WITH_MATCHING_TOTAL_NOT_GAMEPLAY' if target and actual==wanted==comparison else 'SCAN_BOUNDARY_REQUIRES_FURTHER_INVESTIGATION',
        'sourceSHA256':sha(Path(__file__)),'baselineReceiptSHA256':sha(baseline/'receipt.json'),'observationReceiptSHA256':sha(folder/'receipt.json'),
        'gameSHA256':r['gameSHA256'],'runtimeAndCompilerSourcesUnchanged':True,'sameInitialEightStatesAndAllAPICalls':True,
        'nativeInstructions':x['nativeInstructions'],'interpreterInstructions':0,'apiCalls':x['apiCalls'],
        'comparisonInstructionReached':bool(target),'comparisonInstructionExecuted':bool(target and x['nativeInstructions']>x['targetInstructions']),'resumeAddress':x['resumeAddress'],
        'scanBoundaryInstructions':x.get('targetInstructions',0),'postScanInstructions':x['nativeInstructions']-x.get('targetInstructions',x['nativeInstructions']),
        'finalExecutionStatus':x['status'],'missingLibrary':x['missingLibrary'],'missingFunction':x['missingFunction'],'finalStopTarget':x['stopTarget'],
        'nextObservedState':next_state,
        'actualGuestAccumulator':hex(actual),'offlineSum':hex(wanted),'originalComparisonValue':hex(comparison),
        'originalInstructionsSkipped':0,'accumulatorInjected':False,
        'limits':{'priorInstructionCeiling':64000000,'priorDeadlineSeconds':45,'instructionCeiling':1600000000,'deadlineSeconds':r['startupProcessDeadlineSeconds'],
            'workEvidenceSHA256':justification['scanEvidenceSHA256'],'callerOnlyInstructionLowerBound':work['workBounds']['callerOnlyInstructionLowerBound']},
        'scanCompleted':bool(target and actual==wanted==comparison),'startupAdvanced':bool(target),
        'startupComplete':False,'gameInitializationComplete':False,'graphicsInitialized':False,'gameplayQualified':False,
        'phoneUsed':False,'fpsQualified':False,'longSessionHeatQualified':False,
        'scope':'Actual original instruction scan and bounded continuation through unchanged comparison. No independent Windows loader/API qualification.'}
    (out/'analysis.json').write_text(json.dumps(evidence,indent=2)+'\n');print(json.dumps(evidence))


if __name__=='__main__':main()

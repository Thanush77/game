#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Extend the current qualified GTA decoding view, never the loaded game image.

Historical window provenance is verified against the current manifest, rather
than pretending old runtime receipts qualify newer Windows API implementations.
The current completed replay seals those implementations. Model bytes outside
the actual stop capture remain candidates requiring live per-instruction guards.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_captured_extension import prior_windows
from prepare_jsnow_local_gta_code import add_window, verify_artifacts


def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def historical_windows(recipe,manifest):
    """Replay the sealed preparation recipe and compare all window metadata."""
    parent=BASE/'gta-local-inner-allocation-code-v1'
    proof=read(parent/'receipt.json');verify_artifacts(parent,proof)
    assert recipe['projectionParentPath']==str(parent)
    assert recipe['preparationParentReceiptSHA256']==sha(parent/'receipt.json')
    base=ROOT/'Reports/local/jsnow-m6-20261107/gta-callback-code-version-v1'
    previous=ROOT/'Reports/local/jsnow-m6-20261108/gta-captured-thunk-version-v2'
    previous_proof=read(previous/'receipt.json');verify_artifacts(previous,previous_proof)
    assert proof['previousPreparationReceiptSHA256']==sha(previous/'receipt.json')
    assert previous_proof['previousPreparationReceiptSHA256']==sha(base/'receipt.json')
    windows=prior_windows(read(base/'receipt.json'),read(base/'prepared/manifest.json'))
    thunk=ROOT/'Reports/local/jsnow-m6-20261108/gta-spin-startup-v1/receipt.json'
    assert sha(thunk)==previous_proof['captureReceiptSHA256']
    view=read(thunk)['result']['finalCodeObservation']['imageProbes'][-1]
    assert view['readable'] and view['bytes']==32
    windows.append(dict(rva=int(view['address'],16)-0x140000000,hex=view['hex'],provenanceSHA256=sha(thunk)))
    primary=BASE/'gta-fls-helper-model-v1/receipt.json'
    # Resolve the sealed primary by digest, without assuming a historical name.
    if not primary.exists() or sha(primary)!=proof['modelReceiptSHA256']:
        matches=[p for p in BASE.glob('*/receipt.json')if sha(p)==proof['modelReceiptSHA256']]
        assert len(matches)==1;primary=matches[0]
    model=read(primary);verify_artifacts(primary.parent,model)
    assert model['status']=='ACTUAL_NATIVE_REENTRY_WINDOW_MATCHES_INDEPENDENT_RANGE_ARITHMETIC_MODEL_NOT_GAMEPLAY'
    windows.append(dict(rva=model['result']['targetRVA'],hex=model['result']['modelWindow'],
        provenanceSHA256=hashlib.sha256((proof['captureReceiptSHA256']+sha(primary)).encode('ascii')).hexdigest()))
    for item in proof['extraModelWindows']:
        path=Path(item['path']);path=path if path.is_absolute()else ROOT/path
        assert sha(path)==item['sha256'];model=read(path);verify_artifacts(path.parent,model)
        assert model['status']=='ACTUAL_NATIVE_REENTRY_WINDOW_MATCHES_INDEPENDENT_RANGE_ARITHMETIC_MODEL_NOT_GAMEPLAY'
        assert model['gameSHA256']==proof['gameSHA256']
        add_window(windows,dict(rva=model['result']['targetRVA'],hex=model['result']['modelWindow'],provenanceSHA256=sha(path)))
    for item in proof['extraCapturedWindows']:
        path=Path(item['path']);path=path if path.is_absolute()else ROOT/path
        assert sha(path)==item['sha256'];capture=read(path);verify_artifacts(path.parent,capture)
        assert capture['gameSHA256']==proof['gameSHA256'] and not capture.get('failure')
        view=capture['result']['finalCodeObservation']['imageProbes'][-1]
        assert view['readable'] and view['bytes']==32 and view['address']==capture['result']['resumeAddress']
        add_window(windows,dict(rva=int(view['address'],16)-0x140000000,hex=view['hex'],provenanceSHA256=sha(path)))
    metadata=[dict(rva=w['rva'],bytes=len(bytes.fromhex(w['hex'])),
        sha256=hashlib.sha256(bytes.fromhex(w['hex'])).hexdigest(),provenanceSHA256=w['provenanceSHA256'])for w in windows]
    assert metadata==manifest['executionCodeWindows']
    return windows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['capture','analysis','prepared','decoder','output']:parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--model',type=Path,action='append',required=True)
    args=parser.parse_args();capture=read(args.capture);analysis=read(args.analysis)
    assert capture['status']=='LOCAL_GTA_WIDE_CONVERSION_BOUNDARY_PASSED_NOT_GAMEPLAY' and not capture.get('failure')
    assert analysis['status']=='ACTUAL_ORIGINAL_GTA_WIDE_CONVERSION_PROGRESS_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256']==sha(args.capture)
    verify_artifacts(args.capture.parent,capture)
    for name,digest in capture['sourceSHA256'].items():
        assert sha(ROOT/name)==sha(args.capture.parent/'sources'/name)==digest,name
    prepared=args.prepared.resolve();recipe=read(prepared/'receipt.json');verify_artifacts(prepared,recipe)
    manifest=read(prepared/'prepared/manifest.json')
    assert sha(prepared/'prepared/manifest.json')==recipe['manifestSHA256']==capture['manifestSHA256']
    # The old manifest records its preparation-time core, predating qualified
    # runtime changes in later replays. Compiler/ABI inputs must match exactly;
    # the runtime implementation is instead bound to the completed current run.
    runtime_updates={}
    for name,digest in manifest['sourceSHA256'].items():
        current=sha(ROOT/name)
        if current!=digest:
            assert name in {'jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedAddressSpace.h'},name
            assert capture['sourceSHA256'][name]==current,name
            if name.endswith('PreparedAddressSpace.h'):
                old_header=BASE/'gta-compact-inner-allocation-startup-v1/sources'/name
                assert sha(old_header)==digest
                addition=('/* Existing process-owned output capture exposed by core GetStdHandle/WriteFile.\n'
                    ' * An opaque virtual character-device handle, never a memory or host address. */\n'
                    '#define JN_PREPARED_STDOUT_CAPABILITY UINT64_C(0xfedc0001)\n\n')
                assert (ROOT/name).read_text().replace(addition,'',1)==old_header.read_text()
            runtime_updates[name]=dict(preparationSHA256=digest,currentQualifiedSHA256=current)
    assert sha(args.decoder)==manifest['decoderSHA256']
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==capture['gameSHA256']==manifest['inputSHA256']
    assert capture['originalEntryRestarted'] and capture['originalGuestInstructionsSkipped']==0
    assert not capture['originalGamePatched'] and not capture['guestCheckpointRestored']
    result=capture['result'];assert result['status']==10 and not result['observationWallLimitReached']
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    view=result['finalCodeObservation']['imageProbes'][-1]
    assert view['readable'] and view['bytes']==32 and view['address']==result['resumeAddress']==result['stopTarget']
    captured=bytes.fromhex(view['hex']);assert len(captured)==32
    reached=int(view['address'],16)-0x140000000
    windows=historical_windows(recipe,manifest);added=[];primary=False
    for path in args.model:
        model=read(path);verify_artifacts(path.parent,model)
        assert model['status']=='ACTUAL_NATIVE_REENTRY_WINDOW_MATCHES_INDEPENDENT_RANGE_ARITHMETIC_MODEL_NOT_GAMEPLAY' and not model.get('failure')
        assert model['gameSHA256']==capture['gameSHA256']
        for name,digest in model['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
        raw=bytes.fromhex(model['result']['modelWindow']);rva=model['result']['targetRVA']
        assert 32<=len(raw)<=4096
        if rva==reached:assert raw[:32]==captured;primary=True
        add_window(windows,dict(rva=rva,hex=raw.hex(),provenanceSHA256=sha(path)))
        added.append(dict(path=str(path.resolve()),sha256=sha(path),rva=rva,bytes=len(raw)))
    assert primary and len(windows)<=64 and sum(len(bytes.fromhex(w['hex']))for w in windows)<=65536
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(capture['sourceSHA256'])|{'Scripts/prepare_jsnow_current_gta_window.py',
        'Scripts/prepare_jsnow_local_gta_code.py','Scripts/prepare_jsnow_captured_extension.py'}
    report=dict(status='INCOMPLETE',captureReceiptSHA256=sha(args.capture),analysisSHA256=sha(args.analysis),
        previousPreparationReceiptSHA256=sha(prepared/'receipt.json'),gameSHA256=sha(original),
        originalLocalInput=capture['localInputBinding'],capturedRVA=reached,actualCapturedBytes=32,
        addedModelWindows=added,qualifiedRuntimeChangesSinceOldPreparation=runtime_updates,
        uncapturedBytesRequireLiveGuards=True,originalImagePatched=False,
        guestStateInjected=False,nativeCodeExecuted=False,phoneUsed=False,completeGtaBake=False,
        gameplayQualified=False,canPlay=False,liveByteGuardsRequired=True,
        sourceSHA256={name:sha(ROOT/name)for name in sorted(names)})
    try:
        (out/'execution-windows.json').write_text(json.dumps(windows,indent=2)+'\n')
        new=prepare(original,args.decoder.resolve(),out/'prepared',backend_imports=True,partial=True,
            maximum_instructions=65536,large_image=True,entry_startup=True,execution_windows=windows)
        assert new['binaryAssets']==manifest['binaryAssets'] and new['inputSHA256']==manifest['inputSHA256']
        assert new['preparedInstructionGuardVersion']==2 and not new['runtimeCodeGeneration']
        new_operations={str(address):operation for address,operation in new['operations'].items()}
        for address,operation in manifest['operations'].items():
            if any(w['rva']<=int(address)<w['rva']+w['bytes']for w in added):continue
            revised=new_operations[address]
            assert {k:v for k,v in revised.items()if k!='codeWindowSHA256'}=={k:v for k,v in operation.items()if k!='codeWindowSHA256'},address
        operation=new_operations[str(reached)]
        assert operation['guardExpectedBytes']==captured[:operation['length']].hex()
        report.update(status='LOCAL_GTA_REACHED_CODE_WINDOW_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),originalBinaryAssetsUnchanged=True,
            priorOutsideWindowInstructionSemanticsIdentical=True,preparedInstructions=new['reachableInstructions'],
            newWindowUnsupportedStops=[s for s in new['unsupportedInstructions']if any(w['rva']<=s['rva']<w['rva']+w['bytes']for w in added)])
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','preparedInstructions','newWindowUnsupportedStops']}))


if __name__=='__main__':main()

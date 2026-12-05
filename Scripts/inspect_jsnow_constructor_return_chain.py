#!/usr/bin/env python3
"""Check actual saved startup return pointers and table slot, not just counters."""
import argparse
import copy
import json
from pathlib import Path
import struct
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def inspect(result,manifest,table):
    assert result['status']==10 and result['resumeAddress']==result['stopTarget']=='0x1418a0070'
    sample=result['sliceSamples'][-1];assert sample['ip']==result['resumeAddress']
    assert sample['registers'][4]=='0x7000ff08'
    w=sample['stackMemory'];assert w['readable'];raw=bytes.fromhex(w['hex']);start=int(w['address'],16)
    assert len(raw)==w['bytes']
    def word(address):
        offset=address-start;assert 0<=offset<=len(raw)-8;return struct.unpack_from('<Q',raw,offset)[0]
    encodings={0x1804ff2:'ffd0',0x1998acc:'4883ec28',0x1998ad7:'e8a06bf0ff',
        0x189f67c:'48895c2408',0x189f681:'4889742410',0x189f686:'57',0x189f687:'4883ec20',0x189f6a6:'e8c5090000'}
    for address,code in encodings.items():
        op=manifest['operations'][str(address)];assert op['bytes']==op['guardExpectedBytes']==code
    assert word(0x7000ff08)==0x14189f6ab  # helper's original direct CALL return
    assert word(0x7000ff38)==0x141998adc  # original initializer's direct CALL return
    assert word(0x7000ff68)==0x141804ff4  # original table loop's indirect CALL return
    assert word(0x7000ff48)==0 and word(0x7000ff30)==0x1419c0ac8
    # Both prologues preserve nonvolatile RBX. Its saved value is the current
    # table cursor; RSI/RDI and all three nested return addresses agree.
    cursor=word(0x7000ff40);assert cursor==0x1419b0f18
    index=(cursor-0x1419b0ee0)//8;assert index==7 and (cursor-0x1419b0ee0)%8==0
    assert struct.unpack_from('<Q',table,index*8)[0]==0x141998acc
    assert sample['registers'][1]==sample['registers'][3]=='0x142f8bc60'
    assert sample['registers'][6]=='0x142f8bc50'and sample['registers'][7]=='0x4'
    missing=manifest['operations'][str(0x18a0070)]
    assert missing['codeWindowRequired']and missing['bytes']=='2c'
    live=result['terminalImageObservation']['windows'][0]
    assert live['requestAdmitted']and live['window']['readable']and live['window']['address']=='0x1418a0070'
    assert bytes.fromhex(live['window']['hex'])[:13].hex()=='4533c0baa00f0000e95369f7ff'
    return dict(currentConstructorTableIndex=index,currentConstructor='0x141998acc',
        savedTableCursor=hex(cursor),priorStoppedTableIndex=1,
        cursorAdvanceConsistentWithSixMoreInitializerReturns=True,
        threeActualNestedReturnPointersChecked=True,nonvolatileRegisterSavesChecked=True,
        missingHelperOriginalPlaceholder='2c',actualCapturedHelperPrefix='4533c0baa00f0000e95369f7ff',
        staleCodeGuardCorrectlyRejectedTheOldPlaceholder=True,
        everyInitializerReturnIndependentlyTraced=False,wholeProgramWindowsEquivalenceProven=False,
        initializationComplete=False,gameFrameProduced=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    dest=args.output.resolve();dest.relative_to(BASE);assert not dest.exists()
    folder=BASE/'gta-constructor-batch-startup-v1';receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='ORIGINAL_GTA_CONSTRUCTOR_BATCH_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    result=receipt['result'];assert result==read(folder/'reentry.stdout')
    manifest_path=BASE/'gta-constructor-batch-code-v3/prepared/manifest.json'
    assert sha(manifest_path)==receipt['manifestSHA256'];manifest=read(manifest_path)
    views=result['constructorIntakeAtStop']['windows'];spans=[]
    for v in views:
        if v['requestAdmitted']and v['window']['readable']:spans.append((int(v['window']['address'],16),bytes.fromhex(v['window']['hex'])))
    table=core.span_bytes(core.atomic_union(spans),0x1419b0ee0,8061*8)
    report=dict(status='ACTUAL_CONSTRUCTOR_SAVED_RETURN_CHAIN_AND_TABLE_CURSOR_CHECKED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),manifestSHA256=sha(manifest_path),findings=inspect(result,manifest,table),
        priorDiagnosticFailureSourceSHA256=sha(BASE/'constructor-return-chain-before-v2/manifest.json'),
        sourceSHA256={'Scripts/inspect_jsnow_constructor_return_chain.py':sha(__file__)},alteredEvidenceRejected=[])
    for label,address in [('wrongHelperReturn',0x7000ff08),('wrongInitializerReturn',0x7000ff38),
                          ('wrongLoopReturn',0x7000ff68),('wrongSavedTableCursor',0x7000ff40),('wrongSavedEnd',0x7000ff30)]:
        bad=copy.deepcopy(result);w=bad['sliceSamples'][-1]['stackMemory'];raw=bytearray.fromhex(w['hex']);raw[address-int(w['address'],16)]^=1;w['hex']=raw.hex()
        try:inspect(bad,manifest,table)
        except(AssertionError,ValueError,KeyError)as error:report['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
        else:raise AssertionError('Changed return chain accepted:'+label)
    dest.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status=report['status'],findings=report['findings'],rejected=len(report['alteredEvidenceRejected']))))


if __name__=='__main__':main()

#!/usr/bin/env python3
"""Seal cross-run code agreement and an observed original-game name field."""
import argparse
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);assert not out.exists()
    older=BASE/'gta-name-generator-startup-v1';newer=BASE/'gta-list-registration-startup-v1'
    before,after=read(older/'receipt.json'),read(newer/'receipt.json')
    core.verify_files(older,before);core.verify_files(newer,after)
    assert before['status']=='ORIGINAL_GTA_NAME_GENERATOR_OBSERVED_NOT_GAMEPLAY' and after['status']=='ORIGINAL_GTA_LIST_REGISTRATION_OBSERVED_NOT_GAMEPLAY'
    def window(receipt):
        views=receipt['result']['terminalImageObservation']['windows']
        assert all(views[i]['requestAdmitted'] and views[i]['window']['readable']for i in (0,1))
        assert views[0]['window']==views[1]['window'] and views[0]['window']['bytes']==4096
        return views[0]['window']
    left,right=window(before),window(after);offset=int(right['address'],16)-int(left['address'],16)
    assert offset==124
    a_bytes,b_bytes=bytes.fromhex(left['hex']),bytes.fromhex(right['hex'])
    assert a_bytes[offset:]==b_bytes[:4096-offset]
    folder=BASE/'gta-list-registration-code-v1/prepared';manifest=read(folder/'manifest.json')
    assert sha(folder/'manifest.json')==after['manifestSHA256']
    image=folder/'PreparedImage.bin';assert sha(image)==manifest['binaryAssets']['PreparedImage.bin']
    assert manifest['operations'][str(0x1303353)]['bytes']==manifest['operations'][str(0x1303353)]['guardExpectedBytes']=='4883c114'
    assert manifest['operations'][str(0x1303357)]['callTarget']==0x13055b4
    with image.open('rb')as f:f.seek(0x1b53088);alphabet=f.read(62)
    assert alphabet==b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    low,high=0x58bd19e0,0x415d415d;expected=[]
    for _ in range(10):
        value=low*1557985959+high;low=value&0xffffffff;high=(value>>32)&0xffffffff
        expected.append(alphabet[(low&0x7fffffff)%62])
    sample=after['result']['sliceSamples'][-1];probe=sample['imageProbes'][1]
    assert probe['readable'] and probe['bytes']==32 and probe['address']==sample['registers'][2]=='0x1425491b0'
    observed=bytes.fromhex(probe['hex']);assert len(observed)==32 and observed[20:30]==bytes(expected)
    r=dict(status='MATCHED_CODE_WINDOW_AND_ORIGINAL_NAME_FIELD_CONSISTENCY_SEALED_NOT_GAMEPLAY',
        olderCaptureSHA256=sha(older/'receipt.json'),captureReceiptSHA256=sha(newer/'receipt.json'),
        manifestSHA256=sha(folder/'manifest.json'),originalImageSHA256=sha(image),
        crossRunCodeOverlapBytes=4096-offset,crossRunCodeIdentical=True,
        nameField=dict(objectAddress=probe['address'],offset=20,observedHex=observed[20:30].hex(),
            observedASCII=observed[20:30].decode('ascii'),matchesOriginalTableAndDefaultSeedCalculation=True,
            liveSeedGlobalsSampled=False,liveAlphabetSampled=False,allPossibleGeneratorStatesProved=False),
        sourceSHA256={'Scripts/inspect_jsnow_registration_witnesses.py':sha(__file__)},
        gameFrameProduced=False,phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))


if __name__=='__main__':main()

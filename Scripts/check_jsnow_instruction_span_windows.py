#!/usr/bin/env python3
"""Qualify offline span packing against owned geometry and sealed GTA evidence.

No program is prepared or executed. The pinned decoder verifies only the
already captured instruction layout. This does not qualify game behavior.
"""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import plan_jsnow_captured_frontiers as retained
from jsnow_instruction_span_windows import pack
from jsnow_post_stop_requests import DECODER, DECODER_SHA256, _StreamDecoder

ROOT, BASE = retained.ROOT, retained.BASE
STATUS = 'INSTRUCTION_SPAN_WINDOW_PACKING_CHECKED_NOT_PREPARED_OR_EXECUTED'
SOURCES = ('Scripts/jsnow_instruction_span_windows.py', 'Scripts/check_jsnow_instruction_span_windows.py',
           'Scripts/plan_jsnow_captured_frontiers.py', 'Scripts/jsnow_post_stop_requests.py')
PE_SOURCES = tuple(str((retained.FROZEN/'jsnow/Compiler'/name).relative_to(ROOT)) for name in (
                   'PreparePE.py', 'CompileBlocks.py', 'PrepareInstructions.py',
                   'PrepareVectorInstructions.py', 'PrepareFloatingInstructions.py',
                   'PEMetadata.py', 'PartitionPrepared.py', 'PreparedUnits.py', 'PEImageStorage.py')) + (
                   str((retained.FROZEN/'Scripts/generate_aot_block_replay.py').relative_to(ROOT)),
                   str((retained.FROZEN/'jsnow/Windows/PreparedAddressSpace.h').relative_to(ROOT)),)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def contains(windows, at, data):
    matches = [w for w in windows if w['rva'] <= at and
               at + len(data) <= w['rva'] + len(bytes.fromhex(w['hex']))]
    return len(matches) == 1 and bytes.fromhex(matches[0]['hex'])[at-matches[0]['rva']:at-matches[0]['rva']+len(data)] == data


def owned_checks():
    positives = 0
    # These are arbitrary byte-span geometries, not synthetic x64 behavior.
    # Exercise every x64 maximum-length-sized boundary neighborhood.
    for length in range(1, 16):
        for at in range(4096-15, 4097):
            raw = bytearray(b'\x90' * 8192)
            code = bytes(range(1, length+1));raw[at:at+length] = code
            union = [(0, bytes(raw))]
            remaining = 4096-at
            prefix = min(length, remaining) if remaining > 0 else 0
            old = {}
            if prefix:
                old[str(at)] = dict(length=prefix, bytes=code[:prefix].hex(),
                    guardExpectedBytes=code[:prefix].hex(), control='unsupported', codeWindowBoundary=True)
            rows = [dict(rva=at, bytes=code.hex())]
            before = copy.deepcopy((union, old, rows))
            windows = pack(union, old, rows, 'a'*64)
            assert (union, old, rows) == before
            assert contains(windows, at, code)
            assert all(0 < len(bytes.fromhex(w['hex'])) <= 4096 for w in windows)
            assert all(a['rva']+len(bytes.fromhex(a['hex'])) <= b['rva'] for a,b in zip(windows, windows[1:]))
            assert b''.join(bytes.fromhex(w['hex']) for w in windows) == bytes(raw)
            if prefix:assert contains(windows, at, code[:prefix])
            positives += 1
    code = bytes.fromhex('488d058ee0fe00');raw = bytearray(8192);raw[4091:4098] = code
    union = [(0, bytes(raw))]
    old = {'4091':dict(length=5,bytes='488d058ee0',guardExpectedBytes='488d058ee0',
                      control='unsupported',codeWindowBoundary=True)}
    rows = [dict(rva=4091,bytes=code.hex())]
    baseline = retained.aligned_windows(union, old, 'a'*64)
    assert not contains(baseline, 4091, code)
    assert contains(pack(union, old, rows, 'a'*64), 4091, code)
    rejected = []
    def reject(name, u=union, o=old, r=rows, provenance='a'*64):
        before = copy.deepcopy((u,o,r))
        try:pack(u,o,r,provenance)
        except (ValueError, KeyError, TypeError, AssertionError):pass
        else:raise AssertionError('Invalid span packing accepted: '+name)
        assert (u,o,r) == before
        rejected.append(name)
    reject('empty-union', u=[])
    reject('noncanonical-duplicate-union', u=union+union)
    reject('conflicting-union', u=union+[(0,b'x')])
    reject('negative-source', u=[(-1,b'x')])
    reject('empty-source', u=[(0,b'')])
    reject('source-byte-cap', u=[(0,bytes(2097153))])
    reject('window-count-cap', u=[(2*n,b'\x90')for n in range(513)], o={}, r=[dict(rva=0,bytes='90')])
    reject('old-map-type', o=[])
    reject('old-span-overlong', o={'0':dict(length=16,bytes='00'*16)})
    reject('no-new-spans', r=[])
    reject('span-count-cap', r=rows*257)
    reject('duplicate-span', r=rows*2)
    reject('extra-span-field', r=[dict(rows[0], allowed=True)])
    reject('negative-rva', r=[dict(rva=-1,bytes='00')])
    reject('boolean-rva', r=[dict(rva=True,bytes='00')])
    reject('noncanonical-hex', r=[dict(rva=4091,bytes=code.hex().upper())])
    reject('odd-hex', r=[dict(rva=4091,bytes='488')])
    reject('empty-span', r=[dict(rva=4091,bytes='')])
    reject('overlong-span', r=[dict(rva=4091,bytes='00'*16)])
    reject('changed-captured-bytes', r=[dict(rva=4091,bytes='498d058ee0fe00')])
    reject('outside-source', r=[dict(rva=9000,bytes='00')])
    reject('gap-crossing', u=[(0,bytes(raw[:4096])),(4097,bytes(raw[4097:]))])
    reject('overlapping-new-spans', r=rows+[dict(rva=4092,bytes='8d')])
    different = copy.deepcopy(old);different['4091']['control']='next'
    reject('expand-supported-old-span', o=different)
    different = copy.deepcopy(old);different['4091']['guardExpectedBytes']='00'*5
    reject('changed-old-boundary-guard', o=different)
    different = dict(old, **{'4092':dict(length=1,bytes='8d')})
    reject('overlap-old-interior-entry', o=different)
    reject('bad-provenance', provenance='g'*64)
    reject('short-provenance', provenance='a'*63)
    assert positives == 240 and len(set(rejected)) == len(rejected) >= 20
    return positives, rejected


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE)
    parent=BASE/'gta-observed-stack-transfer-code-v1';capture=BASE/'gta-stack-transfer-startup-v1'
    original=BASE/'local-source-v1/Source/GTA5.exe'
    assert not out.exists()
    assert all(out!=p and p not in out.parents for p in (parent,capture,BASE/'registry-runtime-v2',BASE/'local-source-v1'))
    assert sha(parent/'receipt.json')=='7566282290fa99a2f8fa2a0ada9f8b89b1e85c4e9c247475e3c50fc4c425e817'
    assert sha(capture/'receipt.json')=='61e9efc716bde9da15ecd0ecd3246cf2d641d424105581f8a97d2f4da20666c7'
    recipe,saved=read(parent/'receipt.json'),read(capture/'receipt.json')
    assert saved['status']=='BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY' and saved['stage']=='complete'
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    manifest_path=parent/'prepared/manifest.json';manifest=read(manifest_path)
    windows_path=parent/'execution-windows.json';old_windows=read(windows_path)
    raw_path=capture/'reentry.stdout';raw=read(raw_path)
    plan_path=capture/'post-stop-request-plan.json';plan=read(plan_path)
    assert saved['preparedReceiptSHA256']==sha(parent/'receipt.json')
    assert sha(manifest_path)==recipe['manifestSHA256']==saved['manifestSHA256']
    assert all(sha(ROOT/name)==manifest['sourceSHA256'][str((ROOT/name).relative_to(retained.FROZEN))]
               for name in PE_SOURCES)
    assert recipe['artifactSHA256']['execution-windows.json']==sha(windows_path)
    assert saved['artifactSHA256']['reentry.stdout']==sha(raw_path) and raw==saved['result']
    assert saved['artifactSHA256']['post-stop-request-plan.json']==sha(plan_path)
    assert raw['status']==9 and raw['stopAddress']==raw['resumeAddress']=='0x140aa2ffb'
    assert raw['stopTarget']=='0x0' and raw['postStopCodeBandCPUResultAndSnapshotUnchanged'] is True
    assert sha(original)==manifest['inputSHA256'] and sha(DECODER)==manifest['decoderSHA256']==DECODER_SHA256
    inputs=[parent/'receipt.json',capture/'receipt.json',manifest_path,windows_path,raw_path,plan_path,original,DECODER]
    out.mkdir()
    report=dict(schema='jsnow.instruction-span-window-qualification/1',status='INCOMPLETE',
        startedUTC=datetime.now(timezone.utc).isoformat(),sourceSHA256={n:sha(ROOT/n)for n in SOURCES+PE_SOURCES},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p)for p in inputs},decoderSHA256=sha(DECODER),
        caps=dict(retained.CAPS),guestExecuted=False,codePrepared=False,originalGamePatched=False,
        instructionSemanticsQualified=False,phoneUsed=False,gameplayQualified=False)
    decoder=None
    try:
        report['ownedPositiveCases'],report['rejectedControls']=owned_checks()
        pages=[]
        assert raw['postStopCodeBand']['copies']==2
        for row in raw['postStopCodeBand']['pages']:
            first,second=row['first'],row['second']
            if first['address']!='0x140aa3000':continue
            data=bytes.fromhex(first['hex'])
            assert row['requestAdmitted'] is True and first==second and first['readable'] is True
            assert first['bytes']==len(data)==4096;pages.append((0xaa3000,data))
        assert len(pages)==1
        old_union=retained.union_sources([(w['rva'],bytes.fromhex(w['hex']))for w in old_windows])
        assert not any(lo<0xaa4000 and 0xaa3000<lo+len(data)for lo,data in old_union)
        union=retained.union_sources(old_union+pages)
        rows=[dict(rva=row['address']-0x140000000,bytes=row['hex'])for row in plan['body']['instructions']]
        assert len(rows)==24 and sum(len(bytes.fromhex(row['bytes']))for row in rows)==86
        assert rows[0]==dict(rva=0xaa2ffb,bytes='488d058ee0fe00')
        decoder=_StreamDecoder()
        for row,recorded in zip(rows,plan['body']['instructions'],strict=True):
            data=bytes.fromhex(row['bytes']);decoded=decoder.one(data+bytes(15-len(data)))
            assert decoded['length']==len(data) and decoded['allowed'] is True and decoded['opcode']==recorded['opcode']
        report['decodedActualInstructions']=24
        provenance=retained.digest(retained.encoded(dict(evidence=report['evidenceSHA256'],rows=rows)))
        old_only=retained.aligned_windows(union,manifest['operations'],provenance)
        assert not contains(old_only,rows[0]['rva'],bytes.fromhex(rows[0]['bytes']))
        protected_before=copy.deepcopy(manifest['operations'])
        packed=pack(union,manifest['operations'],rows,provenance)
        assert manifest['operations']==protected_before
        pe=retained.production_pe_type()(original.read_bytes(),backend_imports=True,large_image=True,allow_exports=False)
        checked=retained.validate_windows(pe,old_union+pages,manifest['operations'],packed,provenance)
        assert all(contains(packed,row['rva'],bytes.fromhex(row['bytes']))for row in rows)
        assert len(old_windows)==510 and len(packed)<=512
        old_bytes=sum(len(data)for _,data in old_union);new_bytes=sum(len(data)for _,data in union)
        assert old_bytes==1691445 and new_bytes-old_bytes==4096
        (out/'packed-windows.json').write_text(json.dumps(packed,indent=2)+'\n')
        report['actualResult']=dict(oldWindows=len(old_windows),newWindows=len(packed),oldCapturedBytes=old_bytes,
            newCapturedBytes=new_bytes,addedCapturedBytes=4096,protectedInstructionSpans=24,
            wholeOldUnionPreserved=True,oldGuardsPreserved=True,fullNewSpansContained=True,
            oldBoundaryFragmentReproduced=True,oldOperationMetadataUnchanged=True,validation=checked)
        assert all(sha(ROOT/name)==value for name,value in report['sourceSHA256'].items())
        assert all(sha(ROOT/name)==value for name,value in report['evidenceSHA256'].items())
        report.update(status=STATUS,completedUTC=datetime.now(timezone.utc).isoformat())
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if decoder is not None:decoder.close()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.iterdir()if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('status','ownedPositiveCases','actualResult')}))


if __name__=='__main__':main()

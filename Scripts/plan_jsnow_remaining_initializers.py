#!/usr/bin/env python3
"""Bind the remaining original static-initializer table to captured live code.

This only investigates and prepares an offline graph. It never executes a game,
substitutes encrypted file bytes for missing live bytes, or increases a bound.
"""
import argparse
import copy
import json
from pathlib import Path
import struct
import sys
import time

import check_jsnow_constructor_batch_model as core
from prepare_jsnow_constructor_batch_aligned import merge_windows

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE / 'gta-pool-accessor-startup-v1'
PARENT = BASE / 'gta-pool-accessor-code-v1'


def captured_spans(result):
    items = list(result['constructorIntakeAtStop']['windows'])
    for batch in result['constructorDependencyIntakeAtStop']['batches']:
        items.extend(batch['constructorIntakeAtStop']['windows'])
    # Exact readable section tails are intentionally smaller than a page.
    spans = []
    for item in items:
        w = item['window']
        if item['requestAdmitted'] and w['readable']:
            data = bytes.fromhex(w['hex'])
            assert len(data) == w['bytes']
            spans.append((int(w['address'], 16), data))
    return core.atomic_union(spans)


def table_model(result, manifest, image_table):
    assert result['status'] == 6 and result['resumeAddress'] == '0x141804ff2'
    final = result['sliceSamples'][-1]
    lo, hi = int(final['registers'][3], 16), int(final['registers'][7], 16)
    assert (lo, hi) == (0x1419b12e0, 0x1419c0ac8)
    actual = core.span_bytes(captured_spans(result), lo, hi-lo)
    assert actual == image_table
    targets = list(struct.unpack('<' + 'Q' * (len(actual)//8), actual))
    assert len(targets) == len(set(targets)) == 7933 and all(targets)
    assert targets[0] == int(result['stopTarget'], 16) == int(final['registers'][0], 16) == 0x14195b8b4
    op = manifest['operations'][str(0x1804ff2)]
    assert op['bytes'] == 'ffd0' and op['control'] == 'indirect-call'
    assert final['ip'] == result['resumeAddress']
    assert not result['apiTraceTruncated'] and not result['observationWallLimitReached']
    assert result['nativeInstructions'] == 14501978631 and len(result['apiTrace']) == 345
    assert all(c['handled'] == 1 for c in result['apiTrace'])
    return targets, actual


def dry_graph(module, original, decoder, windows, roots):
    """Use the unchanged decoder/discovery; the full prepare repeats validation."""
    pe = module.PE(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    pe.execution_windows = []
    assert 0 < len(windows) <= 512 and sum(len(w['hex'])//2 for w in windows) <= 2097152
    for w in windows:
        raw = bytes.fromhex(w['hex']);pe.read(w['rva'], len(raw), 5)
        pe.execution_windows.append(dict(rva=w['rva'], data=raw, sha256=core.digest(raw), provenanceSHA256=w['provenanceSHA256']))
    assert len(roots) <= 8192 and len({r['rva'] for r in roots}) == len(roots)
    pe.execution_entry_roots = roots
    return module.decode_program(pe, decoder, partial=True, maximum_instructions=65536, entry_startup=True)


def main():
    p = argparse.ArgumentParser(description=__doc__);p.add_argument('--output', type=Path, required=True)
    p.add_argument('--entries', type=int, default=4096);a = p.parse_args()
    assert 1 <= a.entries <= 7933
    out = a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    r = dict(status='INCOMPLETE', sourceSHA256={'Scripts/plan_jsnow_remaining_initializers.py':sha(__file__)},
        originalGameExecuted=False, phoneUsed=False, gameFrameProduced=False, nativeExecutionBoundsChanged=False)
    try:
        receipt, recipe = read(CAPTURE/'receipt.json'), read(PARENT/'receipt.json')
        core.verify_files(CAPTURE, receipt);core.verify_files(PARENT, recipe)
        assert receipt['status'] == 'ORIGINAL_GTA_POOL_ACCESSOR_OBSERVED_NOT_GAMEPLAY' and not receipt.get('failure')
        assert receipt['result'] == read(CAPTURE/'reentry.stdout')
        manifest = read(PARENT/'prepared/manifest.json')
        assert receipt['preparedReceiptSHA256'] == sha(PARENT/'receipt.json') and recipe['manifestSHA256'] == sha(PARENT/'prepared/manifest.json')
        investigation = read(BASE/'pool-accessor-progress-investigation-v1.json')
        core.verify_files(BASE, investigation)
        assert investigation['captureReceiptSHA256'] == sha(CAPTURE/'receipt.json')
        assert investigation['findings']['all338PriorAPIRecordsCompared']
        assert investigation['findings']['runtimeCandidateIdenticalToPrevious']
        assert investigation['findings']['nativeBudgetDelta'] == 1755 and investigation['findings']['apiDispatchDelta'] == 7
        image = PARENT/'prepared/PreparedImage.bin'
        assert sha(image) == manifest['binaryAssets']['PreparedImage.bin']
        with image.open('rb') as f:
            f.seek(0x19b12e0);image_table=f.read(0x19c0ac8-0x19b12e0)
        targets, table = table_model(receipt['result'], manifest, image_table)
        controls = []
        for label, change in (
            ('cursor-shifted',lambda x:x['sliceSamples'][-1]['registers'].__setitem__(3,'0x1419b12e8')),
            ('wrong-target',lambda x:x.update(stopTarget='0x14195b8b5')),
            ('trace-truncated',lambda x:x.update(apiTraceTruncated=True)),
            ('unhandled-record',lambda x:x['apiTrace'][-1].update(handled=0)),
            ('current-register-target-changed',lambda x:x['sliceSamples'][-1]['registers'].__setitem__(0,'0x14195b8b5')),
        ):
            bad=copy.deepcopy(receipt['result']);change(bad)
            try:table_model(bad,manifest,image_table)
            except (AssertionError,ValueError):controls.append(label)
            else:raise AssertionError('Altered table evidence accepted: '+label)
        try:table_model(receipt['result'],manifest,b'\0'+image_table[1:])
        except AssertionError:controls.append('preserved-table-altered')
        else:raise AssertionError('Altered preserved table accepted')
        spans=captured_spans(receipt['result']);old_windows=read(PARENT/'execution-windows.json')
        old_spans=core.atomic_union([(w['rva']+0x140000000,bytes.fromhex(w['hex']))for w in old_windows])
        rows=[]
        for i,target in enumerate(targets):
            prefix=core.span_bytes(spans,target,29)
            assert core.span_bytes(old_spans,target,29)==prefix
            row=dict(tableIndex=128+i,slot=hex(0x1419b12e0+i*8),target=hex(target),prefix29Hex=prefix.hex())
            # Classify, never replace, this common exact list-push function.
            if all(prefix[o:o+3]==v for o,v in ((0,b'\x48\x8b\x05'),(7,b'\x48\x89\x05'),(14,b'\x48\x8d\x05'),(21,b'\x48\x89\x05'))) and prefix[28:]==b'\xc3':
                addresses=[target+o+7+struct.unpack_from('<i',prefix,o+3)[0]for o in(0,7,14,21)]
                if addresses[0]==addresses[3] and addresses[1]==addresses[2]+8:
                    row.update(classification='four-rip-relative-operations-and-return',head=hex(addresses[0]),node=hex(addresses[2]))
            rows.append(row)
        r.update(captureReceiptSHA256=sha(CAPTURE/'receipt.json'),priorPreparationReceiptSHA256=sha(PARENT/'receipt.json'),
            priorManifestSHA256=sha(PARENT/'prepared/manifest.json'),originalImageTableSHA256=core.digest(image_table),
            currentSlot='0x1419b12e0',endSlot='0x1419c0ac8',tableMatchesPreservedImage=True,
            remainingEntries=7933,allTargetEntryBytesCaptured=True,allCapturedPrefixesAlreadyInPriorWindowUnion=True,
            table=rows,alteredEvidenceRejected=controls,profile=dict(maximumRoots=8192,maximumWindows=512,maximumBytes=2097152,maximumInstructions=65536),
            patternedListPushEntries=sum('classification'in row for row in rows),staticClassificationIsNotExecution=True)
        original=Path(receipt['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==manifest['inputSHA256']
        candidate=BASE/'constructor-static-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0,str(candidate));import PreparePE
        assert sha(candidate/'PreparePE.py')==manifest['sourceSHA256']['jsnow/Compiler/PreparePE.py']
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe';assert sha(decoder)==manifest['decoderSHA256']
        provenance=sha(CAPTURE/'receipt.json')
        roots=read(PARENT/'execution-entry-roots.json')+[dict(rva=t-0x140000000,provenanceSHA256=provenance)for t in targets[:a.entries]]
        assert len(roots)==138+a.entries
        r.update(selectedRemainingEntries=a.entries,rootCount=len(roots),
            fullBatchLimitEvidenceSHA256=sha(BASE/'remaining-initializers-plan-v1/receipt.json'))
        windows=old_windows;protected=dict(manifest['operations']);passes=[]
        for attempt in range(8):
            started=time.monotonic();ops=dry_graph(PreparePE,original,decoder,windows,roots)
            # A cut inside a newly discovered instruction is repaired only if
            # all of its original live bytes already exist in the exact union.
            repairs=[]
            # Batch all decoder requests; no fabricated instruction bytes.
            import subprocess
            requests=[];addresses=[]
            for at,op in ops.items():
                if not op.get('codeWindowBoundary'):continue
                try:raw=core.span_bytes(old_spans,at+0x140000000,15)
                except ValueError:continue
                requests.append(raw.hex());addresses.append((at,op,raw))
            decoded=[]
            if requests:
                run=subprocess.run([decoder,'--stream'],input='\n'.join(requests)+'\n',text=True,capture_output=True,check=True,timeout=30)
                decoded=[json.loads(line)['operations'][0]for line in run.stdout.splitlines()]
            assert len(decoded)==len(addresses)
            for (at,old,raw),op in zip(addresses,decoded):
                assert old['length']<op['length']<=15 and raw.startswith(bytes.fromhex(old['guardExpectedBytes']))
                protected[str(at)]=dict(length=op['length'])
                repairs.append(dict(rva=at,priorBytes=old['guardExpectedBytes'],completeBytes=raw[:op['length']].hex(),length=op['length']))
            passes.append(dict(passIndex=attempt,operations=len(ops),windows=len(windows),elapsedSeconds=time.monotonic()-started,repairs=repairs))
            print(json.dumps(passes[-1]),flush=True)
            if not repairs:break
            for at,op in ops.items():
                if not op.get('codeWindowBoundary'):protected[str(at)]=dict(length=op['length'])
            windows=merge_windows([(w['rva'],bytes.fromhex(w['hex']))for w in old_windows],protected,provenance)
        else:raise ValueError('Instruction-boundary alignment did not converge within eight passes')
        (out/'execution-windows.json').write_text(json.dumps(windows,indent=2)+'\n')
        (out/'execution-entry-roots.json').write_text(json.dumps(roots,indent=2)+'\n')
        (out/'discovered-operations.json').write_text(json.dumps(ops,indent=2)+'\n')
        r.update(status='BOUNDED_REMAINING_LIVE_INITIALIZER_ROOTS_GRAPH_PLANNED_NOT_EXECUTED',
            rootCount=len(roots),operations=len(ops),windows=len(windows),capturedBytes=sum(len(w['hex'])//2 for w in windows),
            alignmentPasses=passes,remainingUnsupported=[dict(rva=at,**op)for at,op in ops.items()if op.get('control')=='unsupported'],
            decoderSHA256=sha(decoder),candidateSHA256=sha(candidate/'PreparePE.py'),noNewCodeBytes=True)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'planner-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','remainingEntries','rootCount','operations','windows','capturedBytes','patternedListPushEntries')}))


if __name__=='__main__':main()

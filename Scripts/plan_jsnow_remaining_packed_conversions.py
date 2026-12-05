#!/usr/bin/env python3
"""Plan remaining captured exact packed-conversion sites without adding roots.

Keep the earlier planner and its sealed evidence immutable. This version also
checks an independently audited API tail and captures the stopped body's direct
callees. Decoding describes layout only; no new roots or semantics are admitted.
"""
import argparse
import copy
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import plan_jsnow_captured_frontiers as retained
from plan_jsnow_observed_windows import field
from jsnow_post_stop_requests import _paired_spans, _captured, _StreamDecoder

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('parent', 'capture', 'qualification', 'structure', 'api-audit', 'original', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    parent, capture, qualification, structure, audit, original, out = [
        getattr(args, n).resolve() for n in
        ('parent', 'capture', 'qualification', 'structure', 'api_audit', 'original', 'output')]
    for p in (parent, capture, qualification, structure, audit, original, out):
        p.relative_to(BASE)
    assert not out.exists()
    recipe = read(parent / 'receipt.json')
    core.verify_files(parent, recipe)
    cp, raw_path = capture / 'receipt.json', capture / 'reentry.stdout'
    metadata = {k: field(cp, k, True) for k in (
        'status', 'stage', 'sourceSHA256', 'artifactSHA256', 'preparedReceiptSHA256',
        'manifestSHA256', 'comparison', 'sharedSnapshotComparison')}
    assert metadata['stage'] == 'complete' and 'OBSERVED_NOT_GAMEPLAY' in metadata['status']
    assert metadata['comparison']['allPriorAPIRecordsCompared']
    core.verify_files(capture, metadata)
    assert metadata['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert metadata['manifestSHA256'] == recipe['manifestSHA256']
    proof, structural, api = [read(p) for p in (qualification, structure, audit)]
    for path, record in ((qualification, proof), (structure, structural), (audit, api)):
        core.verify_files(path.parent, record)
    assert proof['status'] == 'EXACT_REACHED_PACKED_INTEGER_FLOAT_SITE_MATCHES_QUALIFIED_EMITTER_NOT_GAMEPLAY'
    assert structural['status'] == 'BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert proof['preparationReceiptSHA256'] == structural['preparationReceiptSHA256'] == sha(parent / 'receipt.json')
    assert api['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api['captureReceiptSHA256'] == sha(cp)
    assert api['manifestSHA256'] == recipe['manifestSHA256']
    assert api['records'] == sum(api['functionCounts'].values()) > 0

    manifest = read(parent / 'prepared/manifest.json')
    assert sha(parent / 'prepared/manifest.json') == recipe['manifestSHA256']
    assert sha(original) == manifest['inputSHA256']
    roots, options = read(parent / 'execution-entry-roots.json'), read(parent / 'options.json')
    retained.preserved_bindings(manifest, options, roots)
    pe = retained.production_pe_type()(original.read_bytes(), backend_imports=True,
                                       large_image=True, allow_exports=False)
    ip = int(field(raw_path, 'resumeAddress'), 16)
    assert field(raw_path, 'status') == 9 and int(field(raw_path, 'stopTarget'), 16) == 0
    snapshot = field(raw_path, 'sliceSamples')[-1]
    assert int(snapshot['ip'], 16) == ip
    assert field(raw_path, 'postStopCodeBandCPUResultAndSnapshotUnchanged') is True
    responses = [json.loads(line) for line in (capture / 'post-stop-responses.jsonl').read_text().splitlines()]
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged']
    assert not responses[-1]['guestExecutionResumed']
    paired = _paired_spans(dict(postStopCodeBand=field(raw_path, 'postStopCodeBand'), responses=responses))
    acquisition_path = capture / 'post-stop-request-plan.json'
    acquisition = read(acquisition_path)
    assert acquisition['actualStop'] == ip and not acquisition['originalGuestResumed']
    assert not acquisition['newRuntimePermissionsGranted']
    assert sha(acquisition_path) == metadata['artifactSHA256']['post-stop-request-plan.json']

    selected, notes, pages = [], [], set()
    def add(address, reason):
        page = address & ~4095
        if page in pages:
            return
        assert len(pages) < 4, 'four-page offline scope bound'
        data = _captured(paired, page, 4096)
        if len(data) != 4096:
            notes.append(dict(address=hex(address), reason='complete paired page unavailable'))
            return
        selected.append(retained.admit_candidate(pe, paired, page, data))
        pages.add(page)
        notes.append(dict(address=hex(address), page=hex(page), reason=reason))

    assert ip==0x14196a0a1
    add(ip, 'actual stopped original packed-conversion site')
    body, direct, decoder, at = [], [], _StreamDecoder(), ip
    try:
        for row in acquisition['body']['instructions']:
            assert row['address'] == at
            data = _captured(paired, at, 15)
            assert len(data) == 15
            op = decoder.one(data)
            n = op['length']
            assert data[:n].hex() == row['hex'] and n == row['length'] and op['opcode'] == row['opcode']
            body.append(dict(address=hex(at), bytes=row['hex'], decoded=op))
            if op['opcode'] == 0xe8:
                target = at + n + op['displacement']
                direct.append(dict(source=at, target=target,
                                   classification='linear-body-direct-callee-candidate-not-proven-reached'))
                add(target, 'direct callee in exact captured stopped body; execution unproven')
            at += n
        assert len(body)==7 and at-ip==40
        assert [r['decoded']['opcode']for r in body]==[0x15b,0x159,0x159,0x158,0x111,0x83,0xc3]
        assert body[0]['bytes']=='0f5bc0' and direct==[]
        original_op=manifest['operations'][str(ip-pe.base)]
        assert original_op['control']=='unsupported'
        assert original_op['bytes']==original_op['guardExpectedBytes']=='0f5bc0'
        assert not original_op.get('preparationScopeStop')
        references=[]
        for index,row in enumerate(body[1:5],1):
            op=row['decoded'];assert op['ripRelative']
            address=int(row['address'],16)+op['length']+op['displacement']
            data=_captured(paired,address,4);assert len(data)==4
            references.append(dict(address=hex(address),bytes=data.hex(),
                operationIndex=index,access='write'if index==4 else'read',pairedCurrentBytes=True))
        assert direct == acquisition['directCalleeCandidates']
        assert at - ip == acquisition['body']['bytes'] <= 2048
    finally:
        decoder.close()
    assert ip & ~4095 in pages
    stack = snapshot['stackMemory']
    offset = int(snapshot['registers'][4], 16) - int(stack['address'], 16) + 40
    assert stack['readable'] and 0 <= offset <= stack['bytes'] - 8
    returned = struct.unpack_from('<Q', bytes.fromhex(stack['hex']), offset)[0]
    assert returned in manifest['returnSites']
    old_spans = [(w['rva'], bytes.fromhex(w['hex'])) for w in read(parent / 'execution-windows.json')]
    sources = old_spans + selected
    union = retained.union_sources(sources)
    inputs = [parent / 'receipt.json', parent / 'prepared/manifest.json',
              parent / 'execution-windows.json', parent / 'execution-entry-roots.json', cp,
              raw_path, capture / 'post-stop-responses.jsonl', acquisition_path,
              qualification, structure, audit, original]
    evidence = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    # A second exact-form stop already belongs to the captured production graph.
    # It is not a new entry root or evidence that the original title reached it.
    additional=[]
    for site in (ip,0x1407d2dbe):
        rva=site-pe.base; operation=manifest['operations'][str(rva)]
        assert operation['control']=='unsupported' and not operation.get('preparationScopeStop')
        assert operation['bytes']==operation['guardExpectedBytes']=='0f5bc0'
        covering=[w for w in read(parent/'execution-windows.json')
                  if w['rva']<=rva and rva+3<=w['rva']+len(bytes.fromhex(w['hex']))]
        assert len(covering)==1
        window=covering[0]; data=bytes.fromhex(window['hex'])
        assert data[rva-window['rva']:rva-window['rva']+3]==bytes.fromhex('0f5bc0')
        assert operation['codeWindowSHA256']==retained.digest(data)
        additional.append(dict(address=hex(site), bytes='0f5bc0', alreadyDiscovered=True,
            provenReached=site==ip, newRootAdded=False, inheritedWindowRVA=window['rva'],
            inheritedWindowSHA256=retained.digest(data), fullExpectedSpanCaptured=True))
    prior_sites=manifest['packedIntegerFloatSiteExtension']['admittedAddresses']
    assert prior_sites==[0x140da65bf,0x14196a14d]
    ledger = dict(schema='jsnow.actual-packed-conversion-sites-capture/1', evidenceSHA256=evidence,
                  actualStop=hex(ip), actualCallerReturn=hex(returned), callerReturnStackOffset=40,
                  conversionAddress=hex(ip), admittedPackedIntegerFloatAddresses=[hex(a)for a in prior_sites+[ip,0x1407d2dbe]],
                  qualifiedAdditionalSites=additional,
                  scalarReferences=references, originalMXCSRObserved=False, snapshot=snapshot,
                  instructions=body, directCallCandidates=direct, candidateNotes=notes,
                  newRoots=[], codeOrDataInvented=False, calleesProvenExecuted=False,
                  decoderBaselineAllowedIsNotCompilerAdmission=True)
    encoded = (json.dumps(ledger, sort_keys=True, separators=(',', ':')) + '\n').encode()
    provenance = retained.digest(encoded)
    windows = retained.aligned_windows(union, manifest['operations'], provenance)
    checked = retained.validate_windows(pe, sources, manifest['operations'], windows, provenance)
    out.mkdir()
    (out / 'code-provenance.json').write_bytes(encoded)
    frontiers = [dict(rva=int(row['address'],16)-pe.base, address=row['address'], currentUnsupported=True,
                      provenReached=row['provenReached'], newRootAdded=False,
                      capturedPrefixHex='0f5bc0') for row in additional]
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots),
                        ('frontiers.json', frontiers)):
        (out / name).write_text(json.dumps(value, indent=2) + '\n')
    report = dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
                  schema='jsnow.actual-initializer-capture-plan/1',
                  sourceSHA256={str(p.relative_to(ROOT)): sha(p) for p in (
                      Path(__file__), ROOT/'Scripts/plan_jsnow_stopped_allocation_caller.py', ROOT/'Scripts/plan_jsnow_observed_windows.py',
                      ROOT/'Scripts/plan_jsnow_captured_frontiers.py', ROOT/'Scripts/jsnow_post_stop_requests.py')},
                  evidenceSHA256=evidence, previousPreparationReceiptSHA256=sha(parent/'receipt.json'),
                  planningParentPath=str(parent), captureReceiptSHA256=sha(cp),
                  manifestSHA256=recipe['manifestSHA256'], originalInputSHA256=manifest['inputSHA256'],
                  decoderSHA256=manifest['decoderSHA256'], qualificationSHA256=sha(qualification),
                  structuralQualificationSHA256=sha(structure), apiTailAuditSHA256=sha(audit),
                  provenanceSHA256=provenance, **checked, frontiers=2, stillUnsupportedFrontiers=2,
                  selectedCapturedPages=len(selected),
                  newCapturedBytes=sum(len(b) for _, b in union)-sum(len(b) for _, b in retained.union_sources(old_spans)),
                  roots=len(roots), newRoots=[], rootListUnchanged=True,
                  priorOperations=len(manifest['operations']),
                  staticInstructionHeadroom=131072-len(manifest['operations']),
                  caps=copy.deepcopy(retained.CAPS), discoveryPerformed=False, decoderInvoked=True,
                  decoderUsedOnlyForBoundedCapturedLayout=True, compilerInvoked=False,
                  parentLeafOnlyQualification=True, wholeParentRoutineEquivalenceClaimed=False,
                  guestExecuted=False, runtimeChanged=False, instructionEmittersChanged=False,
                  originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    report['windowsSHA256'] = sha(out/'execution-windows.json')
    report['rootListSHA256'] = sha(out/'execution-entry-roots.json')
    assert all(sha(ROOT/n) == h for n, h in evidence.items())
    report['artifactSHA256'] = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
    (out/'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'windows', 'capturedBytes',
                                          'selectedCapturedPages', 'newCapturedBytes', 'staticInstructionHeadroom')}))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Seal paired executable coverage and existing frontiers; never discover code.

Fixed evidence: leap-year startup v2 and object16 preparation v1. No decoder,
prepare(), generated game code, compiler, guest execution or device invocation.
The resulting windows are a plan for separately qualified future preparation.
"""
import argparse
from bisect import bisect_left, bisect_right
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
from jsnow_post_stop_requests import DECODER, DECODER_SHA256, TITLE_ORIGINAL_SHA256, _captured, _paired_spans

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'Reports/local/jsnow-gta-intake-20261109'
CAPTURE = BASE/'gta-leap-year-startup-v2'
PREPARATION = BASE/'gta-object16-code-v1'
FROZEN = BASE/'constructor-complete-profile-design-v1/compiler-tree'
CAPS = dict(maximumWindows=512, maximumWindowBytes=4096,
            maximumCapturedBytes=2097152, maximumRoots=8192,
            maximumStaticInstructions=131072)


def require(value, reason):
    if not value:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'))+'\n').encode()


def read_bound(path, expected=None):
    data = Path(path).read_bytes()
    actual = digest(data)
    require(expected is None or actual == expected, 'input-file-digest:'+str(path))
    return json.loads(data), actual


def file_digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def production_pe_type():
    directory = FROZEN/'jsnow/Compiler'
    sys.path.insert(0, str(directory))
    spec = importlib.util.spec_from_file_location('frontier_plan_production_pe', directory/'PreparePE.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PE


def image_range(pe, address, count):
    require(type(address) is int and type(count) is int and 0 < count <= CAPS['maximumWindowBytes'],
            'candidate-range-bound')
    require(pe.base <= address < pe.base+len(pe.image) and count <= pe.base+len(pe.image)-address,
            'candidate-outside-image')


def admit_candidate(pe, paired, address, data):
    """Injected candidates must independently pass the same strict admission."""
    require(type(data) is bytes, 'candidate-bytes-required')
    image_range(pe, address, len(data))
    try:
        pe.read(address-pe.base, len(data), 5)
    except ValueError as error:
        raise ValueError('candidate-not-executable:'+hex(address)) from error
    require(_captured(paired, address, len(data)) == data, 'candidate-not-matching-paired-bytes')
    return address-pe.base, data


def collect_evidence(pe, raw, responses):
    # Keep the reader's intentional exclusions at the top level. Nesting the
    # whole result would accidentally traverse transient samples/API records.
    observed = {k:v for k,v in raw.items() if k not in ('sliceSamples', 'apiTrace')}
    require('responses' not in observed, 'reserved-response-field')
    observed['responses'] = responses
    paired = _paired_spans(observed)
    require(paired, 'paired-evidence-required')
    candidates, ledger = [], []
    for address, data, pointer in paired:
        image_range(pe, address, len(data))
        code = []
        for section in pe.sections:
            if section['permissions'] & 5 != 5:
                continue
            lo = max(address, pe.base+section['rva'])
            hi = min(address+len(data), pe.base+section['rva']+section['size'])
            if lo < hi:
                candidate = admit_candidate(pe, paired, lo, data[lo-address:hi-address])
                candidates.append(candidate)
                code.append(dict(rva=candidate[0], bytes=len(candidate[1])))
        ledger.append(dict(address=hex(address), bytes=len(data), sha256=digest(data),
                           evidencePointer=pointer,
                           evidenceFile='post-stop-responses.jsonl' if pointer.startswith('/responses/') else 'receipt.json#/result',
                           kind='paired-executable-code' if code else 'paired-data-evidence-only',
                           executableIntersections=code,
                           currentExecutePermissionCaptured=False))
    return paired, candidates, ledger


def union_sources(sources):
    merged = []
    for start, data in sorted(sources, key=lambda row:(row[0], len(row[1]))):
        require(type(start) is int and start >= 0 and type(data) is bytes and data, 'source-span')
        if not merged or start > merged[-1][0]+len(merged[-1][1]):
            merged.append((start, data))
            continue
        lo, prior = merged[-1]
        offset = start-lo
        count = min(len(data), len(prior)-offset)
        require(prior[offset:offset+count] == data[:count], 'source-overlap-conflict')
        if offset+len(data) > len(prior):
            merged[-1] = lo, prior+data[count:]
    require(sum(len(data) for _,data in merged) <= CAPS['maximumCapturedBytes'], 'captured-byte-cap')
    return merged


def operation_spans(operations):
    spans = []
    for address, op in operations.items():
        require(isinstance(address, str) and address.isdigit(), 'old-operation-address')
        lo, length = int(address), op['length']
        require(type(length) is int and 1 <= length <= 15, 'old-operation-length')
        require(len(bytes.fromhex(op['bytes'])) == length, 'old-operation-byte-length')
        spans.append((lo, lo+length))
    return sorted(spans)


def aligned_windows(union, operations, provenance, width=4096):
    require(type(width) is int and 1 <= width <= CAPS['maximumWindowBytes'], 'window-width-cap')
    protected = operation_spans(operations)
    starts = [lo for lo,_ in protected]
    prefix_max = []
    for _,hi in protected:
        prefix_max.append(max(hi, prefix_max[-1] if prefix_max else 0))
    windows = []
    for start, raw in union:
        offset = 0
        while offset < len(raw):
            end = start+min(offset+width, len(raw))
            while True:
                index = bisect_left(starts, end)-1
                crossing = []
                while index >= 0 and prefix_max[index] > end:
                    lo, hi = protected[index]
                    if lo < end < hi:
                        crossing.append(lo)
                    index -= 1
                if not crossing:
                    break
                end = min(crossing)
            require(start+offset < end, 'cannot-cut-complete-old-instruction')
            data = raw[offset:end-start]
            windows.append(dict(rva=start+offset, hex=data.hex(), provenanceSHA256=provenance))
            offset += len(data)
    return windows


def validate_windows(pe, sources, operations, windows, provenance):
    require(0 < len(windows) <= CAPS['maximumWindows'], 'window-count-cap')
    require(re.fullmatch('[0-9a-f]{64}', provenance) is not None, 'ledger-digest-format')
    union = union_sources(sources)
    expected = [(a+pe.base,d,'/validated-source-union') for a,d in union]
    starts, ends, values = [], [], []
    last = -1
    for window in windows:
        require(set(window) == {'rva','hex','provenanceSHA256'}, 'window-fields')
        at, text = window['rva'], window['hex']
        require(type(at) is int and isinstance(text,str) and re.fullmatch('[0-9a-f]+',text) and len(text)%2 == 0,
                'window-canonical-range')
        data = bytes.fromhex(text)
        image_range(pe, pe.base+at, len(data))
        pe.read(at, len(data), 5)
        require(at >= last, 'window-overlap')
        require(window['provenanceSHA256'] == provenance, 'window-ledger-binding')
        require(_captured(expected, pe.base+at, len(data)) == data, 'invented-or-changed-window-bytes')
        starts.append(at);last = at+len(data);ends.append(last);values.append(data)
    require(sum(map(len,values)) == sum(len(d) for _,d in union), 'source-union-not-preserved')
    require(sum(map(len,values)) <= CAPS['maximumCapturedBytes'], 'captured-byte-cap')
    guarded = supported_intersections = 0
    for address, op in operations.items():
        lo, hi = int(address), int(address)+op['length']
        left, right = bisect_right(ends, lo), bisect_left(starts, hi)
        touched = left < right
        required = 'guardExpectedBytes' in op or touched and op.get('control') != 'unsupported'
        if not required:
            # An unsupported old placeholder can have encrypted original
            # prefix bytes. It is inventoried, never silently interpreted.
            continue
        index = bisect_right(starts, lo)-1
        require(index >= 0 and starts[index] <= lo and hi <= ends[index], 'incomplete-or-split-old-guard:'+address)
        guard = bytes.fromhex(op.get('guardExpectedBytes',op['bytes']))
        require(len(guard) == op['length'] and values[index][lo-starts[index]:hi-starts[index]] == guard,
                'old-supported-or-expected-guard-changed:'+address)
        guarded += 'guardExpectedBytes' in op
        supported_intersections += op.get('control') != 'unsupported'
    return dict(windows=len(windows), capturedBytes=sum(map(len,values)),
                priorExpectedGuardsPreserved=guarded, priorSupportedIntersectionsCompared=supported_intersections,
                allOverlapsAgree=True, inventedGapBytes=0, oldInstructionCuts=0)


def preserved_bindings(manifest, options, roots):
    require(roots == manifest['executionEntryRoots'] == options['execution_entry_roots'], 'root-list-changed')
    require(len(roots) <= CAPS['maximumRoots'], 'root-count-cap')
    require(len({v['rva'] for v in roots}) == len(roots), 'duplicate-root')
    require(options['maximum_instructions'] == manifest['maximumStaticInstructions'] == CAPS['maximumStaticInstructions'],
            'static-instruction-cap-changed')
    require(manifest['reachableInstructions'] <= CAPS['maximumStaticInstructions'], 'old-static-instruction-cap')
    require(options['constructor_intake_profile'] is True and options['extended_constructor_intake_profile'] is True,
            'wrong-static-profile')
    return dict(originalInputSHA256=manifest['inputSHA256'], decoderSHA256=manifest['decoderSHA256'],
                executionEntryRoots=copy.deepcopy(roots),
                offlineCompilerExtension=copy.deepcopy(manifest['offlineCompilerExtension']),
                unsignedDiv32Extension=copy.deepcopy(manifest['unsignedDiv32Extension']),
                caps=copy.deepcopy(CAPS), runtimeExecutionBoundsChanged=False,
                rootListChanged=False, emitterScopesChanged=False)


def frontier_inventory(pe, paired, candidates, operations, roots):
    spans = [(a+pe.base,d,'/executable-candidate') for a,d in union_sources(candidates)]
    frontiers = {}
    for address, op in operations.items():
        if op.get('control') != 'unsupported':
            continue
        rva = int(address)
        prefix = _captured(spans, pe.base+rva, 15)
        if not prefix:
            continue
        require(_captured(paired,pe.base+rva,len(prefix)) == prefix, 'frontier-not-paired')
        frontiers[rva] = dict(rva=rva,address=hex(pe.base+rva),oldOperation=copy.deepcopy(op),
                              capturedPrefixHex=prefix.hex(),existingIncomingEdges=[],
                              explicitRoot=any(x['rva'] == rva for x in roots),
                              newRootAdded=False,provenReached=False,instructionSupportUnknown=True)
    for address, op in operations.items():
        edges = [(target,'successor') for target in op.get('successors',[])]
        if 'addressTakenTarget' in op:
            edges.append((op['addressTakenTarget'],'address-taken-candidate'))
        for target, kind in edges:
            if target in frontiers:
                frontiers[target]['existingIncomingEdges'].append(dict(sourceRVA=int(address),kind=kind,control=op.get('control')))
    return [frontiers[rva] for rva in sorted(frontiers)]


def self_test():
    """Owned bytes and the production PE.read method; no decoder/game input."""
    PE = production_pe_type()
    pe = PE.__new__(PE)
    pe.base=0x140000000;pe.image=bytearray(0x10000)
    pe.sections=[dict(rva=0,size=0x1000,permissions=1),dict(rva=0x1000,size=0x3000,permissions=5),
                 dict(rva=0x4000,size=0x1000,permissions=1),dict(rva=0x5000,size=0x1000,permissions=3)]
    pe.import_data_ranges=[];pe.import_data_starts=[];pe.export_data_ranges=[]
    def pair(at,data):
        value=dict(address=hex(pe.base+at),bytes=len(data),readable=True,hex=data.hex())
        return dict(requestAdmitted=True,first=value,second=copy.deepcopy(value))
    fixture=dict(code=[pair(0x1000,bytes(range(12)))],data=[pair(0x4000,b'data')])
    paired, candidates, evidence=collect_evidence(pe,fixture,[])
    require(len(candidates)==1 and len(evidence)==2 and evidence[1]['kind']=='paired-data-evidence-only', 'owned-data-evidence')
    operations={'4098':dict(length=3,bytes='020304',guardExpectedBytes='020304')}
    provenance='0'*64
    sources=[(0x1000,bytes(range(12)))];union=union_sources(sources)
    windows=aligned_windows(union,operations,provenance,width=4)
    require([len(bytes.fromhex(w['hex'])) for w in windows]==[2,4,4,2], 'owned-aligned-cut')
    validate_windows(pe,sources,operations,windows,provenance)
    gap=union_sources([(0x1000,b'ab'),(0x1008,b'cd')])
    require(len(gap)==2, 'owned-gap-preserved')
    rejected=[]
    def reject(name,fn):
        try:fn()
        except ValueError:rejected.append(name)
        else:raise AssertionError('negative control admitted:'+name)
    bad=copy.deepcopy(fixture);bad['code'][0]['second']['hex']='ff'+bad['code'][0]['second']['hex'][2:]
    reject('mismatched-paired-copies',lambda:collect_evidence(pe,bad,[]))
    bad=copy.deepcopy(fixture);bad['code'].append(pair(0x1001,b'xx'))
    reject('conflicting-paired-overlap',lambda:collect_evidence(pe,bad,[]))
    bad=copy.deepcopy(fixture);bad['code'][0]['requestAdmitted']=False
    reject('unadmitted-readable-pair',lambda:collect_evidence(pe,bad,[]))
    reject('changed-injected-candidate',lambda:admit_candidate(pe,paired,pe.base+0x1000,b'xxx'))
    reject('absent-injected-candidate',lambda:admit_candidate(pe,paired,pe.base+0x2000,b'x'))
    reject('non-executable-data-candidate',lambda:admit_candidate(pe,paired,pe.base+0x4000,b'data'))
    reject('writable-data-candidate',lambda:admit_candidate(pe,paired,pe.base+0x5000,b'x'))
    reject('out-of-image-candidate',lambda:admit_candidate(pe,paired,pe.base+len(pe.image),b'x'))
    reject('wrapping-candidate',lambda:admit_candidate(pe,paired,(1<<64)-1,b'xx'))
    reject('boolean-candidate-address',lambda:admit_candidate(pe,paired,True,b'x'))
    reject('empty-candidate',lambda:admit_candidate(pe,paired,pe.base+0x1000,b''))
    reject('oversize-candidate',lambda:admit_candidate(pe,paired,pe.base+0x1000,bytes(4097)))
    reject('cross-section-candidate',lambda:admit_candidate(pe,paired,pe.base+0x3ffe,b'xxxx'))
    reject('conflicting-prior-capture-union',lambda:union_sources([(0x1000,b'ab'),(0x1001,b'x')]))
    reject('incomplete-old-supported-guard',lambda:validate_windows(pe,[(0x1000,b'\0\1\2')],operations,
           [dict(rva=0x1000,hex='000102',provenanceSHA256=provenance)],provenance))
    cut=[dict(rva=0x1000,hex='00010203',provenanceSHA256=provenance),dict(rva=0x1004,hex='0405060708090a0b',provenanceSHA256=provenance)]
    reject('cut-inside-old-supported-guard',lambda:validate_windows(pe,sources,operations,cut,provenance))
    badops=copy.deepcopy(operations);badops['4098']['guardExpectedBytes']='0203ff'
    reject('changed-old-supported-guard',lambda:validate_windows(pe,sources,badops,windows,provenance))
    invented=[dict(rva=0x1000,hex='61620000000000006364',provenanceSHA256=provenance)]
    reject('invented-gap-bytes',lambda:validate_windows(pe,gap,{},invented,provenance))
    reject('oversize-output-window',lambda:validate_windows(pe,[(0x1000,bytes(4097))],{},
           [dict(rva=0x1000,hex=bytes(4097).hex(),provenanceSHA256=provenance)],provenance))
    reject('output-window-count-cap',lambda:validate_windows(pe,sources,{},windows*129,provenance))
    reject('output-ledger-binding',lambda:validate_windows(pe,sources,{},windows,'1'*64))
    reject('total-captured-byte-cap',lambda:union_sources([(0,bytes(CAPS['maximumCapturedBytes']+1))]))
    # A boundary prefix may be unsupported, but existing expected bytes remain
    # indivisible and immutable. No test treats an encrypted placeholder as code.
    unsupported={'4096':dict(length=1,bytes='f7',control='unsupported',codeWindowRequired=True)}
    validate_windows(pe,sources,unsupported,windows,provenance)
    owned_manifest=dict(executionEntryRoots=[dict(rva=0x1000,provenanceSHA256=provenance)],
                        maximumStaticInstructions=131072,reachableInstructions=1,
                        inputSHA256='1'*64,decoderSHA256='2'*64,
                        offlineCompilerExtension=dict(admittedAddresses=[pe.base+0x1000]),
                        unsignedDiv32Extension=dict(admittedAddresses=[pe.base+0x1002]))
    owned_options=dict(execution_entry_roots=copy.deepcopy(owned_manifest['executionEntryRoots']),
                       maximum_instructions=131072,constructor_intake_profile=True,
                       extended_constructor_intake_profile=True)
    binding=preserved_bindings(owned_manifest,owned_options,owned_manifest['executionEntryRoots'])
    require(binding['offlineCompilerExtension']==owned_manifest['offlineCompilerExtension'] and
            binding['unsignedDiv32Extension']==owned_manifest['unsignedDiv32Extension'], 'owned-emitter-scope-preservation')
    binding['offlineCompilerExtension']['admittedAddresses'].append(0)
    require(len(owned_manifest['offlineCompilerExtension']['admittedAddresses'])==1, 'owned-emitter-scope-copy')
    reject('changed-root-list',lambda:preserved_bindings(owned_manifest,owned_options,[]))
    bad_options=dict(owned_options,maximum_instructions=262144)
    reject('changed-static-instruction-cap',lambda:preserved_bindings(owned_manifest,bad_options,owned_manifest['executionEntryRoots']))
    bad_options=dict(owned_options,extended_constructor_intake_profile=False)
    reject('changed-static-profile',lambda:preserved_bindings(owned_manifest,bad_options,owned_manifest['executionEntryRoots']))
    return dict(status='OWNED_DATA_ONLY_PLANNER_CONTROLS_PASSED',negativeControlsRejected=len(rejected),
                controls=rejected,productionPEReadUsed=True,alignedCutsChecked=True,
                dataRetainedOnlyAsEvidence=True,decoderInvoked=False,gameExecuted=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=BASE/'captured-frontier-plan-v1')
    parser.add_argument('--self-test',action='store_true')
    args=parser.parse_args()
    controls=self_test()
    if args.self_test:
        print(json.dumps(controls));return
    out=args.output.resolve();out.relative_to(BASE)
    require(not out.exists(),'fresh-plan-directory-required')
    capture,capture_sha=read_bound(CAPTURE/'receipt.json')
    recipe,recipe_sha=read_bound(PREPARATION/'receipt.json')
    require(capture['stage']=='complete' and capture['status']=='ORIGINAL_GTA_LEAP_YEAR_CONTINUATION_OBSERVED_NOT_GAMEPLAY', 'completed-capture-required')
    require(not capture.get('failure') and capture['comparison']['all31921PriorAPIRecordsCompared'], 'capture-comparison-required')
    require(recipe['status']=='MATCHED_CURRENT_OBJECT16_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED' and not recipe.get('failure'), 'preparation-status')
    require(recipe['captureReceiptSHA256']==capture_sha and recipe['previousPreparationReceiptSHA256']==capture['preparedReceiptSHA256'], 'preparation-capture-ancestry')
    manifest,manifest_sha=read_bound(PREPARATION/'prepared/manifest.json',recipe['manifestSHA256'])
    def prep_file(name):
        expected=recipe['artifactSHA256'][name]
        return read_bound(PREPARATION/name,expected)
    prior,_=prep_file('execution-windows.json');options,options_sha=prep_file('options.json')
    roots,roots_sha=prep_file('execution-entry-roots.json')
    root_bytes=(PREPARATION/'execution-entry-roots.json').read_bytes()
    require(digest(root_bytes)==roots_sha, 'root-file-changed-during-read')
    bindings=preserved_bindings(manifest,options,roots)
    require(options['execution_windows']==prior, 'options-window-binding')
    metadata=[dict(rva=w['rva'],bytes=len(bytes.fromhex(w['hex'])),sha256=digest(bytes.fromhex(w['hex'])),
                   provenanceSHA256=w['provenanceSHA256']) for w in prior]
    require(metadata==manifest['executionCodeWindows'], 'prior-window-metadata')
    require(sum(w['bytes']for w in metadata)==options['execution_window_byte_limit']==manifest['executionWindowByteLimit'], 'prior-byte-limit-binding')
    require(manifest['inputSHA256']==capture['gameSHA256']==TITLE_ORIGINAL_SHA256, 'original-title-binding')
    require(manifest['decoderSHA256']==DECODER_SHA256, 'retained-decoder-identity')
    parser_path=FROZEN/'jsnow/Compiler/PreparePE.py'
    require(file_digest(parser_path)==manifest['sourceSHA256']['jsnow/Compiler/PreparePE.py'], 'production-parser-binding')
    require(file_digest(DECODER)==manifest['decoderSHA256'], 'decoder-binding')
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    original_bytes=original.read_bytes()
    require(digest(original_bytes)==manifest['inputSHA256'], 'original-input-binding')
    pe=production_pe_type()(original_bytes,backend_imports=True,large_image=True,allow_exports=False)
    require(pe.base==0x140000000 and len(pe.image)==manifest['imageBytes'], 'parsed-image-binding')
    responses_bytes=(CAPTURE/'post-stop-responses.jsonl').read_bytes()
    require(digest(responses_bytes)==capture['artifactSHA256']['post-stop-responses.jsonl'], 'response-file-binding')
    responses=[json.loads(line)for line in responses_bytes.splitlines()]
    raw=capture['result']
    require(raw['status']==10 and raw['resumeAddress']=='0x140813d5c' and not raw['interpreterInstructions'] and not raw['observationWallLimitReached'], 'actual-capture-boundary')
    paired,candidates,evidence=collect_evidence(pe,raw,responses)
    source_paths={Path(__file__).resolve(),ROOT/'Scripts/jsnow_post_stop_requests.py',parser_path}
    for module in list(sys.modules.values()):
        for related in (module,getattr(module,'legacy',None)):
            filename=getattr(related,'__file__',None)
            if filename:
                path=Path(filename).resolve()
                if path.is_relative_to(FROZEN) and path.suffix=='.py':source_paths.add(path)
    source_paths.add(FROZEN/'jsnow/Windows/PreparedAddressSpace.h')
    source_hashes={str(p.relative_to(ROOT)):file_digest(p)for p in sorted(source_paths)}
    for path in source_paths:
        if path.is_relative_to(FROZEN):
            logical=str(path.relative_to(FROZEN))
            if logical in manifest['sourceSHA256']:
                require(file_digest(path)==manifest['sourceSHA256'][logical], 'frozen-parser-dependency-binding:'+logical)
    prior_sources=[(w['rva'],bytes.fromhex(w['hex']))for w in prior]
    # Validate the retained windows independently before incorporating anything.
    prior_checked=sorted((dict(w,provenanceSHA256='0'*64)for w in prior),key=lambda w:w['rva'])
    validate_windows(pe,prior_sources,manifest['operations'],prior_checked,'0'*64)
    ledger=dict(schema='jsnow.captured-frontier-provenance/1',captureReceiptSHA256=capture_sha,
                preparationReceiptSHA256=recipe_sha,manifestSHA256=manifest_sha,optionsSHA256=options_sha,
                rootListSHA256=roots_sha,sourceSHA256=source_hashes,**bindings,
                pairedEvidence=evidence,priorWindows=manifest['executionCodeWindows'],
                candidateExecutableSpans=len(candidates),newRoots=[],graphGrowthKnown=False,
                discoveryPerformed=False,newInstructionSupportKnown=False,gameplayQualified=False)
    ledger_bytes=encoded(ledger);ledger_sha=digest(ledger_bytes)
    sources=prior_sources+candidates
    windows=aligned_windows(union_sources(sources),manifest['operations'],ledger_sha)
    checked=validate_windows(pe,sources,manifest['operations'],windows,ledger_sha)
    inventory=frontier_inventory(pe,paired,candidates,manifest['operations'],roots)
    require(all(v['existingIncomingEdges'] or v['explicitRoot'] for v in inventory), 'frontier-without-existing-graph-reference')
    snapshots={}
    for name,expected in source_hashes.items():
        data=(ROOT/name).read_bytes();require(digest(data)==expected,'source-changed-during-plan:'+name)
        snapshots[name]=data
    require(file_digest(CAPTURE/'receipt.json')==capture_sha and file_digest(PREPARATION/'receipt.json')==recipe_sha,
            'input-receipt-changed-during-plan')
    out.mkdir()
    (out/'code-provenance.json').write_bytes(ledger_bytes)
    (out/'execution-windows.json').write_text(json.dumps(windows,indent=2)+'\n')
    (out/'execution-entry-roots.json').write_bytes(root_bytes)
    (out/'frontiers.json').write_text(json.dumps(inventory,indent=2)+'\n')
    (out/'controls.json').write_text(json.dumps(controls,indent=2)+'\n')
    for name,data in snapshots.items():
        target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
    report=dict(schema='jsnow.captured-frontier-plan/1',status='CAPTURED_EXECUTABLE_FRONTIERS_PLANNED_NOT_PREPARED_OR_EXECUTED',
                captureReceiptSHA256=capture_sha,preparationReceiptSHA256=recipe_sha,manifestSHA256=manifest_sha,
                originalInputSHA256=manifest['inputSHA256'],decoderSHA256=manifest['decoderSHA256'],
                rootListSHA256=roots_sha,rootListUnchanged=True,sourceSHA256=source_hashes,
                windowsSHA256=file_digest(out/'execution-windows.json'),provenanceSHA256=ledger_sha,
                priorWindows=len(prior),priorCapturedBytes=manifest['executionWindowByteLimit'],
                addedCapturedBytes=checked['capturedBytes']-manifest['executionWindowByteLimit'],
                **checked,frontiers=len(inventory),roots=len(roots),newRoots=[],caps=CAPS,
                priorOperations=len(manifest['operations']),staticInstructionHeadroom=131072-len(manifest['operations']),
                graphGrowthKnown=False,addedReachableOperations=None,decoderInvoked=False,discoveryPerformed=False,
                originalGraphRecomputationRequiredForFuturePreparation=True,emitterScopesChanged=False,
                runtimeExecutePermissionNotEstablishedByRead=True,liveExpectedByteAndExecuteGuardsRequired=True,
                originalGamePatched=False,runtimeChanged=False,executionBoundsChanged=False,
                generatedGameCode=False,guestExecuted=False,phoneUsed=False,gameplayQualified=False,
                controls=controls,
                artifactSHA256={str(p.relative_to(out)):file_digest(p)for p in out.rglob('*')if p.is_file()})
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('status','windows','capturedBytes','addedCapturedBytes','frontiers','graphGrowthKnown')}))


if __name__=='__main__':
    main()

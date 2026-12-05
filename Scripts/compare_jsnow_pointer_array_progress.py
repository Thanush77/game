"""Verify exact captured array-helper coverage and the complete prior API trace."""
import bisect
from functools import lru_cache
import re
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
PARENT = BASE/'gta-small-copy-code-v1'
FOLDER = BASE/'gta-pointer-array-code-v1'
CAPTURE = BASE/'gta-small-copy-startup-v2'
START, LENGTH = 0x61ffe4, 120


def model(m):
    old, new, recipe, ledger = m['old'], m['new'], m['recipe'], m['ledger']
    assert recipe['status'] == 'ACTUAL_CAPTURED_POINTER_ARRAY_HELPER_PREPARED_NOT_EXECUTED' and not recipe.get('failure')
    assert recipe['previousPreparationReceiptSHA256'] == m['priorSHA256']
    assert recipe['captureReceiptSHA256'] == m['captureSHA256']
    assert recipe['codeProvenanceSHA256'] == m['ledgerSHA256']
    assert ledger == dict(schema='jsnow.original-pointer-array-captured-code/1',
        priorPreparationSHA256=m['priorSHA256'], captureSHA256=m['captureSHA256'],
        addedCheckedCaptures=m['added'], originalInputSHA256=old['inputSHA256'])
    assert not any(recipe[k] for k in ('activeCompilerChanged','instructionEmittersChanged','runtimeChanged','executionBoundsChanged','originalGamePatched'))
    assert recipe['liveByteGuardsRequired'] and recipe['onlyNewEntryRootsAdded'] == []
    assert new['executionEntryRoots'] == old['executionEntryRoots'] == m['roots'] and len(m['roots']) == 4251
    assert old['binaryAssets'] == new['binaryAssets'] and old['sourceSHA256'] == new['sourceSHA256']
    mutable = {'operations','reachableInstructions','unsupportedInstructions','generatedSourceSHA256','executionWindowByteLimit',
        'executionCodeWindows','directFunctionCalls','indirectFunctionCalls','returnSites','nativeDispatchGroups',
        'translationUnits','nativeStateProjection','nativeDispatchLayout'}
    assert set(old) == set(new)
    for key in set(old)-mutable: assert old[key] == new[key], key
    assert len(m['added']) == 2 and m['added'][0]['hex'] == m['added'][1]['hex']
    raw = bytes.fromhex(m['added'][0]['hex'])
    assert len(raw) == LENGTH and raw[:10].hex() == '48895c2408574883ec20' and raw[-1:] == b'\xc3'
    sources = [(w['rva'],bytes.fromhex(w['hex'])) for w in m['oldWindows']]+[(START,raw)]
    merged = core.validate_merge(sources, old['operations'], m['windows'], m['ledgerSHA256'])
    assert merged['capturedBytes'] == recipe['capturedBytes'] == new['executionWindowByteLimit'] == 1285050
    assert merged['windows'] == recipe['windows'] == 361
    changed = [at for at, op in old['operations'].items() if new['operations'][at] != op]
    assert changed == recipe['replacedLiveCoverageStops'] == [str(START)]
    assert old['operations'][str(START)].get('codeWindowRequired')
    assert new['operations'][str(START)]['guardExpectedBytes'] == '48895c2408'
    extra = sorted(set(map(int,new['operations']))-set(map(int,old['operations'])))
    assert extra == recipe['onlyNewOperationRVAs'] and extra and all(START<at<START+LENGTH for at in extra)
    spans = [(w['rva'],bytes.fromhex(w['hex'])) for w in m['windows']]
    starts = [lo for lo,_ in spans]; hashes = [core.digest(raw) for _,raw in spans]
    assert new['executionCodeWindows'] == [dict(rva=lo,bytes=len(raw),sha256=h,provenanceSHA256=m['ledgerSHA256']) for (lo,raw),h in zip(spans,hashes)]
    for at, op in new['operations'].items():
        if 'guardExpectedBytes' not in op:
            assert op == old['operations'].get(at) or op.get('control') == 'unsupported'
            continue
        address = int(at); i = bisect.bisect_right(starts,address)-1; assert i>=0
        lo,data = spans[i]; guard = bytes.fromhex(op['guardExpectedBytes'])
        assert len(guard) == op['length'] and address+len(guard)<=lo+len(data)
        assert data[address-lo:address-lo+len(guard)] == guard and op['codeWindowSHA256'] == hashes[i]
    assert all(m['newFunctions'].get(k)==v for k,v in m['oldFunctions'].items())
    assert m['newFunctions'] == m['unitFunctions'] and recipe['priorScalarBodiesPreserved'] == len(m['oldFunctions'])
    groups = m['oldGroups']+[extra]
    assert groups == m['groups'] and len(groups) == new['nativeDispatchGroups'] == 120
    owner = {at:g for g,items in enumerate(groups) for at in items}; order = sorted(owner)
    changed_groups = [g for g in range(119) if m['oldGroupHashes'][g] != m['groupHashes'][g]]
    assert changed_groups == recipe['changedPriorGroups'] == [owner[START]]
    assert recipe['unchangedPriorGroups'] == [g for g in range(119) if g not in changed_groups]
    compiled = sections(m['program']); before = sections(m['oldProgram'])
    assert set(compiled) == set(owner) and len(order) == new['reachableInstructions'] == len(old['operations'])+len(extra)
    for at, text in before.items():
        if at != START: assert compiled[at] == text, hex(at)
    for g, text in enumerate(m['unitTexts']):
        part = sections(text); assert set(part) == set(groups[g])
        for at, body in part.items():
            assert body == compiled[at]
            for target in re.findall(r'goto prepared_([0-9a-f]+);',body): assert owner[int(target,16)] == g
    cold = set(order)-set(map(int,m['fixed']['operations']))
    lo, hi = min(cold)+0x140000000, max(cold)+0x140000000
    assert new['nativeDispatchLayout'] == dict(schema='jsnow.appended-pointer-array-layout/1', layoutSHA256=m['layoutSHA256'],
        basePreparationReceiptSHA256=m['priorSHA256'], oldGroupsByteIdentical=False,
        unchangedPriorGroups=recipe['unchangedPriorGroups'], changedPriorGroups=changed_groups, newGroup=119,
        outsideAppendedRangeFastPath=dict(minimum=lo,maximum=hi,appendedCount=len(cold)))
    entry = m['entry']
    mapping = re.search(r'static const uint16_t jn_prepared_target_groups\[\]=\{([0-9,]+)\};',entry); assert mapping
    assert list(map(int,mapping[1].split(','))) == [owner[at] for at in order]
    targets = re.search(r'const uint64_t jn_prepared_code_targets\[\]=\{([^}]+)\};',entry); assert targets
    assert list(map(int,re.findall(r'UINT64_C\((\d+)\)',targets[1]))) == [at+0x140000000 for at in order]
    for i, at in enumerate(order): assert ((i-len(cold))//512 if at+0x140000000>hi else i//512 if at+0x140000000<lo else owner[at]) == owner[at]
    def execute(text):
        at = text.index('int jn_prepared_execute(JNPreparedCPU *cpu) {')
        return text[at:text.index('\n}',at)+2]
    strip = lambda text:re.sub(r'    static const uint16_t jn_prepared_target_groups\[\]=\{[0-9,]+\};\n','',execute(text))
    current, previous = strip(entry), strip(m['oldEntry'])
    bounds = old['nativeDispatchLayout']['outsideAppendedRangeFastPath']
    current = current.replace(f'if(cpu->ip>UINT64_C({hi}))group=(low-{len(cold)})/512;', f"if(cpu->ip>UINT64_C({bounds['maximum']}))group=(low-{bounds['appendedCount']})/512;")
    current = current.replace(f'else if(cpu->ip<UINT64_C({lo}))group=low/512;', f"else if(cpu->ip<UINT64_C({bounds['minimum']}))group=low/512;")
    line = '        case 119:result=prepared_group_119(cpu);break;\n'
    assert current.count(line)==1 and current.replace(line,'')==previous
    return dict(**merged, priorOperationsCompared=len(old['operations']), onlyCoverageUpgrade=hex(START+0x140000000),
                priorScalarBodiesCompared=len(m['oldFunctions']), changedPriorGroups=changed_groups,
                allRoutesProven=len(order), newOperations=len(extra), noNewRoots=True, gameFrameProduced=False)


def load_model():
    recipe = read(FOLDER/'receipt.json'); core.verify_files(FOLDER,recipe)
    parent = read(PARENT/'receipt.json'); core.verify_files(PARENT,parent)
    capture = read(CAPTURE/'receipt.json'); core.verify_files(CAPTURE,capture)
    assert capture['status']=='ORIGINAL_GTA_SMALL_COPY_OBSERVED_NOT_GAMEPLAY' and capture['result']==read(CAPTURE/'reentry.stdout')
    analysis_path = BASE/'small-copy-progress-investigation-v1.json'
    analysis = read(analysis_path); core.verify_files(BASE,analysis)
    assert analysis['captureReceiptSHA256']==sha(CAPTURE/'receipt.json') and analysis['findings']['all351PriorAPIRecordsCompared']
    assert recipe['actualParentInvestigationSHA256']==sha(analysis_path)
    added = []
    for index in (0,1):
        view = capture['result']['terminalImageObservation']['windows'][index]; w=view['window']
        assert view['requestAdmitted'] and w['readable'] and w['address']==hex(START+0x140000000) and w['bytes']==4096
        added.append(dict(receiptSHA256=sha(CAPTURE/'receipt.json'),windowIndex=index,rva=START,
                          hex=w['hex'][:LENGTH*2],capturedBytes=4096,selectedBytes=LENGTH))
    texts=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text() for g in range(120)]; units={}
    for text in texts:
        for k,v in core.functions(text).items(): assert k not in units; units[k]=v
    return dict(old=read(PARENT/'prepared/manifest.json'), new=read(FOLDER/'prepared/manifest.json'), recipe=recipe,
        priorSHA256=sha(PARENT/'receipt.json'),captureSHA256=sha(CAPTURE/'receipt.json'),added=added,
        ledger=read(FOLDER/'code-provenance.json'),ledgerSHA256=sha(FOLDER/'code-provenance.json'),
        windows=read(FOLDER/'execution-windows.json'),oldWindows=read(PARENT/'execution-windows.json'),roots=read(FOLDER/'execution-entry-roots.json'),
        oldFunctions=core.functions((PARENT/'prepared/PreparedProgram.c').read_text()),newFunctions=core.functions((FOLDER/'prepared/PreparedProgram.c').read_text()),unitFunctions=units,
        groups=read(FOLDER/'layout.json')['groups'],oldGroups=read(PARENT/'layout.json')['groups'],layoutSHA256=sha(FOLDER/'layout.json'),
        fixed=read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json'),entry=(FOLDER/'prepared/PreparedEntry.c').read_text(),oldEntry=(PARENT/'prepared/PreparedEntry.c').read_text(),
        program=(FOLDER/'prepared/PreparedProgram.c').read_text(),oldProgram=(PARENT/'prepared/PreparedProgram.c').read_text(),unitTexts=texts,
        groupHashes=[sha(FOLDER/'prepared'/f'PreparedGroup-{g}.c') for g in range(120)],oldGroupHashes=[sha(PARENT/'prepared'/f'PreparedGroup-{g}.c') for g in range(119)])


def compare_prefix(before, after):
    assert len(before['apiTrace'])==351 and len(after['apiTrace'])>=351
    assert before['apiTrace']==after['apiTrace'][:351]


@lru_cache(maxsize=1)
def load_inputs():
    m=load_model(); proof=model(m); before=read(CAPTURE/'receipt.json')
    candidate=CAPTURE/'sources/jsnow/Windows/PreparedWin32.c'
    assert sha(candidate)==before['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
    return dict(evidence=dict(recipe=m['recipe'],recipeSHA256=sha(FOLDER/'receipt.json'),manifest=m['new'],manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
        before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),proof=proof),candidate=candidate,
        checksSHA256=sha(BASE/'pointer-array-qualified-v1/receipt.json'),expectedHarness=(CAPTURE/'OwnedStartupConsumer.c').read_text(),
        expectedHarnessSHA256=before['harnessSHA256'])


def compare(inputs, after, manifest, source):
    e=inputs['evidence']; before=e['before']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256'] and after['preparedReceiptSHA256']==e['recipeSHA256']
    assert manifest==e['manifest'] and after['manifestSHA256']==e['manifestSHA256']
    assert after['pointerArrayQualificationSHA256']==inputs['checksSHA256']
    assert after['onlyNewEntryRootsAdded']==[] and after['onlyMissingPlaceholderReplaced']==[str(START)]
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    assert source==inputs['expectedHarness'] and after['harnessSHA256']==inputs['expectedHarnessSHA256']
    for key in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions',
        'ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments','ownerEnvironment',
        'ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile','ownerCPUProfile','guestVMProfile','gameSHA256',
        'localInputBinding','observationWindowChange','stagedObservationChange'):
        assert after[key]==before[key],key
    compare_prefix(before['result'],after['result'])
    assert after['result']['nativeInstructions']>before['result']['nativeInstructions']
    assert not after['result']['interpreterInstructions'] and not after['result']['apiTraceTruncated']
    return dict(all351PriorAPIRecordsCompared=True,previousIndependentInvestigationReusedByExactReceipt=True,
                boundedPreparation=e['proof'],nativeBudgetDelta=after['result']['nativeInstructions']-before['result']['nativeInstructions'],
                apiDispatchDelta=after['result']['apiCalls']-before['result']['apiCalls'],rawEvidenceModified=False,gameFrameProduced=False)

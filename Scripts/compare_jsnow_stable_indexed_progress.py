"""Qualify only dispatch regrouping; preserve indexed preparation/API semantics."""
import copy
from functools import lru_cache
import re
import check_jsnow_constructor_batch_model as core
import compare_jsnow_indexed_vtable_progress as indexed

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def sections(text):
    parts=re.split(r'(?m)^(prepared_[0-9a-f]+): \{\n',text);answer={}
    for i in range(1,len(parts),2):
        body=parts[i+1];end=body.find('\n}\n');assert end>=0
        answer[int(parts[i][9:],16)]=body[:end+3]
    return answer


def model_check(m):
    old,new,base=m['indexed'],m['stable'],m['base'];groups=m['layout']['groups']
    addresses=sorted(map(int,base['operations']));extra=sorted(set(map(int,old['operations']))-set(addresses))
    expected=[addresses[i:i+512]for i in range(0,len(addresses),512)]+[extra[i:i+512]for i in range(0,len(extra),512)]
    assert groups==expected and len(groups)==21 and len(extra)==153
    assert new['operations']==old['operations']and new['binaryAssets']==old['binaryAssets']and new['sourceSHA256']==old['sourceSHA256']
    mutable={'generatedSourceSHA256','translationUnits','nativeDispatchLayout'}
    assert set(new)==set(old)|{'nativeDispatchLayout'}
    for k in set(old)-mutable:assert new[k]==old[k],k
    assert new['nativeDispatchLayout']==dict(schema='jsnow.stable-prepared-layout/1',layoutSHA256=m['layoutSHA256'],
        basePreparationReceiptSHA256=m['baseSHA256'],oldGroupsByteIdentical=True)
    assert m['groupSHA256']==m['baseGroupSHA256'] and len(m['groupSHA256'])==20
    assert m['functions']==m['indexedFunctions']==m['unitFunctions']
    owners={a:g for g,items in enumerate(groups)for a in items};order=sorted(owners)
    match=re.search(r'static const uint16_t jn_prepared_target_groups\[\]=\{([0-9,]+)\};',m['entry']);assert match
    assert list(map(int,match[1].split(',')))==[owners[a]for a in order]
    assert 'switch(jn_prepared_target_groups[low])'in m['entry']and 'switch(low/512)'not in m['entry']
    targets=re.search(r'const uint64_t jn_prepared_code_targets\[\]=\{([^}]+)\};',m['entry']);assert targets
    assert list(map(int,re.findall(r'UINT64_C\((\d+)\)',targets[1])))==[a+0x140000000 for a in order]
    normalize=lambda s:re.sub(r'goto prepared_[0-9a-f]+;','return 2;',s)
    left,right=sections(m['indexedProgram']),sections(m['program'])
    assert set(left)==set(right)==set(owners)
    for a in owners:assert normalize(left[a])==normalize(right[a]),hex(a)
    for g,group in enumerate(m['unitTexts']):
        actual=sections(group);assert set(actual)==set(groups[g])
        for a,section in actual.items():
            assert section==right[a],hex(a)
            for target in re.findall(r'goto prepared_([0-9a-f]+);',section):assert owners[int(target,16)]==g
    # The global executor retains the exact previous search/gate/return logic.
    def execute(text):
        start=text.index('int jn_prepared_execute(JNPreparedCPU *cpu) {');return text[start:text.index('\n}',start)+2]
    current=execute(m['entry']);prior=execute(m['indexedEntry'])
    current=re.sub(r'    static const uint16_t jn_prepared_target_groups\[\]=\{[0-9,]+\};\n','',current)
    assert current.replace('switch(jn_prepared_target_groups[low])','switch(low/512)')==prior
    return dict(oldGroupsByteIdentical=20,newGroupsAppended=1,allOperationsIdentical=10249,
        allScalarBodiesIdentical=len(m['functions']),instructionSectionsCompared=len(owners),
        globalDispatchChangeOnlyExactTargetToGroupMap=True,runtimeAndGuardsChanged=False)


@lru_cache(maxsize=1)
def load_inputs():
    parent=indexed.load_inputs();folder=BASE/'gta-indexed-vtable-stable-code-v1';r=read(folder/'receipt.json');core.verify_files(folder,r)
    assert r['status']=='STABLE_OLD_GROUPS_AND_APPENDED_INDEXED_CODE_PREPARED_NOT_EXECUTED'
    basefolder=BASE/'gta-constructor-lock-helper-code-v2/prepared';rawfolder=BASE/'gta-indexed-vtable-code-v2/prepared'
    old=parent['evidence']['manifest'];new=read(folder/'prepared/manifest.json');base=parent['parent']['evidence']['manifest']
    assert sha(folder/'prepared/manifest.json')==r['manifestSHA256']
    unittexts=[(folder/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in range(21)]
    units={}
    for text in unittexts:
        for k,v in core.functions(text).items():assert k not in units;units[k]=v
    m=dict(base=base,indexed=old,stable=new,layout=read(folder/'layout.json'),layoutSHA256=sha(folder/'layout.json'),
        baseSHA256=r['frozenGroupsPreparationReceiptSHA256'],groupSHA256={str(g):sha(folder/'prepared'/f'PreparedGroup-{g}.c')for g in range(20)},
        baseGroupSHA256={str(g):sha(basefolder/f'PreparedGroup-{g}.c')for g in range(20)},
        functions=core.functions((folder/'prepared/PreparedProgram.c').read_text()),indexedFunctions=parent['evidence']['model']['newFunctions'],unitFunctions=units,
        entry=(folder/'prepared/PreparedEntry.c').read_text(),indexedEntry=(rawfolder/'PreparedEntry.c').read_text(),
        program=(folder/'prepared/PreparedProgram.c').read_text(),indexedProgram=(rawfolder/'PreparedProgram.c').read_text(),unitTexts=unittexts)
    proof=model_check(m);qualified=BASE/'stable-indexed-layout-qualified-v3/receipt.json'
    e=dict(parent['evidence'],recipe=r,recipeSHA256=sha(folder/'receipt.json'),manifest=new,manifestSHA256=sha(folder/'prepared/manifest.json'),model=m,proof=proof)
    return dict(parent=parent,evidence=e,checks=parent['checks'],candidate=parent['candidate'],
        checksSHA256=sha(qualified)if qualified.exists()else'unqualified-candidate',addedRoots=parent['evidence']['recipe']['onlyNewEntryRootsAdded'],
        expectedHarness=parent['expectedHarness'],expectedHarnessSHA256=parent['expectedHarnessSHA256'])


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];parent=inputs['parent']
    assert manifest==e['manifest'] and after['preparedReceiptSHA256']==e['recipeSHA256'] and after['manifestSHA256']==e['manifestSHA256']
    assert after['stableDispatchQualificationSHA256']==inputs['checksSHA256'] and after['dispatchLayoutChanged']
    assert after['compilerUnchanged']is False and after['activeCompilerUnchanged']is True
    assert after['candidateCompilerLayoutChanged']is True
    view=copy.deepcopy(after);view.update(preparedReceiptSHA256=parent['evidence']['recipeSHA256'],manifestSHA256=parent['evidence']['manifestSHA256'],
        indexedVtableQualificationSHA256=parent['checksSHA256'],compilerUnchanged=True)
    assert view['result']==after['result']and view['commands']==after['commands']
    prefix=indexed.compare(parent,view,parent['evidence']['manifest'],source)
    return dict(indexed336RecordComparison=prefix,stableDispatchLayout=e['proof'],rawEvidenceModified=False,
        gameFrameProduced=False)

#!/usr/bin/env python3
"""Stage a growable modern critical-section registry; leave active sources alone."""
import argparse
import difflib
import json
from pathlib import Path
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def replace_once(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--output', type=Path, required=True)
    a = p.parse_args(); out = a.output.resolve(); out.relative_to(BASE); out.mkdir(exist_ok=False)
    capture = BASE/'gta-indirect-helper-startup-v1'
    receipt = read(capture/'receipt.json'); core.verify_files(capture, receipt)
    assert receipt['status'] == 'ORIGINAL_GTA_INDIRECT_HELPER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert receipt['comparison']['all26388PriorAPIRecordsCompared']
    result = receipt['result']; assert result == read(capture/'reentry.stdout')
    trace = result['apiTrace']; final = trace[-1]
    assert result['status'] == 2 and result['stopTarget'] == final['arguments'][0] == '0x141fcc138'
    assert result['resumeAddress'] == final['ip'] == '0x1412ddda5'
    assert final['function'] == 'InitializeCriticalSectionAndSpinCount' and not final['handled']
    assert final['outputBefore'] == final['outputAfter'] and final['outputBefore']['hex'] == '00'*40
    live = set()
    for call in trace[:-1]:
        assert call['handled']
        if call['function'] in ('InitializeCriticalSection', 'InitializeCriticalSectionEx', 'InitializeCriticalSectionAndSpinCount'):
            assert call['arguments'][0] not in live; live.add(call['arguments'][0])
        elif call['function'] == 'DeleteCriticalSection': live.remove(call['arguments'][0])
    assert len(live) == 64 and final['arguments'][0] not in live
    source = capture/'sources/jsnow/Windows/PreparedWin32.c'; old = source.read_text()
    assert receipt['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c'] == sha(source)
    new = replace_once(old, '    CriticalSection critical[64];\n',
        '    CriticalSection critical_inline[64];\n    CriticalSection *critical;\n    size_t critical_capacity;\n')
    helper = '''/* Serialized guest model. Grow only private host metadata, never guest memory.
 * Existing entries remain intact if allocation fails. No host pointer is exposed. */
static int grow_critical_registry(JNPreparedWin32 *state) {
    size_t current=state->critical_capacity;
    if(!state->modern_critical_sections || current>=UINT_MAX || current>SIZE_MAX/2)return 0;
    size_t capacity=current*2;
    if(capacity>UINT_MAX)capacity=UINT_MAX;
    if(capacity<=current || capacity>SIZE_MAX/sizeof(*state->critical))return 0;
    CriticalSection *next=calloc(capacity,sizeof(*next));if(!next)return 0;
    memcpy(next,state->critical,current*sizeof(*next));
    if(state->critical!=state->critical_inline)free(state->critical);
    state->critical=next;state->critical_capacity=capacity;return 1;
}

'''
    # Put the private helper after the complete state definition and before invoke.
    marker = 'JNPreparedWin32 *jn_prepared_win32_create(void) {'
    # invoke needs its declaration; the definition itself can follow invoke.
    declaration = 'static int grow_critical_registry(JNPreparedWin32 *);\n'
    at = new.index('static int invoke(')
    new = new[:at]+declaration+new[at:]
    new = replace_once(new, marker, helper+marker)
    new = replace_once(new, '        unsigned limit=state->modern_critical_sections?64:32;',
        '        size_t limit=state->modern_critical_sections?state->critical_capacity:32;')
    new = replace_once(new, '            if(!critical) {\n                if(spin)',
        '            if(!critical && state->modern_critical_sections && grow_critical_registry(state))critical=state->critical+limit;\n            if(!critical) {\n                if(spin)')
    new = replace_once(new, '    JNPreparedWin32 *state=calloc(1,sizeof(*state));if(!state)return NULL;\n',
        '    JNPreparedWin32 *state=calloc(1,sizeof(*state));if(!state)return NULL;\n    state->critical=state->critical_inline;state->critical_capacity=64;\n')
    new = replace_once(new, '        jn_prepared_gdi_destroy(state->gdi);free(state->heap);free(state);',
        '        if(state->critical!=state->critical_inline)free(state->critical);\n        jn_prepared_gdi_destroy(state->gdi);free(state->heap);free(state);')
    tree = out/'runtime-tree/jsnow'; tree.mkdir(parents=True)
    subprocess.run(['cp', '-cR', capture/'sources/jsnow/Windows', tree/'Windows'], check=True)
    candidate = tree/'Windows/PreparedWin32.c'; candidate.write_text(new)
    (out/'intentional.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
        fromfile='before/PreparedWin32.c',tofile='candidate/PreparedWin32.c')))
    r = dict(status='REACHED_65TH_CRITICAL_SECTION_GROWTH_CANDIDATE_NOT_ADOPTED',
        sourceSHA256={'Scripts/prepare_jsnow_critical_registry_growth.py':sha(__file__)},
        captureReceiptSHA256=sha(capture/'receipt.json'), priorRuntimeSHA256=sha(source), candidateRuntimeSHA256=sha(candidate),
        activeRuntimeSHA256=sha(ROOT/'jsnow/Windows/PreparedWin32.c'),
        inheritedQualifiedFrozenRuntimeNotActiveSource=True,
        liveSectionsBeforeFailure=64, nextObject=final['arguments'][0], originalGamePatched=False,
        legacyCapacity=32, modernInlineCapacity=64, modernMetadataGrowsOnDemand=True,
        serializedThreadModelUnchanged=True, originalAPIStateAndByteLayoutUnchanged=True,
        allocationFailureRemainsExplicitRuntimeStop=True, activeRuntimeChanged=False,
        startupComplete=False, gameFrameProduced=False, phoneUsed=False,
        reference='https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-initializecriticalsectionandspincount')
    r['artifactSHA256'] = {str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file()}
    (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k] for k in ('status','liveSectionsBeforeFailure','nextObject')}))


if __name__ == '__main__': main()

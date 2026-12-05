#!/usr/bin/env python3
"""Create a private, reviewable CreateSemaphoreA runtime candidate."""
import argparse
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
ORIGINAL = BASE / 'gta-object-init-startup-v2/sources/jsnow/Windows/PreparedWin32.c'
EXPORT_OLD = '    KERNEL_EXPORT(78,VirtualAlloc),KERNEL_EXPORT(79,VirtualFree)\n'
EXPORT_NEW = '    KERNEL_EXPORT(78,VirtualAlloc),KERNEL_EXPORT(79,VirtualFree),\n    KERNEL_EXPORT(80,CreateSemaphoreA)\n'
CREATE_OLD = '''    if(!strcmp(name,"CreateSemaphoreExW")) {
        uint64_t flags=0,rights=0;
        if(!stack_argument(cpu,4,&flags) || !stack_argument(cpu,5,&rights))return 0;
'''
CREATE_NEW = '''    if(!strcmp(name,"CreateSemaphoreExW") || !strcmp(name,"CreateSemaphoreA")) {
        /* CreateSemaphoreA has four arguments and grants SEMAPHORE_ALL_ACCESS.
         * Never read nonexistent fifth/sixth arguments for this entry point.
         * Names/security remain explicit stops in the shared bounded model. */
        uint64_t flags=0,rights=0x1f0003;
        if(!strcmp(name,"CreateSemaphoreExW") &&
           (!stack_argument(cpu,4,&flags) || !stack_argument(cpu,5,&rights)))return 0;
'''


def candidate(text):
    assert text.count(EXPORT_OLD) == text.count(CREATE_OLD) == 1
    return text.replace(EXPORT_OLD, EXPORT_NEW).replace(CREATE_OLD, CREATE_NEW)


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--output', type=Path, required=True); a = p.parse_args()
    out = a.output.resolve(); out.relative_to(BASE); out.mkdir(exist_ok=False)
    source = ORIGINAL.read_text(); prior = read(BASE / 'gta-object-init-startup-v2/receipt.json')
    assert sha(ORIGINAL) == prior['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
    final = prior['result']; sample = final['sliceSamples'][-1]
    assert final['status'] == 9 and final['missingFunction'] == 'CreateSemaphoreA'
    assert sample['ip'] == final['resumeAddress'] == '0x1412e93bd'
    assert [sample['registers'][i] for i in (1,2,8,9)] == ['0x0','0x0','0x7fff','0x0']
    target = out / 'PreparedWin32.c'; target.write_text(candidate(source))
    saved = out / 'sources/Scripts/prepare_jsnow_semaphore_a.py'; saved.parent.mkdir(parents=True); saved.write_bytes(Path(__file__).read_bytes())
    r = dict(status='REACHED_UNNAMED_CREATE_SEMAPHORE_A_RUNTIME_CANDIDATE_NOT_EXECUTED',
        captureReceiptSHA256=sha(BASE / 'gta-object-init-startup-v2/receipt.json'),
        originalRuntimeSHA256=sha(ORIGINAL), candidateSHA256=sha(target),
        sourceSHA256={'Scripts/prepare_jsnow_semaphore_a.py':sha(__file__)},
        changes=['Append stable builtin export80; preserve exports0..79',
                 'Share real existing semaphore model with four-argument full-access creation'],
        exactReachedArguments=['0x0','0x0','0x7fff','0x0'], originalRuntimeModified=False,
        unsupportedNamingSecurityAndSchedulingRetained=True, gameFrameProduced=False, phoneUsed=False,
        references=['https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createsemaphorea',
                    'https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-createsemaphoreexw'])
    r['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
    (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(r['status'])


if __name__ == '__main__': main()

#!/usr/bin/env python3
"""Stage the owned-static Mac preparation experiment; never compile or execute.

Copies only the sealed registry-runtime-v2 tree into a fresh output directory.
Root/frozen runtime, compiler, original GTA and historical proofs are untouched.
This is NOT dlopen, qualified native-artifact admission or a GTA integration.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
FROZEN = BASE / 'registry-runtime-v2'
OWN = ('Tests/PreparedMacPreparationV2.h', 'Tests/PreparedMacPreparationV2.inc',
       'Tests/PreparedMacPreparationV2Checks.c', 'Scripts/stage_jsnow_mac_preparation_v2.py')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate_output_path(path):
    """Read-only validation shared by stager/checker, before either mkdir."""
    out = path.resolve()
    out.relative_to(BASE)
    protected = FROZEN.resolve()
    if out == protected or protected in out.parents:
        raise ValueError('Protected frozen runtime subtree')
    assert not out.exists(), 'Fresh output only; preserve previous failures'
    return out


def replace(source, before, after, changes):
    assert source.count(before) == 1, ('staged anchor must be unique', before)
    changes.append(dict(before=before, after=after))
    return source.replace(before, after)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = validate_output_path(args.output)
    manifest = FROZEN / 'runtime-manifest.json'
    frozen = json.loads(manifest.read_text())['runtimeSHA256']
    assert frozen['jsnow/Windows/PreparedPE.c'] == '1b9bb055b1425bbb23897af02dd7cf2add143cd9de7d49e3eba9330a7bddb14f'
    assert all(sha(FROZEN / name) == digest for name, digest in frozen.items())
    own = {name: sha(ROOT / name) for name in OWN}
    binding = hashlib.sha256(json.dumps(dict(frozen=frozen, source=own),
                                        sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    changes = []
    source = (FROZEN / 'jsnow/Windows/PreparedPE.c').read_text()
    patches = (
        ('#include "PreparedPE.h"\n', '#include "PreparedPE.h"\n#include "PreparedMacPreparationV2.h"\n'),
        ('    uint64_t virtual_bytes;\n', '    uint64_t virtual_bytes;\n    JNPreparedMacPreparationState *mac_preparation;\n'),
        ('static int code_target(JNPreparedCPU *cpu,uint64_t target) {\n',
         'static int code_target(JNPreparedCPU *cpu,uint64_t target) {\n    if(jn_prepared_mac_preparation_contains(cpu,target,0))return 1;\n'),
        ('int jn_prepared_dispatch_transfer(JNPreparedCPU *cpu) {\n',
         'int jn_prepared_dispatch_transfer(JNPreparedCPU *cpu) {\n    if(jn_prepared_mac_preparation_transfer(cpu))return 1;\n'),
        ('static int return_site(JNPreparedCPU *cpu,uint64_t target) {\n',
         'static int return_site(JNPreparedCPU *cpu,uint64_t target) {\n    if(jn_prepared_mac_preparation_contains(cpu,target,1))return 1;\n'),
        ('    if(s->context.slot || s->context.process->exited)return 0;\n',
         '    if(s->context.slot || s->context.process->exited || s->context.process->mac_preparation)return 0;\n'),
        ('    if(process->pending_exit || process->loader_owner || process->terminating_thread || process->loader_failed ||\n',
         '    if(process->mac_preparation || process->pending_exit || process->loader_owner || process->terminating_thread || process->loader_failed ||\n'),
        ('int jn_prepared_session_step(JNPreparedSession *session,unsigned quota,JNPreparedResult *result) {\n',
         '#include "PreparedMacPreparationV2.inc"\nint jn_prepared_session_step(JNPreparedSession *session,unsigned quota,JNPreparedResult *result) {\n'),
        ('finished=m ? m->program->execute(&session->cpu):jn_prepared_execute(&session->cpu);',
         'finished=m ? m->program->execute(&session->cpu):jn_prepared_mac_preparation_execute(&session->cpu);'),
        ('        free(process->bindings);free(process->image);free(process->image_pages);free(process->image_dirty);free(process);\n',
         '        jn_prepared_mac_preparation_dispose(process->mac_preparation);\n        free(process->bindings);free(process->image);free(process->image_pages);free(process->image_dirty);free(process);\n'),
    )
    for before, after in patches:
        source = replace(source, before, after, changes)
    restored = source
    for change in reversed(changes):
        assert restored.count(change['after']) == 1
        restored = restored.replace(change['after'], change['before'])
    assert restored == (FROZEN / 'jsnow/Windows/PreparedPE.c').read_text()
    observer = (FROZEN / 'Tests/PreparedStartupObserverExpanded.c').read_text()
    observer_changes = []
    observer = replace(observer, '#include "PreparedAddressSpace.h"\n',
                       '#include "PreparedAddressSpace.h"\n#include "PreparedMacPreparationV2.h"\n', observer_changes)
    observer = replace(observer, '    return jn_prepared_budget(cpu,count);\n',
                       '    return jn_prepared_mac_preparation_budget(cpu,count);\n', observer_changes)
    report = dict(status='INCOMPLETE', sourceSHA256=own, frozenRuntimeSHA256=frozen,
                  frozenManifestSHA256=sha(manifest), runtimeBinding=binding,
                  rootRuntimeEdited=False, frozenRuntimeEdited=False, compilerChanged=False,
                  compiled=False, fixtureExecuted=False, guestExecuted=False, phoneUsed=False,
                  ownedStaticPointersOnly=True, seamVersion=2, typedOwnerHandoff=True,
                  separateReturnValidationTokens=True, nativeArtifactAdmissionComplete=False,
                  qualificationReceiptAdmissionComplete=False, dlopenImplemented=False,
                  gtaIntegrationImplemented=False, mechanismUsableForGTA=False,
                  fullGeneratedStaticReplayQualified=False, gameFrameProduced=False)
    out.mkdir()
    try:
        for name in frozen:
            target = out / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(FROZEN / name, target)
        (out / 'jsnow/Windows/PreparedPE.c').write_text(source)
        (out / 'Tests/PreparedStartupObserverExpanded.c').write_text(observer)
        for name in OWN:
            target = out / 'sources' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        for name in ('PreparedMacPreparationV2.h', 'PreparedMacPreparationV2.inc'):
            shutil.copyfile(ROOT / 'Tests' / name, out / 'jsnow/Windows' / name)
        shutil.copyfile(ROOT / 'Tests/PreparedMacPreparationV2Checks.c', out / 'Tests/PreparedMacPreparationV2Checks.c')
        (out / 'jsnow/Windows/PreparedMacPreparationV2Binding.h').write_text(
            '#ifndef JSNOW_MAC_PREPARATION_BINDING_H\n#define JSNOW_MAC_PREPARATION_BINDING_H\n'
            '#define JN_MAC_PREPARATION_RUNTIME_BINDING "' + binding + '"\n'
            '#define JN_MAC_PREPARATION_FIXTURE_SHA256 "' + own['Tests/PreparedMacPreparationV2Checks.c'] + '"\n'
            '#define JN_MAC_PREPARATION_INPUT_SHA256 "' + hashlib.sha256(bytes(64)).hexdigest() + '"\n#endif\n')
        assert all(sha(ROOT / name) == digest for name, digest in own.items())
        assert all(sha(FROZEN / name) == digest for name, digest in frozen.items())
        report.update(status='MAC_PREPARATION_V2_OWNED_STATIC_EXPERIMENT_STAGED_NOT_COMPILED_OR_QUALIFIED',
                      coreEdits=changes, observerEdits=observer_changes, exactCoreInverseVerified=True,
                      deadlineWaitsExcluded=False, terminalStatusClearingImplemented=False)
    finally:
        report['artifactSHA256'] = {str(path.relative_to(out)): sha(path)
                                   for path in out.rglob('*') if path.is_file()}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], runtimeBinding=binding,
                          ownedStaticPointersOnly=True, compiled=False, mechanismUsableForGTA=False)))


if __name__ == '__main__':
    main()

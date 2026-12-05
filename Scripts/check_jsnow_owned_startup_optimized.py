#!/usr/bin/env python3
"""Qualify a source-bound optimized native runtime and observe original startup.

Original operations and permission/version guards remain enforced. A copied diagnostic harness gets
an evidence-bound larger cap and a uint64_t remaining-quota calculation. Normal
product/harness sources, game files and the old proof artifacts are not edited.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


ADDED_API_OBSERVATION_FIELDS=frozenset({'target','nameSource','nativeLookupCall','nativeModule','stackPointer','stackArgumentSlots'})

def legacy_api_observation(record):
    """Compare every old observation field; remove only the qualified additions.

    Never drops unknown future fields or guest state. Partial added schemas
    are errors, not permission to compare a conveniently smaller record.
    """
    result=json.loads(json.dumps(record))
    for call in result.get('apiTrace',[]):
        present=ADDED_API_OBSERVATION_FIELDS.intersection(call)
        if present and present!=ADDED_API_OBSERVATION_FIELDS:
            raise ValueError('Partial added API observation schema')
        for name in present:del call[name]
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--observation', type=Path, required=True)
    p.add_argument('--baseline', type=Path, required=True)
    p.add_argument('--first-write', type=Path, required=True)
    p.add_argument('--fixtures', type=Path, required=True)
    p.add_argument('--phase-evidence', type=Path, required=True)
    p.add_argument('--prepared-version',type=Path)
    p.add_argument('--code-version-checks',type=Path)
    p.add_argument('--startup-services-checks',type=Path)
    p.add_argument('--process-heap-checks',type=Path)
    p.add_argument('--pointer-encoding-checks',type=Path)
    p.add_argument('--module-export-checks',type=Path)
    p.add_argument('--builtin-module-checks',type=Path)
    p.add_argument('--fls-checks',type=Path)
    p.add_argument('--critical-ex-checks',type=Path)
    p.add_argument('--semaphore-checks',type=Path)
    p.add_argument('--stack-guarantee-checks',type=Path)
    p.add_argument('--threadpool-timer-checks',type=Path)
    p.add_argument('--threadpool-wait-checks',type=Path)
    p.add_argument('--write-buffer-checks',type=Path)
    p.add_argument('--observer-checks',type=Path)
    p.add_argument('--stop-before-named-module',action='store_true',
        help='Diagnostic admission barrier: capture a named GetModuleHandleW request without invoking the unqualified module shim')
    p.add_argument('--entry-homes-checks',type=Path)
    p.add_argument('--stack-prefix-reference',type=Path)
    p.add_argument('--reuse-preparation',type=Path)
    p.add_argument('--reuse-object-evidence',type=Path)
    p.add_argument('--followup-instructions',type=int,default=1000,
        help='Bounded post-entry observation, without changing the total instruction ceiling')
    p.add_argument('--reuse-qualified-build',type=Path,
        help='Reuse the exact sealed host and recorded fixture results after an observer-check rejection')
    p.add_argument('--reuse-translation-objects',type=Path,
        help='Reuse source-identical prepared units; relink and qualify the current observer/core')
    p.add_argument('--profile-deadline',type=int,choices=(900,1200,1500),default=900)
    p.add_argument('--timing-evidence',type=Path,
        help='Required measured same-preparation first-write evidence for a 1200-second diagnostic')
    p.add_argument('--timing-preparation',type=Path,
        help='Prior sealed manifest when only qualified runtime/observer sources have changed')
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    if not 1 <= args.followup_instructions <= 1000000:
        p.error('Followup must be 1..1000000 instructions')
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup', 'block-reference'}
    if any(Path(s.strip()).name in busy for s in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Sole build/execution lane occupied')
    observation = args.observation.resolve()
    prepared = observation / 'prepared'
    old = json.loads((observation / 'receipt.json').read_text())
    baseline = json.loads(args.baseline.read_text())
    first = json.loads(args.first_write.read_text())
    fixtures = json.loads(args.fixtures.read_text())
    phase = json.loads(args.phase_evidence.read_text())
    version=None
    services_checks=observer_checks=home_checks=stack_reference=heap_checks=pointer_checks=module_checks=builtin_checks=fls_checks=critical_checks=semaphore_checks=guarantee_checks=timer_checks=wait_checks=write_checks=None
    if args.write_buffer_checks:
        write_checks=json.loads(args.write_buffer_checks.read_text())
        if write_checks.get('failure') or write_checks['status']!='SERIALIZED_GUEST_PROCESS_WRITE_FENCE_AND_REJECTIONS_VERIFIED_NOT_MULTIPROCESSOR_RENDEZVOUS':
            raise ValueError('Qualified serialized-process write fence required')
        for name,digest in write_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified write-fence source changed: '+name)
        for name,digest in write_checks['artifactsSHA256'].items():
            if sha(args.write_buffer_checks.parent/name)!=digest:raise ValueError('Qualified write-fence artifact changed: '+name)
    if args.threadpool_wait_checks:
        wait_checks=json.loads(args.threadpool_wait_checks.read_text())
        if wait_checks.get('failure') or wait_checks['status']!='NEVER_BOUND_THREADPOOL_WAIT_LIFECYCLE_AND_REJECTIONS_VERIFIED_NOT_WORKER_SCHEDULER':
            raise ValueError('Qualified never-bound wait lifecycle required')
        for name,digest in wait_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified wait source changed: '+name)
        for name,digest in wait_checks['artifactsSHA256'].items():
            if sha(args.threadpool_wait_checks.parent/name)!=digest:raise ValueError('Qualified wait artifact changed: '+name)
    if args.threadpool_timer_checks:
        timer_checks=json.loads(args.threadpool_timer_checks.read_text())
        if timer_checks.get('failure') or timer_checks['status']!='NEVER_ARMED_THREADPOOL_TIMER_LIFECYCLE_AND_REJECTIONS_VERIFIED_NOT_WORKER_SCHEDULER':
            raise ValueError('Qualified never-armed timer lifecycle required')
        for name,digest in timer_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified timer source changed: '+name)
        for name,digest in timer_checks['artifactsSHA256'].items():
            if sha(args.threadpool_timer_checks.parent/name)!=digest:raise ValueError('Qualified timer artifact changed: '+name)
    if args.stack_guarantee_checks:
        guarantee_checks=json.loads(args.stack_guarantee_checks.read_text())
        if guarantee_checks.get('failure') or guarantee_checks['status']!='INITIAL_STACK_GUARANTEE_QUERY_AND_NONZERO_REJECTIONS_VERIFIED_NOT_OVERFLOW_OR_SEH':
            raise ValueError('Qualified query-only stack guarantee subset required')
        for name,digest in guarantee_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified stack guarantee source changed: '+name)
        for name,digest in guarantee_checks['artifactsSHA256'].items():
            if sha(args.stack_guarantee_checks.parent/name)!=digest:raise ValueError('Qualified stack guarantee artifact changed: '+name)
    if args.semaphore_checks:
        semaphore_checks=json.loads(args.semaphore_checks.read_text())
        if semaphore_checks.get('failure') or semaphore_checks['status']!='UNNAMED_SEMAPHORE_COUNTS_ACCESS_LIFECYCLE_AND_REJECTIONS_VERIFIED_NOT_SCHEDULER_OR_GAMEPLAY':
            raise ValueError('Qualified semaphore object subset required')
        for name,digest in semaphore_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified semaphore source changed: '+name)
        for name,digest in semaphore_checks['artifactsSHA256'].items():
            if sha(args.semaphore_checks.parent/name)!=digest:raise ValueError('Qualified semaphore artifact changed: '+name)
    if args.critical_ex_checks:
        critical_checks=json.loads(args.critical_ex_checks.read_text())
        if critical_checks.get('failure') or critical_checks['status']!='NO_DEBUG_SINGLE_THREAD_CRITICAL_EX_STATE_RECURSION_CAPACITY_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY':
            raise ValueError('Qualified critical Ex subset required')
        for name,digest in critical_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified critical Ex source changed: '+name)
        for name,digest in critical_checks['artifactsSHA256'].items():
            if sha(args.critical_ex_checks.parent/name)!=digest:raise ValueError('Qualified critical Ex artifact changed: '+name)
    if args.fls_checks:
        fls_checks=json.loads(args.fls_checks.read_text())
        if fls_checks.get('failure') or fls_checks['status']!='NULL_CALLBACK_FLS_STORAGE_LIFECYCLE_EXHAUSTION_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY':
            raise ValueError('Qualified bounded FLS required')
        for name,digest in fls_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified FLS source changed: '+name)
        for name,digest in fls_checks['artifactsSHA256'].items():
            if sha(args.fls_checks.parent/name)!=digest:raise ValueError('Qualified FLS artifact changed: '+name)
    if args.builtin_module_checks:
        builtin_checks=json.loads(args.builtin_module_checks.read_text())
        if builtin_checks.get('failure') or builtin_checks['status']!='OWNED_MAPPED_KERNEL32_AND_IAT_INDEPENDENT_NATIVE_EXPORTS_VERIFIED_NOT_COMPLETE_LOADER_OR_GAMEPLAY':
            raise ValueError('Qualified owned module/native exports required')
        for name,digest in builtin_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified builtin source changed: '+name)
        for name,digest in builtin_checks['artifactsSHA256'].items():
            if sha(args.builtin_module_checks.parent/name)!=digest:raise ValueError('Qualified builtin artifact changed: '+name)
        if builtin_checks.get('builtinExportCount',0)>=38 and not guarantee_checks:
            raise ValueError('Module with stack-guarantee entry requires its query/rejection qualification')
        if builtin_checks.get('builtinExportCount',0)>=43 and not timer_checks:
            raise ValueError('Module with timer entries requires its lifecycle/rejection qualification')
        if builtin_checks.get('builtinExportCount',0)>=47 and not wait_checks:
            raise ValueError('Module with wait entries requires its lifecycle/rejection qualification')
        if builtin_checks.get('builtinExportCount',0)>=48 and not write_checks:
            raise ValueError('Module with write-fence entry requires serialized-process qualification')
    if args.module_export_checks:
        module_checks=json.loads(args.module_export_checks.read_text())
        if module_checks.get('failure') or module_checks['status']!='UNIMPLEMENTED_AND_UNPROVEN_EXPORTS_STOP_WITH_SUPPORTED_CALLS_RETAINED_NOT_A_LOADER_OR_GAMEPLAY':
            raise ValueError('Qualified conservative export behavior required')
        for name,digest in module_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified module source changed: '+name)
        for name,digest in module_checks['artifactsSHA256'].items():
            if sha(args.module_export_checks.parent/name)!=digest:raise ValueError('Qualified module artifact changed: '+name)
    if args.pointer_encoding_checks:
        pointer_checks=json.loads(args.pointer_encoding_checks.read_text())
        if pointer_checks.get('failure') or pointer_checks['status']!='PROCESS_SECRET_POINTER_ENCODING_ROUNDTRIP_AND_GUEST_MEMORY_VERIFIED_NOT_GAMEPLAY':
            raise ValueError('Qualified pointer encoding required')
        for name,digest in pointer_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified pointer encoding source changed: '+name)
        for name,digest in pointer_checks['artifactsSHA256'].items():
            if sha(args.pointer_encoding_checks.parent/name)!=digest:raise ValueError('Qualified pointer artifact changed: '+name)
    if args.process_heap_checks:
        heap_checks=json.loads(args.process_heap_checks.read_text())
        if heap_checks.get('failure') or heap_checks['status']!='BOUNDED_PROCESS_HEAP_DATA_SIZE_OWNERSHIP_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY':
            raise ValueError('Qualified bounded process heap required')
        for name,digest in heap_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified process heap source changed: '+name)
        for name,digest in heap_checks['artifactsSHA256'].items():
            if sha(args.process_heap_checks.parent/name)!=digest:raise ValueError('Qualified heap artifact changed: '+name)
    if args.entry_homes_checks:
        home_checks=json.loads(args.entry_homes_checks.read_text())
        if home_checks.get('failure') or home_checks['status']!='ENTRY_CALLER_HOMES_CORRECT_WITH_ORIGINAL_FAILURE_AND_BOUNDS_REJECTIONS_NOT_GAMEPLAY':
            raise ValueError('Qualified entry caller homes required')
        for name,digest in home_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified entry source changed: '+name)
        if not args.stack_prefix_reference:raise ValueError('New raw independent prefix qualification required')
        stack_reference=json.loads(args.stack_prefix_reference.read_text())
        if stack_reference.get('failure') or stack_reference['status']!='CONDITIONED_CPU_SNAPSHOTS_MATCH_NOT_WINDOWS_OR_GAMEPLAY' or stack_reference['observationReceiptSHA256']!=sha(args.baseline):
            raise ValueError('Qualified corrected-stack CPU prefix required')
        for name,digest in stack_reference['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified independent prefix source changed: '+name)
        if baseline['sourceSHA256']['jsnow/Windows/PreparedPE.c']!=home_checks['sourceSHA256']['jsnow/Windows/PreparedPE.c']:
            raise ValueError('Corrected stack baseline uses a different core')
    if args.startup_services_checks:
        services_checks=json.loads(args.startup_services_checks.read_text())
        if services_checks.get('failure') or services_checks['status']!='GUEST_IDENTITY_AND_REAL_MONOTONIC_CLOCK_WITH_POINTER_REJECTIONS_VERIFIED_NOT_GAMEPLAY':
            raise ValueError('Qualified actual identity/clock services required')
        for name,digest in services_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified identity/clock source changed: '+name)
    if args.observer_checks:
        observer_checks=json.loads(args.observer_checks.read_text())
        if observer_checks.get('failure') or observer_checks['status']!='READ_ONLY_OBSERVER_PRESERVES_BACKEND_RESULTS_AND_LIMITS':
            raise ValueError('Qualified observer required')
        for name,digest in observer_checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified observer source changed: '+name)
    if args.stop_before_named_module and (not observer_checks or not observer_checks['result'].get('moduleAdmissionBarrier')):
        raise ValueError('Qualified module admission barrier required')
    if args.prepared_version:
        if not args.code_version_checks:raise ValueError('Qualified exact-code-version checks required')
        version=json.loads(args.prepared_version.read_text())
        checks=json.loads(args.code_version_checks.read_text())
        if version.get('failure') or checks.get('failure') or version['status']!='BOUNDED_GTA_CODE_VERSION_SOURCE_PREPARED_WITH_LIVE_BYTE_GUARDS_NOT_EXECUTED' or checks['status']!='EXACT_CODE_VERSION_EXECUTION_AND_REJECTIONS_VERIFIED_WITH_ORIGINAL_INITIAL_IMAGE_NOT_GAMEPLAY':
            raise ValueError('Qualified version preparation and behavior required')
        for name,digest in checks['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Code-version qualification sources changed: '+name)
        prepared=args.prepared_version.parent/'prepared'
    if any(r.get('failure') for r in [old, baseline, first, fixtures, phase]):
        raise ValueError('Successful qualification evidence required')
    if old['status'] != 'ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED' or baseline['status'] != old['status']:
        raise ValueError('Complete native original observations required')
    if first['status'] != 'ACTUAL_ORIGINAL_FIRST_IMAGE_REWRITE_MATCHES_QUALIFIED_MODEL_NOT_GAMEPLAY' or first['baselineReceiptSHA256'] != sha(observation / 'receipt.json'):
        raise ValueError('Matching first original rewrite required')
    if fixtures['status'] != 'ORIGINAL_POST_SCAN_FUNCTIONS_MATCH_MODELS_AND_NATIVE_WITH_ACCESS_REJECTIONS_NOT_GAMEPLAY' or fixtures['observationReceiptSHA256'] != sha(observation / 'receipt.json'):
        raise ValueError('Matching native function fixtures required')
    if phase['status'] != 'RECORDED_POST_SCAN_FRAME_MATCHES_BOUNDED_ORIGINAL_PROCESSING_MODEL_NOT_GAMEPLAY' or phase['observationReceiptSHA256'] != sha(observation / 'receipt.json'):
        raise ValueError('Matching original phase-work evidence required')
    if phase['wholePhaseWork']['roundInstructionsOnlyLowerBound'] != 11032263360:
        raise ValueError('Work profile changed')
    manifest = json.loads((prepared / 'manifest.json').read_text())
    if sha(prepared / 'manifest.json') != (version['manifestSHA256'] if version else old['manifestSHA256']):
        raise ValueError('Prepared manifest changed')
    timing=None
    if args.profile_deadline>900:
        if not args.timing_evidence:raise ValueError('Measured timing justification required')
        timing=json.loads(args.timing_evidence.read_text())
        same_preparation=timing['manifestSHA256']==sha(prepared/'manifest.json')
        if not same_preparation and args.timing_preparation:
            prior_manifest=json.loads(args.timing_preparation.read_text())
            same_preparation=sha(args.timing_preparation)==timing['manifestSHA256'] and all(
                prior_manifest[n]==manifest[n] for n in ['inputSHA256','translationUnits','binaryAssets','operations','executionCodeWindows'])
            if not same_preparation and version:
                prior_version_path=args.timing_preparation.parent.parent/'receipt.json'
                prior_version=json.loads(prior_version_path.read_text())
                same_preparation=(sha(args.timing_preparation)==timing['manifestSHA256'] and
                    sha(prior_version_path)==timing.get('preparedVersionReceiptSHA256') and
                    prior_manifest['inputSHA256']==manifest['inputSHA256'] and prior_manifest['binaryAssets']==manifest['binaryAssets'] and
                    bool(prior_version.get('modelReceiptsSHA256')) and all(
                        version.get('modelReceiptsSHA256',{}).get(n)==h for n,h in prior_version['modelReceiptsSHA256'].items()))
        if not same_preparation or timing['gameSHA256']!=old['gameSHA256'] or not timing.get('all41NativeBaselineStatesAndAPIsMatch') or not timing.get('exactActualFirstWriteObservationMatches') or timing['linearTimeProjectionForCapSeconds']<=840 or timing['linearTimeProjectionForCapSeconds']>args.profile_deadline-60:
            raise ValueError('Measured timing does not justify the selected bounded deadline')
    if version:
        original_manifest=json.loads((observation/'prepared/manifest.json').read_text())
        if manifest['inputSHA256']!=old['gameSHA256'] or manifest['binaryAssets']!=original_manifest['binaryAssets'] or manifest['preparedInstructionGuardVersion']!=2:
            raise ValueError('Version preparation changed original loaded data')
        for name,digest in manifest['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Prepared version source changed: '+name)
    for name, digest in {**manifest['translationUnits'], **manifest['binaryAssets']}.items():
        if sha(prepared / name) != digest:
            raise ValueError('Prepared artifact changed: ' + name)
    for name, digest in old['sourceSHA256'].items():
        allowed_change=version and name in {'jsnow/Compiler/PreparePE.py','jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedPE.h'}
        allowed_change=allowed_change or bool(services_checks and name=='jsnow/Windows/PreparedWin32.c') or bool(observer_checks and name in {'Tests/PreparedStartupObserver.c','Tests/PreparedStartupObserver.h'})
        allowed_change=allowed_change or bool(heap_checks and name in {'jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h'})
        if (not allowed_change and sha(ROOT / name) != digest) or sha(observation / 'sources' / name) != digest:
            raise ValueError('Original runtime/compiler/harness source changed: ' + name)
    for name, digest in fixtures['artifactSHA256'].items():
        if sha(args.fixtures.parent / name) != digest:
            raise ValueError('Native function fixture artifact changed')
    fixture_names = ['Tests/PreparedStartupPhaseChecks.c', 'Tests/PreparedMemoryProtectionChecks.c']
    if sha(ROOT / fixture_names[0]) != fixtures['sourceSHA256'][fixture_names[0]]:
        raise ValueError('Original function fixture source changed')
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    tracked = list(dict.fromkeys([*old['sourceSHA256'], *fixture_names, 'Scripts/check_jsnow_owned_startup_optimized.py',
        *(services_checks['sourceSHA256'] if services_checks else []),*(observer_checks['sourceSHA256'] if observer_checks else []),
        *(home_checks['sourceSHA256'] if home_checks else []),*(stack_reference['sourceSHA256'] if stack_reference else []),
        *(heap_checks['sourceSHA256'] if heap_checks else []),*(pointer_checks['sourceSHA256'] if pointer_checks else []),
        *(module_checks['sourceSHA256'] if module_checks else []),*(builtin_checks['sourceSHA256'] if builtin_checks else []),
        *(fls_checks['sourceSHA256'] if fls_checks else []),*(critical_checks['sourceSHA256'] if critical_checks else []),
        *(semaphore_checks['sourceSHA256'] if semaphore_checks else []),
        *(guarantee_checks['sourceSHA256'] if guarantee_checks else []),
        *(timer_checks['sourceSHA256'] if timer_checks else []),
        *(wait_checks['sourceSHA256'] if wait_checks else []),
        *(write_checks['sourceSHA256'] if write_checks else [])]))
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
        'sourceSHA256': {n: sha(ROOT / n) for n in tracked}, 'commands': [],
        'baselineReceiptSHA256': sha(args.baseline), 'observationReceiptSHA256': sha(observation / 'receipt.json'),
        'firstWriteReceiptSHA256': sha(args.first_write), 'functionFixturesReceiptSHA256': sha(args.fixtures),
        'phaseEvidenceSHA256': sha(args.phase_evidence), 'gameSHA256': old['gameSHA256'],
        'manifestSHA256': sha(prepared/'manifest.json'), 'runtimeCompilerSourcesUnchanged': not bool(version),
        'flags': ['-O3', '-flto=thin'], 'sanitizersInOptimizedBuild': False,
        'priorSanitizedEvidenceRetained': True, 'phoneUsed': False, 'gameplayQualified': False,
        'graphicsInitialized': False, 'startupComplete': False, 'fpsQualified': False,
        'longSessionHeatQualified': False, 'originalGuestInstructionsSkipped': 0,
        'guestCheckpointRestored': False, 'gameFilePatched': False}
    if version:
        proof['preparedVersionReceiptSHA256']=sha(args.prepared_version)
        proof['exactCodeVersionChecksReceiptSHA256']=sha(args.code_version_checks)
        proof['intentionalSourceChanges']=['jsnow/Compiler/PreparePE.py','jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedPE.h']
        proof['originalLoadedBinaryAssetsUnchanged']=True
    if services_checks:
        proof['startupServicesChecksReceiptSHA256']=sha(args.startup_services_checks)
        proof['intentionalSourceChanges'].append('jsnow/Windows/PreparedWin32.c')
    if heap_checks:
        proof['processHeapChecksReceiptSHA256']=sha(args.process_heap_checks)
        proof.setdefault('intentionalSourceChanges',[]).extend(['jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h'])
    if pointer_checks:
        proof['pointerEncodingChecksReceiptSHA256']=sha(args.pointer_encoding_checks)
    if module_checks:
        proof['moduleExportChecksReceiptSHA256']=sha(args.module_export_checks)
    if builtin_checks:
        proof['builtinModuleChecksReceiptSHA256']=sha(args.builtin_module_checks)
        proof['ownedKernel32ModuleRange']={'base':'0x76000000','bytes':12288,'exports':builtin_checks.get('builtinExportCount',27)}
    if fls_checks:
        proof['flsChecksReceiptSHA256']=sha(args.fls_checks)
    if critical_checks:
        proof['criticalExChecksReceiptSHA256']=sha(args.critical_ex_checks)
    if semaphore_checks:
        proof['semaphoreChecksReceiptSHA256']=sha(args.semaphore_checks)
    if guarantee_checks:
        proof['stackGuaranteeChecksReceiptSHA256']=sha(args.stack_guarantee_checks)
    if timer_checks:
        proof['threadpoolTimerChecksReceiptSHA256']=sha(args.threadpool_timer_checks)
    if wait_checks:
        proof['threadpoolWaitChecksReceiptSHA256']=sha(args.threadpool_wait_checks)
    if write_checks:
        proof['writeBufferChecksReceiptSHA256']=sha(args.write_buffer_checks)
    if observer_checks:
        proof['observerChecksReceiptSHA256']=sha(args.observer_checks)
        proof['intentionalSourceChanges'].extend(['Tests/PreparedStartupObserver.c','Tests/PreparedStartupObserver.h'])
        proof['namedModuleInvocationWithheldByDiagnosticPolicy']=args.stop_before_named_module
    if home_checks:
        proof['entryHomesChecksReceiptSHA256']=sha(args.entry_homes_checks)
        proof['correctedStackPrefixReferenceSHA256']=sha(args.stack_prefix_reference)
        proof['initialGuestStackCallerHomeBytes']=32
    proof['profileDeadlineSeconds']=args.profile_deadline
    if timing:
        proof['deadlineTimingEvidenceSHA256']=sha(args.timing_evidence)
        proof['deadlineReason']='Same original first-write states; measured 18-billion-cap projection exceeds prior 900-second profile'
    for name in tracked:
        target = out / 'sources' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    # Preserve the large image/translation source identity through the sealed
    # observation path. No game-derived file is modified or regenerated.
    copied = (out / 'sources/Tests/PreparedOwnedStartup.c').read_text()
    replacements = {
        '#include <errno.h>': '#include <errno.h>\n#include <string.h>',
        '1600000000UL': '18000000000UL',
        'unsigned remaining=(unsigned)(parsed-previous),quota=remaining<1024 ? remaining:1024;':
            'uint64_t remaining=parsed-previous;unsigned quota=remaining<1024 ? (unsigned)remaining:1024;',
        'JNPreparedGuestSnapshot guest;JNStartupMemory memory;':
            'JNPreparedGuestSnapshot guest;JNStartupMemory memory;uint8_t xmm[16][16];unsigned xmm_readable;',
        'jn_startup_observer_memory(observer,&last,&samples[sample_count].memory);sample_count++;':
            '''jn_startup_observer_memory(observer,&last,&samples[sample_count].memory);
            samples[sample_count].xmm_readable=observer->cpu!=NULL;
            if(observer->cpu)memcpy(samples[sample_count].xmm,observer->cpu->xmm,sizeof(samples[sample_count].xmm));
            sample_count++;''',
        'printf("]");jn_startup_observer_print_memory(&samples[index].memory);printf("}");':
            '''printf("]");jn_startup_observer_print_memory(&samples[index].memory);
        if(argc==7 && followup>=10000 && target_hit && samples[index].instructions>=target_instructions && samples[index].xmm_readable) {
            printf(",\\"xmm\\":[");
            for(unsigned v=0;v<16;v++) {
                printf("%s\\"",v ? ",":"");
                for(unsigned b=0;b<16;b++)printf("%02x",samples[index].xmm[v][b]);
                printf("\\"");
            }
            printf("]");
        }
        printf("}");''',
        'printf("]");jn_startup_observer_print_calls(observer);':
            '''printf("]");jn_startup_observer_print_calls(observer);
    if(argc==7 && target_hit && followup>=10000) {
        JNStartupMemory final_memory;
        observer->watch_address=last.ip;
        jn_startup_observer_memory(observer,&last,&final_memory);
        printf(",\\"finalCodeObservation\\":{\\"ip\\":\\"0x%llx\\"",(unsigned long long)last.ip);
        jn_startup_observer_print_memory(&final_memory);printf("}");
    }''',
    }
    if args.profile_deadline>900:
        replacements['value>900']='value>'+str(args.profile_deadline)
    if args.stop_before_named_module:
        replacements['if(argc>=4)observer->watch_address=jn_prepared_base+watch_rva;']='observer->stop_before_named_module=1;\n    if(argc>=4)observer->watch_address=jn_prepared_base+watch_rva;'
    if builtin_checks:
        replacements['route.range_count=1;route.ranges[0]=(JNPreparedBackendRange){JN_PREPARED_HEAP_BASE,JN_PREPARED_HEAP_BYTES};']='''route.range_count=2;route.ranges[0]=(JNPreparedBackendRange){JN_PREPARED_HEAP_BASE,JN_PREPARED_HEAP_BYTES};
    route.ranges[1]=(JNPreparedBackendRange){JN_PREPARED_KERNEL32_BASE,JN_PREPARED_KERNEL32_BYTES};'''
    for before, after in replacements.items():
        expected_count=2 if before.startswith('jn_startup_observer_memory(observer,&last,&samples[sample_count].memory);') else 1
        if copied.count(before) != expected_count:
            raise ValueError('Copied diagnostic harness structure changed')
        copied = copied.replace(before, after)
    harness = out / 'OwnedStartupProfile.c'
    harness.write_text(copied)
    proof['copiedHarnessSHA256'] = sha(harness)
    proof['copiedHarnessChanges'] = replacements
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW OPTIMIZED OWNED STARTUP sole sequential lane ' + out.name + '\n')
    def run(command, name, timeout=240):
        command = list(map(str, command))
        proof['commands'].append(command)
        print('JSNOW_OPTIMIZED_STAGE ' + name, flush=True)
        with (out / (name + '.log')).open('w') as stdout, (out / (name + '-progress.log')).open('w') as stderr:
            child = subprocess.Popen(command, cwd=ROOT, stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                child.wait(timeout=timeout)
            except BaseException:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
                raise
        if child.returncode:
            raise ValueError(name + ' failed: ' + (out / (name + '-progress.log')).read_text()[-2000:])
        return (out / (name + '.log')).read_text().strip()
    try:
        windows = out / 'sources/jsnow/Windows'
        flags = ['-std=c11', '-O3', '-flto=thin', '-Wall', '-Wextra', '-Werror', '-I', windows, '-I', out / 'sources/Tests']
        if args.reuse_qualified_build:
            previous=args.reuse_qualified_build.resolve()
            previous_receipt=json.loads((previous/'receipt.json').read_text())
            known_vector=previous_receipt.get('failure')=='ValueError: Bounded observer failed to capture vector registers'
            known_metadata=previous_receipt.get('failure')=='ValueError: Final code observation changed native state or missed readable PC'
            if known_metadata:
                if not observer_checks or not observer_checks.get('nativeObservationChecks',{}).get('directWrappedCPUAndMemoryMatch'):
                    raise ValueError('Qualified native observer required for metadata comparison repair')
                captured=json.loads((previous/'final-code-observer-check.log').read_text())
                reference=json.loads((previous/'final-code-observer-reference.log').read_text())
                extra=captured.pop('finalCodeObservation',None)
                vectors=[s.pop('xmm',None) for s in captured['sliceSamples']]
                if (legacy_api_observation(captured)!=reference or not extra or extra['ip']!=captured['resumeAddress'] or
                    extra['imageProbes'][7]['address']!=extra['ip'] or not extra['imageProbes'][7]['readable'] or
                    not any(v is not None for v in vectors)):
                    raise ValueError('Prior comparison failure was not metadata-only')
                proof['metadataOnlyComparisonRepair']={'allOriginalFieldsIdentical':True,
                    'addedFields':sorted(ADDED_API_OBSERVATION_FIELDS),
                    'capturedSHA256':sha(previous/'final-code-observer-check.log'),
                    'referenceSHA256':sha(previous/'final-code-observer-reference.log')}
            if not known_vector and not known_metadata:
                raise ValueError('Reuse is limited to the known observer-validation rejection')
            if previous_receipt['manifestSHA256']!=proof['manifestSHA256'] or previous_receipt['copiedHarnessSHA256']!=proof['copiedHarnessSHA256']:
                raise ValueError('Reused preparation or copied observer differs')
            for name,digest in proof['sourceSHA256'].items():
                if name!='Scripts/check_jsnow_owned_startup_optimized.py' and previous_receipt['sourceSHA256'].get(name)!=digest:
                    raise ValueError('Reused production or fixture source differs: '+name)
            if sha(previous/'owned-startup')!=previous_receipt['hostSHA256']:
                raise ValueError('Reused host binary changed')
            if previous_receipt['optimizedFunctionChecks']!=fixtures['nativeResult']:
                raise ValueError('Reused function qualification differs')
            for field in ['permissionChangesReal','reservedGapAtomicity','nxEnforced','staleCodeRejected','sessionIsolation']:
                if not previous_receipt['optimizedGuardChecks'].get(field):raise ValueError('Reused guard qualification absent')
            host=out/'owned-startup'
            shutil.copy2(previous/'owned-startup',host)
            for field in ['compiler','hostSHA256','optimizedFunctionChecks','optimizedGuardChecks','arm64VersionUnitAndCoreCompilationOnly']:
                proof[field]=previous_receipt[field]
            proof['reusedBuildReceiptSHA256']=sha(previous/'receipt.json')
            proof['reusedHostPath']=str(previous/'owned-startup')
            proof['fixturesReusedNotRerun']=True
            if previous_receipt.get('arm64VersionUnitAndCoreCompilationOnly'):
                shutil.copy2(previous/'libCodeVersion-arm64-partial.a',out/'libCodeVersion-arm64-partial.a')
        else:
            proof['compiler'] = run(['xcrun', 'clang', '--version'], 'compiler')
            objects = []
            reuse_objects=args.reuse_translation_objects.resolve() if args.reuse_translation_objects else None
            if reuse_objects:
                reuse_receipt=json.loads((reuse_objects/'receipt.json').read_text())
                same_units=reuse_receipt['manifestSHA256']==proof['manifestSHA256']
                if not same_units and home_checks and args.reuse_preparation:
                    prior_units=json.loads(args.reuse_preparation.read_text())
                    same_units=sha(args.reuse_preparation)==reuse_receipt['manifestSHA256'] and all(
                        prior_units[n]==manifest[n] for n in ['inputSHA256','translationUnits','binaryAssets'])
                if not same_units or reuse_receipt['flags']!=proof['flags']:
                    raise ValueError('Reused prepared objects/configuration differ')
                if reuse_receipt['optimizedFunctionChecks']!=fixtures['nativeResult'] or not reuse_receipt['optimizedGuardChecks']['staleCodeRejected']:
                    raise ValueError('Reused object build lacks recorded function/guard qualification')
                for name,digest in proof['sourceSHA256'].items():
                    dependency=(name.startswith('jsnow/Compiler/') or name in {'jsnow/Windows/PreparedPE.h','Tests/PreparedStartupObserver.h'}) if home_checks else name!='Scripts/check_jsnow_owned_startup_optimized.py'
                    if dependency and (reuse_receipt['sourceSHA256'].get(name)!=digest or sha(reuse_objects/'sources'/name)!=digest):
                        raise ValueError('Reused prepared source differs: '+name)
                proof['reusedTranslationBuildReceiptSHA256']=sha(reuse_objects/'receipt.json')
                proof['reusedTranslationObjectsSHA256']={}
                if home_checks:
                    if not args.reuse_object_evidence:raise ValueError('Sealed unchanged object identities required')
                    object_evidence=json.loads(args.reuse_object_evidence.read_text())
                    if object_evidence.get('failure'):raise ValueError('Object evidence failed')
                    proof['reusedObjectEvidenceSHA256']=sha(args.reuse_object_evidence)
            for name in manifest['translationUnits']:
                obj = (reuse_objects or out) / (Path(name).stem + '.o')
                if reuse_objects:
                    proof['reusedTranslationObjectsSHA256'][str(obj)]=sha(obj)
                    if home_checks:
                        sealed=object_evidence.get('reusedTranslationObjectsSHA256',{}).get(str(obj))
                        # A completed fresh build already seals its own object
                        # files. Verify that evidence belongs to this exact
                        # reuse receipt/directory, not an unrelated basename.
                        if sealed is None and args.reuse_object_evidence.resolve()==reuse_objects/'receipt.json':
                            sealed=object_evidence.get('artifactsSHA256',{}).get(obj.name)
                        if sealed!=sha(obj):raise ValueError('Sealed prepared object differs: '+str(obj))
                else:
                    options = ['-Wa,-I' + str(prepared)] if Path(name).suffix == '.S' else [*flags, '-Djn_prepared_budget=jn_startup_observed_budget']
                    run(['xcrun', 'clang', *options, '-c', prepared / name, '-o', obj], Path(name).stem)
                objects.append(obj)
            host = out / 'owned-startup'
            services = ['PreparedWin32.c', 'PreparedGDI.c', 'PreparedBackendRouter.c', 'PreparedText.m', 'PreparedPE.c']
            frameworks = ['-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread']
            run(['xcrun', 'clang', *flags, *objects, *[windows / n for n in services], harness,
                 out / 'sources/Tests/PreparedStartupObserver.c', *frameworks, '-o', host], 'host-build')
            proof['hostSHA256'] = sha(host)
            if reuse_objects:
                # Prepared units, runtime, fixtures and flags are source-identical.
                # The only new compiled harness change is the measured wall cap.
                proof['optimizedFunctionChecks']=reuse_receipt['optimizedFunctionChecks']
                if home_checks:
                    guards=out/'guard-checks'
                    run(['xcrun','clang',*flags,out/'sources/Tests/PreparedMemoryProtectionChecks.c',windows/'PreparedPE.c','-o',guards],'guard-build')
                    proof['optimizedGuardChecks']=json.loads(run([guards],'guard-checks'))
                    if not all(proof['optimizedGuardChecks'].get(n) for n in ['permissionChangesReal','reservedGapAtomicity','nxEnforced','staleCodeRejected','sessionIsolation']):
                        raise ValueError('Optimized corrected-entry guard checks differ')
                else:
                    proof['optimizedGuardChecks']=reuse_receipt['optimizedGuardChecks']
                proof['fixturesReusedNotRerun']=True
                if reuse_receipt.get('arm64VersionUnitAndCoreCompilationOnly') and not home_checks:
                    shutil.copy2(reuse_objects/'libCodeVersion-arm64-partial.a',out/'libCodeVersion-arm64-partial.a')
                    proof['arm64VersionUnitAndCoreCompilationOnly']=True
                if home_checks:
                    sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk')
                    selected=[prepared/n for n in manifest['translationUnits'] if n.endswith('.c') and 'jn_prepared_instruction_guard_expected(' in (prepared/n).read_text()]
                    arm=[]
                    for source in [*selected,windows/'PreparedPE.c',windows/'PreparedWin32.c']:
                        obj=out/(source.stem+'-arm64.o')
                        run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O0','-Wall','-Wextra','-Werror','-I',windows,'-c',source,'-o',obj],source.stem+'-arm64')
                        arm.append(obj)
                    run(['xcrun','libtool','-static','-o',out/'libCodeVersion-arm64-partial.a',*arm],'arm64-partial-archive')
                    proof['arm64VersionUnitAndCoreCompilationOnly']=True
                    proof['arm64CurrentEntryAndWin32BackendCompilationOnly']=True
            else:
                check = out / 'phase-checks'
                run(['xcrun', 'clang', *flags, out / 'sources/Tests/PreparedStartupPhaseChecks.c', *objects, '-o', check], 'phase-build')
                proof['optimizedFunctionChecks'] = json.loads(run([check, args.fixtures.parent / 'cases.bin'], 'phase-checks'))
                if proof['optimizedFunctionChecks'] != fixtures['nativeResult']:
                    raise ValueError('Optimized original-function results differ')
                guards = out / 'guard-checks'
                run(['xcrun', 'clang', *flags, out / 'sources/Tests/PreparedMemoryProtectionChecks.c', windows / 'PreparedPE.c', '-o', guards], 'guard-build')
                proof['optimizedGuardChecks'] = json.loads(run([guards], 'guard-checks'))
                for field in ['permissionChangesReal', 'reservedGapAtomicity', 'nxEnforced', 'staleCodeRejected', 'sessionIsolation']:
                    if not proof['optimizedGuardChecks'].get(field):
                        raise ValueError('Optimized guard behavior unqualified: ' + field)
                if version:
                    sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk')
                    arm=[]
                    selected=[prepared/n for n in manifest['translationUnits'] if n.endswith('.c') and 'jn_prepared_instruction_guard_expected(' in (prepared/n).read_text()]
                    if not selected:raise ValueError('Version-bound generated unit missing')
                    for source in [*selected,windows/'PreparedPE.c']:
                        obj=out/(source.stem+'-arm64.o')
                        run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O0','-Wall','-Wextra','-Werror','-I',windows,'-c',source,'-o',obj],source.stem+'-arm64')
                        arm.append(obj)
                    run(['xcrun','libtool','-static','-o',out/'libCodeVersion-arm64-partial.a',*arm],'arm64-partial-archive')
                    proof['arm64VersionUnitAndCoreCompilationOnly']=True
        check = json.loads(run([host, 'GTA5.exe', '100000', str(0x3bc39b2), str(manifest['entryRVA']), '3', '1000'], 'stop-resume-check', 10))
        if not check['observationTargetReached'] or check['targetInstructions'] or check['nativeInstructions'] != 1000:
            raise ValueError('Optimized before-instruction target/resume differs')
        wide=json.loads(run([host,'GTA5.exe','4294967296',str(0x3bc39b2),str(manifest['entryRVA']),'1','0'],'wide-quota-check',10))
        if not wide['observationTargetReached'] or wide['nativeInstructions'] or wide['status']!=5:
            raise ValueError('Wide remaining quota truncated before the first instruction')
        proof['wideQuotaStopsBeforeFirstInstruction']=True
        if version and args.followup_instructions>=10000:
            command=['GTA5.exe','100000',str(0x382abbb),str(manifest['entryRVA']),'3','10000']
            captured=json.loads(run([host,*command],'final-code-observer-check',10))
            prior_host=args.baseline.resolve().parent/'owned-startup' if home_checks else ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-code-version-v1/owned-startup'
            prior_receipt=json.loads((prior_host.parent/'receipt.json').read_text())
            if sha(prior_host)!=prior_receipt['hostSHA256']:raise ValueError('Prior observer oracle binary changed')
            reference=json.loads(run([prior_host,*command],'final-code-observer-reference',10))
            extra=captured.pop('finalCodeObservation',None)
            vectors=[s.pop('xmm',None) for s in captured['sliceSamples']]
            if legacy_api_observation(captured)!=legacy_api_observation(reference) or not extra or extra['ip']!=captured['resumeAddress'] or extra['imageProbes'][7]['address']!=extra['ip'] or not extra['imageProbes'][7]['readable']:
                raise ValueError('Final code observation changed native state or missed readable PC')
            if not any(v is not None for v in vectors) or any(
                (v is None and s['apiCalls']>0) or
                (v is not None and (len(v)!=16 or any(len(bytes.fromhex(x))!=16 for x in v)))
                for v,s in zip(vectors,captured['sliceSamples'])):
                raise ValueError('Bounded observer failed to capture vector registers')
            proof['readOnlyFinalCodeCaptureMatchesPriorNativeObserver']=True
        start = time.monotonic()
        small = json.loads(run([host, 'GTA5.exe', '64000000', str(0x3bc39b2)], 'baseline', 60))
        proof['baselineElapsedSeconds'] = time.monotonic() - start
        for name in ['status', 'nativeInstructions', 'interpreterInstructions', 'apiCalls', 'resumeAddress', 'sliceSamples', 'apiTrace']:
            actual,expected=small[name],baseline['result'][name]
            if name=='apiTrace':
                actual=legacy_api_observation({'apiTrace':actual})['apiTrace']
                expected=legacy_api_observation({'apiTrace':expected})['apiTrace']
            if actual != expected:
                raise ValueError('Optimized 64-million native baseline differs: ' + name)
        proof['all41NativeBaselineStatesAndAPIsMatch'] = True
        if proof['baselineElapsedSeconds'] * 1600000000 / 64000000 > 500:
            raise ValueError('Optimized timing does not justify bounded first-write validation')
        start = time.monotonic()
        first_result = json.loads(run([host, 'GTA5.exe', '1600000000', str(0x1000), str(0x3761ced), '585', '0'], 'first-write', 600))
        proof['firstWriteElapsedSeconds'] = time.monotonic() - start
        if home_checks:
            for n in ['status','nativeInstructions','interpreterInstructions','apiCalls','resumeAddress']:
                if first_result[n]!=first['result'][n]:raise ValueError('Corrected-entry first-write count/control differs: '+n)
            if first_result['apiTrace']!=small['apiTrace'] or first_result['sliceSamples'][-1]['imageProbes'][7]!=first['result']['sliceSamples'][-1]['imageProbes'][7]:
                raise ValueError('Corrected-entry API results or actual first rewritten bytes differ')
            for actual,expected in zip(first_result['sliceSamples'][:8],small['sliceSamples'][:8]):
                left={**actual,'imageProbes':actual['imageProbes'][:7]}
                right={**expected,'imageProbes':expected['imageProbes'][:7]}
                if left!=right:raise ValueError('Corrected-entry first states differ from independently checked raw baseline')
            proof['firstWriteComparisonMode']='New raw stack baseline; same counts/PC/actual image write/API outcomes; no blind stack-pointer rebasing'
            proof['exactActualFirstWriteObservationMatches']=False
            proof['correctedEntryFirstWriteMeaningfulStateMatches']=True
        else:
            if legacy_api_observation(first_result) != legacy_api_observation(first['result']):
                raise ValueError('Optimized actual first-write observation differs')
            proof['exactActualFirstWriteObservationMatches'] = True
        proof['resultFirstWrite'] = first_result
        prediction = proof['firstWriteElapsedSeconds'] * 18000000000 / first_result['nativeInstructions']
        proof['linearTimeProjectionForCapSeconds'] = prediction
        if prediction > args.profile_deadline-60:
            raise ValueError('Measured optimized timing does not justify the selected re-entry deadline')
        start = time.monotonic()
        proof['result'] = json.loads(run([host, 'GTA5.exe', '18000000000', str(0x382abbb), str(0x382abbb), str(args.profile_deadline-15), str(args.followup_instructions) if version else '1'], 'reentry', args.profile_deadline))
        proof['reentryElapsedSeconds'] = time.monotonic() - start
        result = proof['result']
        if version and result['observationTargetReached']:
            if result['targetInstructions']!=14500559494:
                raise ValueError('Original complete-rewrite instruction prefix changed')
            proof['postEntryNativeInstructions']=result['nativeInstructions']-result['targetInstructions']
        prefix_calls=baseline['result']['apiTrace'] if home_checks else old['result']['apiTrace']
        actual_prefix=legacy_api_observation({'apiTrace':result['apiTrace'][:len(prefix_calls)]})['apiTrace']
        expected_prefix=legacy_api_observation({'apiTrace':prefix_calls})['apiTrace']
        if actual_prefix != expected_prefix or result['interpreterInstructions']:
            raise ValueError('Original prefix API/instruction semantics changed')
        boundaries={hex(0x140000000+int(a)) for a,o in manifest['operations'].items() if o.get('codeWindowBoundary')}
        required={hex(0x140000000+int(a)) for a,o in manifest['operations'].items() if o.get('codeWindowRequired')}
        withheld=result['apiTrace'][-1] if result['apiTrace'] else {}
        if args.stop_before_named_module and withheld.get('invocationWithheld'):
            name=withheld.get('inputString',{})
            if withheld.get('function')!='GetModuleHandleW' or withheld['handled'] or result['status']!=9 or not name.get('terminated') or name.get('inaccessible') or name.get('truncated') or name.get('nullPointer'):
                raise ValueError('Invalid named-module diagnostic boundary')
            proof['capturedNamedModuleRequest']=withheld
            proof['status']='ACTUAL_ORIGINAL_NAMED_MODULE_REQUEST_CAPTURED_BEFORE_UNQUALIFIED_SERVICE_NOT_GAMEPLAY'
        elif version and result['observationTargetReached'] and result['nativeInstructions']>result['targetInstructions'] and ((result['status']==9 and result['resumeAddress'] in boundaries) or (result['status'] in (9,10) and result['resumeAddress'] in required)):
            proof['versionBoundNativeInstructionsExecuted']=result['nativeInstructions']-result['targetInstructions']
            proof['explicitIncompleteCodeWindowStop']=result['resumeAddress'] if result['resumeAddress'] in boundaries else None
            proof['explicitRequiredCodeWindowStop']=result['resumeAddress'] if result['resumeAddress'] in required else None
            proof['status']='ACTUAL_ORIGINAL_NATIVE_CODE_VERSION_EXECUTED_TO_EXPLICIT_BOUNDARY_NOT_GAMEPLAY'
        elif not version and result['observationTargetReached'] and result['resumeAddress'] == '0x14382abbb' and result['status'] == 10:
            watch = result['sliceSamples'][-1]['imageProbes'][7]
            if not watch['readable'] or watch['address'] != '0x14382abbb':
                raise ValueError('Actual re-entry bytes not captured')
            proof['capturedReentry'] = watch
            proof['status'] = 'ACTUAL_ORIGINAL_NATIVE_REWRITE_REACHED_CHANGED_CODE_GUARD_NOT_GAMEPLAY'
        else:
            proof['status'] = 'OPTIMIZED_ORIGINAL_NATIVE_STARTUP_STOPPED_FOR_INVESTIGATION'
        if any(sha(ROOT / n) != digest for n, digest in proof['sourceSHA256'].items()):
            raise ValueError('Sources changed during optimized native observation')
        if any(sha(Path(n))!=digest for n,digest in proof.get('reusedTranslationObjectsSHA256',{}).items()):
            raise ValueError('Reused prepared object changed during observation')
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.iterdir() if p.is_file()}
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        if proof['status'] != 'INCOMPLETE':
            proof['status'] = 'INCOMPLETE'
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW OPTIMIZED OWNED STARTUP DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({k: proof[k] for k in ['status', 'baselineElapsedSeconds', 'firstWriteElapsedSeconds', 'reentryElapsedSeconds']}))


if __name__ == '__main__':
    main()

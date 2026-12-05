"""Derive an optional local post-stop diagnostic branch from the saved host.

Pure source transformation: importing/calling this module never builds a host,
executes a guest, copies headers or opens diagnostic input. The caller must
bind/copy the qualified headers below under its sources/Tests directory, use
regular-file stdout and keep stdin=PIPE open for the bounded request window.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'Reports/local/jsnow-gta-intake-20261109'
PRIOR = BASE/'gta-initializer-followup-v1'
FLAG = '--post-stop-reads'
REQUIRED_HEADERS = (
    'Tests/PreparedPostStopReadPump.h',
    'Tests/PreparedPostStopReadProtocol.h',
    'Tests/PreparedTerminalImageObservation.h',
)

INCLUDE_MARKER = '#include "sources/Tests/PreparedCodeBandObservation.h"\n'
INCLUDE_REPLACEMENT = INCLUDE_MARKER+'#include "sources/Tests/PreparedPostStopReadPump.h"\n'
ARGUMENT_MARKER = '    if(argc!=8)return 2;\n'
ARGUMENT_REPLACEMENT = '''    if(argc!=8 && argc!=9)return 2;
    const int local_post_stop_reads=argc==9;
    if(local_post_stop_reads && strcmp(argv[8],"--post-stop-reads"))return 2;
    /* Diagnose only through regular-file output; reject an unsupported local
     * transport before creating a session or executing any guest work. */
    if(local_post_stop_reads && !jn_post_stop_pump_output_regular(NULL,stdout))return 2;
'''
FINAL_MAIN_JSON_MARKER = 'followup,timed_out ? "true":"false");\n'
DESTRUCTION_MARKER = '    jn_prepared_session_destroy(session);free(observer);jn_prepared_backend_router_destroy(router);jn_prepared_win32_destroy(windows);return 0;\n'
DESTRUCTION_REPLACEMENT = r'''    int local_host_exit=0;
    if(local_post_stop_reads) {
        /* All execution and static observations are complete. Publish the
         * existing result before starting a fresh diagnostic deadline. There
         * is no path from this final branch back to a guest dispatch/step. */
        if(fflush(stdout) || ferror(stdout))local_host_exit=14;
        else {
            JNPreparedCPU diagnostic_before_cpu;
            JNPreparedResult diagnostic_before_result;
            memcpy(&diagnostic_before_cpu,observer->cpu,sizeof(diagnostic_before_cpu));
            memcpy(&diagnostic_before_result,&result,sizeof(diagnostic_before_result));
            JNPreparedGuestSnapshot diagnostic_before_snapshot={0},diagnostic_after_snapshot={0};
            if(!jn_prepared_session_inspect(session,&diagnostic_before_snapshot))local_host_exit=14;
            else {
                JNPostStopReadProtocol diagnostic_state;
                int diagnostic_status=jn_post_stop_read_pump(observer->cpu,1,STDIN_FILENO,stdout,&diagnostic_state);
                int diagnostic_unchanged=!memcmp(&diagnostic_before_cpu,observer->cpu,sizeof(diagnostic_before_cpu)) &&
                    !memcmp(&diagnostic_before_result,&result,sizeof(diagnostic_before_result)) &&
                    jn_prepared_session_inspect(session,&diagnostic_after_snapshot) &&
                    !memcmp(&diagnostic_before_snapshot,&diagnostic_after_snapshot,sizeof(diagnostic_before_snapshot));
                printf("{\"postStopReadsClosure\":true,\"pumpStatus\":%d,\"requests\":%u,\"capturedBytesCharged\":%zu,\"closed\":%s,\"cpuResultAndSnapshotUnchanged\":%s,\"guestExecutionResumed\":false}\n",
                    diagnostic_status,diagnostic_state.requests,diagnostic_state.captured_bytes,
                    diagnostic_state.closed ? "true":"false",diagnostic_unchanged ? "true":"false");
                if(fflush(stdout) || ferror(stdout) || !diagnostic_unchanged)local_host_exit=14;
                else if(diagnostic_status<0)local_host_exit=16;
            }
        }
    }
    jn_prepared_session_destroy(session);free(observer);jn_prepared_backend_router_destroy(router);jn_prepared_win32_destroy(windows);return local_host_exit;
'''


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def original_harness():
    """Return only the receipt-bound, unchanged successful follow-up host."""
    receipt=json.loads((PRIOR/'receipt.json').read_bytes())
    assert receipt['status']=='ORIGINAL_GTA_INITIALIZER_FOLLOWUP_OBSERVED_NOT_GAMEPLAY'
    path=PRIOR/'OwnedStartupConsumer.c'
    assert sha(path)==receipt['artifactSHA256']['OwnedStartupConsumer.c']
    return path.read_text()


def harness(source):
    """Return the exact host plus three explicitly checked source insertions.

    argc8 keeps its prior branch, output, guest loop and observation limits.
    argc9 accepts exactly FLAG, before session creation. The optional branch
    closes with public CPU/result/snapshot checks only: opaque host code cannot
    inspect the core's private remaining budget; actual-core fixtures own that
    invariant. No session cancellation, write, resume or new backend is added.
    """
    assert source==original_harness()
    assert source.count(INCLUDE_MARKER)==source.count(ARGUMENT_MARKER)==source.count(DESTRUCTION_MARKER)==1
    assert source.count(FINAL_MAIN_JSON_MARKER)==1
    assert source.index(FINAL_MAIN_JSON_MARKER)+len(FINAL_MAIN_JSON_MARKER)==source.index(DESTRUCTION_MARKER)
    assert source.endswith(DESTRUCTION_MARKER+'}\n')
    derived=source.replace(INCLUDE_MARKER,INCLUDE_REPLACEMENT)
    derived=derived.replace(ARGUMENT_MARKER,ARGUMENT_REPLACEMENT)
    derived=derived.replace(DESTRUCTION_MARKER,DESTRUCTION_REPLACEMENT)
    # Inverting only these exact insertions must reproduce every prior byte.
    restored=derived.replace(INCLUDE_REPLACEMENT,INCLUDE_MARKER)
    restored=restored.replace(ARGUMENT_REPLACEMENT,ARGUMENT_MARKER)
    restored=restored.replace(DESTRUCTION_REPLACEMENT,DESTRUCTION_MARKER)
    assert restored==source
    assert derived.count('jn_post_stop_read_pump(')==1
    after_pump=derived[derived.index('int diagnostic_status=jn_post_stop_read_pump('):]
    assert 'jn_prepared_session_step(' not in after_pump
    assert 'jn_prepared_session_cancel(' not in derived
    assert 'jn_prepared_session_resume(' not in derived
    assert '->context' not in DESTRUCTION_REPLACEMENT
    assert source.count('jn_prepared_session_step(')==derived.count('jn_prepared_session_step(')==1
    return derived


def derivation_evidence(source):
    """Source-only evidence for the caller's separate integration qualification."""
    derived=harness(source)
    return dict(schema='jsnow.optional-local-post-stop-host-derivation/1',
        status='SOURCE_DERIVED_NOT_COMPILED_OR_EXECUTED',
        priorReceiptSHA256=sha(PRIOR/'receipt.json'),
        originalHarnessSHA256=hashlib.sha256(source.encode()).hexdigest(),
        derivedHarnessSHA256=hashlib.sha256(derived.encode()).hexdigest(),
        sourceSHA256={'Scripts/jsnow_post_stop_host.py':sha(Path(__file__))},
        requiredHeaderSHA256={name:sha(ROOT/name) for name in REQUIRED_HEADERS},
        explicitFlag=FLAG,defaultArgc=8,diagnosticArgc=9,
        onlyCheckedSourceChanges=['include-qualified-pump','exact-optional-flag-before-session','terminal-branch-before-destroy'],
        priorSourceRecoveredByExactInverse=True,mainJSONFlushedBeforePump=True,
        inputTransport='owner-held-stdin-pipe',outputTransport='regular-file',
        postPumpGuestExecutionPossible=False,wholeCPUResultPublicSnapshotCompared=True,
        privateCoreRemainingClaimedByOpaqueHost=False,
        headersCopied=False,hostCompiled=False,guestExecuted=False,runtimeChanged=False,
        gameFrameProduced=False,gameplayQualified=False,phoneUsed=False)

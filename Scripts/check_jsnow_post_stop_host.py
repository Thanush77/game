#!/usr/bin/env python3
"""Qualify the actual optional host branch using the small existing owned PE.

Runs only when explicitly invoked on the sole build lane. No GTA translation
unit/image/object is linked: the successful followup harness and its observer
are used unchanged with the 16-instruction CPUID/GetSystemInfo/ExitProcess PE.
Core, router, graphics/text, observer, owned code and both hosts are rebuilt
with ASan/UBSan. The recorded Win32 backend object is reused unsanitized; this
limitation is explicit in the receipt. No device or original game is executed.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_host as host

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
ACTUAL = BASE/'gta-initializer-followup-v1'
OWNED = BASE/'constructor-intake-qualified-v1'
PROTOCOL = BASE/'post-stop-reads-qualified-v1'


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def line_from_regular_file(path, offset, process, deadline):
    """Await a complete JSON line without changing the host's stdout transport."""
    while time.monotonic() < deadline:
        with path.open('rb') as stream:
            stream.seek(offset)
            data = stream.read()
        if b'\n' in data:
            line, _ = data.split(b'\n', 1)
            return json.loads(line), offset+len(line)+1
        if process.poll() is not None:
            raise AssertionError('Host exited before publishing a complete diagnostic line')
        time.sleep(0.01)
    raise TimeoutError('Owned host diagnostic line deadline')


def validate_main(value, manifest):
    assert value['status'] == 0 and value['exited'] == 1 and value['exitCode'] == 0
    assert value['nativeInstructions'] == len(manifest['operations']) == 16
    assert value['interpreterInstructions'] == 0 and value['apiCalls'] == 2
    assert not value['apiTraceTruncated'] and not value['observationWallLimitReached']
    assert len(value['apiTrace']) == 1
    assert value['apiTrace'][0]['function'] == 'GetSystemInfo' and value['apiTrace'][0]['handled'] == 1
    assert value['terminalImageObservation']['cpuResultAndSnapshotUnchanged']
    assert value['postStopCodeBandCPUResultAndSnapshotUnchanged']
    assert value['constructorIntakeCPUResultAndSnapshotUnchanged']
    assert value['constructorDependencyIntakeCPUResultAndSnapshotUnchanged']
    # Literal GTA constructor/code requests exceed this 24KiB image. They
    # remain explicit denials, rather than invented game state or coverage.
    views = list(value['constructorIntakeAtStop']['windows'])
    for batch in value['constructorDependencyIntakeAtStop']['batches']:
        views.extend(batch['constructorIntakeAtStop']['windows'])
    outside = 0
    for view in views:
        window = view['window']
        if int(window['address'], 16)-0x140000000 >= manifest['imageBytes']:
            assert not view['requestAdmitted'] and not window['readable'] and window['hex'] == ''
            outside += 1
    assert outside > 100
    return dict(nativeInstructions=16, interpreterInstructions=0,
                observedBackendCalls=1, processExited=True,
                boundedOutsideOwnedImageReadDenials=outside,
                allExistingPublicStateChecksPassed=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    actual = read(ACTUAL/'receipt.json')
    assert actual['status'] == 'ORIGINAL_GTA_INITIALIZER_FOLLOWUP_OBSERVED_NOT_GAMEPLAY'
    original = host.original_harness()
    derived = host.harness(original)
    derivation = host.derivation_evidence(original)
    assert digest(original) == actual['artifactSHA256']['OwnedStartupConsumer.c']
    assert digest(derived) == derivation['derivedHarnessSHA256']
    # Independently inspect the placement and absence of a post-pump execution
    # route. The opaque host does not inspect the core's private quota fields.
    assert derived.index('strcmp(argv[8],"--post-stop-reads")') < derived.index('jn_prepared_win32_create(')
    assert derived.index('jn_post_stop_pump_output_regular(NULL,stdout)') < derived.index('jn_prepared_session_create(')
    branch = derived[derived.index('    int local_host_exit=0;'):]
    assert branch.count('jn_post_stop_read_pump(') == 1
    assert 'jn_prepared_session_step(' not in branch and 'jn_prepared_session_resume(' not in branch
    assert 'memcpy(&diagnostic_before_cpu,observer->cpu,sizeof(diagnostic_before_cpu));' in branch
    assert 'memcpy(&diagnostic_before_result,&result,sizeof(diagnostic_before_result));' in branch
    assert 'fflush(stdout)' in branch[:branch.index('jn_post_stop_read_pump(')]

    qualified = read(PROTOCOL/'receipt.json')
    core.verify_files(PROTOCOL, qualified)
    assert qualified['status'] == 'BOUNDED_READ_ONLY_POST_STOP_PROTOCOL_REAL_CORE_STATE_AND_LIMITS_QUALIFIED_NOT_GAMEPLAY'
    assert len(qualified['checks']) == 2 and all(check['cases'] == 119 and
        check['realPumpEndToEndCases'] == 6 and check['wholeCPUResultSnapshotAndRemainingUnchanged']
        for check in qualified['checks'])
    for name in host.REQUIRED_HEADERS:
        assert sha(ROOT/name) == qualified['sourceSHA256'][name]
    owned = read(OWNED/'receipt.json')
    manifest = read(OWNED/'prepared/manifest.json')
    assert owned['status'] == 'BOUNDED_CONSTRUCTOR_BATCH_READS_PRESERVE_REAL_CORE_STATE_AND_DENIALS_NOT_GAMEPLAY'
    assert sha(OWNED/'prepared/manifest.json') == owned['manifestSHA256']
    assert manifest['imageBytes'] == 24576 and manifest['entryRVA'] == 0x1020
    assert len(manifest['operations']) == 16 and not manifest['unsupportedInstructions']
    assert not manifest['translationUnits'] and not manifest['binaryAssets']
    assert sha(OWNED/'prepared/PreparedProgram.c') == owned['artifactSHA256']['prepared/PreparedProgram.c']
    fixture = BASE/'cpuid-v2/cpuid.exe'
    assert sha(fixture) == owned['ownedFixtureSHA256'] == manifest['inputSHA256']
    assert manifest['operations'][str(0x1000)]['bytes'] == '0fa2'
    assert manifest['operations'][str(0x1002)]['bytes'] == 'c3'

    frozen = Path(actual['actualCompiledSourceRoot'])
    runtime_hashes = actual['compiledRuntimeSourceSHA256']
    assert all(sha(frozen/name) == value for name, value in runtime_hashes.items())
    backend = Path(actual['backendObjectPath'])
    assert sha(backend) == actual['backendObjectSHA256']
    observer_source = frozen/'Tests/PreparedStartupObserverExpanded.c'
    observer_header = frozen/'Tests/PreparedStartupObserverExpanded.h'
    assert sha(observer_source) == actual['compiledObserverSourceSHA256']['source']
    assert sha(observer_header) == actual['compiledObserverSourceSHA256']['header']
    stage_source = ACTUAL/'sources/Tests/PreparedStartupRngWindow.h'
    assert sha(stage_source) == actual['artifactSHA256']['sources/Tests/PreparedStartupRngWindow.h']
    profile_source = frozen.parent/'reference-profile.h'
    frozen_build_receipt = read(frozen.parent/'receipt.json')
    assert sha(profile_source) == frozen_build_receipt['artifactSHA256']['reference-profile.h']
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in
                   subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    names = ('Scripts/check_jsnow_post_stop_host.py', 'Scripts/jsnow_post_stop_host.py',
             'Scripts/check_jsnow_constructor_batch_model.py', *host.REQUIRED_HEADERS)
    compiled_names = ('jsnow/Windows/PreparedPE.c', 'jsnow/Windows/PreparedGDI.c',
                      'jsnow/Windows/PreparedBackendRouter.c', 'jsnow/Windows/PreparedText.m',
                      'Tests/PreparedStartupObserverExpanded.c')
    copy_headers = ('Tests/GtaTextObservation.h', 'Tests/PreparedTerminalImageObservation.h',
                    'Tests/PreparedConstructorIntake.h', 'Tests/PreparedCodeBandObservation.h',
                    'Tests/PreparedStartupObserverExpanded.h')
    frozen_inputs = {name:sha(frozen/name) for name in (*compiled_names, *copy_headers)}
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={name:sha(ROOT/name) for name in names}, actualHarnessReceiptSHA256=sha(ACTUAL/'receipt.json'),
        originalHarnessSHA256=digest(original), derivedHarnessSHA256=digest(derived),
        originalProtocolQualificationSHA256=sha(PROTOCOL/'receipt.json'),
        ownedPreparationQualificationSHA256=sha(OWNED/'receipt.json'),
        ownedManifestSHA256=sha(OWNED/'prepared/manifest.json'), ownedFixtureSHA256=sha(fixture),
        frozenRuntimeSourceRoot=str(frozen), frozenRuntimeSourceSHA256=runtime_hashes,
        frozenHostInputSHA256=frozen_inputs, actualDiagnosticStageHeaderSHA256=sha(stage_source),
        actualReferenceProfileSHA256=sha(profile_source), reusedBackendObjectPath=str(backend),
        reusedBackendObjectSHA256=sha(backend), reusedBackendObjectSanitized=False,
        sanitizedInputs=[*compiled_names, 'owned/PreparedProgram.c', 'OriginalStartupConsumer.c', 'OwnedStartupConsumer.c'],
        sanitizerScope='ASan/UBSan O1/O3 for rebuilt sources; prebuilt Win32 backend and system frameworks are not instrumented',
        backendRecompiled=False, fullOriginalGameRelink=False, originalGameTranslationObjectsLinked=0,
        defaultModeUnchangedByExactSourceInverse=True, privateCoreBudgetCheckedByThisHost=False,
        privateCoreBudgetEvidenceInheritedFromProtocolQualification=True,
        runtimeChanged=False, gameExecuted=False, phoneUsed=False, commands=[], processes=[], checks=[])
    lane = ROOT/'Reports/local/wine-pipeline.log'
    report['pipelineLogTailBeforeBuild'] = lane.read_text()[-1000:]

    def store():
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')

    def run(command, label):
        command = list(map(str, command))
        report['commands'].append(command)
        store()
        with (out/(label+'.stdout')).open('wb') as stdout, (out/(label+'.stderr')).open('wb') as stderr:
            subprocess.run(command, cwd=out, stdout=stdout, stderr=stderr, check=True, timeout=180)

    def file_process(command, label, input_bytes=b'', expected=0):
        """All successful and argv-control stdout remains an actual regular file."""
        command = list(map(str, command))
        report['commands'].append(command)
        with (out/(label+'.stdout')).open('wb') as stdout, (out/(label+'.stderr')).open('wb') as stderr:
            process = subprocess.Popen(command, cwd=out, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr)
            try:
                process.communicate(input=input_bytes, timeout=20)
                assert process.returncode == expected, (label, process.returncode)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
        report['processes'].append(dict(label=label, returncode=process.returncode,
                                        stdinPipe=True, stdoutRegularFile=True))
        return (out/(label+'.stdout')).read_bytes()

    with lane.open('a') as stream:
        stream.write('\nJSNOW POST STOP HOST sole sequential owned qualification lane '+out.name+'\n')
    try:
        (out/'OriginalStartupConsumer.c').write_text(original)
        (out/'OwnedStartupConsumer.c').write_text(derived)
        (out/'derivation.json').write_text(json.dumps(derivation, indent=2)+'\n')
        for name in names:
            target = out/'sources'/name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
        for name in copy_headers:
            target = out/'sources'/name
            target.parent.mkdir(parents=True, exist_ok=True)
            if name == 'Tests/PreparedTerminalImageObservation.h':
                assert sha(frozen/name) == sha(ROOT/name)
            target.write_bytes((frozen/name).read_bytes())
        (out/'sources/Tests/PreparedStartupRngWindow.h').write_bytes(stage_source.read_bytes())
        (out/'reference-profile.h').write_bytes(profile_source.read_bytes())
        owned_source = out/'owned/PreparedProgram.c'
        owned_source.parent.mkdir()
        owned_source.write_bytes((OWNED/'prepared/PreparedProgram.c').read_bytes())
        # The unchanged actual host declares C:\\GTA5\\GTA5.exe, and its
        # program-name contract correctly rejects cpuid.exe. Only the owner's
        # declared name is GTA5.exe here: linked/executed bytes remain the
        # sealed small owned CPUID fixture, never original game code.
        arguments = ['GTA5.exe', '1024', '4096', '4176', '5', '64', '4177']
        # Prefix/anchor are distinct in-image bytes that this owned program
        # never executes. Its normal process exit permanently ends execution.
        for optimization in ('O1', 'O3'):
            flags = ['-std=c11', '-'+optimization, '-g', '-Wall', '-Wextra', '-Werror',
                     '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                     '-DJN_PREPARED_MAC_STARTUP_VM_2G=1', '-I', out/'sources/Tests',
                     '-I', frozen/'jsnow/Windows', '-I', frozen/'Tests', '-I', out]
            objects = []
            for index, name in enumerate(compiled_names):
                target = out/(optimization+'-runtime-'+str(index)+'.o')
                run(['xcrun', 'clang', *flags, '-c', frozen/name, '-o', target], optimization+'-runtime-'+str(index))
                objects.append(target)
            prepared_object = out/(optimization+'-owned-code.o')
            run(['xcrun', 'clang', *flags, '-Djn_prepared_budget=jn_startup_observed_budget',
                 '-c', owned_source, '-o', prepared_object], optimization+'-owned-code')
            objects.extend([prepared_object, backend])
            binaries = {}
            for kind, source in (('original', 'OriginalStartupConsumer.c'), ('derived', 'OwnedStartupConsumer.c')):
                binary = out/(optimization+'-'+kind+'-host')
                run(['xcrun', 'clang', *flags, *objects, out/source,
                     '-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation',
                     '-pthread', '-o', binary], optimization+'-'+kind+'-build')
                binaries[kind] = binary
            baseline_bytes = file_process([binaries['original'], *arguments], optimization+'-original-default')
            default_bytes = file_process([binaries['derived'], *arguments], optimization+'-derived-default',
                                          input_bytes=b'not a diagnostic request\n')
            assert baseline_bytes == default_bytes
            baseline = json.loads(baseline_bytes)
            owned_proof = validate_main(baseline, manifest)
            for index, bad in enumerate(('--post-stop-read', '--POST-STOP-READS', '--post-stop-reads-extra')):
                assert file_process([binaries['derived'], *arguments, bad],
                                    optimization+'-invalid-ninth-'+str(index), expected=2) == b''
            assert file_process([binaries['derived'], *arguments, host.FLAG, 'extra'],
                                optimization+'-extra-tenth', expected=2) == b''
            # The exact flag also rejects pipe stdout before any session.
            pipe_command = list(map(str, [binaries['derived'], *arguments, host.FLAG]))
            report['commands'].append(pipe_command)
            with (out/(optimization+'-pipe-output.stderr')).open('wb') as stderr:
                process = subprocess.Popen(pipe_command, cwd=out, stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE, stderr=stderr)
                try:
                    pipe_output, _ = process.communicate(input=b'', timeout=10)
                    assert process.returncode == 2 and pipe_output == b''
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=5)
            report['processes'].append(dict(label=optimization+'-pipe-output', returncode=2,
                                            stdinPipe=True, stdoutRegularFile=False,
                                            preSessionTransportRejection=True))

            label = optimization+'-read-eof'
            command = list(map(str, [binaries['derived'], *arguments, host.FLAG]))
            report['commands'].append(command)
            output_path = out/(label+'.stdout')
            with output_path.open('wb') as stdout, (out/(label+'.stderr')).open('wb') as stderr:
                process = subprocess.Popen(command, cwd=out, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr)
                try:
                    deadline = time.monotonic()+20
                    main_value, offset = line_from_regular_file(output_path, 0, process, deadline)
                    assert main_value == baseline and process.poll() is None
                    assert process.stdin is not None
                    request = b'READ 0x140001000 3\n'
                    process.stdin.write(request)
                    process.stdin.flush()
                    response, offset = line_from_regular_file(output_path, offset, process, deadline)
                    image = dict(address='0x140001000', bytes=3, readable=True, hex='0fa2c3')
                    assert response == dict(accepted=True, sequence=1, requestAdmitted=True,
                        matchedReadableCopies=True, first=image, second=image,
                        capturedBytesCharged=6, closed=False)
                    assert process.poll() is None
                    process.stdin.close()
                    process.wait(timeout=max(0.1, deadline-time.monotonic()))
                    assert process.returncode == 0
                finally:
                    if process.stdin is not None and not process.stdin.closed:
                        process.stdin.close()
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=5)
            lines = [json.loads(line) for line in output_path.read_text().splitlines()]
            assert len(lines) == 4 and lines[0] == baseline and lines[1] == response
            assert lines[2] == dict(accepted=False, sequence=1, error='eof', closed=True)
            assert lines[3] == dict(postStopReadsClosure=True, pumpStatus=0, requests=1,
                capturedBytesCharged=6, closed=True, cpuResultAndSnapshotUnchanged=True,
                guestExecutionResumed=False)
            report['processes'].append(dict(label=label, returncode=0, stdinPipe=True,
                                            stdoutRegularFile=True, mainResultPublishedBeforeInput=True,
                                            checkedReadResponseBeforeEOF=True, explicitEOFAndClosure=True))
            report['checks'].append(dict(optimization=optimization, ownedHarness=owned_proof,
                exactDefaultOutputPreserved=True, invalidNinthArgumentsRejected=3,
                extraTenthArgumentRejected=True, pipeStdoutRejectedBeforeSession=True,
                exactFlagCheckedReadEOFClosurePassed=True, requests=1, pairedBytesCharged=6,
                wholeCPUResultAndPublicSnapshotUnchanged=True, postPumpExecutionPathAbsent=True))
            store()
        assert all(sha(ROOT/name) == value for name, value in report['sourceSHA256'].items())
        assert all(sha(frozen/name) == value for name, value in runtime_hashes.items())
        assert all(sha(frozen/name) == value for name, value in frozen_inputs.items())
        assert sha(stage_source) == report['actualDiagnosticStageHeaderSHA256']
        assert sha(profile_source) == report['actualReferenceProfileSHA256']
        assert sha(backend) == report['reusedBackendObjectSHA256']
        report['status'] = 'OPTIONAL_ACTUAL_HOST_WITH_OWNED_PE_DEFAULT_ARGV_READ_EOF_AND_PUBLIC_STATE_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(path.relative_to(out)):sha(path) for path in out.rglob('*')
                                   if path.is_file() and path.name != 'receipt.json'}
        store()
        with lane.open('a') as stream:
            stream.write('JSNOW POST STOP HOST DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'], checks=report['checks'])))


if __name__ == '__main__':
    main()

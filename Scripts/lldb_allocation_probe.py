"""Original LLDB experiment on our stopped, development-signed probe only.

Uses public LLDB and SDK APIs. No code-signing flag changes, private memory
accounting, kernel patches or game code. Import from LLDB's Python console.
The caller owns and releases the RX page allocated with SBProcess.AllocateMemory.
"""
import json
from pathlib import Path
import lldb
import signal
import struct
import time
from datetime import datetime, timezone
from debugger_pool_priming import writes as priming_writes


def release_placeholder_in_app(debugger, target, process, record, save_progress):
    names = ('pc_wine_probe_debugger_release_requested',
             'pc_wine_probe_debugger_release_completed',
             'pc_wine_probe_debugger_release_result')
    variables = [target.FindFirstGlobalVariable(name) for name in names]
    if not all(variable.IsValid() for variable in variables):
        return False  # Compatibility with previously installed probe binaries.
    addresses = [variable.GetLoadAddress() for variable in variables]
    if any(address in (0, (1 << 64) - 1) for address in addresses):
        raise RuntimeError('App-side release controls have no load address.')

    def read_integer(address):
        error = lldb.SBError()
        data = process.ReadMemory(address, 4, error)
        if error.Fail() or len(data) != 4:
            raise RuntimeError('Could not read app-side release status: ' + str(error))
        return struct.unpack('<i', data)[0]

    if read_integer(addresses[1]) != 0:
        raise RuntimeError('App-side placeholder release was already requested.')
    error = lldb.SBError()
    written = process.WriteMemory(addresses[0], struct.pack('<i', 1), error)
    if error.Fail() or written != 4:
        raise RuntimeError('Could not request app-side placeholder release: ' + str(error))
    record.update(placeholderReleaseMethod='compiledAppStopHandshake',
                  phase='waitingForAppReleaseStop', placeholderReleaseStopRetries=0)
    save_progress()
    previous_async = debugger.GetAsync()
    debugger.SetAsync(True)
    try:
        continued = process.Continue()
        if continued.Fail():
            raise RuntimeError('Could not resume app for placeholder release: ' + str(continued))
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            time.sleep(0.1)
            state = process.GetState()
            if state in (lldb.eStateExited, lldb.eStateDetached, lldb.eStateInvalid):
                raise RuntimeError(f'App left debugger before release completed (state={state}).')
            if state != lldb.eStateStopped:
                continue
            reasons = [(thread.GetStopReason(), thread.GetStopReasonDataAtIndex(0))
                       for thread in process
                       if thread.GetStopReason() not in (lldb.eStopReasonNone, lldb.eStopReasonInvalid)]
            if not reasons or any(reason != lldb.eStopReasonSignal or number != signal.SIGSTOP
                                  for reason, number in reasons):
                raise RuntimeError(f'Unexpected stop during app-side release: {reasons}.')
            completed = read_integer(addresses[1])
            if completed:
                result = read_integer(addresses[2])
                record['placeholderReleaseResult'] = result
                if completed != 1 or result < 0:
                    raise RuntimeError(f'App-side placeholder release failed ({completed}, {result}).')
                record['phase'] = 'preparingAllocation'
                save_progress()
                return True
            # CoreDevice may deliver the attach SIGSTOP after the first resume.
            # Continue only that signal; never swallow a fault or breakpoint.
            record['placeholderReleaseStopRetries'] += 1
            if record['placeholderReleaseStopRetries'] > 20:
                raise RuntimeError('App-side release repeatedly interrupted by SIGSTOP.')
            continued = process.Continue()
            if continued.Fail():
                raise RuntimeError('Could not continue pending attach stop: ' + str(continued))
        raise RuntimeError('App did not release and stop within 60 seconds; keep it in the foreground.')
    except Exception:
        if process.GetState() in (lldb.eStateRunning, lldb.eStateStepping):
            process.Stop()
        raise
    finally:
        debugger.SetAsync(previous_async)


def prepare_compiled(debugger, destination, prime=True, pool_bytes=16384, wait_seconds=0, prime_mode="full", native_pool=False):
    """Prepare a bounded executable pool; resume separately in LLDB.

    prime=True writes zeroes with the public debugger memory-write API before
    the app creates its writable alias. The app supplies all executed code.
    wait_seconds lets a batch-mode attach finish stopping the process first.
    """
    target = debugger.GetSelectedTarget()
    process = target.GetProcess()
    for _ in range(int(wait_seconds * 4)):
        # CoreDevice attach may publish its target/process asynchronously.
        # An SBProcess obtained before that remains invalid; reacquire it.
        target = debugger.GetSelectedTarget()
        process = target.GetProcess()
        if process.GetState() == lldb.eStateStopped:
            break
        time.sleep(0.25)
    if process.GetState() != lldb.eStateStopped:
        raise RuntimeError('The development probe must be stopped; '
                           f'valid={process.IsValid()}, pid={process.GetProcessID()}, state={process.GetState()}.')
    if not target.GetTriple().startswith('arm64'):
        raise RuntimeError('This check requires arm64 iPhone.')
    wine_pools = tuple(mib * 1024 * 1024 for mib in (128, 256, 512))
    if type(pool_bytes) is not int or pool_bytes not in (16384, 32 * 1024 * 1024, *wine_pools):
        raise ValueError('Only the bounded native/FEX/Wine probe allocations are supported.')
    if prime_mode not in ("full", "page-touch", "none"):
        raise ValueError("Unknown executable-page preparation method.")
    if prime_mode == "none":
        prime = False
    if native_pool:
        fixture = target.FindFirstGlobalVariable('pc_probe_pool_check_requested')
        if not fixture.IsValid() or fixture.GetValueAsSigned(0) != 1:
            raise RuntimeError('Native full-pool qualification fixture was not requested.')
    wine_mode = pool_bytes in wine_pools and not native_pool
    requested_bytes = None
    if wine_mode:
        # The Wine probe shapes its free address space so this first-fit
        # allocation lands above FEX's floor; allocating earlier defeats that.
        placement = target.FindFirstGlobalVariable('pc_wine_probe_placement_ready')
        if not placement.IsValid() or placement.GetValueAsSigned(0) != 1:
            raise RuntimeError('The Wine probe has not prepared its address space yet.')
        requested = target.FindFirstGlobalVariable('pc_wine_probe_requested_pool_bytes')
        if requested.IsValid():
            requested_bytes = requested.GetValueAsUnsigned(0)
            if requested_bytes != pool_bytes:
                raise RuntimeError('Debugger pool size does not match the Wine app request.')
        elif pool_bytes != wine_pools[0]:
            raise RuntimeError('Larger Wine pools require the app requested-size symbol.')
    record = dict(scope='Compiled physical iPhone probe preparation',
                  checkedAtUTC=datetime.now(timezone.utc).isoformat(),
                  pageBytes=16384, allocationBytes=pool_bytes, debuggerInitialZeroWrite=prime,
                  status='RUNNING', executedCodeSuppliedBy='compiled app',
                  primingMethod=prime_mode if prime else 'none', nativePoolQualification=native_pool,
                  debuggerPayloadBytes=0, primingElapsedSeconds=0)
    if wine_mode:
        record.update(wineRequestedPoolBytes=requested_bytes,
                      legacyWine128MiBContract=requested_bytes is None)
    path = Path(destination)
    def save_progress():
        record['updatedAtUTC'] = datetime.now(timezone.utc).isoformat()
        temporary = path.with_suffix(path.suffix + '.tmp')
        temporary.write_text(json.dumps(record, indent=2) + '\n')
        temporary.replace(path)

    record.update(processIdentifier=process.GetProcessID(), phase='preparingAllocation')
    save_progress()
    address_var = target.FindFirstGlobalVariable('pc_probe_debugger_rx_address')
    ready_var = target.FindFirstGlobalVariable('pc_probe_debugger_rx_ready')
    bytes_var = target.FindFirstGlobalVariable('pc_probe_debugger_rx_bytes')
    if not address_var.IsValid() or not ready_var.IsValid() or not bytes_var.IsValid():
        raise RuntimeError('Compiled probe control symbols missing.')
    if ready_var.GetValueAsSigned(-1) != 0:
        raise RuntimeError('The probe already has a pool, or its ready flag is unreadable.')
    controls = [address_var.GetLoadAddress(), bytes_var.GetLoadAddress(), ready_var.GetLoadAddress()]
    if any(address in (0, (1 << 64) - 1) for address in controls):
        raise RuntimeError('Compiled probe control symbols have no load address.')
    try:
        app_released = wine_mode and release_placeholder_in_app(
            debugger, target, process, record, save_progress)
    except Exception as exc:
        record.update(status='FAILED', error=str(exc))
        save_progress()
        raise
    if wine_mode and not app_released and target.FindFunctions('pc_wine_probe_release_placeholder').GetSize():
        # Free the app's placeholder only now, while every app thread is
        # stopped, so the first-fit allocation below lands in it.
        options = lldb.SBExpressionOptions()
        options.SetLanguage(lldb.eLanguageTypeC)
        options.SetIgnoreBreakpoints(True)
        options.SetTimeoutInMicroSeconds(10 * 1000 * 1000)
        options.SetTryAllThreads(False)
        options.SetStopOthers(True)
        record['placeholderReleaseMethod'] = 'legacyInferiorExpression'

        def evaluate(expression):
            # CoreDevice's attach SIGSTOP can land during the first expression
            # ("Execution was interrupted, reason: signal SIGSTOP"); LLDB then
            # restores the thread, so the call is simply repeated. Changing the
            # SIGSTOP policy instead made LLDB resume the process.
            for attempt in range(6):
                for _ in range(40):
                    if process.GetState() == lldb.eStateStopped:
                        break
                    time.sleep(0.25)
                value = target.EvaluateExpression(expression, options)
                if value.GetError().Success() or 'interrupted' not in str(value.GetError()):
                    return value, attempt
                time.sleep(0.5)
            return value, attempt

        # A harmless call first absorbs the pending stop signal.
        _, record['warmupRetries'] = evaluate('(int)getpid()')
        released, retries = evaluate('(int)pc_wine_probe_release_placeholder()')
        record['placeholderReleaseRetries'] = retries
        if not released.GetError().Success():
            error_text = 'Could not release the app pool placeholder: ' + str(released.GetError())
            record.update(status='FAILED', error=error_text)
            path.write_text(json.dumps(record, indent=2) + '\n')
            raise RuntimeError(error_text)
        record['placeholderReleaseResult'] = released.GetValueAsSigned(-1)
        # After an interrupted attempt, -1 means that attempt already freed it;
        # the range checks below still reject a misplaced pool.
        if record['placeholderReleaseResult'] < 0 and not retries:
            raise RuntimeError('The app has no pool placeholder to release.')
    error = lldb.SBError()
    rx = process.AllocateMemory(pool_bytes, lldb.ePermissionsReadable | lldb.ePermissionsExecutable, error)
    if error.Fail():
        record.update(status='FAILED', error=str(error))
        path.write_text(json.dumps(record, indent=2) + '\n')
        raise RuntimeError(str(error))
    ready_attempted = False

    def write(address, data):
        error = lldb.SBError()
        count = process.WriteMemory(address, data, error)
        if error.Fail() or count != len(data):
            raise RuntimeError('Debugger memory write failed or was short: ' + str(error))

    try:
        # Check the whole allocation before zeroing it or publishing a pointer.
        end = rx + pool_bytes
        if rx <= 0 or rx % 16384 or end > (1 << 64):
            raise RuntimeError('Debugger returned an invalid or unaligned pool range.')
        if wine_mode:
            if rx < 0x119000000:
                raise RuntimeError('Wine pool is below the supported FEX address floor.')
            if rx < 0x8000000000 and end > 0x7000000000:
                raise RuntimeError('Wine pool overlaps the guest image address band.')
            if rx < 0x148000000 and end > 0x140000000:
                raise RuntimeError('Wine pool overlaps the reserved executable window.')
        record.update(rxAddress=hex(rx), rangeValidatedBeforeZeroing=True,
                      phase='primingExecutablePages', primedBytes=0)
        save_progress()
        if prime:
            priming_started = time.monotonic()
            transmitted = 0
            for offset, payload in priming_writes(pool_bytes, prime_mode):
                write(rx + offset, payload)
                transmitted += len(payload)
                covered = min(pool_bytes, offset + (16384 if prime_mode == 'page-touch' else len(payload)))
                record['primedBytes'] = covered
                record['debuggerPayloadBytes'] = transmitted
                if covered % (16 * 1024 * 1024) == 0 or covered == pool_bytes:
                    save_progress()
            record['primingElapsedSeconds'] = time.monotonic() - priming_started
        write(controls[0], struct.pack('<Q', rx))
        write(controls[1], struct.pack('<Q', pool_bytes))
        ready_attempted = True
        write(controls[2], struct.pack('<i', 1))
        record.update(status='PREPARED_NOT_EXECUTED', phase='readyToDetach')
        save_progress()
        print('Compiled alias probe prepared; resume to run the app. RX remains owned by debugger.')
        return rx
    except Exception as exc:
        # A failed/partial ready write or report write must not leave a live
        # ready flag pointing into freed memory. Keep the allocation if the
        # debugger cannot revoke publication; do not resume such a failed run.
        can_release = True
        if ready_attempted:
            try:
                write(controls[2], struct.pack('<i', 0))
            except Exception as rollback_error:
                can_release = False
                record['rollbackError'] = str(rollback_error)
        if can_release:
            release_error = process.DeallocateMemory(rx)
            record['allocationReleased'] = release_error.Success()
            if release_error.Fail():
                record['rollbackError'] = str(release_error)
        else:
            record['allocationReleased'] = False
        record.update(status='FAILED', error=str(exc))
        path.write_text(json.dumps(record, indent=2) + '\n')
        raise


def prepare_pool_qualification(debugger, destination, pool_bytes, prime_mode):
    """Only the explicit original native fixture; kill it on failed prep."""
    try:
        return prepare_compiled(debugger, destination, prime=True,
                                pool_bytes=pool_bytes, wait_seconds=120,
                                prime_mode=prime_mode, native_pool=True)
    except Exception:
        process = debugger.GetSelectedTarget().GetProcess()
        # Our selected target is the dedicated fixture bundle. Prevent a
        # partially published/primed pool from being resumed on debugger exit.
        if process.IsValid():
            process.Kill()
        raise


def run_alias(debugger, rx, destination):
    target = debugger.GetSelectedTarget()
    process = target.GetProcess()
    if process.GetState() != lldb.eStateStopped:
        raise RuntimeError('Our test process must be stopped before evaluation.')
    options = lldb.SBExpressionOptions()
    options.SetLanguage(lldb.eLanguageTypeC)
    options.SetTimeoutInMicroSeconds(10_000_000)
    options.SetIgnoreBreakpoints(True)
    if not target.GetTriple().startswith('arm64'):
        raise RuntimeError('This SDK ABI check is specific to arm64 iPhone.')
    # LLDB 16.1 cannot locate C SDK headers for this iOS 27 remote target.
    # These are public declarations/constants checked against iPhoneOS18.1
    # mach/vm_map.h, arm/vm_types.h, vm_prot.h and OSCacheControl.h.
    # No unsupported/private system function is declared here.
    options.SetPrefix('''
        typedef unsigned int uint32_t;
        typedef unsigned long vm_address_t;
        typedef unsigned long vm_size_t;
        typedef int vm_prot_t;
        typedef int kern_return_t;
        extern unsigned int mach_task_self_;
        extern int vm_remap(unsigned int, unsigned long *, unsigned long,
            unsigned long, int, unsigned int, unsigned long, int,
            int *, int *, unsigned int);
        extern int vm_protect(unsigned int, unsigned long, unsigned long,
                              int, int);
        extern int vm_deallocate(unsigned int, unsigned long, unsigned long);
        extern void sys_icache_invalidate(void *, unsigned long);
        #define mach_task_self() mach_task_self_
        #define VM_FLAGS_ANYWHERE 1
        #define VM_INHERIT_NONE 2
        #define VM_PROT_READ 1
        #define VM_PROT_WRITE 2
        #define KERN_SUCCESS 0
        #define FALSE 0
    ''')
    # This body runs inside the app. LLDB does not write the generated 42/43
    # instructions for this test; the process writes its own RW alias.
    expression = '''({
        vm_address_t rx = (vm_address_t)RX_ADDRESS;
        vm_address_t rw = 0;
        vm_prot_t current = 0, maximum = 0;
        long answer = -1;
        kern_return_t kr = vm_remap(mach_task_self(), &rw, 16384, 0,
            VM_FLAGS_ANYWHERE, mach_task_self(), rx, FALSE,
            &current, &maximum, VM_INHERIT_NONE);
        if (kr != KERN_SUCCESS) answer = -1000 - kr;
        else {
            kr = vm_protect(mach_task_self(), rw, 16384, FALSE,
                            VM_PROT_READ | VM_PROT_WRITE);
            if (kr != KERN_SUCCESS) answer = -2000 - kr;
            else {
                volatile uint32_t *code = (volatile uint32_t *)rw;
                code[0] = 0x52800540U; code[1] = 0xd65f03c0U;
                sys_icache_invalidate((void *)rw, 8);
                sys_icache_invalidate((void *)rx, 8);
                if (*(volatile uint32_t *)rx != code[0]) answer = -3001;
                else {
                    int first = ((int (*)(void))rx)();
                    if (first != 42) answer = -3002;
                    else {
                        code[0] = 0x52800560U;
                        sys_icache_invalidate((void *)rw, 8);
                        sys_icache_invalidate((void *)rx, 8);
                        int second = ((int (*)(void))rx)();
                        answer = second == 43 ? 4243 : -3003;
                    }
                }
            }
            if (vm_deallocate(mach_task_self(), rw, 16384) != KERN_SUCCESS)
                answer = -4001;
        }
        answer;
    })'''.replace('RX_ADDRESS', hex(rx))
    record = {
        'scope': 'Physical iPhone, public LLDB RX allocation; app-side RW alias/write/rewrite through expression evaluation',
        'status': 'RUNNING', 'debuggerAttached': True,
        'method': 'SBProcess.AllocateMemory RX; vm_remap; vm_protect RW alias; app writes/executes 42 then rewrites/executes 43; releases alias',
        'limitations': 'Debugger-assisted native permission experiment only; no FEX/Wine/GTA, standalone behavior or large code cache tested'
    }
    path = Path(destination)
    path.write_text(json.dumps(record, indent=2) + '\n')
    value = target.EvaluateExpression(expression, options)
    passed = value.GetError().Success() and value.GetValueAsSigned(-1) == 4243
    record.update(status='PASS' if passed else 'FAILED',
                  evaluationSucceeded=value.GetError().Success(),
                  actualResult=value.GetValue(), error=str(value.GetError()),
                  observedReturns=[42, 43] if passed else [])
    path.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2))

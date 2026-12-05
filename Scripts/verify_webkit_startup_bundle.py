#!/usr/bin/env python3
"""Collect independent startup failures in one source-frozen batch.

Keeps every failed group and runs the remaining groups. This small Mac uses
one worker to bound memory; the report distinguishes component checks from
the original game, device presentation and frame-rate qualification.
"""
import argparse,hashlib,json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualified',type=Path,required=True)
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--game-inputs',type=Path,default=ROOT/'Reports/local/gta-hybrid-20261005/inputs-full-static-closure/root')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--metal-host',type=Path,help='Current sanitizer-built native Metal host instead of sealed baseline host')
    parser.add_argument('--render-snapshot-reference',type=Path,help='Current pinned-ABI native graph result')
    parser.add_argument('--metal-surface-host',type=Path,help='Current sanitizer-built offscreen Metal surface declaration fixture')
    parser.add_argument('--metal-string-host',type=Path,help='Current host with independent Foundation string reference')
    parser.add_argument('--file-info-host',type=Path,help='Current sanitizer-built NT file host')
    parser.add_argument('--file-info-root',type=Path,help='Owned sample.bin and large.bin directory for original file-information/read exports')
    parser.add_argument('--bit-mutation-reference',type=Path,default=ROOT/'Reports/local/webkit-translator-20261014/adaptive-graphs-v1/memory-bit-mutation-v1/reference.json')
    parser.add_argument('--packed-int-float-reference',type=Path,default=ROOT/'Reports/local/webkit-translator-20261014/adaptive-graphs-v1/packed-int-float-v1/reference.json')
    parser.add_argument('--packed-narrow-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-narrow-20261018/reference.json')
    parser.add_argument('--pop-flags-reference',type=Path,default=ROOT/'Reports/local/webkit-pop-flags-20261018/reference.json')
    parser.add_argument('--packed-float-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/reference-v1/reference.json')
    parser.add_argument('--packed-divide-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-divide-20261016/reference-v1/reference.json')
    parser.add_argument('--display-config-layout',type=Path,default=ROOT/'Reports/local/webkit-display-config-20261016/layout.json')
    parser.add_argument('--display-source-layout',type=Path,default=ROOT/'Reports/local/webkit-display-source-name-20261016/layout.json')
    parser.add_argument('--display-mode-layout',type=Path,default=ROOT/'Reports/local/webkit-display-mode-20261016/layout.json')
    parser.add_argument('--nonclient-metrics-layout',type=Path,default=ROOT/'Reports/local/webkit-nonclient-metrics-20261016/layout.json')
    parser.add_argument('--byte-shift-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/byte-shift-reference-v1/reference.json')
    parser.add_argument('--movs-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/movs-reference-v1/reference.json')
    parser.add_argument('--comis-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/comis-reference-v1/reference.json')
    parser.add_argument('--eager-flags-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/eager-flags-baseline.js')
    parser.add_argument('--packed-double-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/packed-double-reference-v1/reference.json')
    parser.add_argument('--packed-sqrt-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/packed-sqrt-reference-v1/reference.json')
    parser.add_argument('--rsqrt-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/rsqrt-reference-v1/reference.json')
    parser.add_argument('--rcp-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/rcp-reference-v1/reference.json')
    parser.add_argument('--mxcsr-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/mxcsr-reference-v1/reference.json')
    parser.add_argument('--float-control-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/float-control-reference-v1/reference.json')
    parser.add_argument('--context-reference',type=Path,default=ROOT/'Reports/local/webkit-packed-float-20261015/context-reference-v1/reference.json')
    parser.add_argument('--check-deferred-flags',action='store_true',help='Include the retained experimental arithmetic-flag comparison')
    parser.add_argument('--retry-failed',type=Path,help='Reuse unchanged passed groups; rerun only failures')
    args=parser.parse_args();q=args.qualified.resolve();inputs=args.inputs.resolve();out=args.output.resolve()
    metal_host=args.metal_host.resolve() if args.metal_host else q/'metal-host'
    render_reference=args.render_snapshot_reference.resolve() if args.render_snapshot_reference else q/'render-snapshots-result.json'
    if out.exists():raise RuntimeError('Fresh combined result directory required')
    out.mkdir(parents=True)
    node=lambda name,*a:['node',str(ROOT/'Tests'/name),*[str(p) for p in a]]
    suites=[('cpu-windows-regression',node('WebKitX64WasmTests.js',q/'native-vectors.json',q),240),
        ('real-child-processes',node('WebKitChildProcessTests.js',inputs/'child-fixture-v1'),60),
        ('private-image-protection',node('WebKitImageProtectionTests.js',inputs/'image-protection-fixture-v1'),60),
        ('original-winsock-resolver',node('WebKitWinsockTests.js',args.game_inputs.resolve()),60),
        ('original-semaphore-lifecycle',node('WebKitSemaphoreTests.js',inputs/'semaphore-fixture-v1'),60),
        ('original-mutant-lifecycle',node('WebKitMutantTests.js'),60),
        ('original-object-directories',node('WebKitObjectDirectoryTests.js'),60),
        ('original-ios-metal-display',node('WebKitMetalDisplayTests.js',q),60),
        ('original-display-configuration',node('WebKitDisplayConfigTests.js',args.display_config_layout.resolve()),60),
        ('original-display-source-name',node('WebKitDisplaySourceNameTests.js',args.display_source_layout.resolve()),60),
        ('original-display-mode-settings',node('WebKitDisplayModeTests.js',args.display_mode_layout.resolve()),60),
        ('original-monitor-selection',node('WebKitMonitorTests.js'),60),
        ('original-com-thread-detach',node('WebKitThreadCOMTests.js'),60),
        ('original-nonclient-metrics',node('WebKitNonClientMetricsTests.js',args.nonclient_metrics_layout.resolve()),60),
        ('original-logical-font-objects',node('WebKitFontObjectTests.js'),60),
        ('original-adjusted-window-rects',node('WebKitWindowRectTests.js'),60),
        ('original-user-atom-names',node('WebKitAtomNameTests.js'),60),
        ('original-unavailable-window-focus',node('WebKitWindowFocusUnavailableTests.js'),60),
        ('original-execution-state-advisory',node('WebKitExecutionStateTests.js'),60),
        ('original-cursor-info-fallback',node('WebKitCursorInfoTests.js'),60),
        ('scalar-compare-subnormals',node('WebKitCompareDenormalTests.js'),60),
        ('original-certificate-fallback',node('WebKitCertificateBackendTests.js',args.game_inputs.resolve(),inputs/'child-fixture-v1'),60),
        ('original-opengl-lifecycle',node('WebKitOpenGLLifecycleTests.js',args.game_inputs.resolve(),inputs/'opengl-lifecycle-fixture-v1'),60),
        ('owned-display-contexts',node('WebKitDisplayTests.js',args.game_inputs.resolve(),inputs/'display-fixture-v10',inputs/'native-file-host-v2'),60),
        ('original-shared-atoms',node('WebKitAtomTests.js',inputs/'atom-fixture-v1'),60),
        ('real-named-pipes',node('WebKitPipeTests.js'),60),
        ('instruction-cache',node('WebKitInstructionCacheTests.js'),60),
        ('bounded-instruction-fetch',node('WebKitInstructionFetchTests.js'),60),
        ('bounded-translation-cache',['node','--expose-gc',str(ROOT/'Tests/WebKitTranslationCacheTests.js')],60),
        ('prefetch-hints',node('WebKitPrefetchTests.js'),60),
        ('process-snapshots-sections',node('WebKitProcessSnapshotTests.js'),60),
        ('teb-unicode-files',node('WebKitTEBUnicodeTests.js'),60),('process-paths',node('WebKitProcessPathsTests.js'),60),
        ('startup-flags',node('WebKitStartupFlagsTests.js'),60),('bootstrap-events',node('WebKitBootstrapEventTests.js'),60),
        ('large-images',node('WebKitLargeImageAdmissionTests.js'),60),('module-admission',node('WebKitModuleAdmissionTests.js'),60),
        ('image-rounding',node('WebKitImageRoundingTests.js'),60),('user-services',node('WebKitWindowsUserTests.js'),60),
        ('user-thread-cleanup',node('WebKitUserThreadLifecycleTests.js'),60),
        ('native-return-reference',node('WebKitReturnTests.js',inputs/'return-reference.json'),60),
        ('native-memory-bit-reference',node('WebKitMemoryBitTests.js',inputs/'memory-bit-reference.json'),60),
        ('native-memory-bit-mutations',node('WebKitMemoryBitMutationTests.js',args.bit_mutation_reference.resolve()),60),
        ('native-packed-integer-float',node('WebKitPackedIntegerFloatTests.js',args.packed_int_float_reference.resolve()),60),
        ('native-packed-double-narrowing',node('WebKitPackedNarrowTests.js',args.packed_narrow_reference.resolve()),60),
        ('native-user-mode-pop-flags',node('WebKitPopFlagsTests.js',args.pop_flags_reference.resolve()),60),
        ('monotonic-virtual-timestamp',node('WebKitTimestampTests.js',inputs/'child-fixture-v1'),60),
        ('original-empty-input-queries',node('WebKitEmptyInputQueriesTests.js'),60),
        ('original-double-click-time',node('WebKitDoubleClickTimeTests.js'),60),
        ('original-raw-input-registration',node('WebKitRawInputRegistrationTests.js'),60),
        ('original-keyboard-queries',node('WebKitKeyboardQueriesTests.js'),60),
        ('original-key-names',node('WebKitKeyNameTests.js'),60),
        ('original-ui-language',node('WebKitUILanguageTests.js',inputs/'child-fixture-v1'),60),
        ('native-packed-float-product-select',node('WebKitPackedFloatTests.js',args.packed_float_reference.resolve()),60),
        ('native-masked-multiply32',node('WebKitMultiply32Tests.js'),60),
        ('native-masked-arithmetic32',node('WebKitArithmetic32Tests.js'),90),
        ('native-vector-float-comparisons',node('WebKitVectorCompareTests.js'),90),
        ('native-x87-exact-transfers',node('WebKitX87TransferTests.js'),90),
        ('native-packed-float-divide',node('WebKitPackedDivideTests.js',args.packed_divide_reference.resolve()),60),
        ('native-packed-byte-shifts',node('WebKitByteShiftTests.js',args.byte_shift_reference.resolve()),60),
        ('native-repeated-memory-copy',node('WebKitMovsTests.js',args.movs_reference.resolve()),60),
        ('native-signaling-float-compare',node('WebKitComisTests.js',args.comis_reference.resolve()),60),
        ('native-packed-double-conversions',node('WebKitPackedDoubleTests.js',args.packed_double_reference.resolve()),60),
        ('native-packed-square-roots',node('WebKitPackedSqrtTests.js',args.packed_sqrt_reference.resolve()),60),
        ('native-reciprocal-square-roots',node('WebKitReciprocalSqrtTests.js',args.rsqrt_reference.resolve()),60),
        ('native-reciprocals',node('WebKitReciprocalTests.js',args.rcp_reference.resolve()),60),
        ('native-mxcsr-controls',node('WebKitMXCSRTests.js',args.mxcsr_reference.resolve()),90),
        ('native-scalar-flush-controls',node('WebKitFloatControlTests.js',args.float_control_reference.resolve()),60),
        ('native-context-capture',node('WebKitContextCaptureTests.js',args.context_reference.resolve(),inputs/'child-fixture-v1'),60),
        ('native-lea-reference',node('WebKitLeaTests.js',inputs/'lea-reference.json'),60),
        ('native-float-reference',node('WebKitFloatWidthTests.js',inputs/'float-reference-v2.json'),60),
        ('native-sqrt-reference',node('WebKitSqrtTests.js',inputs/'float-reference-v2.json'),60),
        ('native-stos-reference',node('WebKitStosTests.js',inputs/'stos-reference.json'),60),
        ('native-scas-reference',node('WebKitScasTests.js',inputs/'scas-reference-v1/reference.json'),60),
        ('native-push-immediate-reference',node('WebKitPushImmediateTests.js',inputs/'push-immediate-reference-v1/reference.json'),60),
        ('memory-lookup-permissions',node('WebKitMemoryLookupTests.js'),60),
        ('original-shared-windows-clock',node('WebKitSharedClockTests.js',inputs/'child-fixture-v1'),60),
        ('original-system-cpu-information',node('WebKitSystemInfoTests.js',inputs/'child-fixture-v1'),60),
        ('original-system-memory-status',node('WebKitMemoryStatusTests.js',inputs/'child-fixture-v1'),60),
        ('consistent-virtual-cpu-profile',node('WebKitCPUProfileTests.js',inputs/'child-fixture-v1'),60),
        ('original-processor-architecture-queries',node('WebKitArchitectureQueryTests.js',inputs/'child-fixture-v1'),60),
        ('original-wine-debug-output',node('WebKitDebugOutputTests.js',inputs/'child-fixture-v1'),60),
        ('original-context-continuation',node('WebKitContinueContextTests.js',inputs/'child-fixture-v1'),60),
        ('exited-launcher-backing',node('WebKitProcessRetirementTests.js',inputs/'child-fixture-v1'),60),
        ('resident-cpu-context',node('WebKitResidentContextTests.js',inputs/'child-fixture-v1'),60),
        ('resident-worker-context',node('WebKitWorkerResidentContextTests.js',inputs/'child-fixture-v1'),60),
        ('original-open-thread-handles',node('WebKitOpenThreadTests.js',inputs/'child-fixture-v1'),60),
        ('thread-creation-failure-state',node('WebKitThreadFailureTests.js',inputs/'child-fixture-v1'),60),
        ('retired-thread-slot-reuse',node('WebKitThreadReuseTests.js',inputs/'child-fixture-v1'),60),
        ('real-nt-thread-capacity',node('WebKitThreadCapacityTests.js',inputs/'child-fixture-v1'),60),
        ('real-nt-handle-budget',node('WebKitHandleBudgetTests.js',inputs/'child-fixture-v1'),60),
        ('windows-handle-interoperability',node('WebKitHandleInteropTests.js',inputs/'child-fixture-v1'),60),
        ('original-absent-console',node('WebKitAbsentConsoleTests.js',inputs/'child-fixture-v1'),60),
        ('original-unavailable-hook-errors',node('WebKitHookUnavailableTests.js'),60),
        ('pinned-service-catalog',node('WebKitServiceCatalogTests.js'),60),
        ('linked-executable-graphs',node('WebKitGraphTests.js'),60),
        ('changing-hot-graph-phases',node('WebKitGraphPhaseTests.js'),60),
        ('retired-linked-graphs',['node','--expose-gc',str(ROOT/'Tests/WebKitGraphRetirementTests.js')],60),
        ('observed-game-allocation',node('WebKitGameAllocationTests.js'),60),
        ('memory-ownership-diagnostics',node('WebKitMemoryDiagnosticsTests.js'),60),
        ('execution-allocation-lifetime',['node','--expose-gc',str(ROOT/'Tests/WebKitExecutionAllocationTests.js')],60),
        ('instruction-mapping-revalidation',node('WebKitMappingRevalidationTests.js'),60),
        ('runner-mapping-reuse',node('WebKitMappingReuseRunnerTests.js'),60),
        ('startup-failure-observation',node('WebKitStartupObservationTests.js'),60),
        ('compiler-scratch-lifetime',['node','--expose-gc',str(ROOT/'Tests/WebKitCompilerLifetimeTests.js')],60),
        ('owned-image-source-retirement',node('WebKitImageSourceReleaseTests.js',inputs/'child-fixture-v1'),60),
        ('render-command-abi',node('WebKitRenderSnapshotTests.js',render_reference),60),
        # Full 32 MiB snapshots and native GPU readback can exceed one minute
        # on this 2-core Mac. This is a host diagnostic deadline; the actual
        # iPhone startup acceptance target remains independently 60 seconds.
        ('native-metal-buffer-coherence',node('WebKitMetalBufferHostTests.js',metal_host,out/'native-metal-buffer-detail.json'),180),
        ('native-shader-ownership',node('WebKitShaderHostTests.js',q/'shader-host',out/'native-shader-detail.json'),60)]
    if args.check_deferred_flags:suites.append(('deferred-arithmetic-flags',node('WebKitDeferredFlagsTests.js',args.eager_flags_reference.resolve()),60))
    if args.metal_string_host:suites.append(('original-metal-device-name',node('WebKitMetalStringTests.js',q,args.metal_string_host.resolve(),out/'native-metal-string-detail.json'),90))
    if args.metal_host:suites.append(('native-metal-capacity',node('WebKitMetalCapacityTests.js',args.metal_host.resolve(),out/'native-metal-capacity-detail.json'),90))
    if args.metal_surface_host:suites.append(('original-metal-surfaces',node('WebKitMetalSurfaceTests.js',q,args.metal_surface_host.resolve(),out/'native-metal-surface-detail.json'),90))
    if bool(args.file_info_host)!=bool(args.file_info_root):raise RuntimeError('File information host and owned fixture required together')
    if args.file_info_host:
        suites.append(('original-file-information',node('WebKitFileInformationTests.js',args.file_info_host.resolve(),args.file_info_root.resolve(),out/'native-file-information-detail.json'),90))
        suites.append(('original-directory-enumeration',node('WebKitDirectoryTests.js',args.file_info_host.resolve(),out/'native-directory-detail.json'),90))
    files=list((ROOT/'PCGameRuntime/WebKitGuestEngine').glob('*.js'))
    files += [ROOT/'Tests'/Path(next(arg for arg in cmd[1:] if arg.endswith('.js'))).name for _,cmd,_ in suites]
    files += [ROOT/'Scripts/verify_webkit_startup_bundle.py',ROOT/'Tests/Fixtures/WebKitWineChildProcess.c',ROOT/'Tests/Fixtures/WebKitWineImageProtection.c',ROOT/'Tests/Fixtures/WebKitWineSemaphores.c',ROOT/'Tests/Fixtures/WebKitWineOpenGLLifecycle.c',ROOT/'Tests/Fixtures/WebKitWineDisplay.c',ROOT/'Tests/WebKitReturnNativeOracle.c',ROOT/'Tests/WebKitMemoryBitNativeOracle.c',ROOT/'Tests/WebKitLeaNativeOracle.c']
    # The main CPU suite imports this numerical/fault fixture separately.
    # Seal that dependency as well as its top-level test entry point.
    files.append(ROOT/'Tests/WebKitScalarFloatTests.js')
    files += [ROOT/'Scripts/audit_webkit_service_catalog.js',ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/win32syscalls.h',ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/hook.c',ROOT/'ThirdParty/build/wine-interpreter-x64-src/include/winerror.h']
    files.append(ROOT/'Tests/Fixtures/WebKitWineAtoms.c')
    files += [ROOT/'Tests/WebKitAtomNameNativeOracle.c',
              ROOT/'Reports/local/webkit-atom-name-20261017/original-atom-functions.inc',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/class.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/input.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/include/kbd.h',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/user32/user32.spec',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/server/atom.c']
    files += [ROOT/'Tests/WebKitExecutionStateNativeOracle.c',
              ROOT/'Reports/local/webkit-execution-state-20261017/make-reference.py',
              ROOT/'Reports/local/webkit-execution-state-20261017/original-execution-state.inc',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/unix/system.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/kernel32/powermgnt.c']
    files += [ROOT/'Tests/WebKitCursorInfoNativeOracle.c',
              ROOT/'Reports/local/webkit-cursor-info-20261017/make-reference.py',
              ROOT/'Reports/local/webkit-cursor-info-20261017/original-cursor-info.inc']
    files.append(ROOT/'Tests/WebKitScasNativeOracle.c')
    files.append(ROOT/'Tests/WebKitPushImmediateNativeOracle.c')
    files.append(ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/unix/env.c')
    files.append(ROOT/'Tests/WebKitMemoryBitMutationNativeOracle.c')
    files.append(ROOT/'Tests/WebKitPackedIntegerFloatNativeOracle.c')
    files.append(ROOT/'Tests/WebKitPackedNarrowNativeOracle.c')
    files.append(ROOT/'Tests/WebKitPopFlagsNativeOracle.c')
    files.append(ROOT/'Tests/WebKitPackedFloatNativeOracle.c')
    files.append(ROOT/'Tests/WebKitPackedDivideNativeOracle.c')
    files += [ROOT/'Reports/local/webkit-display-config-20261016/layout.c',
              ROOT/'Reports/local/webkit-display-source-name-20261016/layout.c',
              ROOT/'Reports/local/webkit-display-mode-20261016/layout.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/include/wingdi.h',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/include/d3dkmdt.h']
    files.append(ROOT/'Tests/WebKitByteShiftNativeOracle.c')
    files.append(ROOT/'Tests/WebKitMovsNativeOracle.c')
    files.append(ROOT/'Tests/WebKitComisNativeOracle.c')
    files.append(ROOT/'Tests/WebKitPackedDoubleNativeOracle.c')
    files.append(ROOT/'Tests/WebKitPackedSqrtNativeOracle.c')
    files.append(ROOT/'Tests/WebKitReciprocalSqrtNativeOracle.c')
    files.append(ROOT/'Tests/WebKitReciprocalNativeOracle.c')
    files += [ROOT/'Tests/WebKitMXCSRNativeOracle.c',ROOT/'Tests/WebKitFloatControlNativeOracle.c',ROOT/'Tests/WebKitScalarFloatNativeOracle.c']
    files.append(ROOT/'Tests/WebKitContextNativeOracle.c')
    files.append(ROOT/'Tests/WebKitCompareDenormalNativeOracle.c')
    files.append(ROOT/'Tests/WebKitMultiply32NativeOracle.c')
    files.append(ROOT/'Tests/WebKitArithmetic32NativeOracle.c')
    files.append(ROOT/'Tests/WebKitVectorCompareNativeOracle.c')
    files.append(ROOT/'Tests/WebKitX87TransferNativeOracle.c')
    files += [ROOT/'ThirdParty/build/wine-interpreter-x64-src/server/mutex.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/server/directory.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/server/object.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/kernelbase/sync.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/server/thread.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/unix/sync.c']
    files += [ROOT/'ThirdParty/downloads/madeira/research/dxmt/src/winemetal'/name for name in
              ['winemetal.h','winemetal_thunks.h','winemetal_thunks.c','unix/winemetal_unix.c']]
    files += [ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/dce.c',ROOT/'ThirdParty/build/wine-interpreter-x64-src/include/winuser.h']
    files += [ROOT/'Reports/local/webkit-nonclient-metrics-20261016/layout.c',
              ROOT/'Reports/local/webkit-window-rect-20261017/reference.c',
              ROOT/'Reports/local/webkit-window-rect-20261017/original-function.c',
              ROOT/'Reports/local/webkit-nonclient-metrics-20261016/font-layout.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/font.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/driver.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/gdi32/text.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/gdiobj.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/user32/sysparams.c']
    files += [ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/dib.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/bitmap.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/gdi32/objects.c']
    files += [ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/window.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/defwnd.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/user32/win.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/user32/winproc.c',
              ROOT/'ThirdParty/build/wine-interpreter-x64-src/server/window.c']
    files += [ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/ntsyscalls.h',ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/unix/thread.c',ROOT/'ThirdParty/build/wine-interpreter-x64-src/server/thread.c']
    files += [ROOT/'ThirdParty/build/wine-interpreter-x64-src/include/ddk/wdm.h',ROOT/'ThirdParty/build/wine-interpreter-x64-src/server/fd.c']
    files += [ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/unix/system.c',ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/process.c',ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/kernelbase/process.c',ROOT/'ThirdParty/build/wine-interpreter-x64-src/include/winnt.h']
    files += [ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/unix/debug.c',ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/unixlib.h']
    files += [ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/unix/signal_x86_64.c',ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/unix/server.c',ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/signal_x86_64.c',ROOT/'ThirdParty/build/wine-interpreter-x64-src/include/winternl.h']
    sources={str(p.relative_to(ROOT)):sha(p) for p in files}
    if args.file_info_host:
        for name in ['PCGameRuntime/WebKitGuestEngine/NTFileHost.swift','PCGameRuntime/WebKitGuestEngine/GameFileService.swift',
                     'Tests/WebKitNTFileHostTool.swift','Tests/WebKitNTFileHostTests.swift']:
            sources[name]=sha(ROOT/name)
    artifacts={str(p.relative_to(ROOT)):sha(p) for p in [inputs/'native-file-host-v2',ROOT/'ThirdParty/build/wine-interpreter-x64-src/include/ntgdi.h',args.game_inputs/'windows/system32/ws2_32.dll',args.game_inputs/'windows/system32/ucrtbase.dll',inputs/'display-fixture-v6/display.exe',inputs/'opengl-lifecycle-fixture-v1/opengl-lifecycle.exe',inputs/'semaphore-fixture-v1/semaphores.exe',inputs/'child-fixture-v1/child-main.exe',inputs/'image-protection-fixture-v1/image-protection.exe',inputs/'return-reference.json',inputs/'memory-bit-reference.json',
        inputs/'float-reference-v2.json',inputs/'stos-reference.json',inputs/'lea-reference.json',q/'native-vectors.json',q/'metal-host',q/'shader-host',q/'render-snapshots-result.json']}
    for artifact in [ROOT/'Reports/local/webkit-compare-denormal-20261017/reference.json',ROOT/'Reports/local/webkit-compare-denormal-20261017/reference']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [ROOT/'Reports/local/webkit-multiply32-20261017/reference.json',ROOT/'Reports/local/webkit-multiply32-20261017/reference']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [ROOT/'Reports/local/webkit-arithmetic32-20261017/reference.json',ROOT/'Reports/local/webkit-arithmetic32-20261017/reference']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [ROOT/'Reports/local/webkit-vector-compare-20261017/reference.json',ROOT/'Reports/local/webkit-vector-compare-20261017/reference']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [ROOT/'Reports/local/webkit-x87-transfer-20261018/reference.json',ROOT/'Reports/local/webkit-x87-transfer-20261018/reference']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    if args.metal_host or args.metal_string_host:
        artifacts[str(render_reference.relative_to(ROOT))]=sha(render_reference)
        for source in ['PCGameRuntime/WebKitGuestEngine/MetalHost.m','RuntimeDeviceProbe/JitFreeMetalBridge.c',
                       'RuntimeDeviceProbe/JitFreeMetalBridge.h','Tests/WebKitMetalPublicProvider.m',
                       'Tests/WebKitMetalStringOracle.m','Tests/WebKitMetalStringOracle.h']:
            sources[source]=sha(ROOT/source)
        for source in (ROOT/'RuntimeDeviceProbe').glob('JitFreeMetal*.inc'):
            sources[str(source.relative_to(ROOT))]=sha(source)
        sources['Tests/WebKitMetalCommands.inc']=sha(ROOT/'Tests/WebKitMetalCommands.inc')
        for source in ['Tests/WebKitRenderSnapshotTests.c','PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.c',
                       'PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.h']:
            sources[source]=sha(ROOT/source)
        for source in ['Tests/JitFreeMetalEncoderLabelTests.c',
                       'ThirdParty/downloads/madeira/research/dxmt/src/winemetal/winemetal_thunks.c',
                       'ThirdParty/downloads/madeira/research/dxmt/src/winemetal/unix/winemetal_unix.c']:
            sources[source]=sha(ROOT/source)
        sources['PCGameRuntime/WebKitGuestEngine/MetalHost.h']=sha(ROOT/'PCGameRuntime/WebKitGuestEngine/MetalHost.h')
        for artifact in [metal_host,*([args.metal_string_host.resolve()] if args.metal_string_host else [])]:
            artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    if args.metal_surface_host:
        sources['Tests/WebKitMetalSurfaceHostTool.m']=sha(ROOT/'Tests/WebKitMetalSurfaceHostTool.m')
        for source in ['RuntimeDeviceProbe/JitFreeMetalSurfaceProvider.m','RuntimeDeviceProbe/JitFreeMetalSurfaceProvider.h',
                       'RuntimeDeviceProbe/ExecutionProbe.h','Tests/WebKitX64HostService.swift',
                       'PCGameRuntime/App/HallowWebKitGameSession.swift','Scripts/configure_hallow_webkit.py',
                       'PCGameRuntime.xcodeproj/project.pbxproj']:
            sources[source]=sha(ROOT/source)
        artifacts[str(args.metal_surface_host.resolve().relative_to(ROOT))]=sha(args.metal_surface_host.resolve())
    if args.file_info_host:
        for artifact in [args.file_info_host.resolve(),args.file_info_root.resolve()/'sample.bin',args.file_info_root.resolve()/'large.bin']:
            artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process/ntdll.dll',ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/win32u/x86_64-windows/win32u.dll',ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/combase/x86_64-windows/combase.dll']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [ROOT/'Reports/local/webkit-atom-name-20261017/reference.json',
                     ROOT/'Reports/local/webkit-atom-name-20261017/reference',
                     ROOT/'Reports/local/webkit-execution-state-20261017/reference.json',
                     ROOT/'Reports/local/webkit-execution-state-20261017/reference',
                     ROOT/'Reports/local/webkit-cursor-info-20261017/reference.json',
                     ROOT/'Reports/local/webkit-cursor-info-20261017/reference']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    artifacts[str((inputs/'atom-fixture-v1/atoms.exe').relative_to(ROOT))]=sha(inputs/'atom-fixture-v1/atoms.exe')
    artifacts.pop(str((inputs/'display-fixture-v6/display.exe').relative_to(ROOT)))
    for artifact in [inputs/'display-fixture-v10/display.exe',inputs/'scas-reference-v1/reference.json',inputs/'scas-reference-v1/native-oracle',inputs/'push-immediate-reference-v1/reference.json',inputs/'push-immediate-reference-v1/native-oracle',ROOT/'ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/sysparams.c']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.bit_mutation_reference.resolve(),args.bit_mutation_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.packed_int_float_reference.resolve(),args.packed_int_float_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.packed_narrow_reference.resolve(),args.packed_narrow_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.pop_flags_reference.resolve(),args.pop_flags_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.packed_float_reference.resolve(),args.packed_float_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.packed_divide_reference.resolve(),args.packed_divide_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.display_config_layout.resolve(),args.display_config_layout.resolve().parent/'layout']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.display_source_layout.resolve(),args.display_source_layout.resolve().parent/'layout']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.display_mode_layout.resolve(),args.display_mode_layout.resolve().parent/'layout']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.nonclient_metrics_layout.resolve(),args.nonclient_metrics_layout.resolve().parent/'layout',
                     ROOT/'Reports/local/webkit-window-rect-20261017/reference.json',
                     ROOT/'Reports/local/webkit-window-rect-20261017/reference',
                     ROOT/'Reports/local/webkit-nonclient-metrics-20261016/font-layout.json',
                     ROOT/'Reports/local/webkit-nonclient-metrics-20261016/font-layout',
                     ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/gdi32/x86_64-windows/gdi32.dll',
                     ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/user32/x86_64-windows/user32.dll']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.byte_shift_reference.resolve(),args.byte_shift_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.movs_reference.resolve(),args.movs_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.comis_reference.resolve(),args.comis_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.packed_double_reference.resolve(),args.packed_double_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.packed_sqrt_reference.resolve(),args.packed_sqrt_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.rsqrt_reference.resolve(),args.rsqrt_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.rcp_reference.resolve(),args.rcp_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for reference in [args.mxcsr_reference.resolve(),args.float_control_reference.resolve()]:
        for artifact in [reference,reference.parent/'native-oracle']:
            artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    for artifact in [args.context_reference.resolve(),args.context_reference.resolve().parent/'native-oracle']:
        artifacts[str(artifact.relative_to(ROOT))]=sha(artifact)
    if args.check_deferred_flags:artifacts[str(args.eager_flags_reference.resolve().relative_to(ROOT))]=sha(args.eager_flags_reference.resolve())
    (out/'source-hashes.json').write_text(json.dumps(sources,indent=2)+'\n')
    report={'scope':'Source-frozen Windows startup and native bridge component batch','groups':[],'sources':sources,'artifacts':artifacts,
        'gameplayQualified':False,'fpsQualified':False,'physicalIPhoneTested':False,'fullDefectMatrixRerun':False}
    previous=None
    if args.retry_failed:
        previous=json.loads((args.retry_failed/'result.json').read_text())
        if previous.get('sourceChangedDuringTests') or previous.get('artifactsChangedDuringTests'):raise RuntimeError('Cannot reuse changing test inputs')
        delta=[n for n,h in previous['sources'].items() if sources.get(n)!=h]
        allowed={'Scripts/verify_webkit_startup_bundle.py'}|{str(Path(next(arg for arg in r['command'][1:] if arg.endswith('.js'))).relative_to(ROOT)) for r in previous['groups'] if not r['passed']}
        if any(n not in allowed for n in delta):raise RuntimeError('Implementation or passed test changed; a complete batch is required')
        if previous['artifacts']!=artifacts:raise RuntimeError('Reference or native host changed')
        report['previousBatch']=str(args.retry_failed);report['harnessDelta']=delta
    for name,cmd,timeout in suites:
        retained=next((r for r in previous['groups'] if r['name']==name and r['passed']),None) if previous else None
        if retained:
            if sha(args.retry_failed/(name+'.json'))!=retained['resultSHA256']:raise RuntimeError('Prior passed result changed')
            for suffix in ['.json','.stderr']:(out/(name+suffix)).write_bytes((args.retry_failed/(name+suffix)).read_bytes())
            entry=dict(retained);entry['reusedFrom']=str(args.retry_failed);report['groups'].append(entry)
            print(name,'REUSED PASS',entry.get('checks',0),flush=True);continue
        start=time.monotonic();entry={'name':name,'command':cmd,'passed':False}
        try:
            result=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True,timeout=timeout)
            stdout=result.stdout;stderr=result.stderr;entry['exitCode']=result.returncode
            if result.returncode==0:
                try:body=json.loads(stdout);entry['passed']=body.get('passed') is True;entry['checks']=body.get('checks',0)
                except json.JSONDecodeError:entry['error']='Expected a structured complete result'
        except subprocess.TimeoutExpired as error:
            stdout=error.stdout or '';stderr=error.stderr or '';entry['error']='Group exceeded its execution deadline'
        if isinstance(stdout,bytes):stdout=stdout.decode(errors='replace')
        if isinstance(stderr,bytes):stderr=stderr.decode(errors='replace')
        (out/(name+'.json')).write_text(stdout);(out/(name+'.stderr')).write_text(stderr)
        entry['elapsedSeconds']=time.monotonic()-start;entry['resultSHA256']=sha(out/(name+'.json'))
        if not entry['passed']:entry['failure']=stderr[-2500:]
        report['groups'].append(entry);report['failedGroups']=[r['name'] for r in report['groups'] if not r['passed']]
        (out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        print(name, 'PASS' if entry['passed'] else 'FAIL',entry.get('checks',0),flush=True)
    report['sourceChangedDuringTests']=[n for n,h in sources.items() if sha(ROOT/n)!=h]
    report['artifactsChangedDuringTests']=[n for n,h in artifacts.items() if sha(ROOT/n)!=h]
    report['failedGroups']=[r['name'] for r in report['groups'] if not r['passed']]
    report['passed']=not(report['failedGroups'] or report['sourceChangedDuringTests'] or report['artifactsChangedDuringTests'])
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n');return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())

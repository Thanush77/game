#!/usr/bin/env python3
"""Qualify only the interpreter/Wine-clock bridge in our existing iPhone app.

Explicit invocation drives the phone; never attaches LLDB or prepares a pool.
Use --mode arm-offline, unplug and manually launch, then --mode collect.
This diagnostic does not launch GTA or establish standalone game support.
"""
import argparse
import datetime
import hashlib
import json
import plistlib
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = 'local.PCGameRuntime'
REPORT = 'Documents/jit-free-wine-clock-check.json'
BUILD = ROOT/'Reports/local/jit-free-wine-20261003'


def qualify(report, previous_run=None, armed_at=None, require_tls=False, require_modules=False, require_memory=False, require_wine_core=False, require_wine_process=False, require_wine_files=False, require_wine_loader=False):
    if not isinstance(report, dict): return False
    checks = [report.get('scope') == 'PHYSICAL IPHONE TEST',
              isinstance(report.get('hardwareModel'), str) and report.get('hardwareModel','').startswith('iPhone'),
              isinstance(report.get('runID'), str) and bool(report.get('runID')),
              report.get('runID') != previous_run,
              report.get('debuggerState') == 0, report.get('passed') is True,
              report.get('status') in ('PASS — native Wine clock bridge only',
                                      'PASS — native Wine clock and static TLS bridge only',
                                      'PASS — native Wine clocks, static TLS and DLL workload only',
                                      'PASS — original interpreter clocks, TLS, DLL and memory workloads only',
                                      'PASS — interpreter components and real Wine NTDLL workloads only',
                                      'PASS — interpreter components and original Wine process workload only',
                                      'PASS — interpreter components and original Wine process/file/loader workloads only',
                                      'PASS — interpreter components and original Wine process/file workloads only'),
              report.get('adapterStatus') == 0, report.get('engineError') == 0, report.get('returned') is True,
              report.get('returnValue') == 0, report.get('counterCalls') == 2,
              report.get('systemTimeCalls') == 2, report.get('rejectedPointers') == 0,
              report.get('clockValuesValidated') is True,
              report.get('fixtureSHA256') == '8f7c897706c68ce346df02bfa82450cb428b68fcab30a56925214c597d450ed0',
              report.get('debuggerPreparationRequested') is False,
              report.get('networkRequested') is False,
              report.get('hostExecutableAllocationRequestedByBridge') is False,
              report.get('fullWineIntegrated') is False, report.get('direct3DIntegrated') is False,
              report.get('gtaVTested') is False]
    if require_tls:
        tls = report.get('staticTLS')
        if not isinstance(tls, dict): return False
        cases = tls.get('cases')
        if not isinstance(cases, list) or len(cases) != 3: return False
        checks += [tls.get('passed') is True,
                   tls.get('fixtureSHA256') == 'b34e1533acd883920ca5f89522cd1be6cdc5b5782335e4bad37fe4b58be34f61',
                   tls.get('fullWindowsThreadsIntegrated') is False, tls.get('gtaVTested') is False]
        for case, (base, slot, reason, relocated) in zip(cases, [(0x140000000,0,1,0), (0x150000000,17,1,5), (0x130000000,7,2,5)]):
            if not isinstance(case, dict): return False
            checks += [case.get('passed') is True, case.get('loadBase') == base,
                       case.get('slot') == slot, case.get('attachReason') == reason,
                       case.get('relocatedFields') == relocated, case.get('adapterStatus') == 0,
                       case.get('returned') is True, case.get('returnValue') == 0,
                       case.get('tlsValuesValidated') is True, case.get('clockValuesValidated') is True,
                       case.get('attachCallbacks') == 1, case.get('detachCallbacks') == 1,
                       case.get('counterCalls') == 2, case.get('systemTimeCalls') == 2]
    if require_modules:
        modules = report.get('moduleLinking')
        if not isinstance(modules, dict): return False
        cases = modules.get('cases')
        if not isinstance(cases, list) or len(cases) != 3: return False
        checks += [modules.get('passed') is True, modules.get('fullWindowsProcessesIntegrated') is False,
                   modules.get('direct3DIntegrated') is False, modules.get('gtaVTested') is False,
                   modules.get('fixtureSHA256') == {
                       'module-main.exe': '03e62f66e859d01a59691bfb1facc03c9b91d64d28fa2d43168d660f0b40c73e',
                       'forward.dll': '5bbac5644e8c512a419b1d15c67f9485e0fc7ddef37c744f123e76238844ba65',
                       'math.dll': 'c648fb0aa944787a7c2b05790789b41bdce3adba3cd64347bd0ee8e52e45adc5'}]
        for case, base in zip(cases, [0x140000000,0x150000000,0x130000000]):
            if not isinstance(case, dict): return False
            checks += [case.get('passed') is True, case.get('loadBase') == base,
                       case.get('adapterStatus') == 0, case.get('engineError') == 0, case.get('mappedModules') == 3,
                       case.get('moduleOrder') == ['math.dll','forward.dll','module-main.exe'],
                       case.get('dllAttachCalls') == 1, case.get('dllDetachCalls') == 1,
                       case.get('counterCalls') == 2, case.get('returned') is True,
                       case.get('returnValue') == 0, case.get('initializationValuesValidated') is True]
    if require_memory:
        memory = report.get('guestMemory')
        if not isinstance(memory,dict): return False
        cases = memory.get('cases')
        if not isinstance(cases,list) or len(cases)!=3: return False
        checks += [memory.get('passed') is True,
                   memory.get('fixtureSHA256') == 'f19746d7ce99e1e4bd80f3e906f26071dee79eeedaa075ecd5252056bc74c74e',
                   memory.get('hostExecutableAllocationRequested') is False,
                   memory.get('fullWindowsMemoryIntegrated') is False,
                   memory.get('direct3DIntegrated') is False,memory.get('gtaVTested') is False]
        for case,base in zip(cases,[0x140000000,0x150000000,0x130000000]):
            if not isinstance(case,dict): return False
            checks += [case.get('passed') is True,case.get('loadBase') == base,
                       case.get('adapterStatus') == 0,case.get('engineError') == 0,
                       case.get('returned') is True,case.get('returnValue') == 0,
                       case.get('mappedModules') == 1,case.get('memoryAPICalls') == 15,
                       case.get('allocations') == 1,case.get('releases') == 1,
                       case.get('instructionCacheFlushes') == 2,case.get('peakGuestReservedBytes') == 4096,
                       case.get('outstandingGuestReservedBytes') == 0,
                       case.get('guestFunctionValues') == [42,43],case.get('memoryValuesValidated') is True]
    if require_wine_core:
        core=report.get('wineCore')
        if not isinstance(core,dict): return False
        cases=core.get('cases')
        if not isinstance(cases,list) or len(cases)!=6: return False
        checks += [core.get('passed') is True, core.get('hostExecutableAllocationRequested') is False,
                   core.get('fullWindowsProcessesIntegrated') is False,core.get('direct3DIntegrated') is False,
                   core.get('gtaVTested') is False,core.get('fixtureSHA256')=={
                       'wine-core-main.exe':'faa90d62c314236454ccd141e53ead2f9e37bb550cd5f92ea137a51744379e38',
                       'nt-memory-main.exe':'6d32e41a765f7f55c483aa93c01eaaddd6d5423da8127766f12738189dbdfcda',
                       'ntdll.dll':'2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b'}]
        plans=[(name,base) for name in ('wine-core-main.exe','nt-memory-main.exe')
               for base in (0x140000000,0x150000000,0x170000000)]
        for case,(name,base) in zip(cases,plans):
            if not isinstance(case,dict): return False
            memory=name=='nt-memory-main.exe'; relocated=base==0x170000000
            checks += [case.get('passed') is True,case.get('workload')==name,case.get('mainLoadBase')==base,
                       case.get('wineLoadBase')==(0x200000000 if relocated else 0x170000000),
                       case.get('wineRelocatedFields')==(292 if relocated else 0),
                       case.get('adapterStatus')==0,case.get('engineError')==0,case.get('returned') is True,
                       case.get('returnValue')==0,case.get('failedModule')==0xffffffff,
                       case.get('dllAttachCalls')==1,case.get('dllDetachCalls')==1,
                       case.get('faultInstructionPointer')==0,case.get('faultAddress')==0,case.get('faultAccessType')==0,
                       case.get('outputsValidated') is True,case.get('ntSyscallCalls')==(7 if memory else 0),
                       case.get('ntUnimplementedCalls')==(1 if memory else 0),
                       case.get('lastNtSyscall')==(0xffff if memory else 0),
                       case.get('counterCalls')==(1 if memory else 0),case.get('systemTimeCalls')==(1 if memory else 0),
                       case.get('memoryAllocations')==(1 if memory else 0),case.get('memoryReleases')==(1 if memory else 0),
                       case.get('peakGuestReservedBytes')==(8192 if memory else 0),case.get('outstandingGuestReservedBytes')==0]
    if require_wine_process:
        process=report.get('wineProcess')
        if not isinstance(process,dict): return False
        cases=process.get('cases')
        if not isinstance(cases,list) or len(cases)!=3: return False
        checks += [process.get('passed') is True,process.get('unsupportedNTServicesRemain') is True,
                   process.get('fullWindowsProcessesIntegrated') is False,process.get('direct3DIntegrated') is False,
                   process.get('hostExecutableAllocationRequested') is False,process.get('gtaVTested') is False,
                   process.get('nlsSHA256')=={
                       'locale.nls':'868e5d3a3f115c2649706f566f9741aa3e2c6927c10b3f07d5e4c76b0e403115',
                       'sortdefault.nls':'2e58e6165d423c8764af40ebd30a9567e4ca710e230f93817e36df7bed3fd433',
                       'l_intl.nls':'ad190cb85aa387d3d92a9d97ff254e20bf982a2ea9c11c2cad651ba0f8d20584',
                       'c_1252.nls':'e2634ee32da7977d762d2d45be2053309ee718572a7d8bb0034180dc1b0b6b76',
                       'c_437.nls':'04d741575060dfcd57d8650f70e65db154944bae95e8dfbe058fadee639e21d0',
                       'c_20127.nls':'951a19ce0d3c785d12ea94cb28ce5c2c096d302e35b3fb3e8b35248a006435ba',
                       'normnfc.nls':'d89888aee9e19d046d3d13aa5d385b81e86655285ce04cb7d4e6cb27132b7c0a'},
                   process.get('fixtureSHA256')=={
                       'process-main.exe':'cb7f625faebcedbd04b1294d44bd80c9a18b27b602a788e490a137baaeb61d92',
                       'ntdll.dll':'2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',
                       'kernelbase.dll':'acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129',
                       'kernel32.dll':'9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5'}]
        for case,base in zip(cases,[0x140000000,0x150000000,0x174000000]):
            if not isinstance(case,dict): return False
            relocated=base==0x174000000
            checks += [case.get('passed') is True,case.get('mainLoadBase')==base,
                       case.get('moduleOrder')==['ntdll.dll','kernelbase.dll','kernel32.dll','process-main.exe'],
                       case.get('moduleBases')==[0x170000000,0x200000000 if relocated else 0x174000000,0x178000000,base],
                       case.get('moduleRelocatedFields')==[0,323 if relocated else 0,0,0 if base==0x140000000 else 1],
                       case.get('allImportsUseRealWineDLLs') is True,case.get('adapterStatus')==0,
                       case.get('engineError')==0,case.get('failedModule')==0xffffffff,
                       case.get('returned') is True,case.get('returnValue')==0,
                       case.get('dllAttachCalls')==3,case.get('dllDetachCalls')==3,
                       case.get('bootstrapCalls')==1,case.get('bootstrapValue')==0,case.get('processChecks')==31,
                       isinstance(case.get('processHeapAddress'),int) and case['processHeapAddress']>=0x100000000,
                       case.get('ntSyscallCalls')==14,case.get('ntUnimplementedCalls')==5,
                       case.get('faultInstructionPointer')==0,case.get('faultAddress')==0,case.get('faultAccessType')==0]
    if require_wine_files:
        files=report.get('wineFiles')
        if not isinstance(files,dict): return False
        cases=files.get('cases')
        if not isinstance(cases,list) or len(cases)!=3: return False
        checks += [files.get('passed') is True,files.get('readOnlyLocalDrive') is True,
                   files.get('asynchronousIOIntegrated') is False,files.get('unsupportedNTServicesRemain') is True,
                   files.get('fullWindowsProcessesIntegrated') is False,files.get('direct3DIntegrated') is False,
                   files.get('hostExecutableAllocationRequested') is False,files.get('gtaVTested') is False,
                   files.get('wineVersionInitRVA')==0x69a60,
                   files.get('fileBackedViewsIntegrated') is True,files.get('privateCopyViewsIntegrated') is True,
                   files.get('imageSectionsIntegrated') is True,files.get('sharedWritableViewsIntegrated') is False,
                   files.get('dynamicWineLoaderIntegrated') is False,
                   files.get('loaderImportsAndRelocationsIntegrated') is False,
                   files.get('externalFileMutationCoherenceIntegrated') is False,
                   files.get('fixtureSHA256')=={
                       'file-main.exe':'3a34f7bb6a01059b161ff7bf78856cc11d6d7be384364beafe7d18c2512025ee',
                       'assets/image.dll':'8dad6ec811fc8771d0ef7272a38e8667eb218d66b7dc111c3a6163f65bb094af',
                       'assets/sample.bin':'15e2b0d3c33891ebb0f1ef609ec419420c20e320ce94c65fbc8c3312448eb225',
                       'assets/旅行🎮.bin':'15e2b0d3c33891ebb0f1ef609ec419420c20e320ce94c65fbc8c3312448eb225'},
                   files.get('wineDLLSHA256')=={
                       'ntdll.dll':'2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',
                       'kernelbase.dll':'acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129',
                       'kernel32.dll':'9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5'}]
        for case,base in zip(cases,[0x140000000,0x150000000,0x174000000]):
            if not isinstance(case,dict): return False
            relocated=base==0x174000000
            checks += [case.get('passed') is True,case.get('mainLoadBase')==base,
                       case.get('moduleOrder')==['ntdll.dll','kernelbase.dll','kernel32.dll','file-main.exe'],
                       case.get('moduleBases')==[0x170000000,0x200000000 if relocated else 0x174000000,0x178000000,base],
                       case.get('moduleRelocatedFields')==[0,323 if relocated else 0,0,0 if base==0x140000000 else 1],
                       case.get('allImportsUseRealWineDLLs') is True,case.get('adapterStatus')==0,
                       case.get('engineError')==0,case.get('failedModule')==0xffffffff,
                       case.get('returned') is True,case.get('returnValue')==0,
                       case.get('dllAttachCalls')==3,case.get('dllDetachCalls')==3,
                       case.get('bootstrapCalls')==1,case.get('bootstrapValue')==0,case.get('fileChecks')==63,
                       case.get('fileOpens')==5,case.get('fileCloses')==5,case.get('fileBytesRead')==14,
                       case.get('outstandingFileHandles')==0,case.get('fileAPICalls')==23,
                       case.get('sectionChecks')==255,case.get('sectionAPICalls')==17,
                       case.get('sectionCreates')==2,case.get('sectionCloses')==2,
                       case.get('sectionMaps')==4,case.get('sectionUnmaps')==4,
                       case.get('sectionBytesLoaded')==18,case.get('peakGuestMappedBytes')==49152,
                       case.get('imageChecks')==511,case.get('imageMappedSize')==24576,
                       case.get('imageSectionsCreated')==1,case.get('imageViewsMapped')==2,
                       case.get('imageInformationQueries')==1,
                       case.get('outstandingSectionHandles')==0,case.get('outstandingSectionViews')==0,
                       case.get('ntSyscallCalls')==59,case.get('ntUnimplementedCalls')==10,case.get('lastNtStatus')==0,
                       case.get('faultInstructionPointer')==0,case.get('faultAddress')==0,case.get('faultAccessType')==0]
    if require_wine_loader:
        loader=report.get('wineLoader')
        if not isinstance(loader,dict): return False
        cases=loader.get('cases')
        if not isinstance(cases,list) or len(cases)!=3: return False
        checks += [loader.get('passed') is True, loader.get('originalWineDynamicLoaderExecuted') is True,
                   loader.get('dynamicImportsAndRelocations') is True,
                   loader.get('hostExecutableAllocationRequested') is False,
                   loader.get('fullWindowsProcessesIntegrated') is False,
                   loader.get('windowsThreadsIntegrated') is False, loader.get('graphicsIntegrated') is False,
                   loader.get('gtaVTested') is False,
                   loader.get('moduleSHA256')=={'loader-main.exe':'eaeafcdc7dc232506070d8c2bdbdf9c2a5d02c215974ac5546763dcdfb0e4a42',
                       'assets/image.dll':'e09c7cb076bd7edf85e524fa2fd79294bb7a7b225794a252369e08fdfca093cf'}]
        for case,base in zip(cases,[0x140000000,0x150000000,0x174000000]):
            if not isinstance(case,dict): return False
            image=case.get('dynamicImageBase')
            checks += [case.get('passed') is True,case.get('mainLoadBase')==base,
                       isinstance(image,int) and image>=0x400000000 and image%65536==0,
                       case.get('loaderChecks')==15,case.get('adapterStatus')==0,case.get('engineError')==0,
                       case.get('returned') is True,case.get('returnValue')==0,case.get('imageViewsMapped')==1,
                       case.get('outstandingSectionViews')==0,case.get('outstandingSectionHandles')==0,
                       case.get('outstandingFileHandles')==0,case.get('faultInstructionPointer')==0,
                       case.get('faultAddress')==0]
    if armed_at:
        try:
            checks.append(datetime.datetime.fromisoformat(report['recordedAt'].replace('Z','+00:00')) >=
                          datetime.datetime.fromisoformat(armed_at))
        except (KeyError, ValueError, TypeError): return False
    return all(checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', required=True)
    parser.add_argument('--mode', choices=['check','arm-offline','collect'], default='check')
    parser.add_argument('--install', action='store_true', help='Install the frozen signed build before check/arm; replaces the app bundle, preserving its data.')
    parser.add_argument('--build', type=Path, default=BUILD, help='Frozen signed diagnostic build and validation directory.')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    args.output = args.output or args.build/'device'
    args.output.mkdir(parents=True, exist_ok=True)
    validation = json.loads((args.build/'validation.json').read_text())
    state_path = args.output/'offline-test-state.json'

    def device(name, *command, required=True):
        output = args.output/(name+'.json')
        result = subprocess.run(['xcrun','devicectl','--timeout','20','--json-output',str(output),
                                 'device',*command,'--device',args.device],capture_output=True,text=True,timeout=30)
        (args.output/(name+'.log')).write_text(result.stdout+result.stderr)
        if required and result.returncode: raise RuntimeError('Device operation failed: '+name)
        return json.loads(output.read_text()) if output.exists() else {}

    def copy(name, source, destination, required=True):
        return device(name,'copy','from','--domain-type','appDataContainer','--domain-identifier',BUNDLE,
                      '--source',source,'--destination',str(destination),required=required)

    if args.install:
        if args.mode == 'collect': parser.error('Do not install or launch while collecting a manual offline run.')
        app = ROOT/validation['appPath']
        if hashlib.sha256((app/'PCGameRuntime').read_bytes()).hexdigest() != validation['appBinarySHA256']:
            raise RuntimeError('Frozen signed app differs from its validation report.')
        subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
        device('install','install','app',str(app))
    previous_path = args.output/'previous-clock-report.json'
    if args.mode != 'collect':
        previous_path.unlink(missing_ok=True)
        copy('previous-report',REPORT,previous_path,required=False)
        previous = json.loads(previous_path.read_text()) if previous_path.exists() else {}
        launch_flag = '--arm-native-interpreter-wine-check' if args.mode == 'arm-offline' else '--native-interpreter-wine-check'
        # Arguments must be after the bundle identifier. Keep --device before it.
        launch_path = args.output/'launch.json'
        subprocess.run(['xcrun','devicectl','--timeout','20','--json-output',str(launch_path),
                        'device','process','launch','--device',args.device,'--terminate-existing',BUNDLE,'--',launch_flag],
                       check=True,capture_output=True,text=True,timeout=30)
        if args.mode == 'arm-offline':
            prefs_path = args.output/'armed-preferences.plist'
            for attempt in range(10):
                prefs_path.unlink(missing_ok=True)
                copy('arm-prefs-'+str(attempt),'Library/Preferences/'+BUNDLE+'.plist',prefs_path,required=False)
                if prefs_path.exists() and plistlib.loads(prefs_path.read_bytes()).get('nativeJitFreeWineCheckOnNextLaunch') is True: break
                time.sleep(1)
            else: raise RuntimeError('Next-launch flag did not persist; leave app running and inspect it.')
            pid = json.loads(launch_path.read_text())['result']['process']['processIdentifier']
            device('terminate','process','terminate','--pid',str(pid))
            state_path.write_text(json.dumps({'previousRunID':previous.get('runID'),
                'armedAt':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
            print('Armed and stopped. Unplug USB, turn Wi-Fi/cellular/VPN off, and open PCGameRuntime manually. Reconnect only to collect the saved report.')
            return
        state = {'previousRunID':previous.get('runID')}
    else:
        state = json.loads(state_path.read_text())
    destination = args.output/('offline-clock-report.json' if args.mode == 'collect' else 'connected-clock-report.json')
    for attempt in range(10):
        destination.unlink(missing_ok=True)
        copy('clock-report-'+str(attempt),REPORT,destination,required=False)
        if destination.exists():
            report = json.loads(destination.read_text())
            if report.get('runID') != state.get('previousRunID') and report.get('status') != 'RUNNING': break
        time.sleep(1)
    else: raise RuntimeError('No fresh completed report; no pass inferred.')
    require_tls = validation.get('staticTLSIncluded') is True
    require_modules = validation.get('moduleLinkingIncluded') is True
    require_memory = validation.get('guestMemoryIncluded') is True
    require_wine_core = validation.get('wineCoreIncluded') is True
    require_wine_process = validation.get('wineProcessIncluded') is True
    require_wine_files = validation.get('wineFilesIncluded') is True
    require_wine_loader = validation.get('wineLoaderIncluded') is True
    passed = qualify(report,state.get('previousRunID'),state.get('armedAt'),require_tls,require_modules,require_memory,require_wine_core,require_wine_process,require_wine_files,require_wine_loader)
    scope = 'Interpreter components and original Windows process/file/loader workloads only' if require_wine_loader else \
            'Interpreter components and original Windows process/file workloads only' if require_wine_files else \
            'Interpreter components and original Windows process/NLS/heap workload only' if require_wine_process else \
            'Interpreter components and real Wine NTDLL/PRIVATE NT memory workloads only' if require_wine_core else \
            'Original interpreter clocks, TLS, DLL and PRIVATE memory workloads only' if require_memory else \
            'Interpreter/native clocks, static TLS and original DLL workload only' if require_modules else \
            'Interpreter to native Wine clocks and static TLS only' if require_tls else 'Interpreter to native Wine clocks only'
    assessment = {'scope':scope,'passed':passed,
                  'manualOfflineRunCollected':args.mode=='collect','conditionsAutomaticallyAttested':False,
                  'gtaStandaloneOfflineReady':False,'gtaVTested':False,'reportPath':str(destination)}
    (args.output/'assessment.json').write_text(json.dumps(assessment,indent=2)+'\n')
    print(json.dumps(assessment,indent=2))
    if not passed: raise SystemExit(1)


if __name__ == '__main__': main()

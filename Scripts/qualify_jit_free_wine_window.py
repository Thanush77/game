#!/usr/bin/env python3
"""Check the physical original-Wine headless USER lifecycle evidence.

This deliberately does not qualify GDI/display/Direct3D, disconnected cold
launch or GTA timing. USB installation and result collection remain explicit.
"""
import argparse
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--build',type=Path,required=True)
parser.add_argument('--device-result',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=json.loads(args.build.read_text());device=json.loads(args.device_result.read_text())
host=json.loads(Path(build['qualifiedHostReport']).read_text())
folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-window'
expected=json.loads((folder/'expected.json').read_text())
checks={}
checks['headlessBuild']=build.get('headlessWindowLifecycleOnly') is True and build.get('renderClearOnly') is False
checks['devicePassed']=device.get('passed') is True and device.get('scope')=='PHYSICAL IPHONE TEST'
checks['deviceIdentity']=device.get('hardwareModel')=='iPhone18,2' and device.get('osVersion','').startswith('Version 27.0')
checks['noDebugger']=device.get('debuggerState')==0 and device.get('debuggerStateAfter')==0 and device.get('debuggerPreparationRequested') is False
checks['noNativeExecutableAllocation']=device.get('hostExecutableAllocationRequested') is False
checks['noNetworkRequested']=device.get('networkRequested') is False
checks['noDisplayClaim']=device.get('windowDisplayPresented') is False and device.get('headlessWindowLifecycleOnly') is True
checks['noGTACounterfeitClaim']=device.get('gtaVTested') is False and device.get('independentGTAStartupTested') is False
checks['hostPassed']=host.get('passed') is True and host.get('expectedLifecycleFieldsMatched') is True
checks['sourceHashes']=all(digest(ROOT/p)==sha for p,sha in build['sourceSHA256'].items())
checks['actualCompilationHashes']=all(digest(ROOT/p)==sha for p,sha in build['actualCompilationSHA256'].items())
checks['nativeInputs']=not build.get('nativeInputSHA256')
checks['signedExecutable']=digest(args.build.parent/'RuntimeDeviceProbe.app/RuntimeDeviceProbe')==build['executableSHA256']
checks['TCIArchive']=digest(ROOT/'ThirdParty/build/unicorn-tci-current-ios/libunicorn.a')==build['TCIArchiveSHA256']
checks['fixtureHashes']=device.get('moduleSHA256')==host.get('originalDllSHA256')==expected['sha256'] and \
    all(digest(folder/p)==sha for p,sha in expected['sha256'].items())
processes=device.get('wineProcesses',[])
checks['oneOriginalProcess']=len(processes)==1 and processes[0].get('executable')=='window-main.exe'
process=processes[0] if len(processes)==1 else {}
checks['engineCompleted']=process.get('passed') is True and process.get('adapterStatus')==0 and process.get('engineError')==0 and process.get('returned')==1
checks['expectedLifecycle']=all(process.get('checks' if k=='WindowProcessChecks' else k)==v for k,v in expected['success'].items()
                              if k.startswith('WindowProcess') or k=='returnValue')
checks['cleanup']=all(process.get(k)==0 for k in ('outstandingThreads','outstandingKernelHandles','outstandingUserWindows','outstandingUserClasses'))
checks['originalCallbacks']=process.get('userCallbacksCompleted',0)>0 and process.get('userCallbackMaxDepth',0)>=2
checks['geometry']=all(process.get(k,0)>0 for k in ('WindowProcessScreenWidth','WindowProcessScreenHeight','WindowProcessClientWidth','WindowProcessClientHeight'))
report=dict(passed=all(checks.values()),checks=checks,scope='Physical original Wine headless USER lifecycle/callbacks only',
    runID=device.get('runID'),runMilliseconds=device.get('runMilliseconds'),hardwareModel=device.get('hardwareModel'),
    signedExecutableSHA256=build['executableSHA256'],sourceSHA256=build['sourceSHA256'],
    usbUsedForInstallLaunchAndCollection=True,disconnectedOfflineLaunchTested=False,
    displayedWindowTested=False,gdiPaintingTested=False,fullDirect3DTested=False,gtaVTested=False,
    standaloneGTAWithin60SecondsQualified=False)
args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ('passed','runMilliseconds','checks')},indent=2))
if not report['passed']:raise SystemExit('Headless USER evidence failed qualification')

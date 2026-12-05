#!/usr/bin/env python3
"""Check physical normal-Wine render evidence without inferring GTA readiness."""
import argparse,hashlib,json,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--build-dir',type=Path,default=ROOT/'Reports/local/wine-render-20261005/ios-final')
args=parser.parse_args();folder=args.build_dir.resolve()
build=json.loads((folder/'build.json').read_text())
report=json.loads((folder/'device-result.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
if build.get('bundleID')!='local.RuntimeDeviceProbe' or build.get('renderClearOnly') is not True:
    raise RuntimeError('Separate signed render probe required')
if sha(folder/'RuntimeDeviceProbe.app/RuntimeDeviceProbe')!=build['executableSHA256']:
    raise RuntimeError('Signed probe changed')
for name,digest in build['actualCompilationSHA256'].items():
    if sha(ROOT/name)!=digest:raise RuntimeError('Compilation source changed: '+name)
for name,digest in build['nativeInputSHA256'].items():
    if sha(ROOT/name)!=digest:raise RuntimeError('Original native provider input changed: '+name)
if report.get('scope')!='PHYSICAL IPHONE TEST' or report.get('hardwareModel')!='iPhone18,2' or report.get('passed') is not True:
    raise RuntimeError('Passing target iPhone record required')
uuid.UUID(report['runID'])
for key in ('debuggerState','debuggerStateAfter'):
    if type(report.get(key)) is not int or report[key]!=0:raise RuntimeError('Debugger-free physical record required')
for key in ('debuggerPreparationRequested','hostExecutableAllocationRequested','networkRequested','gtaVTested','independentGTAStartupTested'):
    if report.get(key) is not False:raise RuntimeError('Unexpected probe claim: '+key)
host=json.loads(Path(build['qualifiedHostReport']).read_text())
if report.get('moduleSHA256')!=host.get('originalDllSHA256'):raise RuntimeError('Physical fixture differs from host qualification')
for name,digest in report['moduleSHA256'].items():
    if sha(folder/'RuntimeDeviceProbe.app/jit-free-wine-render'/name)!=digest:raise RuntimeError('Staged image changed: '+name)
processes=report.get('wineProcesses',[])
if len(processes)!=1:raise RuntimeError('One ordinary authored render process required')
p=processes[0]
required={'executable':'render-main.exe','passed':True,'renderedPixelsVerified':True,'adapterStatus':0,'engineError':0,
    'returned':1,'returnValue':0,'checks':255,'imagesMapped':4,'lastCommandStatus':4,'clearReadbackCalls':1,
    'metalReferencesAfterCleanup':0,'metalCleanupFailures':0,'outstandingThreads':0,'outstandingKernelHandles':0,'gtaVTested':False}
if any(p.get(k)!=v for k,v in required.items()):raise RuntimeError('Incomplete rendering/cleanup evidence')
milliseconds=report.get('runMilliseconds')
if type(milliseconds) not in (int,float) or not 0<milliseconds<60000:raise RuntimeError('Invalid component timing')
result=dict(passed=True,scope='Physical original Wine normal loader and signed DXMT/Metal render clear only',
    runID=report['runID'],hardwareModel=report['hardwareModel'],runMilliseconds=milliseconds,
    debuggerAttached=False,executablePreparationRequested=False,renderedPixelsVerified=True,
    usbUsedForInstallationAndCollection=True,disconnectedOfflineConditionsAttested=False,
    gtaVTested=False,standaloneGTAWithin60SecondsQualified=False,fullDirect3DIntegrationQualified=False,
    unsupportedNtCalls=p['ntUnimplementedCalls'],unsupportedUnixCalls=p['unixUnsupportedCalls'],
    signedExecutableSHA256=build['executableSHA256'],sourceSHA256=build['sourceSHA256'])
(folder/'qualification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:result[k] for k in ('passed','runMilliseconds','renderedPixelsVerified','standaloneGTAWithin60SecondsQualified')}))

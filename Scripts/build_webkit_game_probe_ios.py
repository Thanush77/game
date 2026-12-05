#!/usr/bin/env python3
"""Build the isolated read-only actual-game startup candidate.

Requires current full Node regression plus independent native references for
the new CPU subset, and a physical renderer baseline. A separately qualified
bounded native string delta is optional; no other native changes are admitted.
Does not claim a fresh full defect matrix or gameplay.
"""
import argparse,hashlib,json,plistlib,re,subprocess
from datetime import datetime,timezone
from pathlib import Path
from build_webkit_x64_probe_ios import copy_resource,sha,ROOT

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline',type=Path,required=True)
    p.add_argument('--game-report',type=Path,required=True)
    p.add_argument('--regression',type=Path,required=True)
    p.add_argument('--cpu-evidence',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--module-cache',type=Path,required=True)
    p.add_argument('--file-evidence',type=Path)
    p.add_argument('--metal-evidence',type=Path,help='Physical original-export string delta qualification directory')
    p.add_argument('--profile',type=Path,help='Renewed matching profile; renderer baseline remains immutable')
    a=p.parse_args();out=a.output.resolve();base=a.baseline.resolve()
    if out.exists():raise RuntimeError('Fresh candidate output required')
    evidence=json.loads(a.cpu_evidence.read_text())
    if evidence.get('status')!='CURRENT_GAME_CPU_SUBSET_CHECKED':raise RuntimeError('Current CPU reference/regression evidence required')
    for name,h in evidence['sources'].items():
        if sha(ROOT/name)!=h:raise RuntimeError('CPU source changed after reference execution: '+name)
    regression=json.loads(a.regression.read_text())
    if regression.get('passed') is not True or regression.get('checks',0)<169596 or regression.get('failures')!=[]:
        raise RuntimeError('Complete current Windows/CPU regression required')
    if sha(a.regression)!=evidence['regressionSHA256']:raise RuntimeError('Regression evidence mismatch')
    original=json.loads((base/'manifest.json').read_text());sealed=json.loads((base/'frozen-source-hashes.json').read_text())
    physical=json.loads((base/'window-d3d-device-validation.json').read_text())
    if physical.get('status')!='PHYSICAL_ORIGINAL_USER_D3D_TEXTURED_INTEGRATION_QUALIFIED':raise RuntimeError('Physical original renderer baseline required')
    if sha((base/'RuntimeDeviceProbe.app/RuntimeDeviceProbe'))!=original['executableSHA256']:
        raise RuntimeError('Renderer baseline executable changed')
    metal_delta=None
    if a.metal_evidence:
        from verify_webkit_metal_strings import verify
        metal_delta=verify(a.metal_evidence,file_evidence=a.file_evidence,guest_evidence=a.cpu_evidence)
        recorded=json.loads((a.metal_evidence/'physical-validation.json').read_text())
        for key in ['status','probeBuild','sources','nativeDelta','nativeObjects','deviceResultSHA256','manifestSHA256','hostValidationSHA256']:
            if recorded.get(key)!=metal_delta.get(key):raise RuntimeError('Metal delta evidence changed: '+key)
    game=json.loads(a.game_report.read_text())
    if not game.get('imagePrepared') or game.get('gameFilesModified') is not False or game.get('nativeMetalHostExit')!=0 or game.get('nativeFileHostExit')!=0 or game.get('sourceChangedDuringExecution') or game.get('fileInputsChangedDuringExecution'):
        raise RuntimeError('Current read-only actual game execution report required')
    for name,h in game['diagnosticSources'].items():
        if sha(ROOT/name)!=h:raise RuntimeError('Game integration source changed since execution: '+name)
    profile=a.profile.resolve() if a.profile else base/'RuntimeDeviceProbe.app/embedded.mobileprovision'
    signing=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(profile)],stderr=subprocess.DEVNULL))
    if signing['ExpirationDate'].replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc):raise RuntimeError('Expired profile')
    if not signing['Entitlements'].get('application-identifier','').endswith('.local.RuntimeDeviceProbe'):
        raise RuntimeError('Profile must authorize only the isolated probe bundle')
    ids={hashlib.sha1(c).hexdigest().upper() for c in signing['DeveloperCertificates']}
    identities=subprocess.check_output(['security','find-identity','-v','-p','codesigning'],text=True)
    identity=next((s for s in re.findall(r'\b[0-9A-F]{40}\b',identities) if s in ids),None)
    if not identity:raise RuntimeError('Matching signing identity unavailable')
    out.mkdir(parents=True);app=out/'RuntimeDeviceProbe.app';app.mkdir();folder=app/'WindowsGame';folder.mkdir()
    (folder/'root/game').mkdir(parents=True);(folder/'root/windows/system32').mkdir(parents=True)
    records={};pins={};paths={};sources=dict(evidence['sources'])
    native_sources=['PCGameRuntime/WebKitGuestEngine/MetalHost.m','PCGameRuntime/WebKitGuestEngine/MetalHost.h',
        'PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.c','PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.h',
        'RuntimeDeviceProbe/JitFreeMetalBridge.c','RuntimeDeviceProbe/JitFreeMetalBridge.h',
        'Tests/WebKitMetalPublicProvider.m','Tests/WebKitMetalCommands.inc','RuntimeDeviceProbe/JitFreeShaderBridge.c',
        'RuntimeDeviceProbe/JitFreeShaderBridge.h','PCGameRuntime/WebKitGuestEngine/WebKitShaderSnapshots.c',
        'PCGameRuntime/WebKitGuestEngine/WebKitShaderSnapshots.h','PCGameRuntime/WebKitGuestEngine/ShaderHost.m',
        'PCGameRuntime/WebKitGuestEngine/ShaderHost.h','PCGameRuntime/WebKitGuestEngine/ShaderNativeProvider.c',
        'Tests/WebKitX64HostService.swift','PCGameRuntime/WebKitGuestEngine/NTFileHost.swift','Tests/WebKitX64ClockImports.h']
    native_sources += [n for n in sealed if n.startswith('RuntimeDeviceProbe/JitFreeMetal') and n.endswith('.inc')]
    for name in native_sources:
        if name=='PCGameRuntime/WebKitGuestEngine/NTFileHost.swift' and a.file_evidence:
            provider=json.loads(a.file_evidence.read_text())
            if provider.get('status')!='CURRENT_READONLY_FILE_PROVIDER_CHECKED' or provider.get('sourceSHA256')!=sha(ROOT/name):
                raise RuntimeError('Current native file provider evidence required')
            for entry in provider['artifacts']:
                if sha(Path(entry['path']))!=entry['sha256']:raise RuntimeError('Native file provider evidence changed')
            checked=json.loads(Path(provider['resultPath']).read_text())
            if not checked.get('passed') or checked.get('checks',0)<678 or checked.get('liveHandles')!=0:raise RuntimeError('Native file provider checks failed')
            sources[name]=provider['sourceSHA256'];continue
        if metal_delta and name in metal_delta['nativeDelta']:
            if sha(ROOT/name)!=metal_delta['sources'][name]:raise RuntimeError('Qualified native string delta changed: '+name)
            sources[name]=metal_delta['sources'][name];continue
        if sha(ROOT/name)!=sealed[name]:raise RuntimeError('Native qualified renderer source changed: '+name)
        sources[name]=sealed[name]
    def asset(name,source,relative=None):
        relative=relative or name;dest=folder/relative;dest.parent.mkdir(parents=True,exist_ok=True)
        copy_resource(source,dest);records[name]={'relative':relative,'sha256':sha(dest)}
    for name,r in game['admittedFiles'].items():
        source=Path(r['source']);guest=r['windowsPath']
        if Path(name).name!=name or not guest.startswith('\\??\\C:\\') or sha(source)!=r['sha256']:
            raise RuntimeError('Unchanged game input seal/path mismatch')
        relative='root/'+guest[7:].replace('\\','/')
        if any(part in ['.','..'] for part in Path(relative).parts):raise RuntimeError('Invalid owned input path')
        asset(name,source,relative);pins[name]=r['sha256'];paths[name]=guest
    destinations={r['relative'].lower():r for r in records.values()}
    for name,r in game.get('fileInputs',{}).items():
        source=Path(r['source']);guest=r['windowsPath']
        if not guest.startswith('\\??\\C:\\game\\') or sha(source)!=r['sha256']:
            raise RuntimeError('Original filesystem input changed')
        relative='root/'+guest[7:].replace('\\','/')
        if any(part in ['.','..'] for part in Path(relative).parts):raise RuntimeError('Invalid original filesystem input path')
        existing=destinations.get(relative.lower())
        if existing:
            if existing['sha256']!=r['sha256']:raise RuntimeError('Conflicting unchanged filesystem input')
        else:
            asset('filesystem/'+name,source,relative);destinations[relative.lower()]=records['filesystem/'+name]
    js=['X64Wasm','WindowsRuntime','WindowsProcess','WindowsThreads','WindowsUser','WindowsCallbacks',
        'WindowsWindows','WindowsDisplay','WindowsAtoms','WindowsSections','WindowsProcessInfo','WindowsChildProcesses','WindowsPipes','WindowsBootstrapEvents','WindowsWinsock','WindowsCertificateBackend','WindowsOpenGLBootstrap','WindowsMetal','WindowsShaders','WindowsRenderCommands','WinePreloadedLoader','WineGameStartup']
    for name in js:
        source=ROOT/'PCGameRuntime/WebKitGuestEngine'/(name+'.js');asset(name+'.js',source);sources[str(source.relative_to(ROOT))]=sha(source)
    (folder/'pins.json').write_text(json.dumps({'pins':pins,'paths':paths,'startupLibraries':game.get('startupLibraries',[]),'childExecutables':game.get('childExecutables',[])},sort_keys=True))
    records['pins.json']={'relative':'pins.json','sha256':sha(folder/'pins.json')}
    scripts=''.join('<script src="'+name+'.js"></script>' for name in js)
    html='<!doctype html><meta charset="utf-8"><title>Actual Windows GTA startup</title><pre id="stage">Loading original game dependencies…</pre>'+scripts+'''<script>
    (async()=>{try{const resource=async name=>{const r=await fetch(name,{cache:'no-store'});if(!r.ok)throw Error('Missing original game input: '+name);return new Uint8Array(await r.arrayBuffer());};
    const graphCompilationTimings=[],largeAllocations=[];let executionStart=0,droppedGraphTimings=0,latestStage='Loading original dependencies';
    const activeSchedulers=new Map(),ownership=()=>[...activeSchedulers.keys()].map(s=>s.process.memoryInventory());
    const memoryDiagnostics=new PCX64Wasm.MemoryDiagnostics({onEvent:event=>{
      if(event.kind==='grow-failed'||event.kind==='backing-retired'||
         event.kind.startsWith('grow-')&&event.targetBytes-event.oldBytes>=128*1024*1024)
        window.webkit.messageHandlers.progress.postMessage({phase:'WebAssembly memory '+event.kind,
          elapsedMs:performance.now()-executionStart,memoryEvent:event,memoryOwnership:ownership(),
          memoryDiagnostics:memoryDiagnostics.snapshot()});
    }});
    const investigationSeconds=window.PC_GAME_INVESTIGATION_SECONDS===undefined?60:window.PC_GAME_INVESTIGATION_SECONDS;
    if(!Number.isInteger(investigationSeconds)||investigationSeconds<60||investigationSeconds>900)throw Error('Invalid bounded investigation window');
    // The original startup has now retired more than 14 billion instructions.
    // Its 10-billion test allowance must not stop a faster implementation
    // before the independent wall deadline. This changes observation limits
    // only; guest instructions, clocks and the 60-second target stay intact.
    const serviceTraces=new Map(),schedule=PCWindowsThreads.WindowsScheduler.prototype.run;
    PCWindowsThreads.WindowsScheduler.prototype.run=async function(...args){
      this.timeoutMs=investigationSeconds*1000;this.budget=100000000000;
      const p=this.process;
      if(!serviceTraces.has(p)){
        const trace={processId:String(p.processId),main:p.main,calls:[],dropped:0},original=p.service;
        serviceTraces.set(p,trace);
        p.service=async function(gate){
          const state=p.memory.state(),record={elapsedMs:performance.now()-executionStart,retired:p.scheduler.retired,
            number:Number(state.registers[0]&0xffffffffn),rip:state.rip.toString(16),
            args:[10,2,8,9].map(r=>state.registers[r].toString(16)),gsBase:state.gsBase.toString(16)};
          try{record.stack=Array.from(p.memory.read(state.registers[4],256));}catch(_){}
          if(record.number===24)try{
            const a=PCWindowsWasm.ntArguments(p.memory,6,gate).args,
              value=address=>new DataView(p.memory.read(address,8).buffer).getBigUint64(0,true);
            record.allocation={base:value(a[1]).toString(16),bytes:String(value(a[3])),flags:Number(a[4]&0xffffffffn),protection:Number(a[5]&0xffffffffn),before:p.memory.usage()};
            if(value(a[3])>=128n*1024n*1024n&&largeAllocations.length<8){
              largeAllocations.push(record);
              // Persist the actual request before synchronous commitment can
              // hit a WebContent limit; a five-second heartbeat is too late.
              const {stack,...copied}=record;
              window.webkit.messageHandlers.progress.postMessage({phase:'large Windows allocation starting',largeAllocations:[copied],elapsedMs:performance.now()-executionStart,
                memoryDiagnostics:memoryDiagnostics.snapshot(),memoryOwnership:ownership()});
            }
          }catch(_){}
          if(trace.calls.length===128){trace.calls.shift();trace.dropped++;}trace.calls.push(record);
          try{const result=await original.call(this,gate);
            if(result?.schedulerAction)record.action=result.schedulerAction;
            else record.result=p.memory.view.getBigUint64(0,true).toString(16);
            if(record.allocation)record.allocation.after=p.memory.usage();
            return result;
          }catch(error){record.error=String(error);throw error;}
        };
      }
      activeSchedulers.set(this,performance.now());try{return await schedule.apply(this,args);}finally{activeSchedulers.delete(this);}};
    const compileGraph=PCX64Wasm.compileGraph;
    PCX64Wasm.compileGraph=async (...args)=>{const started=performance.now(),graph=await compileGraph(...args),finished=performance.now();
      const timing={elapsedBeforeMs:started-executionStart,buildMs:finished-started,nativeCompileMs:graph.compileMs,instructions:graph.instructionCount,wasmBytes:graph.wasmBytes};
      if(graphCompilationTimings.length<64)graphCompilationTimings.push(timing);else droppedGraphTimings++;
      const originalRun=graph.run;graph.run=budget=>{const before=performance.now();try{return originalRun(budget);}finally{timing.firstRunMs=performance.now()-before;graph.run=originalRun;}};
      return graph;};
    const config=await(await fetch('pins.json')).json();executionStart=performance.now();
    const heartbeat=setInterval(()=>{const now=performance.now();window.webkit.messageHandlers.progress.postMessage({phase:latestStage,heartbeat:true,elapsedMs:now-executionStart,
      memoryDiagnostics:memoryDiagnostics.snapshot(),memoryOwnership:ownership(),
      largeAllocations:largeAllocations.map(({stack,...r})=>r),
      execution:[...activeSchedulers].map(([s,start])=>({processId:String(s.process.processId),main:s.process.main,elapsedMs:now-start,retired:s.retired,switches:s.switches,memoryUsage:s.memory.usage(),maximumLinearBytes:s.memory.maximumBytes,
        rip:s.memory.view.getBigUint64(PCX64Wasm.ABI.rip,true).toString(16),hostPending:!!s.memory.hostPending,threads:s.threads.map(t=>({id:String(t.id),state:t.state,phase:t.phase}))}))});},5000);
    let result;try{result=await PCWineGameStartup.run(resource,r=>window.webkit.messageHandlers.hostService.postMessage(r),{
    ...config,memoryDiagnostics,onStage:(name,memory)=>{latestStage=name;document.getElementById('stage').textContent=name;window.webkit.messageHandlers.progress.postMessage({phase:name,guestMemory:memory});}});}finally{clearInterval(heartbeat);}
    result.graphCompilationTimings=graphCompilationTimings;result.droppedGraphTimings=droppedGraphTimings;
    result.windowsServiceTraces=[...serviceTraces.values()];
    result.largeAllocations=largeAllocations;
    result.effectiveDiagnosticExecutionLimits={timeoutMs:investigationSeconds*1000,instructionBudget:100000000000,acceptanceTargetMs:60000,extendedInvestigation:investigationSeconds>60};
    window.webkit.messageHandlers.result.postMessage(JSON.stringify(result));}catch(e){window.webkit.messageHandlers.result.postMessage(JSON.stringify({error:String(e),passed:false}));}})();
    </script>'''
    (folder/'index.html').write_text(html);records['index.html']={'relative':'index.html','sha256':sha(folder/'index.html')}
    (folder/'game-inputs.json').write_text(json.dumps(records,sort_keys=True))
    copy_resource(profile,app/'embedded.mobileprovision')
    ent=out/'entitlements.plist';ent.write_bytes(plistlib.dumps({k:v for k,v in signing['Entitlements'].items() if k in [
        'application-identifier','com.apple.developer.team-identifier','get-task-allow','keychain-access-groups']}))
    info={'CFBundleIdentifier':'local.RuntimeDeviceProbe','CFBundleExecutable':'RuntimeDeviceProbe','CFBundleName':'Actual GTA Startup',
        'CFBundleDisplayName':'Actual GTA Startup','CFBundlePackageType':'APPL','CFBundleVersion':datetime.now().strftime('%Y%m%d%H%M%S'),
        'CFBundleShortVersionString':'1.0','MinimumOSVersion':'18.0','LSRequiresIPhoneOS':True,'UIDeviceFamily':[1],
        'UIFileSharingEnabled':True,'UISupportedInterfaceOrientations':['UIInterfaceOrientationPortrait','UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight'],
        'X64WasmEngineSHA256':sha(ROOT/'PCGameRuntime/WebKitGuestEngine/X64Wasm.js')}
    (app/'Info.plist').write_bytes(plistlib.dumps(info));frameworks=app/'Frameworks';frameworks.mkdir()
    library=base/'RuntimeDeviceProbe.app/Frameworks/libWineNativeCheck.dylib'
    if sha(library)!=original['originalShaderLibrary']['embeddedSHA256']:raise RuntimeError('Original renderer library changed')
    asset_hash=sha(library);copy_resource(library,frameworks/library.name)
    sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    objects=[]
    for name in ['wine-clock','MetalHost','WebKitRenderSnapshots','JitFreeMetalBridge','WebKitMetalPublicProvider',
        'JitFreeShaderBridge','WebKitShaderSnapshots','ShaderHost','ShaderNativeProvider']:
        source=Path(metal_delta['nativeObjects'][name]['path']) if metal_delta and name in ['MetalHost','JitFreeMetalBridge','WebKitMetalPublicProvider'] else base/(name+'.o')
        copy_resource(source,out/source.name);objects.append(str(out/source.name))
    # Native objects come from the immutable baseline or the separately tested
    # bounded string delta. Guest CPU work stays JS/Wasm data, never RX pages.
    harness=ROOT/'Tests/WebKitGameDeviceApp.swift';sources[str(harness.relative_to(ROOT))]=sha(harness)
    file_service=ROOT/'PCGameRuntime/WebKitGuestEngine/GameFileService.swift';sources[str(file_service.relative_to(ROOT))]=sha(file_service)
    folder_access=ROOT/'PCGameRuntime/WebKitGuestEngine/GameFolderAccess.swift';sources[str(folder_access.relative_to(ROOT))]=sha(folder_access)
    sources['Scripts/build_webkit_game_probe_ios.py']=sha(Path(__file__))
    with (out/'build.log').open('w') as log:
        subprocess.run(['xcrun','swiftc','-parse-as-library','-O','-sdk',sdk,'-target','arm64-apple-ios18.0',
            '-module-cache-path',str(a.module_cache.resolve()),'-import-objc-header',str(ROOT/'Tests/WebKitX64ClockImports.h'),
            str(harness),str(file_service),str(folder_access),str(ROOT/'Tests/WebKitX64HostService.swift'),str(ROOT/'PCGameRuntime/WebKitGuestEngine/NTFileHost.swift'),
            *objects,str(frameworks/library.name),'-Xlinker','-rpath','-Xlinker','@executable_path/Frameworks',
            '-framework','UIKit','-framework','SwiftUI','-framework','WebKit','-framework','Metal',
            '-Xclang-linker','-isysroot','-Xclang-linker',sdk,'-Xlinker','-syslibroot','-Xlinker',sdk,
            '-o',str(app/'RuntimeDeviceProbe')],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
        subprocess.run(['codesign','--force','--sign',identity,'--entitlements',str(ent),str(app)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        subprocess.run(['codesign','--verify','--deep','--strict',str(app)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=30)
    for name,h in sources.items():
        if sha(ROOT/name)!=h:raise RuntimeError('Candidate source changed while building: '+name)
        dest=out/'frozen-sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);copy_resource(ROOT/name,dest)
    report={'status':'SIGNED_READONLY_GAME_STARTUP_CANDIDATE','probeBuild':info['CFBundleVersion'],'sources':sources,
        'resources':records,'registrySHA256':sha(folder/'game-inputs.json'),'executableSHA256':sha(app/'RuntimeDeviceProbe'),
        'nativeLibrarySHA256':asset_hash,'nativeObjectHashes':{Path(n).name:sha(Path(n)) for n in objects},
        'nativeSourceBaseline':str(base),'hostGameReportSHA256':sha(a.game_report),'regressionSHA256':sha(a.regression),
        'cpuEvidenceSHA256':sha(a.cpu_evidence),'profileExpiresUTC':signing['ExpirationDate'].isoformat()+'Z',
        'nativeFileProviderEvidenceSHA256':sha(a.file_evidence) if a.file_evidence else None,
        'nativeMetalDeltaEvidenceSHA256':sha(a.metal_evidence/'physical-validation.json') if a.metal_evidence else None,
        'fullDefectMatrixRerun':False,'gameFilesModified':False,'completeGameAssetsPresent':False,
        'gameplayQualified':False,'fpsQualified':False,'installed':False}
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'status':report['status'],'build':report['probeBuild'],'resources':len(records)}))
if __name__=='__main__':main()

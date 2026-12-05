#!/usr/bin/env python3
"""Verify original D3D shader parsing/reflection on the isolated physical probe.

This is not shader compilation, a drawn/presented frame, GTA or FPS evidence.
"""
import argparse,datetime,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--probe',type=Path,required=True);p.add_argument('--host-validation',type=Path,required=True);p.add_argument('--compile',action='store_true',help='Require actual original SM50 compilation of both shaders, not only parsing.');p.add_argument('--libraries',action='store_true',help='Also require copied compiled bytes, both Metal functions and a real render pipeline.');a=p.parse_args()
 if a.libraries and not a.compile:p.error('--libraries requires --compile')
 out=a.probe.resolve();m=json.loads((out/'manifest.json').read_text());h=json.loads(a.host_validation.read_text());r=json.loads((out/'device-d3d-shaders-result.json').read_text())
 def require(ok,label):
  if not ok:raise RuntimeError('Original shader physical verification failed: '+label)
 require(m['status']=='SIGNED_PROBE_READY' and h['status']=='HOST_QUALIFIED','passing exact source build')
 require(r.get('passed') is True and r.get('shaderParsing') is True and r.get('realD3DDeviceCreated') is True and r.get('realD3DShadersCreated') is True,
  'actual original factory/device/vertex/pixel shader result')
 require(r.get('probeBuild')==m['probeBuild'] and r.get('hostValidationSHA256')==m['hostValidationSHA256']==sha(a.host_validation) and
  r.get('engineSHA256')==m['engineSHA256'],'current build identity')
 require(r.get('physicalIPhoneTested') is True and r.get('appState')==0 and r.get('thermalState')==0,'foreground physical test and nominal thermals')
 require(r.get('clientResult')=='0' and r.get('gtaVTested') is False and r.get('renderedFrame') is False,'return and explicit limited scope')
 c=r['originalClient'];require(all(c.get(k)==v for k,v in {'Stage':11 if a.libraries else 9 if a.compile else 8,'Checks':1023 if a.libraries else 255 if a.compile else 127,'HRESULT':0,'FeatureLevel':0xa000}.items()),'all real shader client stages')
 require(r.get('shaderCompilation') is a.compile,'explicit compiler mode')
 if a.compile:require(c.get('CompiledShaders')==2 and r.get('realOriginalShadersCompiled') is True,'both original shaders actually compiled')
 if a.libraries:
  require(r.get('shaderLibraries') is True and r.get('realCompiledShaderPipeline') is True and
   c.get('CompiledLibraries')==2 and c.get('CompiledFunctions')==2 and c.get('CompiledPipeline')==1 and c.get('CompiledBytes',0)>0,'original compiled shader libraries/functions/pipeline')
 require(all(int(c[k],16)>0 for k in ['Factory','Device','Context','VertexShader','PixelShader']),'actual guest COM objects')
 t=r['execution']['threads'];require(len(t)==6 and all(x['state']=='exited' and x['exitCode']=='0' for x in t),'all real guest threads exit')
 # DXMT requests argument arrays only for nonempty reflection. The passthrough
 # vertex shader has none; the textured pixel shader makes the one query.
 s=r['nativeShaderStats'];require(all(s.get(k)==v for k,v in {'parsedShaders':4 if a.compile else 2,'compiledShaders':2 if a.compile else 0,'argumentQueries':1,'calls':15 if a.libraries else 13 if a.compile else 5,'liveObjects':0,'liveBytes':0,'rejected':0,'poisoned':0}.items()),
  'actual original native parser/reflection and complete object ownership')
 if a.libraries:require(s.get('liveCopiedSpans')==0 and s.get('bitcodeQueries')==2 and s.get('exportedBitcodeBytes')==c['CompiledBytes'], 'copied compiled byte ownership and counts')
 require(r['nativeHostServiceRejected']==0 and r['nativeHostServiceHandled']==r['nativeHostServiceCalls'],'all native requests complete')
 require(all(r['nativeMetalStats'].get(k)==0 for k in ['liveHandles','nativeReferences','libraryDataBytes','bufferDataBytes','providerFailures','cleanupFailures','nativeLibraryErrors','nativeRenderPipelineErrors']),
  'native GPU resource lifetime')
 if a.libraries:require(all(r['nativeMetalStats'].get(k)==v for k,v in {'renderPipelineCreateCalls':5,'libraryCreateCalls':3,'functionCreateCalls':36,'dispatchDataCalls':3}.items()), 'real compiled Metal library/function/render-pipeline factories')
 require(r['closedMemory']['mappedBytes']==0 and r['closedVirtualUser']['closed'],'guest memory and USER cleanup')
 for name,digest in {**h['sources'],**m['diagnosticSources']}.items():require(sha(ROOT/name)==digest,'frozen source '+name)
 app=Path(m['app']);require(sha(app/'RuntimeDeviceProbe')==m['executableSHA256'],'native executable')
 for name,digest in m['resources'].items():require(sha(app/'X64WasmProbe'/name)==digest,'frozen resource '+name)
 lib=m['originalShaderLibrary'];require(sha(app/'Frameworks/libWineNativeCheck.dylib')==lib['embeddedSHA256'] and
  sha(ROOT/'ThirdParty/build/wine-ios-native-link/libWineNativeCheck.dylib')==lib['sourceSHA256'],'genuine linked original iOS parser library')
 require(sha(ROOT/'Reports/wine-ios-native-link.json')==lib['strictLinkReportSHA256'],'original library provenance')
 subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True,capture_output=True)
 report={'status':'PHYSICAL_ORIGINAL_COMPILED_SHADER_PIPELINE_QUALIFIED' if a.libraries else 'PHYSICAL_ORIGINAL_SHADER_COMPILATION_QUALIFIED' if a.compile else 'PHYSICAL_ORIGINAL_D3D_SHADER_PARSE_AND_REFLECTION_QUALIFIED','verifiedUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),
  'probeBuild':m['probeBuild'],'evidenceSHA256':sha(out/'device-d3d-shaders-result.json'),'verifierSHA256':sha(__file__),'elapsedSeconds':r['harnessSeconds'],
  'physicalIPhoneTested':True,'realOriginalParserExecuted':True,'originalVertexAndPixelShadersCreated':True,'nativeParsedShaders':s['parsedShaders'],'nativeCompiledShaders':s['compiledShaders'],
  'allSixThreadsExited':True,'nativeShaderObjectsRemaining':0,'allFrozenHashesMatched':True,'strictSignatureVerified':True,
  'shaderCompilationQualified':a.compile,'compiledShaderLibrariesQualified':a.libraries,'compiledRenderPipelineQualified':a.libraries,'drawnFrameQualified':False,'gtaVTested':False,'fpsMeasured':False,'unpluggedColdLaunchQualified':False}
 (out/'shader-device-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()

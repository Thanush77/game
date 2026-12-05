#!/usr/bin/env python3
"""Build/sign the isolated existing HALLOW Test lane using baked libraries only."""
import argparse
from datetime import datetime,timezone
import fnmatch,hashlib,json,plistlib,re,shutil,subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];BUNDLE='local.HaloCubeNode';UDID='00008150-0011394A0E61401C'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def capture(cmd):return subprocess.check_output(list(map(str,cmd)),stderr=subprocess.PIPE,timeout=30)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--intake',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 if any(Path(x.strip()).name in {'make','cmake','clang','clang++','swiftc','swift-frontend','xcodebuild','ld'} for x in capture(['ps','-Ao','comm']).decode().splitlines()):raise ValueError('Build lane occupied')
 profiles=Path.home()/'Library/Developer/Xcode/UserData/Provisioning Profiles';choices=[]
 for path in profiles.glob('*.mobileprovision'):
  d=plistlib.loads(capture(['security','cms','-D','-i',path]));e=d['Entitlements']
  if e.get('application-identifier','').endswith('.'+BUNDLE) and UDID in d.get('ProvisionedDevices',[]) and d['ExpirationDate'].replace(tzinfo=timezone.utc)>datetime.now(timezone.utc):choices.append((d['ExpirationDate'],path,d))
 if not choices:raise ValueError('Unexpired existing HALLOW Test profile required')
 _,profile,info=max(choices,key=lambda x:x[0]);rights=dict(info['Entitlements'])
 appid=rights['application-identifier'];prefix=appid.split('.')[0]
 if 'keychain-access-groups' in rights:
  groups=rights['keychain-access-groups']
  group=prefix+'.'+BUNDLE
  if not any(fnmatch.fnmatchcase(group,g) for g in groups):raise ValueError('Existing profile group mismatch')
  rights['keychain-access-groups']=[group]
 certs={hashlib.sha1(c).hexdigest().upper() for c in info['DeveloperCertificates']}
 identities=capture(['security','find-identity','-v','-p','codesigning']).decode()
 identity=next((s for s in re.findall(r'\b[A-F0-9]{40}\b',identities) if s in certs),None)
 if not identity:raise ValueError('Existing developer key not available')
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);app=out/'BakedShaderProof.app';app.mkdir()
 inputs={};assets={}
 results=json.loads((a.intake/'results.json').read_text())['results']
 for result in results:
  if result['status']!='shader-candidate-prepared':continue
  marker=Path(result['artifact']).resolve();record=json.loads(marker.read_text());stage=record['reflection']['stage'];library=marker.parent/record['output']['path']
  if sha(library)!=record['output']['sha256']:raise ValueError('Baked library changed')
  shutil.copyfile(library,app/(stage+'.metallib'));shutil.copyfile(marker,app/(stage+'-artifact.json'))
  (app/(stage+'-reflection.json')).write_text(json.dumps(record['reflection'],sort_keys=True))
  assets[stage]=sha(library);inputs[str(marker.relative_to(ROOT))]=sha(marker);inputs[str(library.relative_to(ROOT))]=sha(library)
 if set(assets)!={'vertex','pixel'}:raise ValueError('Both actual baker outputs required')
 sources=[ROOT/'jsnow/Bakery/ShaderPixelProof.mm',ROOT/'jsnow/Bakery/BakedShaderProofApp.swift',ROOT/'jsnow/Bakery/ShaderPixelProof.h',Path(__file__).resolve()]
 inputs.update({str(p.relative_to(ROOT)):sha(p) for p in sources})
 build=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
 record={'status':'INCOMPLETE','sourceSHA256':inputs,'bakedLibrarySHA256':assets,'bundleIdentifier':BUNDLE,'buildID':build,
  'profileExpiresUTC':info['ExpirationDate'].isoformat(),'installed':False,'phoneUsed':False,'gameplayQualified':False,'commands':[]}
 lane=ROOT/'Reports/local/wine-pipeline.log'
 with lane.open('a') as f:f.write('\nJSNOW BAKED SHADER IOS sole sequential build '+out.name+'\n')
 def run(cmd,name):
  cmd=list(map(str,cmd));record['commands'].append(cmd)
  with (out/(name+'.stdout')).open('w') as so,(out/(name+'.stderr')).open('w') as se:subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,timeout=180,check=True)
 try:
  sdk=capture(['xcrun','--sdk','iphoneos','--show-sdk-path']).decode().strip()
  obj=out/'pixels.o'
  run(['xcrun','clang++','-std=c++20','-target','arm64-apple-ios18.0','-isysroot',sdk,'-O2','-fobjc-arc','-fblocks','-Wall','-Wextra','-Werror','-c',sources[0],'-o',obj],'pixels-build')
  run(['xcrun','swiftc','-target','arm64-apple-ios18.0','-sdk',sdk,'-swift-version','5','-j','1','-num-threads','1','-O','-parse-as-library','-import-objc-header',sources[2],sources[1],obj,'-lc++','-framework','Metal','-framework','Foundation','-o',app/'BakedShaderProof'],'app-build')
  (app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':BUNDLE,'CFBundleExecutable':'BakedShaderProof','CFBundleDisplayName':'HALLOW Test','CFBundleName':'BakedShaderProof','CFBundlePackageType':'APPL','CFBundleVersion':build,'CFBundleShortVersionString':'1.0','MinimumOSVersion':'18.0','UIDeviceFamily':[1],'LSRequiresIPhoneOS':True,'UILaunchScreen':{}}))
  shutil.copyfile(profile,app/'embedded.mobileprovision');(out/'rights.plist').write_bytes(plistlib.dumps(rights))
  run(['codesign','--force','--sign',identity,'--entitlements',out/'rights.plist','--generate-entitlement-der','--timestamp=none',app],'sign')
  run(['codesign','--verify','--deep','--strict',app],'verify')
  symbols=capture(['xcrun','nm','-u',app/'BakedShaderProof']).decode();(out/'imports.txt').write_text(symbols)
  if any(s in symbols for s in ('SM50','_LLVM','_pthread_jit_write_protect_np')):raise ValueError('Unexpected shader compiler/JIT import')
  if any(sha(ROOT/n)!=h for n,h in inputs.items()):raise ValueError('Build source changed')
  record.update(status='SIGNED_BAKED_METAL_DEPENDENCY_PROOF_NOT_INSTALLED',app=str(app),executableSHA256=sha(app/'BakedShaderProof'),applicationShaderConverterLinked=False)
 finally:
  (out/'receipt.json').write_text(json.dumps(record,indent=2)+'\n')
  with lane.open('a') as f:f.write('JSNOW BAKED SHADER IOS DONE '+record['status']+' lane released\n')
 print(json.dumps({'status':record['status'],'app':str(app)}))

if __name__=='__main__':main()

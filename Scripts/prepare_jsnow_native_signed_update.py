#!/usr/bin/env python3
"""Seal an isolated HALLOW update with the existing matching development profile.

No profile request, account sign-in, device operation, installation, data removal
or build. Keeps the unsigned candidate and original signed application intact.
"""
import argparse
from datetime import datetime,timezone
import hashlib,json,plistlib,re,struct,subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
UDID='00008150-0011394A0E61401C'
BASELINE=ROOT/'Reports/local/jsnow-20261021/hallow-native-build-v1/derived/Build/Products/Release-iphoneos/PCGameRuntime.app'
BASELINE_SHA='866dd30891b429a2e505a542f5ef8efee4315da313dde84c46e70257dfc0d99e'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def text_sha(p):
    b=p.read_bytes()
    if struct.unpack_from('<I',b)[0]!=0xfeedfacf:raise ValueError('Expected thin arm64 Mach-O')
    offset=32
    for _ in range(struct.unpack_from('<I',b,16)[0]):
        cmd,size=struct.unpack_from('<II',b,offset)
        if size<8 or offset+size>len(b):raise ValueError('Invalid Mach-O load command')
        if cmd==0x19:
            for index in range(struct.unpack_from('<I',b,offset+64)[0]):
                section=offset+72+80*index
                if section+80>offset+size:raise ValueError('Invalid section')
                if b[section:section+16].rstrip(b'\0')==b'__text':
                    _,length,start=struct.unpack_from('<QQI',b,section+32)
                    if start+length>len(b):raise ValueError('Invalid text extent')
                    return hashlib.sha256(b[start:start+length]).hexdigest()
        offset+=size
    raise ValueError('Missing text section')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--receipt',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--profile-from',type=Path,default=BASELINE,
        help='Existing officially signed HALLOW app carrying a renewed matching development profile.')
    a=p.parse_args();receipt=json.loads(a.receipt.read_text())
    if receipt['status']!='BUILT_UNSIGNED_NATIVE_INPUT_CANDIDATE' or receipt['exitCode']:
        raise ValueError('Successful source-sealed full app build required')
    for n,h in receipt['sourceSHA256'].items():
        if sha(Path(n))!=h:raise ValueError('Build input changed: '+n)
    derived=Path(receipt['command'][receipt['command'].index('-derivedDataPath')+1])
    source=derived/'Build/Products/Release-iphoneos/PCGameRuntime.app'
    executable=source/'PCGameRuntime'
    if sha(executable)!=receipt['candidateExecutableSHA256'] or sha(BASELINE/'PCGameRuntime')!=BASELINE_SHA:
        raise ValueError('Candidate or preserved original executable changed')
    def output(command):return subprocess.check_output(list(map(str,command)),stderr=subprocess.PIPE,timeout=30)
    old_info=plistlib.loads((BASELINE/'Info.plist').read_bytes())
    info=plistlib.loads((source/'Info.plist').read_bytes())
    for key in ['CFBundleIdentifier','TelegramDatabaseAccessGroup']:
        if info[key]!=old_info[key]:raise ValueError('Update identity differs: '+key)
    if info['CFBundleIdentifier']!='local.PCGameRuntime' or list((source/'Frameworks').glob('*')):
        raise ValueError('Unexpected product or nested code; explicit review required')
    profile_source=a.profile_from.resolve()
    output(['codesign','--verify','--deep','--strict',profile_source])
    source_rights=plistlib.loads(output(['codesign','-d','--entitlements',':-',profile_source]))
    profile=plistlib.loads(output(['security','cms','-D','-i',profile_source/'embedded.mobileprovision']))
    if profile['ExpirationDate'].replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc):
        raise ValueError('Existing profile expired')
    if UDID not in profile.get('ProvisionedDevices',[]):raise ValueError('Phone not in existing profile')
    entitlements=plistlib.loads(output(['codesign','-d','--entitlements',':-',BASELINE]))
    if source_rights!=entitlements:raise ValueError('Renewed profile source changed account/memory rights')
    if info['TelegramDatabaseAccessGroup'] not in entitlements.get('keychain-access-groups',[]):
        raise ValueError('Existing account access group missing')
    if entitlements!=profile['Entitlements']:raise ValueError('Original signing/profile rights differ')
    certs={hashlib.sha1(c).hexdigest().upper()for c in profile['DeveloperCertificates']}
    identities=output(['security','find-identity','-v','-p','codesigning']).decode()
    choices=[h for h in re.findall(r'\b[A-F0-9]{40}\b',identities)if h in certs]
    if not choices:raise ValueError('No existing valid signing identity matches the profile')
    runtime=source/'gta-startup-root';manifest=json.loads((runtime/'startup-inputs.json').read_text())
    if(runtime/'game').exists():raise ValueError('Runtime must not bundle game installation')
    for n,h in manifest['inputSHA256'].items():
        path=Path(n)
        if path.is_absolute()or'..'in path.parts or sha(runtime/path)!=h:raise ValueError('Runtime resource changed')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    app=out/'HALLOW.app';subprocess.run(['cp','-cR',str(source),str(app)],check=True)
    build=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    info['CFBundleVersion']=build;info['PCGDiagnosticBuildID']=build
    (app/'Info.plist').write_bytes(plistlib.dumps(info))
    subprocess.run(['cp',str(profile_source/'embedded.mobileprovision'),str(app/'embedded.mobileprovision')],check=True)
    rights=out/'entitlements.plist';rights.write_bytes(plistlib.dumps(entitlements))
    command=['codesign','--force','--sign',choices[0],'--entitlements',str(rights),
        '--generate-entitlement-der','--timestamp=none',str(app)]
    signed=subprocess.run(command,capture_output=True,text=True,timeout=60)
    (out/'sign.log').write_text(signed.stdout+signed.stderr);signed.check_returncode()
    output(['codesign','--verify','--deep','--strict',app])
    actual=plistlib.loads(output(['codesign','-d','--entitlements',':-',app]))
    if actual!=entitlements or text_sha(executable)!=text_sha(app/'PCGameRuntime'):
        raise ValueError('Signing changed code or account/memory rights')
    if sha(BASELINE/'PCGameRuntime')!=BASELINE_SHA or sha(executable)!=receipt['candidateExecutableSHA256']:
        raise ValueError('Preserved input mutated')
    config={'scope':'Signed update prepared with existing identity/profile; no device operation',
        'buildID':build,'bundleIdentifier':info['CFBundleIdentifier'],'app':str(app),
        'telegramDatabaseAccessGroup':info['TelegramDatabaseAccessGroup'],
        'originalProjectSHA256':sha(ROOT/'PCGameRuntime.xcodeproj/project.pbxproj'),
        'generatedProjectSHA256':sha(ROOT/'PCGameRuntime-jsnow.xcodeproj/project.pbxproj'),
        'sourceBuildReceiptSHA256':sha(a.receipt),'unsignedExecutableSHA256':sha(executable),
        'signedExecutableSHA256':sha(app/'PCGameRuntime'),'textSectionSHA256':text_sha(app/'PCGameRuntime'),
        'preservedOriginalSHA256':BASELINE_SHA,'sourceSHA256':receipt['sourceSHA256'],
        'profileExpirationUTC':profile['ExpirationDate'].replace(tzinfo=timezone.utc).isoformat(),
        'profileSource':str(profile_source),'profileSHA256':sha(profile_source/'embedded.mobileprovision'),
        'runtimeResourceSHA256':manifest['inputSHA256'],'installed':False,'gameplayQualified':False,'fpsQualified':False}
    (out/'configuration.json').write_text(json.dumps(config,indent=2)+'\n')
    print(json.dumps({k:config[k]for k in ['buildID','app','installed','gameplayQualified']}))
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Reuse an unchanged signed diagnostic engine with the original GTA case.

Only the diagnostic dataset selector/resource seal changes. No compilation,
game modification, installation, debugger or gameplay qualification occurs.
"""
import argparse
from datetime import datetime,timezone
import hashlib,json,plistlib,re,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();base=a.build.resolve();out=a.output.resolve()
    if out.exists():raise RuntimeError('Fresh output directory required')
    m=json.loads((base/'manifest.json').read_text());app=base/'RuntimeDeviceProbe.app'
    if not all(m.get(k) for k in ['authoredWindowsFixture','nativeOwnedChildSessionEnabled','offlineWinsockServicesEnabled']):
        raise RuntimeError('Expected the same source-frozen Winsock/session fixture engine')
    for name,digest in m['sourceSHA256'].items():
        if sha(ROOT/name)!=digest:raise RuntimeError('Compiled source changed: '+name)
    if sha(app/'RuntimeDeviceProbe')!=m['executableSHA256']:raise RuntimeError('Engine changed')
    inputs=json.loads((app/'gta-startup-root/startup-inputs.json').read_text())
    for name,digest in inputs['inputSHA256'].items():
        if sha(app/'gta-startup-root'/name)!=digest:raise RuntimeError('Original diagnostic input changed: '+name)
    if inputs.get('completeGameAssetsPresent') is not False or inputs.get('gameFilesModified') is not False:
        raise RuntimeError('Only unchanged partial original inputs supported')
    profile=app/'embedded.mobileprovision'
    signing=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(profile)],stderr=subprocess.DEVNULL))
    if signing['ExpirationDate'].replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc):raise RuntimeError('Expired profile')
    ids={hashlib.sha1(c).hexdigest().upper() for c in signing['DeveloperCertificates']}
    identities=subprocess.check_output(['security','find-identity','-v','-p','codesigning'],text=True)
    identity=next((s for s in re.findall(r'\b[0-9A-F]{40}\b',identities) if s in ids),None)
    if not identity:raise RuntimeError('Matching signing identity unavailable')
    out.mkdir();new=out/'RuntimeDeviceProbe.app';shutil.copytree(app,new)
    inputs.update(mainRelativePath='game/GTA5.exe',mainExecutableSHA256=inputs['gameExecutableSHA256'],authoredWindowsFixture=False)
    (new/'gta-startup-root/startup-inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    ent=out/'Entitlements.plist';ent.write_bytes(plistlib.dumps(signing['Entitlements']))
    with (out/'signing.log').open('w') as log:
        subprocess.run(['codesign','--force','--sign',identity,'--entitlements',str(ent),str(new)],stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run(['codesign','--verify','--strict',str(new)],stdout=log,stderr=subprocess.STDOUT,check=True)
    m.update(status='SIGNED_GTA_CASE_SAME_DIAGNOSTIC_ENGINE_NOT_INSTALLED',recordedAt=datetime.now(timezone.utc).isoformat(),
        authoredWindowsFixture=False,executableSHA256=sha(new/'RuntimeDeviceProbe'),
        reusedEngineManifestSHA256=sha(base/'manifest.json'),resourceSelectorChanged=True)
    m['sourceSHA256'][str(Path(__file__).resolve().relative_to(ROOT))]=sha(Path(__file__).resolve())
    (out/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
    print(json.dumps({'status':m['status'],'app':str(new)}))
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Build only an isolated authored memory-growth fixture, never the game app.

No ceiling increase, native executable helper, debugger attachment or game
files. Physical footprint must be measured externally, not inferred from JS.
"""
import argparse, datetime, hashlib, json, plistlib, re, shutil, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--platform', choices=['mac', 'ios'], default='mac')
    parser.add_argument('--profile', type=Path)
    parser.add_argument('--module-cache', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise RuntimeError('Fresh output required')
    out.mkdir(parents=True)
    app = out/'MemoryGrowth.app'
    contents = app if args.platform == 'ios' else app/'Contents'
    resources = contents if args.platform == 'ios' else contents/'Resources'
    directory = resources/'MemoryProbe'
    directory.mkdir(parents=True)
    sources = ['PCGameRuntime/WebKitGuestEngine/X64Wasm.js', 'Tests/WebKitMemoryGrowthProbe.js',
               'Tests/WebKitMemoryGrowthApp.swift', 'Scripts/build_webkit_memory_probe.py']
    hashes = {n: hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in sources}
    shutil.copyfile(ROOT/sources[0], directory/'engine.js')
    shutil.copyfile(ROOT/sources[1], directory/'probe.js')
    (directory/'index.html').write_text('''<!doctype html><meta charset="utf-8">
<title>Controlled memory growth</title><pre id="status">Starting authored experiment</pre>
<script src="engine.js"></script><script src="probe.js"></script><script>
(async()=>{try {
 const mode=new URL(location.href).searchParams.get('mode')||'nonshared';
 const result=await PCMemoryGrowthProbe.run({mode,onProgress:value=>{
   document.getElementById('status').textContent=value.phase;
   window.webkit.messageHandlers.progress.postMessage(JSON.stringify(value));
 }});
 window.webkit.messageHandlers.result.postMessage(JSON.stringify(result));
}catch(error){window.webkit.messageHandlers.result.postMessage(JSON.stringify({status:'failed',error:String(error),gtaTested:false}));}})();
</script>''')
    sdk = 'iphoneos' if args.platform == 'ios' else 'macosx'
    sdk_path = subprocess.check_output(['xcrun', '--sdk', sdk, '--show-sdk-path'], text=True).strip()
    binary = contents/'MemoryGrowth' if args.platform == 'ios' else contents/'MacOS/MemoryGrowth'
    binary.parent.mkdir(parents=True, exist_ok=True)
    info = {'CFBundleExecutable': 'MemoryGrowth', 'CFBundleIdentifier': 'local.RuntimeDeviceProbe',
            'CFBundleName': 'Memory Growth Diagnostic', 'CFBundleDisplayName': 'Memory Growth Diagnostic',
            'CFBundlePackageType': 'APPL', 'CFBundleVersion': datetime.datetime.now().strftime('%Y%m%d%H%M%S'),
            'CFBundleShortVersionString': '1.0'}
    command = ['xcrun', '--sdk', sdk, 'swiftc', '-O', '-parse-as-library', '-sdk', sdk_path,
               '-module-cache-path', str(args.module_cache.resolve()), str(ROOT/sources[2]), '-o', str(binary)]
    if args.platform == 'ios':
        if args.profile is None:
            raise RuntimeError('Matching isolated profile required')
        profile = plistlib.loads(subprocess.check_output(['security', 'cms', '-D', '-i', str(args.profile)], stderr=subprocess.DEVNULL))
        if profile['ExpirationDate'].replace(tzinfo=datetime.timezone.utc) <= datetime.datetime.now(datetime.timezone.utc):
            raise RuntimeError('Expired diagnostic profile')
        if not profile['Entitlements'].get('application-identifier', '').endswith('.local.RuntimeDeviceProbe'):
            raise RuntimeError('Profile must match isolated probe')
        certificates = {hashlib.sha1(c).hexdigest().upper() for c in profile['DeveloperCertificates']}
        identities = subprocess.check_output(['security', 'find-identity', '-v', '-p', 'codesigning'], text=True)
        identity = next((s for s in re.findall(r'\b[0-9A-F]{40}\b', identities) if s in certificates), None)
        if identity is None:
            raise RuntimeError('Matching signing identity unavailable')
        command += ['-target', 'arm64-apple-ios18.0']
        info.update({'MinimumOSVersion': '18.0', 'LSRequiresIPhoneOS': True, 'UIDeviceFamily': [1],
                     'UIFileSharingEnabled': True, 'UISupportedInterfaceOrientations': ['UIInterfaceOrientationPortrait',
                         'UIInterfaceOrientationLandscapeLeft', 'UIInterfaceOrientationLandscapeRight']})
    else:
        info['CFBundleIdentifier'] = 'local.MemoryGrowthMac'
    (contents/'Info.plist').write_bytes(plistlib.dumps(info))
    result = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(result.stdout+result.stderr)
    result.check_returncode()
    if args.platform == 'ios':
        shutil.copyfile(args.profile, app/'embedded.mobileprovision')
        ent = {k: v for k, v in profile['Entitlements'].items() if k in [
            'application-identifier', 'com.apple.developer.team-identifier', 'get-task-allow', 'keychain-access-groups']}
        ent_path = out/'entitlements.plist'; ent_path.write_bytes(plistlib.dumps(ent))
        subprocess.run(['codesign', '--force', '--sign', identity, '--entitlements', str(ent_path), str(app)], check=True)
        subprocess.run(['codesign', '--verify', '--strict', str(app)], check=True)
    else:
        subprocess.run(['codesign', '--force', '--sign', '-', str(app)], check=True)
    if any(hashlib.sha256((ROOT/n).read_bytes()).hexdigest() != h for n, h in hashes.items()):
        raise RuntimeError('Source changed during build')
    manifest = {'sources': hashes, 'platform': args.platform, 'app': str(app),
                'executableSHA256': hashlib.sha256(binary.read_bytes()).hexdigest(),
                'resources': {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in directory.iterdir()},
                'physicalIPhoneTested': False, 'gtaTested': False, 'processFootprintMeasured': False}
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps({'app': str(app), 'platform': args.platform}))


if __name__ == '__main__':
    main()

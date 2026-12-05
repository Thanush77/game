#!/usr/bin/env python3
"""Renew official development signing for a preserved HALLOW package.

Xcode builds a minimal provisioning target, never installed. Its new profile
signs an APFS clone of the existing HALLOW bundle. No runtime rebuild, device
operation, credential export, uninstall or account/game data operation occurs.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import re
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
UDID = '00008150-0011394A0E61401C'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def output(command):
    return subprocess.check_output(list(map(str, command)), stderr=subprocess.PIPE, timeout=30)


def sections(path):
    """Hash all Mach-O section bytes, excluding the code-signing envelope."""
    data = path.read_bytes()
    if struct.unpack_from('<I', data)[0] != 0xfeedfacf:
        raise ValueError('Thin arm64 Mach-O required')
    found = {}
    offset = 32
    for _ in range(struct.unpack_from('<I', data, 16)[0]):
        command, size = struct.unpack_from('<II', data, offset)
        if size < 8 or offset + size > len(data):
            raise ValueError('Invalid Mach-O')
        if command == 0x19:
            for index in range(struct.unpack_from('<I', data, offset + 64)[0]):
                pos = offset + 72 + 80 * index
                if pos + 80 > offset + size:
                    raise ValueError('Invalid section')
                section, segment = struct.unpack_from('<16s16s', data, pos)
                _, length, start = struct.unpack_from('<QQI', data, pos + 32)
                flags = struct.unpack_from('<I', data, pos + 64)[0]
                # Zero-fill sections have no file bytes.
                if flags & 0xff in (1, 0xc, 0x12):
                    continue
                if start + length > len(data):
                    raise ValueError('Invalid section extent')
                key = segment.rstrip(b'\0').decode() + '/' + section.rstrip(b'\0').decode()
                if key in found:
                    raise ValueError('Duplicate section')
                found[key] = hashlib.sha256(data[start:start + length]).hexdigest()
        offset += size
    if '__TEXT/__text' not in found:
        raise ValueError('No native text')
    return found


def resources(app, executable):
    result = {}
    for path in app.rglob('*'):
        relative = path.relative_to(app).as_posix()
        if path.is_symlink():
            raise ValueError('Unexpected bundle symlink')
        if not path.is_file() or relative in (executable, 'Info.plist', 'embedded.mobileprovision') or relative.startswith('_CodeSignature/'):
            continue
        result[relative] = sha(path)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--configuration', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    for row in output(['ps', '-Ao', 'comm=']).decode().splitlines():
        if Path(row.strip()).name in {'xcodebuild', 'swiftc', 'swift-frontend', 'clang', 'make', 'cmake', 'ld'}:
            raise ValueError('Build lane occupied')
    config = json.loads(args.configuration.read_text())
    original = Path(config['app']).resolve()
    info = plistlib.loads((original / 'Info.plist').read_bytes())
    executable = info['CFBundleExecutable']
    if info['CFBundleIdentifier'] != 'local.PCGameRuntime' or str(info['CFBundleVersion']) != config['buildID']:
        raise ValueError('Preserved main HALLOW build required')
    if sha(original / executable) != config['signedExecutableSHA256']:
        raise ValueError('Original executable does not match its receipt')
    if list((original / 'Frameworks').glob('*')):
        raise ValueError('Nested code needs separate signing review')
    output(['codesign', '--verify', '--deep', '--strict', original])
    rights = plistlib.loads(output(['codesign', '-d', '--entitlements', ':-', original]))
    team = rights['com.apple.developer.team-identifier']
    if rights['application-identifier'] != team + '.local.PCGameRuntime' or info['TelegramDatabaseAccessGroup'] not in rights['keychain-access-groups']:
        raise ValueError('Original account identity mismatch')
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    out.chmod(0o700)
    before = resources(original, executable)
    code = sections(original / executable)
    build = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    receipt = {'status': 'INCOMPLETE', 'buildID': build, 'bundleIdentifier': 'local.PCGameRuntime',
               'previousBuild': config['buildID'], 'originalExecutableSHA256': sha(original / executable),
               'configurationSHA256': sha(args.configuration), 'installed': False, 'runtimeRebuilt': False,
               'gameplayQualified': False, 'fpsQualified': False}
    project = out / 'Profile.xcodeproj'
    project.mkdir()
    (out / 'main.c').write_text('int main(void) { return 0; }\n')
    (out / 'Rights.plist').write_bytes(plistlib.dumps(rights))
    stubinfo = {'CFBundleIdentifier': 'local.PCGameRuntime', 'CFBundleExecutable': 'Profile',
                'CFBundlePackageType': 'APPL', 'CFBundleVersion': build,
                'CFBundleShortVersionString': '16', 'LSRequiresIPhoneOS': True,
                'MinimumOSVersion': '18.0', 'UIDeviceFamily': [1, 2]}
    (out / 'Info.plist').write_bytes(plistlib.dumps(stubinfo))
    (project / 'project.pbxproj').write_text('''// !$*UTF8*$!
{ archiveVersion = 1; classes = {}; objectVersion = 56; objects = {
000000000000000000000001 = {isa = PBXProject; buildConfigurationList = 000000000000000000000010; compatibilityVersion = "Xcode 14.0"; mainGroup = 000000000000000000000002; productRefGroup = 000000000000000000000003; projectDirPath = ""; projectRoot = ""; targets = (000000000000000000000004,);};
000000000000000000000002 = {isa = PBXGroup; children = (000000000000000000000005,000000000000000000000003,); sourceTree = "<group>";};
000000000000000000000003 = {isa = PBXGroup; children = (000000000000000000000006,); name = Products; sourceTree = "<group>";};
000000000000000000000004 = {isa = PBXNativeTarget; buildConfigurationList = 000000000000000000000011; buildPhases = (000000000000000000000008,000000000000000000000009,); buildRules = (); dependencies = (); name = Profile; productName = Profile; productReference = 000000000000000000000006; productType = "com.apple.product-type.application";};
000000000000000000000005 = {isa = PBXFileReference; lastKnownFileType = sourcecode.c.c; path = main.c; sourceTree = "<group>";};
000000000000000000000006 = {isa = PBXFileReference; explicitFileType = wrapper.application; path = Profile.app; sourceTree = BUILT_PRODUCTS_DIR;};
000000000000000000000007 = {isa = PBXBuildFile; fileRef = 000000000000000000000005;};
000000000000000000000008 = {isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = (000000000000000000000007,); runOnlyForDeploymentPostprocessing = 0;};
000000000000000000000009 = {isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0;};
000000000000000000000010 = {isa = XCConfigurationList; buildConfigurations = (000000000000000000000012,); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;};
000000000000000000000011 = {isa = XCConfigurationList; buildConfigurations = (000000000000000000000013,); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;};
000000000000000000000012 = {isa = XCBuildConfiguration; buildSettings = {SDKROOT = iphoneos; IPHONEOS_DEPLOYMENT_TARGET = 18.0;}; name = Release;};
000000000000000000000013 = {isa = XCBuildConfiguration; buildSettings = {PRODUCT_NAME = Profile; PRODUCT_BUNDLE_IDENTIFIER = local.PCGameRuntime; INFOPLIST_FILE = Info.plist; CODE_SIGN_ENTITLEMENTS = Rights.plist; CODE_SIGN_STYLE = Automatic; TARGETED_DEVICE_FAMILY = "1,2";}; name = Release;};
}; rootObject = 000000000000000000000001; }
''')
    products = out / 'products'
    command = ['xcodebuild', '-project', str(project), '-target', 'Profile', '-configuration', 'Release',
               '-sdk', 'iphoneos', '-arch', 'arm64', '-jobs', '2', '-allowProvisioningUpdates',
               '-allowProvisioningDeviceRegistration', 'DEVELOPMENT_TEAM=' + team,
               'CODE_SIGN_IDENTITY=Apple Development', 'SYMROOT=' + str(products),
               'OBJROOT=' + str(out / 'intermediates'), 'COMPILER_INDEX_STORE_ENABLE=NO', 'build']
    receipt['command'] = command
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:
        log.write('\nHALLOW PROFILE RENEWAL ' + build + ' sole official Xcode provisioning target jobs2; no runtime rebuild\n')
    try:
        with (out / 'xcode-private.log').open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=300)
        profilepath = products / 'Release-iphoneos/Profile.app/embedded.mobileprovision'
        profile = plistlib.loads(output(['security', 'cms', '-D', '-i', profilepath]))
        if profile['ExpirationDate'].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc) or UDID not in profile.get('ProvisionedDevices', []):
            raise ValueError('Fresh profile must include the existing iPhone')
        if any(profile['Entitlements'].get(key) != value for key, value in rights.items()):
            raise ValueError('Renewed profile changed existing account/memory rights')
        certs = {hashlib.sha1(c).hexdigest().upper() for c in profile['DeveloperCertificates']}
        ids = output(['security', 'find-identity', '-v', '-p', 'codesigning']).decode()
        choices = [s for s in re.findall(r'\b[A-F0-9]{40}\b', ids) if s in certs]
        if not choices:
            raise ValueError('Matching valid development identity unavailable')
        app = out / 'HALLOW.app'
        subprocess.run(['cp', '-cR', str(original), str(app)], check=True)
        updated = dict(info, CFBundleVersion=build, PCGDiagnosticBuildID=build)
        (app / 'Info.plist').write_bytes(plistlib.dumps(updated))
        (app / 'embedded.mobileprovision').write_bytes(profilepath.read_bytes())
        output(['codesign', '--force', '--sign', choices[0], '--entitlements', out / 'Rights.plist',
                '--generate-entitlement-der', '--timestamp=none', app])
        output(['codesign', '--verify', '--deep', '--strict', app])
        actual = plistlib.loads(output(['codesign', '-d', '--entitlements', ':-', app]))
        if actual != rights or sections(app / executable) != code or resources(app, executable) != before:
            raise ValueError('Account rights, executable sections or bundle resources changed')
        if sha(original / executable) != receipt['originalExecutableSHA256'] or resources(original, executable) != before:
            raise ValueError('Preserved original was modified')
        receipt.update(status='READY_RENEWED_HALLOW_DEVELOPMENT_UPDATE', app=str(app),
                       profileExpires=profile['ExpirationDate'].isoformat(),
                       executableSHA256=sha(app / executable), executableSections=code,
                       resourceSHA256=before, resourcesUnchanged=True,
                       accountAndMemoryRightsUnchanged=True, originalPreserved=True,
                       provisioningTargetInstalled=False)
    except Exception as error:
        receipt['errorType'] = type(error).__name__
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        with lane.open('a') as log:
            log.write('HALLOW PROFILE RENEWAL DONE ' + receipt['status'] + ' lane released\n')
    print(json.dumps({key: receipt[key] for key in ('status', 'buildID', 'profileExpires', 'installed')}))


if __name__ == '__main__':
    main()

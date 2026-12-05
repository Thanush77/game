#!/usr/bin/env python3
"""Add bounded Phase3 experiments to the existing generated HALLOW project.
Preserves bundle ID, signing, entitlements and account data. Does not build/install.
"""
import hashlib
import plistlib
import argparse
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--build-id', default=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S'))
args = parser.parse_args()
if not args.build_id.isdigit(): parser.error('Build ID must be numeric')
PROJECT = ROOT / 'PCGameRuntime-jsnow.xcodeproj/project.pbxproj'
STAGE = ROOT / 'Reports/local/halo-phase3-20261024'
STAGE.mkdir(parents=True, exist_ok=True)
backup = STAGE / 'project.before-phase3.pbxproj'
if not backup.exists(): backup.write_bytes(PROJECT.read_bytes())
project = plistlib.loads(PROJECT.read_bytes())
objects = project['objects']
target = next(o for o in objects.values() if o.get('isa') == 'PBXNativeTarget' and o.get('name') == 'PCGameRuntime')
source_phase = next(objects[k] for k in target['buildPhases'] if objects[k]['isa'] == 'PBXSourcesBuildPhase')
resource_phase = next(objects[k] for k in target['buildPhases'] if objects[k]['isa'] == 'PBXResourcesBuildPhase')
main_group = objects[objects[project['rootObject']]['mainGroup']]
def add(path, phase, kind):
    ref = next((k for k,v in objects.items() if v.get('isa')=='PBXFileReference' and v.get('path')==path), None)
    ref = ref or hashlib.sha256(('phase3:ref:'+path).encode()).hexdigest()[:24].upper()
    build = next((k for k,v in objects.items() if v.get('isa')=='PBXBuildFile' and v.get('fileRef')==ref), None)
    build = build or hashlib.sha256(('phase3:build:'+path).encode()).hexdigest()[:24].upper()
    objects[ref] = {'isa':'PBXFileReference', 'lastKnownFileType':kind, 'path':path, 'sourceTree':'SOURCE_ROOT'}
    objects[build] = {'isa':'PBXBuildFile', 'fileRef':ref}
    if build not in phase['files']: phase['files'].append(build)
    if ref not in main_group['children']: main_group['children'].append(ref)
for path in sorted((ROOT/'Phase3/Sources/HaloExperiments').glob('*.swift')):
    add(str(path.relative_to(ROOT)), source_phase, 'sourcecode.swift')
add('PCGameRuntime/App/HaloPhase3View.swift', source_phase, 'sourcecode.swift')
add('Phase3/PrivacyInfo.xcprivacy', resource_phase, 'text.xml')
configs = objects[target['buildConfigurationList']]['buildConfigurations']
old_info = objects[configs[0]]['buildSettings']['INFOPLIST_FILE']
info = plistlib.loads((ROOT/old_info).read_bytes())
info['CFBundleVersion'] = args.build_id
info['CFBundleShortVersionString'] = '16'
info_path = STAGE/'Info.plist'
info_path.write_bytes(plistlib.dumps(info))
for config in configs: objects[config]['buildSettings']['INFOPLIST_FILE'] = str(info_path.relative_to(ROOT))
PROJECT.write_bytes(plistlib.dumps(project, sort_keys=False))
print('Prepared existing HALLOW project; private original project backup retained; no device action.')

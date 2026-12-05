#!/usr/bin/env python3
"""Add the checked WebKit runtime to the existing HALLOW target in place.

Preserves the user's current UI/brand/build settings and the probe target.
Runtime resources contain Windows libraries and manifests only; game files
are fetched through the player's Telegram cache at runtime.
"""
import argparse, hashlib, json, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--resources', type=Path, required=True)
    p.add_argument('--backup', type=Path, required=True)
    a = p.parse_args()
    resources = a.resources.resolve()
    if not (resources / 'game-inputs.json').is_file(): raise RuntimeError('Prepared WindowsGame resources required')
    project = ROOT / 'PCGameRuntime.xcodeproj/project.pbxproj'
    original = project.read_text()
    if not a.backup.exists(): a.backup.write_text(original)
    data = json.loads(subprocess.check_output(['plutil', '-convert', 'json', '-o', '-', str(project)]))
    objects = data['objects']
    target = next(v for v in objects.values() if v.get('isa') == 'PBXNativeTarget' and v.get('name') == 'PCGameRuntime')
    phases = {objects[i]['isa']: i for i in target['buildPhases']}
    configs = objects[target['buildConfigurationList']]['buildConfigurations']
    main_group = objects[data['rootObject']]['mainGroup']
    uid = lambda name: hashlib.sha256(('hallow-webkit:' + name).encode()).hexdigest()[:24].upper()
    sources = [
        'PCGameRuntime/App/HallowWebKitGameSession.swift', 'PCGameRuntime/App/HallowWebKitLaunch.swift',
        'PCGameRuntime/App/TelegramGameStore.swift', 'CloudGaming/gameStream/HallowSavedCatalog.swift', 'Tests/WebKitX64HostService.swift',
        'PCGameRuntime/WebKitGuestEngine/NTFileHost.swift', 'PCGameRuntime/WebKitGuestEngine/GameFileService.swift',
        'PCGameRuntime/WebKitGuestEngine/CloudFileLease.swift', 'PCGameRuntime/WebKitGuestEngine/CloudPlaceholderLayout.swift',
        'PCGameRuntime/WebKitGuestEngine/MetalHost.m', 'PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.c',
        'PCGameRuntime/WebKitGuestEngine/ShaderHost.m', 'PCGameRuntime/WebKitGuestEngine/WebKitShaderSnapshots.c',
        'PCGameRuntime/WebKitGuestEngine/ShaderNativeProvider.c', 'RuntimeDeviceProbe/JitFreeShaderBridge.c',
        'Tests/WebKitMetalPublicProvider.m', 'RuntimeDeviceProbe/JitFreeMetalSurfaceProvider.m',
        'RuntimeDeviceProbe/PCGamesCloudFiles.c', 'RuntimeDeviceProbe/PCGamesCloudEngine.c']
    text = original
    def append(section, value):
        nonlocal text
        marker = '/* End ' + section + ' section */'
        if marker not in text: raise RuntimeError('Missing section: ' + section)
        text = text.replace(marker, value + '\n' + marker, 1)
    def insert_list(identifier, field, value):
        nonlocal text
        pattern = r'(' + identifier + r'(?: /\*[^\n]*?\*/)? = \{[\s\S]*?\b' + field + r' = \(\n)'
        text, n = re.subn(pattern, lambda m: m[1] + value, text, count=1)
        if n != 1: raise RuntimeError('Missing list: ' + identifier + '.' + field)
    for name in sources:
        if any(o.get('path') == name and o.get('isa') == 'PBXFileReference' for o in objects.values()):
            # Existing shared Metal bridge stays compiled once in HALLOW.
            continue
        if not (ROOT / name).is_file(): raise RuntimeError('Missing source: ' + name)
        ref, build = uid(name), uid('build:' + name)
        if ref in text: continue
        kind = 'sourcecode.swift' if name.endswith('.swift') else 'sourcecode.c.objc' if name.endswith('.m') else 'sourcecode.c.c'
        flags = (' settings = {COMPILER_FLAGS = "-fobjc-arc"; };' if name=='RuntimeDeviceProbe/JitFreeMetalSurfaceProvider.m' else
                 ' settings = {COMPILER_FLAGS = "-fno-objc-arc"; };' if name.endswith('.m') else '')
        append('PBXFileReference', f'\t\t{ref} /* {name} */ = {{isa = PBXFileReference; lastKnownFileType = {kind}; path = "{name}"; sourceTree = SOURCE_ROOT; }};')
        append('PBXBuildFile', f'\t\t{build} /* {name} in Sources */ = {{isa = PBXBuildFile; fileRef = {ref};{flags} }};')
        insert_list(main_group, 'children', f'\t\t\t\t{ref} /* {name} */,\n')
        insert_list(phases['PBXSourcesBuildPhase'], 'files', f'\t\t\t\t{build} /* {name} */,\n')
    ref, build = uid('WindowsGame'), uid('build:WindowsGame')
    if ref not in text:
        append('PBXFileReference', f'\t\t{ref} /* WindowsGame */ = {{isa = PBXFileReference; lastKnownFileType = folder; path = "{resources}"; sourceTree = "<absolute>"; }};')
        append('PBXBuildFile', f'\t\t{build} /* WindowsGame in Resources */ = {{isa = PBXBuildFile; fileRef = {ref}; }};')
        insert_list(main_group, 'children', f'\t\t\t\t{ref} /* WindowsGame */,\n')
        insert_list(phases['PBXResourcesBuildPhase'], 'files', f'\t\t\t\t{build} /* WindowsGame */,\n')
    else:
        text = re.sub(r'(' + ref + r'[^\n]*?path = )"[^"]+"', lambda m: m[1] + json.dumps(str(resources)), text, count=1)
    for identifier in configs:
        pattern = r'(' + identifier + r'[^\n]*? = \{[\s\S]*?buildSettings = \{)([\s\S]*?)(\n\t\t\t\};)'
        match = re.search(pattern, text)
        if not match: raise RuntimeError('Missing main target configuration')
        settings = match[2]
        # Manual development signing packages one real optimized executable,
        # as in the qualified product build. Xcode's debug-loader dylib needs
        # a separate signature and is inappropriate for this packaging path.
        for key, value in [('ENABLE_DEBUG_DYLIB', 'NO'), ('SWIFT_OPTIMIZATION_LEVEL', '"-O"')]:
            if re.search(r'\b' + key + r' = [^;]+;', settings):
                settings = re.sub(r'\b' + key + r' = [^;]+;', key + ' = ' + value + ';', settings)
            else:
                settings += '\n\t\t\t\t' + key + ' = ' + value + ';'
        settings = re.sub(r'CODE_SIGN_ENTITLEMENTS = [^;]+;',
            'CODE_SIGN_ENTITLEMENTS = PCGameRuntime/Hallow.entitlements;', settings)
        settings = re.sub(r'(SWIFT_ACTIVE_COMPILATION_CONDITIONS = ")([^"]*)";',
            lambda m: m[1] + m[2] + ('' if 'PC_WEBKIT_GAME_MAIN' in m[2] else ' PC_WEBKIT_GAME_MAIN PC_WEBKIT_GAME_FILES') + '";', settings)
        if 'PC_WEBKIT_GAME_MAIN=1' not in settings:
            settings = settings.replace('GCC_PREPROCESSOR_DEFINITIONS = (', 'GCC_PREPROCESSOR_DEFINITIONS = ("PC_WEBKIT_GAME_MAIN=1", "PC_WK_ORIGINAL_SHADERS=1",')
        # Match the source-qualified copied-data graphics harness. Without
        # these opt-ins the bridge can create D3D setup objects but rejects
        # texture creation and DXMT's real rendering/blit command batches.
        for define in ['PC_JF_METAL_GAME_RENDER=1', 'PC_JF_METAL_GAME_TEXTURES=1',
                       'PC_JF_METAL_EXTENDED_HANDLES=1']:
            if define not in settings:
                settings = settings.replace('GCC_PREPROCESSOR_DEFINITIONS = (',
                    'GCC_PREPROCESSOR_DEFINITIONS = (' + json.dumps(define) + ', ')
        text = text[:match.start(2)] + settings + text[match.end(2):]
    project.write_text(text)
    subprocess.run(['plutil', '-lint', str(project)], check=True)
    print(json.dumps({'target': 'HALLOW', 'bundleIdentifier': 'local.PCGameRuntime', 'cloudOnly': True,
                      'resources': str(resources), 'projectSHA256': hashlib.sha256(project.read_bytes()).hexdigest()}))

if __name__ == '__main__': main()

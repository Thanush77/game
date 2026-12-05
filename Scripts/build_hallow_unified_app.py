#!/usr/bin/env python3
"""Build HALLOW's existing account/upload/JSNOW preparation UI, unsigned only.

Uses a separate project. Never installs, re-signs the installed app, reads its
container, connects Telegram or starts a local game runtime. Legacy transport
components remain linked; the unified product selects native preparation and
does not contact a broker/worker. Native AAA launch remains unqualified.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
import build_hallow_gamestream as core

ROOT = Path(__file__).resolve().parents[1]
STREAM = ROOT / 'CloudGaming/gameStream'
ISOLATED = ROOT / 'Reports/local/webkit-memory-20261014/game 2/jsnow/ios/JsnowPlayer'
SWIFT = ['HallowCloudAPI.swift', 'HallowCloudPlaySession.swift', 'HallowCloudUpload.swift',
         'HallowGameStreamPlayer.swift', 'HallowStreamFrameOrder.swift', 'HallowStreamCPUUsage.swift',
         'HallowStreamDisplayFormat.swift', 'HallowGameStreamControl.swift', 'HallowGameStreamHTTP.swift',
         'HallowExistingTelegram.swift','HallowNativeUpload.swift','HallowGamePreparation.swift','HallowLegacyBakeInput.swift',
         'HallowVerifiedGameSource.swift','HallowRemoteGamePreparation.swift',
         'HallowTelegramMediaAccess.swift']
C = ['HallowGameStreamSession.c', 'HallowH264Adapter.c', 'HallowOpusAdapter.c', 'HallowPairCrypto.c']


def encode(value):
    if isinstance(value, dict):
        return '{\n' + '\n'.join(json.dumps(k)+' = '+encode(v)+';' for k,v in value.items()) + '\n}'
    if isinstance(value, list): return '('+', '.join(encode(v) for v in value)+')'
    if isinstance(value, bool): return '1' if value else '0'
    if isinstance(value, int): return str(value)
    return json.dumps(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--telegram-media-experiment', action='store_true',
                        help='Include the development-only existing-account media adapter; does not start a call')
    parser.add_argument('--jsnow-shared-world', action='store_true',
                        help='Compile opt-in bounded native world/input components; does not enable unsupported games')
    parser.add_argument('--phase0-native-build',type=Path,
                        help='Link the verified small-title native adapter; no game PAK is bundled')
    parser.add_argument('--phase0-package',type=Path,
                        help='Staged matching title data, used only for original license notices')
    parser.add_argument('--stored-view-engine',action='store_true',
                        help='Play the native title through the JSNOW stored-view engine (Experiments/JSNOWCells) instead of the first player')
    args = parser.parse_args()
    if bool(args.phase0_native_build) != bool(args.phase0_package):
        raise ValueError('The native adapter and its verified notice package must be supplied together')
    if args.stored_view_engine and not args.phase0_native_build:
        raise ValueError('The stored-view engine needs the native title host')
    busy = {'xcodebuild','swiftc','swift-frontend','clang','clang++','make','cmake','ld'}
    if any(Path(p.strip()).name in busy for p in core.output(['ps','-Ao','comm']).splitlines()):
        raise SystemExit('Build lane occupied')
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    default = ROOT / 'PCGameRuntime.xcodeproj/project.pbxproj'
    prior = core.sha(default) if default.is_file() else None
    original_info = ROOT / 'PCGameRuntime/Resources/Info.plist'
    info_before = core.sha(original_info)
    report = {'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'jobs':2,
              'bundleIdentifier':'local.PCGameRuntime','signed':False,'installed':False,'phoneUsed':False,
              'telegramContacted':False,'gameExecuted':False,'gameplay120Qualified':False,'commands':[]}
    report['telegramMediaExperimentIncluded'] = args.telegram_media_experiment
    report['jsnowSharedWorldIncluded'] = args.jsnow_shared_world
    report['jsnowSharedWorldActivated'] = False
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nHALLOW UNIFIED APP '+report['startedUTC']+' sole xcodebuild jobs2 '+out.name+'\n')
    def run(command, logfile, timeout=120):
        command = list(map(str,command)); report['commands'].append(command)
        with (out/logfile).open('w') as f:
            subprocess.run(command,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)
    try:
        base = ROOT/'Reports/local/hallow-worker-20261024'
        dependencies = {}
        libraries = [base/'gamestream-repro-ios-v1/build/libmoonlight-common-c.a',
                     base/'gamestream-repro-ios-v1/build/enet/libenet.a',base/'opus-ios-v1/build/libopus.a',
                     ROOT/'ThirdParty/build/openssl-ios-install/lib/libcrypto.a']
        transport = json.loads((base/'gamestream-repro-ios-v1/receipt.json').read_bytes())
        lock = json.loads((STREAM/'source-lock.json').read_bytes())
        upstream = ROOT/'ThirdParty/downloads/moonlight-common-c-421bd74'
        if not transport.get('buildSucceeded') or core.fingerprint(upstream,lock) != transport['sourceSHA256']:
            raise RuntimeError('Pinned transport source does not match its build')
        for path in libraries[:2]:
            if core.sha(path) != transport['artifactsSHA256'][str(path.relative_to(base/'gamestream-repro-ios-v1'))]:
                raise RuntimeError('Pinned transport archive changed')
        if core.sha(libraries[2]) != json.loads((base/'opus-ios-v1/receipt.json').read_bytes())['archiveSHA256']:
            raise RuntimeError('Pinned Opus archive changed')
        for path in libraries+[ROOT/'ThirdParty/build/tdlib-ios/libPCGRTelegramNamespaced.a']:
            dependencies[str(path.relative_to(ROOT))] = core.sha(path)
        native_sources = []
        native_resources = []
        if args.phase0_native_build:
            native = json.loads((args.phase0_native_build/'receipt.json').read_bytes())
            if native['status'] != 'NATIVE_GAME_HOST_COMPILED_AND_LINKED_FOR_ARM64_IOS_NOT_DEPLOYED':
                raise ValueError('Verified linked ARM64 iOS title required')
            for name,digest in native['sourceSHA256'].items():
                if core.sha(ROOT/name) != digest: raise ValueError('Native host source changed')
            archive = Path(native['archive'])
            if core.sha(archive) != native['archiveSHA256']: raise ValueError('Native host archive changed')
            dependencies[str(archive.relative_to(ROOT))] = native['archiveSHA256'];libraries.append(archive)
            package = args.phase0_package.resolve()
            manifest = json.loads((package/'jsnow-prepared-title-v1.json').read_bytes())
            notice = next(f for f in manifest['files'] if f['path']=='LICENSES.txt')
            if manifest['runtime'] != 'jsnow-librequake-native-v1' or core.sha(package/'LICENSES.txt') != notice['sha256']:
                raise ValueError('Matching native title notices required')
            notice_target = out/'LibreQuake-LICENSES.txt';shutil.copyfile(package/'LICENSES.txt',notice_target)
            run(['xcrun','-sdk','iphoneos','metal','-std=metal3.1','--target=air64-apple-ios18.0','-c',
                 ROOT/'jsnow/Phase0/Display.metal','-o',out/'display.air'],'display-shader.log')
            run(['xcrun','-sdk','iphoneos','metallib',out/'display.air','-o',out/'display.metallib'],'display-library.log')
            native_resources = [notice_target,out/'display.metallib']
            native_sources = [STREAM/'HallowPreparedTitle.swift',STREAM/'HallowNativeSaves.swift',
                              ROOT/'jsnow/Phase0/NativePlayer.swift',ROOT/'jsnow/Phase0/PlayerBridge.c',ROOT/'jsnow/Phase0/AudioRing.c']
            report.update(preparedNativeRuntimeLinked=True,nativeArchiveSHA256=native['archiveSHA256'],
                          gamePAKsBundled=False,phase0Complete=False,liveTelegram=False)
        report['storedViewEngineIncluded'] = args.stored_view_engine
        if args.stored_view_engine:
            # The engine's Swift sources are compiled into the app. The bridge export reads the title's state, so it is
            # compiled here against the same engine headers and linked next to the pinned host archive (which is not changed).
            cells = ROOT/'Experiments/JSNOWCells/Sources'; bridge = ROOT/'Experiments/JSNOWNeuralWorld/bridge_host.c'
            engine = ROOT/'ThirdParty/downloads/jsnow-phase0-tyrquake/tyrquake-67db338ff4d27fdbcead61d4e54938d758ae62cb'
            sdk = core.output(['xcrun','--sdk','iphoneos','--show-sdk-path']).strip()
            run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=gnu11','-O2','-fno-strict-aliasing',
                 '-DHAVE_STDINT_H','-DHAVE_INTTYPES_H','-D__LIBRETRO__','-DNQ_HACK','-I'+str(engine/'common'),
                 '-I'+str(engine/'libretro-common/include'),'-I'+str(ROOT/'jsnow/Phase0'),'-I'+str(bridge.parent),
                 '-c',bridge,'-o',out/'bridge_host.o'],'bridge-compile.log')
            run(['xcrun','libtool','-static','-o',out/'libjsnowbridge.a',out/'bridge_host.o'],'bridge-archive.log')
            libraries.append(out/'libjsnowbridge.a')
            native_sources += [cells/'Core.swift',cells/'Normals.swift',cells/'Prepare.swift',cells/'App.swift',
                               STREAM/'HallowStoredViewPlayer.swift']
            report['storedViewBridgeSHA256'] = {str(bridge.relative_to(ROOT)):core.sha(bridge),
                str(bridge.with_suffix('.h').relative_to(ROOT)):core.sha(bridge.with_suffix('.h')),'libjsnowbridge.a':core.sha(out/'libjsnowbridge.a')}
        project_name = 'PCGameRuntime-Prepared' if args.phase0_native_build else 'PCGameRuntime-GameStream'
        run(['python3',ROOT/'Scripts/generate_project.py','--telegram-client','--project-name',project_name],'project.log')
        project = ROOT/(project_name+'.xcodeproj')
        doc = json.loads(core.output(['plutil','-convert','json','-o','-',str(project/'project.pbxproj')]))
        objects = doc['objects']; uid = lambda text:hashlib.sha256(text.encode()).hexdigest()[:24].upper()
        # Keep the original account and the streaming-only foreground uploader,
        # client/UI, but do not compile local emulation, sparse game caches or
        # demo screens into the streaming entry point.
        client_app_sources = {'PCGameRuntimeApp.swift','HallowUnifiedLibrary.swift',
                              'HallowUploadView.swift','TelegramDownloadsModel.swift','TelegramDownloadsView.swift'}
        if args.phase0_native_build:
            client_app_sources.update({'HallowPreparedLibrary.swift','HallowPreparedTelegramCheck.swift'})
        if args.jsnow_shared_world:
            client_app_sources.update({'ControllerMonitor.swift', 'TouchControllerOverlay.swift'})
        old_builds = objects[uid('sources')]['files']
        selected = []
        for build_id in old_builds:
            ref = objects[objects[build_id]['fileRef']]
            path = ref.get('path','')
            if path.startswith('PCGameRuntime/App/') and Path(path).name not in client_app_sources:
                continue
            if path.startswith('Phase3/'):
                continue
            selected.append(build_id)
        objects[uid('sources')]['files'] = selected
        report['legacyLocalAppSourcesExcluded'] = len(old_builds)-len(selected)
        report['clientEntrySources'] = sorted(client_app_sources)
        def add(name, value):
            key = uid('unified:'+name)
            if key in objects: raise RuntimeError('Project identity collision')
            objects[key] = value
            return key
        group = objects[uid('group')]['children']; builds = objects[uid('sources')]['files']
        shared = [*[STREAM/n for n in SWIFT+C],ISOLATED/'HaloCloudLibrary.swift',ISOLATED/'HaloCloudPlayView.swift',*native_sources]
        if args.jsnow_shared_world:
            shared += [ROOT/'jsnow/World'/n for n in
                       ['SharedWorld.swift', 'WorldCPUUsage.swift', 'WorldInputWorker.swift', 'WorldGameplayEvidence.swift']]
            shared.append(STREAM/'HallowWorldInputBridge.swift')
        for path in shared:
            name = str(path.relative_to(ROOT))
            ref = add(name,{'isa':'PBXFileReference','lastKnownFileType':'sourcecode.c.c' if path.suffix=='.c' else 'sourcecode.swift',
                            'path':name,'sourceTree':'SOURCE_ROOT'})
            group.append(ref); builds.append(add('build:'+name,{'isa':'PBXBuildFile','fileRef':ref}))
        for path in native_resources:
            ref = add('native-resource:'+path.name,{'isa':'PBXFileReference','lastKnownFileType':'file','path':str(path),'sourceTree':'<absolute>'})
            group.append(ref);objects[uid('resources')]['files'].append(add('native-resource-build:'+path.name,{'isa':'PBXBuildFile','fileRef':ref}))
        notices = out/'GameStreamLicenses'; notices.mkdir()
        for source,name in [('moonlight-common-c-421bd74/LICENSE.txt','Moonlight.txt'),
                            ('moonlight-common-c-421bd74/enet/LICENSE','ENet.txt'),
                            ('moonlight-common-c-421bd74/nanors/LICENSE','NanoRS.txt'),('opus-1.6.1/COPYING','Opus.txt')]:
            shutil.copy2(ROOT/'ThirdParty/downloads'/source,notices/name)
        ref = add('licenses',{'isa':'PBXFileReference','lastKnownFileType':'folder','path':str(notices),'sourceTree':'<absolute>'})
        group.append(ref);objects[uid('resources')]['files'].append(add('licenses-build',{'isa':'PBXBuildFile','fileRef':ref}))
        info = plistlib.loads(original_info.read_bytes())
        info.update(CFBundleShortVersionString='17.0',CFBundleVersion=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S'),
                    NSLocalNetworkUsageDescription='Receives game video and sends controls to the game service on this network.')
        candidate_info = out/'Info.plist';candidate_info.write_bytes(plistlib.dumps(info))
        swift_conditions = '$(inherited) HALLOW_GAMESTREAM JSNOW_TDLIB PC_HALLOW_UNIFIED_MAIN'
        if args.telegram_media_experiment:
            swift_conditions += ' JSNOW_TELEGRAM_MEDIA_EXPERIMENT'
        if args.jsnow_shared_world:
            swift_conditions += ' JSNOW_SHARED_WORLD'
        if args.phase0_native_build:
            swift_conditions += ' JSNOW_PHASE0_NATIVE'
        if args.stored_view_engine:
            swift_conditions += ' JSNOW_STORED_VIEWS'
        for name in ['Debug','Release']:
            settings = objects[uid('target:'+name)]['buildSettings']
            settings.update(SWIFT_ACTIVE_COMPILATION_CONDITIONS=swift_conditions,
                            SWIFT_OBJC_BRIDGING_HEADER='CloudGaming/gameStream/HallowUnifiedBridge.h',INFOPLIST_FILE=str(candidate_info))
            settings['HEADER_SEARCH_PATHS'] += [str(STREAM),str(upstream/'src'),str(ROOT/'ThirdParty/downloads/opus-1.6.1/include'),
                                                str(ROOT/'ThirdParty/build/openssl-ios-install/include')]
            settings['OTHER_LDFLAGS'] += list(map(str,libraries))
            if args.phase0_native_build:
                settings['SWIFT_OBJC_BRIDGING_HEADER']=('CloudGaming/gameStream/HallowStoredViewBridge.h' if args.stored_view_engine
                                                        else 'CloudGaming/gameStream/HallowUnifiedNativeBridge.h')
                settings['IPHONEOS_DEPLOYMENT_TARGET']='18.0'
                settings['HEADER_SEARCH_PATHS'] += [str(ROOT/'jsnow/Phase0'),str(ROOT/'ThirdParty/downloads/jsnow-phase0-tyrquake/tyrquake-67db338ff4d27fdbcead61d4e54938d758ae62cb/libretro-common/include')]
        (project/'project.pbxproj').write_text('// !$*UTF8*$!\n'+encode(doc)+'\n')
        files = [*[ROOT/'PCGameRuntime/App'/n for n in sorted(client_app_sources)],
                 *shared,*sorted(STREAM.glob('*.h')),STREAM/'HallowSavedCatalog.swift',ROOT/'RuntimeDeviceProbe/TelegramClientBridge.c',
                 ROOT/'RuntimeDeviceProbe/TelegramClientBridge.h',ROOT/'Scripts/generate_project.py',Path(__file__).resolve(),
                 original_info,candidate_info,project/'project.pbxproj',ROOT/'Package.swift',ROOT/'PCGameRuntime/Package.swift']
        files += sorted(p for p in (ROOT/'PCGameRuntime/Core').rglob('*') if p.is_file() and p.suffix in {'.swift','.c','.h','.cpp','.m','.mm','.metal'})
        if args.phase0_native_build:
            files += [ROOT/'jsnow/Phase0/Display.metal',*sorted((ROOT/'jsnow/Phase0').glob('*.h')),*native_resources]
        report['sourceSHA256'] = {str(p.relative_to(ROOT)):core.sha(p) for p in files}
        report['dependencySHA256'] = dependencies
        report['candidateVersion'] = info['CFBundleVersion']
        report['legacyDatabaseAccessGroupPreserved'] = info.get('TelegramDatabaseAccessGroup') == plistlib.loads(original_info.read_bytes()).get('TelegramDatabaseAccessGroup')
        run(['xcodebuild','-project',project,'-scheme','PCGameRuntime','-configuration','Release','-sdk','iphoneos',
             '-destination','generic/platform=iOS','-derivedDataPath',out/'derived','-jobs','2','CODE_SIGNING_ALLOWED=NO',
             'CODE_SIGNING_REQUIRED=NO','COMPILER_INDEX_STORE_ENABLE=NO','build'],'build.log',2400 if args.stored_view_engine else 900)
        app = out/'derived/Build/Products/Release-iphoneos/PCGameRuntime.app'
        actual = plistlib.loads((app/'Info.plist').read_bytes())
        if actual['CFBundleIdentifier']!='local.PCGameRuntime' or not actual.get('CADisableMinimumFrameDurationOnPhone'):
            raise RuntimeError('Wrong app identity or high-refresh configuration')
        if not (app/'GameStreamLicenses/Moonlight.txt').is_file() or not (app/'TelegramConfig.plist').is_file():
            raise RuntimeError('Missing streaming notices or existing account configuration')
        if args.phase0_native_build:
            if not (app/'display.metallib').is_file() or not (app/'LibreQuake-LICENSES.txt').is_file():
                raise ValueError('Native title display/notice resources missing')
            if any(app.rglob('*.pak')): raise ValueError('A game PAK was unexpectedly bundled')
        report['executableSHA256'] = core.sha(app/actual['CFBundleExecutable'])
        report['defaultProjectUnchanged'] = (core.sha(default) if default.is_file() else None)==prior
        report['originalInfoUnchanged'] = core.sha(original_info)==info_before
        report['sourcesUnchanged'] = all(core.sha(ROOT/p)==h for p,h in {**report['sourceSHA256'],**dependencies}.items())
        if not all(report[k] for k in ['defaultProjectUnchanged','originalInfoUnchanged','sourcesUnchanged','legacyDatabaseAccessGroupPreserved']):
            raise RuntimeError('Source, project or account-configuration preservation failed')
        report['status'] = 'PASS_UNSIGNED_UNIFIED_HALLOW_BUILD_ONLY'
    finally:
        report['completedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write('HALLOW UNIFIED APP DONE '+report['status']+' '+out.name+' lane released\n')
    print(json.dumps({'status':report['status'],'receipt':str(out/'receipt.json'),'installed':False}))


if __name__ == '__main__':main()

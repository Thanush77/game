#!/usr/bin/env python3
"""Build an isolated iPhone CPU comparison app; never installs or launches it.

The upstream core is unmodified. Its feature config is restricted to available
iOS APIs, with JIT/fork/sockets disabled. This is not a GTA or App Store build.
Only one build may run at a time on this Mac.
"""
import concurrent.futures
import hashlib
import json
import plistlib
import shutil
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'Reports/local/interpreter-cpu-20261005/ios'
PIN='f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    source=ROOT/'ThirdParty/downloads/blink-interpreter'
    revision=subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
    if revision!=PIN:raise RuntimeError('Unexpected upstream revision')
    profile=ROOT/'Reports/local/jit-free-shaders-20261005/ios-current/RuntimeDeviceProbe.app/embedded.mobileprovision'
    signing=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(profile)]))
    if signing.get('Entitlements',{}).get('application-identifier')!='5D24ZUVL72.local.RuntimeDeviceProbe':
        raise RuntimeError('Expected the existing separate RuntimeDeviceProbe profile')
    sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    build=ROOT/'ThirdParty/build/blink-interpreter-ios'
    build.mkdir(parents=True,exist_ok=True)
    # Use the matching upstream configuration template, not fork headers.
    features={'DISABLE_JIT','DISABLE_SOCKETS','DISABLE_VFS','DISABLE_STRACE',
        'HAVE_INT128','HAVE_SA_LEN','HAVE_MEMCCPY','HAVE_SEEKDIR','HAVE_REALPATH',
        'HAVE_FDATASYNC','HAVE_VASPRINTF','HAVE_MAP_SHARED','HAVE_DEV_URANDOM',
        'HAVE_MAP_ANONYMOUS','HAVE_SYS_MOUNT_H'}
    config=source.joinpath('config.h.in').read_text()
    import re
    config=re.sub(r'(?m)^(?:// )?#define ((?:HAVE_|DISABLE_)[A-Z0-9_]+)\s*$',
        lambda m: ('#define ' if m[1] in features else '// #define ')+m[1],config)
    (build/'config.h').write_text(config)
    common=['xcrun','clang','-target','arm64-apple-ios17.0','-isysroot',sdk,
        '-std=gnu11','-O3','-DNDEBUG','-fno-common','-pthread','-D_DARWIN_C_SOURCE',
        '-D_FILE_OFFSET_BITS=64','-iquote',str(build),'-iquote',str(source)]
    files=sorted(p for p in (source/'blink').glob('*.c') if p.name not in ('blink.c','blinkenlights.c'))
    objdir=build/'objects';objdir.mkdir(exist_ok=True)
    def compile_one(p):
        obj=objdir/(p.stem+'.o')
        log=OUT/(p.stem+'.compile.log')
        cmd=common+['-c',str(p),'-o',str(obj)]
        # Reuse only exact source/config/command matches from this script.
        key=hashlib.sha256((sha(p)+sha(build/'config.h')+json.dumps(cmd)).encode()).hexdigest()
        stamp=obj.with_suffix('.stamp')
        if obj.exists() and stamp.exists() and stamp.read_text()==key:return obj
        with log.open('w') as f:
            subprocess.run(cmd,check=True,stdout=f,stderr=subprocess.STDOUT)
        stamp.write_text(key)
        return obj
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        objects=list(pool.map(compile_one,files))
    archive=build/'libblink-nojit.a'
    subprocess.run(['xcrun','ar','rcs',str(archive),*[str(p) for p in objects]],check=True)
    project=OUT/'InterpreterCpuProbe.xcodeproj';project.mkdir(exist_ok=True)
    entries={};counter=1
    def new(body):
        nonlocal counter
        key=f'{counter:024X}';counter+=1;entries[key]=body;return key
    def refs(values):return ', '.join(values)
    def quoted(value):return '"'+str(value).replace('\\','\\\\').replace('"','\\"')+'"'
    sourcepaths=[ROOT/'Tests'/p for p in ('InterpreterCpuProbe.m','InterpreterCpuBenchmarkMain.c',
        'BlinkCpuBenchmark.c','TciCpuBenchmark.c')]+[ROOT/'RuntimeDeviceProbe/JitFreePEImage.c']
    filerefs=[];sourcebuild=[]
    for path in sourcepaths:
        file=new('isa = PBXFileReference; lastKnownFileType = '+('sourcecode.c.objc' if path.suffix=='.m' else 'sourcecode.c.c')+'; path = '+quoted(path)+'; sourceTree = "<absolute>";')
        filerefs.append(file)
        flags=' settings = { COMPILER_FLAGS = '+quoted('-iquote '+str(build)+' -iquote '+str(source))+'; };' if path.name=='BlinkCpuBenchmark.c' else ''
        sourcebuild.append(new('isa = PBXBuildFile; fileRef = '+file+';'+flags))
    dll=ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/ntdll/x86_64-windows/ntdll.dll'
    if sha(dll)!='2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b':raise RuntimeError('NTDLL changed')
    file=new('isa = PBXFileReference; lastKnownFileType = file; path = '+quoted(dll)+'; sourceTree = "<absolute>";')
    filerefs.append(file);res=new('isa = PBXBuildFile; fileRef = '+file+';')
    app=new('isa = PBXFileReference; explicitFileType = wrapper.application; path = InterpreterCpuProbe.app; sourceTree = BUILT_PRODUCTS_DIR;')
    products=new('isa = PBXGroup; children = ('+app+'); name = Products; sourceTree = "<group>";')
    group=new('isa = PBXGroup; children = ('+refs(filerefs+[products])+'); sourceTree = "<group>";')
    srcphase=new('isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = ('+refs(sourcebuild)+'); runOnlyForDeploymentPostprocessing = 0;')
    resphase=new('isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = ('+res+'); runOnlyForDeploymentPostprocessing = 0;')
    frameworks=new('isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0;')
    plist={'CFBundleDisplayName':'CPU Comparison','CFBundleExecutable':'$(EXECUTABLE_NAME)',
        'CFBundleIdentifier':'$(PRODUCT_BUNDLE_IDENTIFIER)','CFBundleName':'$(PRODUCT_NAME)',
        'CFBundlePackageType':'APPL','CFBundleShortVersionString':'0.1','CFBundleVersion':'1',
        'LSRequiresIPhoneOS':True,'UIFileSharingEnabled':True,'UILaunchScreen':{},
        'UISupportedInterfaceOrientations':['UIInterfaceOrientationPortrait','UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight']}
    (OUT/'Info.plist').write_bytes(plistlib.dumps(plist))
    tci=ROOT/'ThirdParty/build/unicorn-tci-current-ios/libunicorn.a'
    headers=[ROOT/'Tests',ROOT/'RuntimeDeviceProbe',ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include']
    settings='''CLANG_ENABLE_OBJC_ARC = YES; CLANG_ENABLE_MODULES = YES;
        SDKROOT = iphoneos; IPHONEOS_DEPLOYMENT_TARGET = 17.0; TARGETED_DEVICE_FAMILY = 1;
        GCC_OPTIMIZATION_LEVEL = 3; GCC_PREPROCESSOR_DEFINITIONS = ("$(inherited)", "PC_CPU_BENCHMARK_EMBEDDED=1", "NDEBUG=1");
        PRODUCT_NAME = "$(TARGET_NAME)"; PRODUCT_BUNDLE_IDENTIFIER = local.RuntimeDeviceProbe;
        CODE_SIGN_STYLE = Manual; DEVELOPMENT_TEAM = 5D24ZUVL72;
        CODE_SIGN_IDENTITY = "Apple Development"; PROVISIONING_PROFILE = '''+quoted(signing['UUID'])+''';
        GENERATE_INFOPLIST_FILE = NO; INFOPLIST_FILE = '''+quoted(OUT/'Info.plist')+''';
        HEADER_SEARCH_PATHS = ('''+refs(quoted(p) for p in headers)+''');
        OTHER_LDFLAGS = ("$(inherited)", '''+quoted(archive)+', '+quoted(tci)+''', "-framework", UIKit, "-framework", Foundation);
    '''
    cfg=new('isa = XCBuildConfiguration; buildSettings = {'+settings+'}; name = Release;')
    cfgl=new('isa = XCConfigurationList; buildConfigurations = ('+cfg+'); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;')
    target=new('isa = PBXNativeTarget; buildConfigurationList = '+cfgl+'; buildPhases = ('+refs([srcphase,frameworks,resphase])+'); buildRules = (); dependencies = (); name = InterpreterCpuProbe; productName = InterpreterCpuProbe; productReference = '+app+'; productType = "com.apple.product-type.application";')
    pcfg=new('isa = XCBuildConfiguration; buildSettings = {}; name = Release;')
    pcl=new('isa = XCConfigurationList; buildConfigurations = ('+pcfg+'); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;')
    mainobj=new('isa = PBXProject; attributes = { LastUpgradeCheck = 1600; }; buildConfigurationList = '+pcl+'; compatibilityVersion = "Xcode 14.0"; developmentRegion = en; hasScannedForEncodings = 0; knownRegions = (en, Base); mainGroup = '+group+'; productRefGroup = '+products+'; projectDirPath = ""; projectRoot = ""; targets = ('+target+');')
    (project/'project.pbxproj').write_text('// !$*UTF8*$!\n{ archiveVersion = 1; classes = {}; objectVersion = 56; objects = {\n'+''.join(key+' = {'+body+'};\n' for key,body in entries.items())+'}; rootObject = '+mainobj+'; }\n')
    with (OUT/'app-build.log').open('w') as log:
        subprocess.run(['xcodebuild','-project',str(project),'-target','InterpreterCpuProbe',
            '-configuration','Release','-sdk','iphoneos','-jobs','2',
            'CODE_SIGNING_ALLOWED=NO','CONFIGURATION_BUILD_DIR='+str(OUT/'product'),'build'],
            check=True,stdout=log,stderr=subprocess.STDOUT)
    # Reuse the valid development profile for the existing separate probe.
    # Xcode cannot request a new profile while its account is unavailable.
    appfolder=OUT/'product/InterpreterCpuProbe.app'
    shutil.copyfile(profile,appfolder/'embedded.mobileprovision')
    entitlements=OUT/'Entitlements.plist'
    entitlements.write_bytes(plistlib.dumps(signing['Entitlements']))
    with (OUT/'signing.log').open('w') as log:
        subprocess.run(['codesign','--force','--sign','Apple Development','--entitlements',
            str(entitlements),str(appfolder)],check=True,stdout=log,stderr=subprocess.STDOUT)
        subprocess.run(['codesign','--verify','--strict',str(appfolder)],
            check=True,stdout=log,stderr=subprocess.STDOUT)
    manifest={'scope':'SEPARATE IPHONE CPU COMPARISON APP: not GTA',
        'blinkRevision':revision,'blinkConfig':config,'blinkArchiveSha256':sha(archive),
        'ntdllSha256':sha(dll),'tciArchiveSha256':sha(tci),'sources':{str(p.relative_to(ROOT)):sha(p) for p in sourcepaths},
        'executableSha256':sha(OUT/'product/InterpreterCpuProbe.app/InterpreterCpuProbe'),
        'bundleIdentifier':'local.RuntimeDeviceProbe','deviceInstalled':False,
        'gtaVTested':False,'standaloneGta60SecondsQualified':False}
    (OUT/'build-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Separate CPU comparison app signed: '+str(OUT/'product/InterpreterCpuProbe.app'))

if __name__=='__main__':main()

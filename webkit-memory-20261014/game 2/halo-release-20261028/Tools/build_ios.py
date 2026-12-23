#!/usr/bin/env python3
"""Build only the isolated lab identity unsigned. Never installs or signs."""
import argparse,hashlib,json,plistlib,re,subprocess
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REPO=next(p for p in ROOT.parents if (p/'CloudGaming/gameStream').is_dir())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--host',default='',help='Internal test host; omitted means no connection attempt')
    args=parser.parse_args()
    if args.host and not re.fullmatch(r'[A-Za-z0-9.:-]{1,253}',args.host):raise SystemExit('Invalid test host')
    if any(Path(s.strip()).name in {'xcodebuild','swift-frontend','swiftc','clang','cmake','make','ld'}
           for s in subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()):raise SystemExit('Build lane occupied')
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    sources=sorted(p for p in (ROOT/'ios').glob('*.swift') if not p.name.endswith('Tests.swift'))
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'jobs':2,
        'signed':False,'installed':False,'phoneUsed':False,'gameplayQualified':False,
        'bundleIdentifier':'local.HaloReleaseLab','sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in [*sources,ROOT/'ios/Info.plist',Path(__file__).resolve()]}}
    pipeline=REPO/'Reports/local/wine-pipeline.log'
    with pipeline.open('a') as log:log.write('\nHALO RELEASE APP '+receipt['startedUTC']+' sole xcodebuild jobs2 unsigned lab\n')
    try:
        info=plistlib.loads((ROOT/'ios/Info.plist').read_bytes());info['HaloHost']=args.host;info['UILaunchScreen']={}
        plistlib.dump(info,(out/'Info.plist').open('wb'))
        objects={}
        def add(isa,**fields):
            key=f'{len(objects)+1:024X}';objects[key]=dict(isa=isa,**fields);return key
        def encode(value):
            if isinstance(value,dict):return '{\n'+'\n'.join(json.dumps(k)+' = '+encode(v)+';' for k,v in value.items())+'\n}'
            if isinstance(value,list):return '('+', '.join(encode(v) for v in value)+')'
            if isinstance(value,int):return str(value)
            return json.dumps(value)
        files=[add('PBXFileReference',lastKnownFileType='sourcecode.swift',path=str(p),sourceTree='<absolute>') for p in sources]
        product=add('PBXFileReference',explicitFileType='wrapper.application',path='HaloClient.app',sourceTree='BUILT_PRODUCTS_DIR')
        source_phase=add('PBXSourcesBuildPhase',buildActionMask=2147483647,files=[add('PBXBuildFile',fileRef=f) for f in files],runOnlyForDeploymentPostprocessing=0)
        resources=add('PBXResourcesBuildPhase',buildActionMask=2147483647,files=[],runOnlyForDeploymentPostprocessing=0)
        frameworks=add('PBXFrameworksBuildPhase',buildActionMask=2147483647,files=[],runOnlyForDeploymentPostprocessing=0)
        group=add('PBXGroup',children=files+[product],sourceTree='<group>')
        settings=dict(PRODUCT_NAME='HaloClient',PRODUCT_MODULE_NAME='HaloClient',PRODUCT_BUNDLE_IDENTIFIER='local.HaloReleaseLab',
            SWIFT_VERSION='5.0',SWIFT_OPTIMIZATION_LEVEL='-O',SWIFT_COMPILATION_MODE='wholemodule',
            GENERATE_INFOPLIST_FILE='NO',INFOPLIST_FILE=str(out/'Info.plist'),
            IPHONEOS_DEPLOYMENT_TARGET='17.0',SDKROOT='iphoneos',SUPPORTED_PLATFORMS='iphoneos',TARGETED_DEVICE_FAMILY='1',
            CLANG_ENABLE_MODULES='YES',CODE_SIGN_STYLE='Automatic',MARKETING_VERSION='1.0',CURRENT_PROJECT_VERSION='1')
        cfg=add('XCBuildConfiguration',name='Release',buildSettings=settings)
        cfglist=add('XCConfigurationList',buildConfigurations=[cfg],defaultConfigurationName='Release',defaultConfigurationIsVisible=0)
        target=add('PBXNativeTarget',buildConfigurationList=cfglist,buildPhases=[source_phase,frameworks,resources],buildRules=[],dependencies=[],
            name='HaloClient',productName='HaloClient',productReference=product,productType='com.apple.product-type.application')
        pcfg=add('XCBuildConfiguration',name='Release',buildSettings={'SWIFT_VERSION':'5.0','CLANG_ENABLE_MODULES':'YES'})
        pcfglist=add('XCConfigurationList',buildConfigurations=[pcfg],defaultConfigurationName='Release',defaultConfigurationIsVisible=0)
        projectid=add('PBXProject',attributes={'LastUpgradeCheck':'1610'},buildConfigurationList=pcfglist,compatibilityVersion='Xcode 14.0',
            developmentRegion='en',knownRegions=['en','Base'],mainGroup=group,productRefGroup=group,projectDirPath='',projectRoot='',targets=[target])
        project=out/'HaloClient.xcodeproj';project.mkdir()
        (project/'project.pbxproj').write_text('// !$*UTF8*$!\n'+encode(dict(archiveVersion=1,classes={},objectVersion=56,objects=objects,rootObject=projectid))+'\n')
        cmd=['xcodebuild','-project',str(project),'-target','HaloClient','-configuration','Release','-sdk','iphoneos',
            '-derivedDataPath',str(out/'derived'),'-jobs','2','CODE_SIGNING_ALLOWED=NO','CODE_SIGNING_REQUIRED=NO','COMPILER_INDEX_STORE_ENABLE=NO','build']
        # A target-only build uses explicit output roots instead of schemes.
        cmd=cmd[:cmd.index('-derivedDataPath')]+cmd[cmd.index('-jobs'):]
        cmd[-1:-1]=['SYMROOT='+str(out/'products'),'OBJROOT='+str(out/'intermediates')]
        receipt['command']=cmd
        with (out/'build.log').open('w') as log:subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
        app=out/'products/Release-iphoneos/HaloClient.app';built=plistlib.loads((app/'Info.plist').read_bytes())
        if built['CFBundleIdentifier']!='local.HaloReleaseLab' or not built.get('CADisableMinimumFrameDurationOnPhone'):raise RuntimeError('Wrong lab identity/display configuration')
        receipt['executableSHA256']=sha(app/built['CFBundleExecutable'])
        receipt['linkedPlatform']=subprocess.check_output(['xcrun','vtool','-show-build',str(app/built['CFBundleExecutable'])],text=True)
        if 'platform IOS\n' not in receipt['linkedPlatform']:raise RuntimeError('Wrong platform')
        if any(sha(ROOT/n)!=h for n,h in receipt['sourceSHA256'].items()):raise RuntimeError('Source changed during build')
        receipt['gameAssetFilesBundled']=[str(p.relative_to(app)) for p in app.rglob('*') if p.suffix.lower() in {'.exe','.rpf','.zip','.bin'}]
        if receipt['gameAssetFilesBundled']:raise RuntimeError('Unexpected game assets')
        receipt['status']='PASS'
    finally:
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with pipeline.open('a') as log:log.write('HALO RELEASE APP DONE '+receipt['status']+' lane released\n')
    print(json.dumps({'status':receipt['status'],'receipt':str(out/'receipt.json')}))
if __name__=='__main__':main()

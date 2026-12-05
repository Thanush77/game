#!/usr/bin/env python3
"""Check current-root registry integration against an explicitly qualified core."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
sys.path.insert(0, str(core.ROOT/'jsnow/Compiler'))
from PreparePE import prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--runtime', type=Path)
    parser.add_argument('--core', type=Path, required=True)
    args = parser.parse_args();out = args.output.resolve();out.relative_to(core.BASE)
    assert not out.exists()
    boundary = core.BASE/'observed-initializer-registry-boundary-v1.json'
    analysis = core.read(boundary)
    assert analysis['status'] == 'ACTUAL_REGISTRY_IMPORT_ARGUMENTS_AND_W_KEY_CAPTURED_NOT_GAMEPLAY'
    basic = args.core.resolve();basic.relative_to(core.BASE)
    qualified = core.read(basic/'receipt.json');core.verify_files(basic,qualified)
    assert qualified['status'] == 'BOUNDED_READ_ONLY_REGISTRY_SNAPSHOT_CHECKED_NOT_WIN32_OR_GAMEPLAY'
    lane = core.ROOT/'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    names = [str(p.relative_to(core.ROOT)) for p in (core.ROOT/'jsnow/Windows').iterdir()
             if p.is_file() and p.suffix in ('.h','.c','.inc','.m','.mm')]
    names += ['Scripts/check_jsnow_current_registry_win32.py','Tests/Fixtures/JsnowRegistry.c',
              'Tests/PreparedRegistryWin32Checks.c','Scripts/analyze_jsnow_registry_boundary.py']
    overrides={}
    if args.runtime:
        args.runtime=args.runtime.resolve();args.runtime.relative_to(core.BASE)
        variant=core.read(args.runtime/'runtime-manifest.json')
        assert variant['reversesExactlyToPriorRuntime']
        overrides={n:h for n,h in variant['runtimeSHA256'].items()if n.startswith('jsnow/Windows/')}
        assert all(core.sha(args.runtime/n)==h for n,h in overrides.items())
    report = dict(status='INCOMPLETE', sourceSHA256={n:core.sha(core.ROOT/n)for n in sorted(names)},
                  boundarySHA256=core.sha(boundary),coreQualificationSHA256=core.sha(basic/'receipt.json'),
                  commands=[],checks=[],gameFrameProduced=False,phoneUsed=False,
                  dynamicAdvapiImageImplemented=False,queryOrWriteImportsAdmitted=False)
    report['compiledRuntimeOverrideSHA256']=overrides
    if overrides:report['runtimeVariantManifestSHA256']=core.sha(args.runtime/'runtime-manifest.json')
    out.mkdir()
    with lane.open('a')as log:log.write('\nJSNOW REGISTRY WIN32 sole build lane '+out.name+'\n')
    def run(command,label,timeout=240):
        cmd=list(map(str,command));report['commands'].append(cmd)
        result=subprocess.run(cmd,cwd=core.ROOT,text=True,capture_output=True,timeout=timeout)
        (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
        assert not result.returncode,(label,result.returncode,result.stderr[-4000:])
        return result.stdout
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(((args.runtime if n in overrides else core.ROOT)/n).read_bytes())
        cc=core.ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        fixture=out/'registry.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,RegistryMain',
             '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowRegistry.c',
             '-lkernel32','-ladvapi32','-o',fixture],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',fixture],'symbols').splitlines():
            fields=line.split()
            if len(fields)==3 and fields[2].startswith('Registry'):symbols[fields[2]]=int(fields[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v)for n,v in symbols.items()]
        decoder=core.ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v11/decode-pe'
        manifest=prepare(fixture,decoder,out/'prepared',backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'],manifest['unsupportedInstructions']
        report['fixtureSHA256']=core.sha(fixture);report['fixtureManifestSHA256']=core.sha(out/'prepared/manifest.json')
        units=[out/'prepared'/n for n in manifest['translationUnits']]or[out/'prepared/PreparedProgram.c']
        win=out/'sources/jsnow/Windows'
        flags=['-std=c11','-Wall','-Wextra','-Werror','-I',win]
        graphics=[win/'PreparedGDI.c',win/'PreparedText.m']
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for level in ('O1','O3'):
            binary=out/level
            run(['xcrun','clang',*flags,'-'+level,'-fsanitize=address,undefined','-fno-sanitize-recover=all',
                 *defines,*units,out/'sources/Tests/PreparedRegistryWin32Checks.c',*graphics,*frameworks,'-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'))
            assert result==dict(sdkCases=2,directCases=6,rejections=12,ownershipCases=6,gameplay=False),result
            report['checks'].append(dict(optimization=level,result=result))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip()
        for i,source in enumerate([win/'PreparedPE.c',win/'PreparedWin32.c',*units]):
            run(['xcrun','clang',*flags,'-O2','-target','arm64-apple-ios18.0','-isysroot',sdk,
                 '-c',source,'-o',out/('arm64-'+str(i)+'.o')],'arm64-'+str(i))
        assert all(core.sha(core.ROOT/n)==h for n,h in report['sourceSHA256'].items())
        if overrides:assert all(core.sha(args.runtime/n)==h for n,h in overrides.items())
        report['status']='REGISTRY_OPEN_W_AND_TYPED_CLOSE_SDK_GUEST_ABI_AND_REJECTIONS_CHECKED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):core.sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW REGISTRY WIN32 DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'])))


if __name__=='__main__':main()

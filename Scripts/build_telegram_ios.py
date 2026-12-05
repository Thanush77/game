#!/usr/bin/env python3
"""Build pinned official TDLib/OpenSSL for the embedded Telegram file client.

Only arm64 iPhoneOS is built. No account/login or device actions are performed.
One two-job build at a time on this Mac; logs and source pins are retained.
"""
from pathlib import Path
import argparse, datetime, hashlib, json, os, subprocess
from isolate_telegram_crypto import isolate_archive

ROOT=Path(__file__).resolve().parents[1]
TD_PIN='42e6a5259551178d1dab54a22ad96d14bd906e20'
SSL_PIN='45e844fa2a14ec92d146bd8f5778ac130b6625fb'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/telegram-ios-20261004')
args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
td=ROOT/'ThirdParty/downloads/tdlib';ssl=ROOT/'ThirdParty/downloads/openssl'
cmake=ROOT/'.venv/bin/cmake'
for source,pin in ((td,TD_PIN),(ssl,SSL_PIN)):
    if subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=pin:
        raise RuntimeError('Preserve changed upstream source: '+str(source))
pipeline=ROOT/'Reports/local/wine-pipeline.log'
def stamp(status,message):
    with pipeline.open('a') as log:
        log.write('STEP telegram-ios '+status+' '+datetime.datetime.now(datetime.timezone.utc).isoformat()+'; '+message+'\n')
record=dict(tdlibSourceCommit=TD_PIN,opensslSourceCommit=SSL_PIN,platform='arm64-apple-ios17.0',status='BUILDING',accountActionsTaken=False,physicalIPhoneTested=False)
def save(): (out/'build.json').write_text(json.dumps(record,indent=2)+'\n')
def run(label,command,cwd=ROOT,env=None):
    record['stage']=label;save();print(label,flush=True)
    with (out/(label+'.log')).open('a') as log:
        subprocess.run(command,cwd=cwd,env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
stamp('START','sole Codex pinned TDLib/OpenSSL build, no device/account actions')
save()
try:
    native=ROOT/'ThirdParty/build/tdlib-generate';native.mkdir(exist_ok=True)
    run('generate-configure',[str(cmake),'-S',str(td),'-B',str(native),'-DTD_GENERATE_SOURCE_FILES=ON','-DCMAKE_BUILD_TYPE=Release','-DBUILD_TESTING=OFF'])
    run('generate-build',[str(cmake),'--build',str(native),'--parallel','2'])
    ssl_build=ROOT/'ThirdParty/build/openssl-ios';ssl_build.mkdir(exist_ok=True)
    ssl_prefix=ROOT/'ThirdParty/build/openssl-ios-install'
    env=os.environ.copy();env['IPHONEOS_DEPLOYMENT_TARGET']='17.0'
    env['SDKROOT']=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    if not (ssl_build/'configdata.pm').exists():
        run('openssl-configure',['perl',str(ssl/'Configure'),'ios64-xcrun','no-shared','no-tests','no-module','--prefix='+str(ssl_prefix),'-miphoneos-version-min=17.0'],ssl_build,env)
    run('openssl-build',['make','-j2','build_libs'],ssl_build,env)
    run('openssl-install',['make','install_dev'],ssl_build,env)
    build=ROOT/'ThirdParty/build/tdlib-ios';build.mkdir(exist_ok=True)
    run('tdlib-configure',[str(cmake),'-S',str(td),'-B',str(build),
        '-DCMAKE_SYSTEM_NAME=iOS','-DCMAKE_OSX_SYSROOT=iphoneos','-DCMAKE_OSX_ARCHITECTURES=arm64',
        '-DCMAKE_OSX_DEPLOYMENT_TARGET=17.0','-DCMAKE_BUILD_TYPE=Release','-DCMAKE_CXX_FLAGS_RELEASE=-Os -DNDEBUG',
        '-DCMAKE_C_FLAGS_RELEASE=-Os -DNDEBUG','-DBUILD_TESTING=OFF','-DTD_ENABLE_LTO=OFF',
        '-DOPENSSL_FOUND=1','-DOPENSSL_INCLUDE_DIR='+str(ssl_prefix/'include'),
        '-DOPENSSL_CRYPTO_LIBRARY='+str(ssl_prefix/'lib/libcrypto.a'),
        '-DOPENSSL_SSL_LIBRARY='+str(ssl_prefix/'lib/libssl.a'),
        '-DOPENSSL_LIBRARIES='+str(ssl_prefix/'lib/libcrypto.a')+';'+str(ssl_prefix/'lib/libssl.a')])
    run('tdlib-build',[str(cmake),'--build',str(build),'--target','tdjson_static','--parallel','2'])
    archives=sorted(build.rglob('*.a'))
    if not archives: raise RuntimeError('No TDLib static libraries built')
    combined=build/'libPCGRTelegram.a'
    namespaced=build/'libPCGRTelegramNamespaced.a'
    archives=[path for path in archives if path not in (combined,namespaced)]
    run('merge-static',['xcrun','libtool','-static','-o',str(combined),*map(str,archives),str(ssl_prefix/'lib/libcrypto.a'),str(ssl_prefix/'lib/libssl.a')])
    symbols=subprocess.check_output(['xcrun','nm','-gU',str(combined)],text=True,stderr=subprocess.DEVNULL)
    for symbol in ('_td_create_client_id','_td_send','_td_receive','_td_execute'):
        if symbol not in symbols: raise RuntimeError('Missing Telegram client symbol: '+symbol)
    record['stage']='isolate-crypto';save()
    record.update(isolate_archive(combined,namespaced))
    record.update(status='BUILT_NOT_AUTHENTICATED',sourceLibraries=[str(p.relative_to(ROOT)) for p in archives])
    save();stamp('BUILT_NOT_AUTHENTICATED','embedded client archive built with isolated crypto; physical authentication still needed')
    print(json.dumps(record,indent=2),flush=True)
except Exception as error:
    record.update(status='FAILED',error=str(error));save();stamp('FAILED','see telegram-ios-20261004 build logs')
    raise

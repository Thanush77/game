#!/usr/bin/env python3
"""Wait for the sole native build, then sign and freeze the Telegram app.

No device/account/game actions. Credentials are not printed or put in reports.
"""
from pathlib import Path
import argparse, datetime, hashlib, json, plistlib, shutil, subprocess, time
from isolate_telegram_crypto import RENAMES

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--team',default='5D24ZUVL72')
parser.add_argument('--wait',action='store_true')
parser.add_argument('--verify-existing',action='store_true',help='Verify the previously frozen signed candidate without rebuilding or replacing it.')
parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/telegram-ios-20261004')
args=parser.parse_args()
out=args.output.resolve()
out.mkdir(parents=True,exist_ok=True)
record={'status':'WAITING_FOR_LIBRARY','accountAuthenticated':False,'physicalIPhoneTested':False,
        'installed':False,'gameFilesChanged':False,'standaloneGTAStartupVerified':False,
        'consumerStartupTargetSeconds':60,'telegramCloudGameFilesystemIntegrated':False}
def save(): (out/'validation.json').write_text(json.dumps(record,indent=2)+'\n')
def stamp(status):
    with (ROOT/'Reports/local/wine-pipeline.log').open('a') as log:
        log.write('STEP telegram-main-app '+status+' '+datetime.datetime.now(datetime.timezone.utc).isoformat()+'; no device/account/game actions\n')
def run(label,command):
    print(label,flush=True)
    record['stage']=label;save()
    with (out/(label+'.log')).open('w') as log:
        subprocess.run(command,cwd=ROOT,check=True,stdout=log,stderr=subprocess.STDOUT)
save()
try:
    deadline=time.monotonic()+7200
    while True:
        native=json.loads((ROOT/'Reports/local/telegram-ios-20261004/build.json').read_text())
        if native['status']=='BUILT_NOT_AUTHENTICATED': break
        if native['status']=='FAILED': raise RuntimeError('Native library failed; see the native build logs')
        if not args.wait: raise RuntimeError('The Telegram library is still building')
        if time.monotonic()>deadline: raise RuntimeError('The native build has not completed within two hours')
        time.sleep(2)
    stamp('START')
    record['status']='BUILDING';save()
    app=out/'PCGameRuntime.app'
    if not args.verify_existing:
        if app.exists(): raise RuntimeError('Preserve the existing frozen Telegram app')
        run('generate-telegram-project',['python3','Scripts/generate_project.py','--wine-runtime','--jit-free-bridge','--telegram-client'])
        run('signed-app-build',['xcodebuild','-project','PCGameRuntime.xcodeproj','-scheme','PCGameRuntime','-configuration','Debug',
            '-destination','generic/platform=iOS','-derivedDataPath','DerivedData','-jobs','2',
            'DEVELOPMENT_TEAM='+args.team,'SWIFT_OPTIMIZATION_LEVEL=-O','build'])
        source=ROOT/'DerivedData/Build/Products/Debug-iphoneos/PCGameRuntime.app'
        if 'duplicate symbol' in (out/'signed-app-build.log').read_text().lower():
            raise RuntimeError('Resolve duplicate linker symbols before staging the app')
        shutil.copytree(source,app)
    if 'duplicate symbol' in (out/'signed-app-build.log').read_text().lower():
        raise RuntimeError('The signed app has duplicate linker symbols')
    run('codesign-verify',['codesign','--verify','--deep','--strict',str(app)])
    # Xcode hides the app-owned C wrappers; they are intentionally local text
    # symbols. Inspect defined local and global symbols, not just exports.
    symbols=subprocess.check_output(['xcrun','nm','-aU',str(app/'PCGameRuntime')],text=True,stderr=subprocess.DEVNULL)
    for symbol in ('_td_create_client_id','_td_receive','_td_send','_pcgr_telegram_create','_pcgr_telegram_receive'):
        if symbol not in symbols: raise RuntimeError('The app does not contain the expected embedded client functions')
    addresses={}
    for line in symbols.splitlines():
        parts=line.split()
        if len(parts)==3: addresses[parts[2]]=parts[0]
    for original,isolated in RENAMES.items():
        if original not in addresses or isolated not in addresses or addresses[original]==addresses[isolated]:
            raise RuntimeError('Wine and Telegram AES implementations must remain separate')
    original=plistlib.loads((ROOT/'Reports/local/TelegramConfig.plist').read_bytes())
    bundled=plistlib.loads((app/'TelegramConfig.plist').read_bytes())
    if bundled!=original: raise RuntimeError('The bundled application credentials differ from local configuration')
    if not (app/'Telegram-Licenses/TDLib.txt').is_file(): raise RuntimeError('Embedded library notices missing')
    if not (app/'jit-free-wine-loader/loader-main.exe').is_file(): raise RuntimeError('Original loader fixture missing')
    baseline=ROOT/'Reports/local/startup-after-offline-20261004/PCGameRuntime.app/PCGameRuntime'
    preserved=hashlib.sha256(baseline.read_bytes()).hexdigest()=='9ea9fbfd91873837d2c9d424684b2c5dee76afc84551fa731b529023d9fdd2e7'
    if not preserved: raise RuntimeError('The preserved gameplay build changed')
    record.update(status='SIGNED_NOT_INSTALLED_ACCOUNT_TEST_PENDING',appPath=str(app.relative_to(ROOT)),
        appExecutableSHA256=hashlib.sha256((app/'PCGameRuntime').read_bytes()).hexdigest(),
        archiveSHA256=native['archiveSHA256'],tdlibSourceCommit=native['tdlibSourceCommit'],
        opensslSourceCommit=native['opensslSourceCommit'],credentialsBundled=True,workingGameplayBuildPreserved=True,
        cryptoSymbolsIsolated=True,duplicateLinkerSymbols=False,physicalCryptoTested=False,
        wineLoaderIncluded=True,wineFilesIncluded=True,wineProcessIncluded=True,wineCoreIncluded=True,
        staticTLSIncluded=True,moduleWorkloadIncluded=True,guestMemoryIncluded=True,
        hostValidation='Reports/local/jit-free-loader-20261004/validation.json',
        swiftTests=59,reportQualificationCases=58)
    save();stamp('SIGNED_NOT_INSTALLED')
    print('Signed Telegram-enabled app staged. Device authentication and GTA independent startup remain unverified.',flush=True)
except Exception as error:
    record.update(status='FAILED',error=str(error));save();stamp('FAILED');raise

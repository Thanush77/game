#!/usr/bin/env python3
"""Generate a dependency-free Xcode project for the app and its local Swift package."""
import hashlib
import argparse
import json
import plistlib
import shutil
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--interpreter-probe', action='store_true', help='Include the separately built GPL Unicorn TCI research engine in RuntimeDeviceProbe only (iPhoneOS).')
parser.add_argument('--fex-probe', action='store_true', help='Include bounded native FEX arithmetic probe (iPhoneOS, debugger required).')
parser.add_argument('--wine-probe', action='store_true', help='Link the native Wine/DXMT runtime into RuntimeDeviceProbe and run the original console fixture through Wine (iPhoneOS, debugger-prepared pool required).')
parser.add_argument('--wine-runtime', action='store_true', help='Also link the Wine/DXMT runtime into the main PCGameRuntime app so PLAY runs the imported game through Wine (implies --wine-probe).')
parser.add_argument('--jit-free-bridge', action='store_true', help='Add the bounded TCI-to-native-Wine clock diagnostic to the main app (requires --wine-runtime; not a game backend).')
parser.add_argument('--independent-windows', action='store_true', help='Embed the independent Win64 interpreter prototype in the main app (requires --jit-free-bridge; does not support GTA).')
parser.add_argument('--telegram-client', action='store_true', help='Embed the verified official TDLib client in the main app.')
parser.add_argument('--project-name', default='PCGameRuntime', help='Generate a separately named project in this repository without overwriting the default project.')
parser.add_argument('--telegram-config', type=Path, default=ROOT / 'Reports/local/TelegramConfig.plist', help='Local application API credentials; values are never written to build reports.')
args = parser.parse_args()
if re.fullmatch(r'[A-Za-z0-9_-]{1,80}', args.project_name) is None:
    raise SystemExit('Project name must be a simple repository-local name.')
include_telegram = args.telegram_client
telegram_links, telegram_headers = [], []
if include_telegram:
    report = json.loads((ROOT / 'Reports/local/telegram-ios-20261004/build.json').read_text())
    archive = ROOT / report.get('archivePath', '')
    if (report.get('status') != 'BUILT_NOT_AUTHENTICATED' or
            report.get('tdlibSourceCommit') != '42e6a5259551178d1dab54a22ad96d14bd906e20' or
            report.get('opensslSourceCommit') != '45e844fa2a14ec92d146bd8f5778ac130b6625fb' or
            report.get('cryptoSymbolsVerified') is not True or
            not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest() != report.get('archiveSHA256')):
        raise SystemExit('Build the pinned Telegram client before enabling it.')
    config = args.telegram_config.resolve()
    try:
        values = plistlib.loads(config.read_bytes())
        identifier, api_hash = values.get('api_id'), values.get('api_hash')
        valid = (type(identifier) is int and 0 < identifier <= 2147483647 and
                 isinstance(api_hash, str) and len(api_hash) == 32 and
                 all(c in '0123456789abcdefABCDEF' for c in api_hash))
    except Exception:
        valid = False
    if not valid:
        raise SystemExit('Provide valid Telegram application credentials in the local plist.')
    # Keep the input private locally, while making the installed app resource
    # readable by iOS's app user. The staging directory remains owner-only.
    credential_stage = ROOT / 'Reports/local/telegram-ios-20261004/config'
    credential_stage.mkdir(parents=True, exist_ok=True)
    os.chmod(credential_stage, 0o700)
    staged_config = credential_stage / 'TelegramConfig.plist'
    staged_config.write_bytes(plistlib.dumps(values))
    os.chmod(staged_config, 0o644)
    config = staged_config
    telegram_links = ['$(SRCROOT)/' + str(archive.relative_to(ROOT)), '-lc++', '-lz']
    telegram_headers = ['$(SRCROOT)/ThirdParty/downloads/tdlib', '$(SRCROOT)/ThirdParty/build/tdlib-ios']
    licenses = ROOT / 'Reports/local/Telegram-Licenses'
    licenses.mkdir(exist_ok=True)
    for source, name in [('ThirdParty/downloads/tdlib/LICENSE_1_0.txt', 'TDLib.txt'),
                         ('ThirdParty/downloads/openssl/LICENSE.txt', 'OpenSSL.txt'),
                         ('ThirdParty/downloads/tdlib/sqlite/sqlite/LICENSE', 'SQLite.txt')]:
        shutil.copy2(ROOT / source, licenses / name)
include_tci = args.interpreter_probe
include_bridge = args.jit_free_bridge
include_independent = args.independent_windows
if include_independent and not include_bridge:
    raise SystemExit('--independent-windows requires --jit-free-bridge and its reviewed interpreter archive.')
include_fex = args.fex_probe
include_wine_app = args.wine_runtime
include_wine = args.wine_probe or include_wine_app
if include_bridge:
    if not include_wine_app:
        raise SystemExit('--jit-free-bridge requires --wine-runtime for the native Wine exports.')
    tci_archive = ROOT / 'ThirdParty/build/unicorn-tci-current-ios/libunicorn.a'
    tci_report = json.loads((ROOT / 'Reports/unicorn-tci-ios-build.json').read_text())
    if (hashlib.sha256(tci_archive.read_bytes()).hexdigest() != tci_report['archiveSHA256'] or
            '#define CONFIG_TCG_INTERPRETER 1' not in (tci_archive.parent / 'config-host.h').read_text()):
        raise SystemExit('The reviewed TCI interpreter archive/configuration differs from its build report.')
if include_fex and not (ROOT / 'ThirdParty/build/fex-probe-ios/libFEXProbe.a').is_file():
    raise SystemExit('Build Scripts/build_fex_probe.py before generating the FEX probe configuration.')
MADEIRA_APP = 'ThirdParty/downloads/madeira/app/Madeira'
wine_link = {}
if include_wine:
    callback_report = ROOT / 'Reports/wine-ntdll-callback-build.json'
    module_folder = f'{MADEIRA_APP}/arm64ec-windows'
    if callback_report.is_file():
        callback = json.loads(callback_report.read_text())
        module = ROOT / callback['binary']['path']
        if (callback['status'] != 'COMPILED_NOT_EXECUTED' or
                hashlib.sha256(module.read_bytes()).hexdigest() != callback['binary']['sha256']):
            raise SystemExit('Corrected Wine ntdll differs from its build report.')
        module_folder = str(module.parent.relative_to(ROOT))
    network_report = ROOT / 'Reports/wine-nsi-build.json'
    if network_report.is_file():
        if not callback_report.is_file():
            raise SystemExit('The network runtime requires the verified corrected NTDLL build.')
        network = json.loads(network_report.read_text())
        module = ROOT / network['binary']['path']
        if (network['status'] != 'COMPILED_NOT_EXECUTED' or
                hashlib.sha256(module.read_bytes()).hexdigest() != network['binary']['sha256'] or
                hashlib.sha256((module.parent / 'ntdll.dll').read_bytes()).hexdigest() != network['ntdllSHA256'] or
                network['ntdllSHA256'] != callback['binary']['sha256']):
            raise SystemExit('Network NSI/NTDLL binaries differ from their build reports.')
        module_folder = str(module.parent.relative_to(ROOT))
    wine_link = json.loads((ROOT / 'Reports/wine-ios-native-link.json').read_text())
    bundle = json.loads((ROOT / 'Reports/wine-probe-bundle.json').read_text())
    if wine_link.get('status') != 'LINKED_NOT_EXECUTED':
        raise SystemExit('Run Scripts/link_wine_ios_runtime.py to a clean link before generating the Wine probe.')
    if bundle.get('status') != 'AUDITED_NOT_EXECUTED':
        raise SystemExit('Run Scripts/prepare_wine_probe_bundle.py before generating the Wine probe.')
def uid(name): return hashlib.sha256(name.encode()).hexdigest()[:24].upper()
objects = {}
def obj(name, content):
    objects[uid(name)] = content
    return uid(name)
def refs(names): return ", ".join(uid(n) for n in dict.fromkeys(names)) + ","
app_files = sorted((ROOT / "PCGameRuntime/App").glob("*.swift"))
app_files += sorted((ROOT / "Phase3/Sources/HaloExperiments").glob("*.swift"))
app_files.append(ROOT / "CloudGaming/gameStream/HallowSavedCatalog.swift")
file_names, build_names = [], []
for file in app_files:
    name = str(file.relative_to(ROOT))
    file_names.append(name); build_names.append("build:" + name)
    obj(name, f'isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = "{name}"; sourceTree = SOURCE_ROOT;')
    obj("build:" + name, f'isa = PBXBuildFile; fileRef = {uid(name)};')
file_names.append('phase3privacy')
obj('phase3privacy', 'isa = PBXFileReference; lastKnownFileType = text.xml; path = "Phase3/PrivacyInfo.xcprivacy"; sourceTree = SOURCE_ROOT;')
obj('mainbuild:phase3privacy', f'isa = PBXBuildFile; fileRef = {uid("phase3privacy")};')
independent_sources = []
if include_independent:
    independent_sources = ['RuntimeDeviceProbe/PCIndependentWindows.c', 'RuntimeDeviceProbe/IndependentWindowsAPI.c']
    for name in independent_sources + ['RuntimeDeviceProbe/PCIndependentWindows.h', 'RuntimeDeviceProbe/IndependentWindowsAPI.h']:
        file_names.append(name)
        kind = 'sourcecode.c.h' if name.endswith('.h') else 'sourcecode.c.c'
        obj(name, f'isa = PBXFileReference; lastKnownFileType = {kind}; path = "{name}"; sourceTree = SOURCE_ROOT;')
    for name in ['IndependentWindowsApp/IndependentWindowsSession.swift', 'IndependentWindowsApp/IndependentWindowsApp.swift']:
        file_names.append(name); build_names.append('build:' + name)
        obj(name, f'isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = "{name}"; sourceTree = SOURCE_ROOT;')
        obj('build:' + name, f'isa = PBXBuildFile; fileRef = {uid(name)};')
    # This original executable is an internal regression workload, never a
    # substitution for the user's game. Require the exact host-tested bytes.
    host = ROOT / 'Reports/local/independent-threads-20261004'
    qualification = json.loads((host / 'threaded-game-report.json').read_text())
    fixture = host / 'threaded-game.exe'
    if qualification.get('passed') is not True or hashlib.sha256(fixture.read_bytes()).hexdigest() != qualification.get('testedExecutableSHA256'):
        raise SystemExit('Run the independent threaded-game host qualification before embedding the prototype.')
    qualified_sources = qualification.get('sourceSHA256', {})
    required_sources = {'RuntimeDeviceProbe/PCIndependentWindows.c', 'RuntimeDeviceProbe/IndependentWindowsAPI.c',
                        'RuntimeDeviceProbe/PCIndependentWindows.h', 'RuntimeDeviceProbe/IndependentWindowsAPI.h',
                        'PCGameRuntime/Core/IndependentWindows/PEWindowsLauncher.swift', 'IndependentWindowsApp/IndependentWindowsSession.swift'}
    if not required_sources.issubset(qualified_sources):
        raise SystemExit('The independent Windows qualification is missing current source hashes.')
    for name in required_sources:
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != qualified_sources[name]:
            raise SystemExit('The independent Windows sources differ from their host qualification.')
    file_names.append('independentfixture')
    obj('independentfixture', f'isa = PBXFileReference; lastKnownFileType = file; path = "{fixture}"; sourceTree = "<absolute>";')
for name in ('RuntimeDeviceProbe/TelegramClientBridge.c', 'RuntimeDeviceProbe/TelegramClientBridge.h'):
    file_names.append(name)
    obj(name, f'isa = PBXFileReference; lastKnownFileType = {"sourcecode.c.c" if name.endswith(".c") else "sourcecode.c.h"}; path = "{name}"; sourceTree = SOURCE_ROOT;')
    if name.endswith('.c'):
        build_names.append('build:' + name)
        obj('build:' + name, f'isa = PBXBuildFile; fileRef = {uid(name)};')
if include_telegram:
    file_names.append('telegramconfig')
    obj('telegramconfig', f'isa = PBXFileReference; lastKnownFileType = text.plist.xml; path = "{config}"; sourceTree = "<absolute>";')
    obj('mainbuild:telegramconfig', f'isa = PBXBuildFile; fileRef = {uid("telegramconfig")};')
    file_names.append('telegramlicenses')
    obj('telegramlicenses', f'isa = PBXFileReference; lastKnownFileType = folder; path = "{licenses}"; sourceTree = "<absolute>";')
    obj('mainbuild:telegramlicenses', f'isa = PBXBuildFile; fileRef = {uid("telegramlicenses")};')
bridge_sources = []
if include_bridge:
    bridge_sources = ['RuntimeDeviceProbe/JitFreeWineBridge.c', 'RuntimeDeviceProbe/JitFreeModuleBridge.c', 'RuntimeDeviceProbe/JitFreeMetalBridge.c', 'RuntimeDeviceProbe/JitFreeMetalProvider.m', 'RuntimeDeviceProbe/JitFreeGuestMemory.c', 'RuntimeDeviceProbe/JitFreeProcessEnvironment.c', 'RuntimeDeviceProbe/JitFreeFileSystem.c', 'RuntimeDeviceProbe/JitFreePEImage.c', 'RuntimeDeviceProbe/JitFreeWineClockProvider.c']
    for name in bridge_sources + ['RuntimeDeviceProbe/JitFreeWineBridge.h', 'RuntimeDeviceProbe/JitFreeMetalBridge.h', 'RuntimeDeviceProbe/JitFreeGuestMemory.h', 'RuntimeDeviceProbe/JitFreeProcessEnvironment.h', 'RuntimeDeviceProbe/JitFreeFileSystem.h', 'RuntimeDeviceProbe/JitFreePEImage.h']:
        file_names.append(name)
        kind = 'sourcecode.c.h' if name.endswith('.h') else 'sourcecode.c.objc' if name.endswith('.m') else 'sourcecode.c.c'
        obj(name, f'isa = PBXFileReference; lastKnownFileType = {kind}; path = "{name}"; sourceTree = SOURCE_ROOT;')
    file_names.append('jitfreefixture')
    obj('jitfreefixture', 'isa = PBXFileReference; lastKnownFileType = file; path = "PCGameRuntime/Fixtures/jit-free-clocks-x64.exe"; sourceTree = SOURCE_ROOT;')
    file_names.append('jitfreetlsfixture')
    obj('jitfreetlsfixture', 'isa = PBXFileReference; lastKnownFileType = file; path = "PCGameRuntime/Fixtures/jit-free-tls-x64.exe"; sourceTree = SOURCE_ROOT;')
    file_names.append('jitfreemodulefixtures')
    obj('jitfreemodulefixtures', 'isa = PBXFileReference; lastKnownFileType = folder; path = "PCGameRuntime/Fixtures/jit-free-modules"; sourceTree = SOURCE_ROOT;')
    file_names.append('jitfreememoryfixture')
    obj('jitfreememoryfixture', 'isa = PBXFileReference; lastKnownFileType = folder; path = "PCGameRuntime/Fixtures/jit-free-memory"; sourceTree = SOURCE_ROOT;')
    file_names.append('jitfreewinecorefixture')
    obj('jitfreewinecorefixture', 'isa = PBXFileReference; lastKnownFileType = folder; path = "PCGameRuntime/Fixtures/jit-free-wine-core"; sourceTree = SOURCE_ROOT;')
    file_names.append('jitfreewineprocessfixture')
    obj('jitfreewineprocessfixture', 'isa = PBXFileReference; lastKnownFileType = folder; path = "PCGameRuntime/Fixtures/jit-free-wine-process"; sourceTree = SOURCE_ROOT;')
    file_names.append('jitfreewinefilefixture')
    obj('jitfreewinefilefixture', 'isa = PBXFileReference; lastKnownFileType = folder; path = "PCGameRuntime/Fixtures/jit-free-wine-files"; sourceTree = SOURCE_ROOT;')
    file_names.append('jitfreewineloaderfixture')
    obj('jitfreewineloaderfixture', 'isa = PBXFileReference; lastKnownFileType = folder; path = "PCGameRuntime/Fixtures/jit-free-wine-loader"; sourceTree = SOURCE_ROOT;')
    file_names.append('jitfreewinemetalfixture')
    obj('jitfreewinemetalfixture', 'isa = PBXFileReference; lastKnownFileType = folder; path = "PCGameRuntime/Fixtures/jit-free-wine-metal"; sourceTree = SOURCE_ROOT;')
    obj('jitfreewinemetalfixturebuild', f'isa = PBXBuildFile; fileRef = {uid("jitfreewinemetalfixture")};')
    file_names.append('jitfreewineshaderfixture')
    obj('jitfreewineshaderfixture', 'isa = PBXFileReference; lastKnownFileType = folder; path = "PCGameRuntime/Fixtures/jit-free-wine-shader"; sourceTree = SOURCE_ROOT;')
    obj('jitfreewineshaderfixturebuild', f'isa = PBXBuildFile; fileRef = {uid("jitfreewineshaderfixture")};')
obj("app", 'isa = PBXFileReference; explicitFileType = wrapper.application; path = PCGameRuntime.app; sourceTree = BUILT_PRODUCTS_DIR;')
obj("products", f'isa = PBXGroup; children = ({uid("app")},); name = Products; sourceTree = "<group>";')
obj("group", f'isa = PBXGroup; children = ({refs(file_names + ["products"])}); sourceTree = "<group>";')
# Xcode recursively warms file types under every local package, including
# unrelated downloads when the package root is the repository. Keep its
# package scope in the app sources; derive the manifest to avoid drift from
# the root manifest used by CLI tests.
scoped_manifest = (ROOT / 'Package.swift').read_text().replace('"PCGameRuntime/', '"')
(ROOT / 'PCGameRuntime/Package.swift').write_text(scoped_manifest)
obj("package", 'isa = XCLocalSwiftPackageReference; relativePath = PCGameRuntime;')
obj("product", f'isa = XCSwiftPackageProductDependency; package = {uid("package")}; productName = RuntimeCore;')
obj("corebuild", f'isa = PBXBuildFile; productRef = {uid("product")};')
obj("sources", f'isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = ({refs(build_names)}); runOnlyForDeploymentPostprocessing = 0;')
obj("frameworks", f'isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = ({uid("corebuild")},); runOnlyForDeploymentPostprocessing = 0;')
obj("resources", f'isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = ({refs(["mainbuild:phase3privacy"] + (["mainbuild:telegramconfig", "mainbuild:telegramlicenses"] if include_telegram else []))}); runOnlyForDeploymentPostprocessing = 0;')
telegram_settings = ('GCC_PREPROCESSOR_DEFINITIONS = ("$(inherited)", "PCGR_TELEGRAM_CLIENT=1", "TDJSON_STATIC_DEFINE=1"); '
                     'HEADER_SEARCH_PATHS = (' + ', '.join('"' + p + '"' for p in telegram_headers) + '); '
                     'OTHER_LDFLAGS = ("$(inherited)", ' + ', '.join('"' + p + '"' for p in telegram_links) + ');') if include_telegram else ''
for config in ["Debug", "Release"]:
    obj("project:" + config, f'isa = XCBuildConfiguration; name = {config}; buildSettings = {{ CLANG_ENABLE_MODULES = YES; SDKROOT = iphoneos; IPHONEOS_DEPLOYMENT_TARGET = 17.0; SWIFT_VERSION = 5.0; }};')
    opt = "-Onone" if config == "Debug" else "-O"
    obj("target:" + config, f'''isa = XCBuildConfiguration; name = {config}; buildSettings = {{
        PRODUCT_NAME = "$(TARGET_NAME)"; PRODUCT_BUNDLE_IDENTIFIER = local.PCGameRuntime;
        INFOPLIST_FILE = PCGameRuntime/Resources/Info.plist; GENERATE_INFOPLIST_FILE = NO;
        CODE_SIGN_STYLE = Automatic; TARGETED_DEVICE_FAMILY = "1";
        SWIFT_VERSION = 5.0; SWIFT_OPTIMIZATION_LEVEL = "{opt}";
        SWIFT_EMIT_LOC_STRINGS = YES; SUPPORTED_PLATFORMS = "{'iphoneos' if include_telegram else 'iphoneos iphonesimulator'}";
        SWIFT_OBJC_BRIDGING_HEADER = RuntimeDeviceProbe/TelegramClientBridge.h; {telegram_settings}
        ENABLE_USER_SCRIPT_SANDBOXING = YES; }};''')
for kind in ["project", "target"]:
    obj(kind + "config", f'isa = XCConfigurationList; buildConfigurations = ({refs([kind + ":Debug", kind + ":Release"])}); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;')
obj("target", f'''isa = PBXNativeTarget; buildConfigurationList = {uid("targetconfig")};
    buildPhases = ({refs(["sources", "frameworks", "resources"])}); buildRules = (); dependencies = ();
    name = PCGameRuntime; packageProductDependencies = ({uid("product")},); productName = PCGameRuntime;
    productReference = {uid("app")}; productType = "com.apple.product-type.application";''')
# A separate process/bundle contains a potentially fatal native-code probe.
# It does not link a game runtime or request custom execution entitlements.
probe_files, probe_builds = [], []
probe_inputs = [("RuntimeDeviceProbeApp.swift", "sourcecode.swift"), ("ExecutionProbe.c", "sourcecode.c.c"), ("ExecutionProbe.h", "sourcecode.c.h")]
if include_tci:
    probe_inputs += [("InterpreterProbe.swift", "sourcecode.swift"), ("InterpreterProbe.c", "sourcecode.c.c"), ("InterpreterProbe.h", "sourcecode.c.h")]
if include_wine:
    probe_inputs += [("WineProbe.m", "sourcecode.c.objc"), ("WineProbe.h", "sourcecode.c.h"),
                     (f"../{MADEIRA_APP}/PrefixExtractor.c", "sourcecode.c.c")]
if include_bridge:
    # A separate bundle qualifies the Metal interpreter without replacing an
    # existing gameplay process or its process-specific executable pool.
    probe_inputs += [("../"+name, "sourcecode.c.objc" if name.endswith('.m') else "sourcecode.c.c") for name in bridge_sources]
    probe_inputs += [("../PCGameRuntime/App/"+name,"sourcecode.swift") for name in
                     ('JitFreeWineModuleCheck.swift','JitFreeWineProcessContext.swift','JitFreeWineMetalCheck.swift')]
for filename, filetype in probe_inputs:
    name = str(Path("RuntimeDeviceProbe", filename)).replace("RuntimeDeviceProbe/../", "")
    probe_files.append(name)
    obj(name, f'isa = PBXFileReference; lastKnownFileType = {filetype}; path = "{name}"; sourceTree = SOURCE_ROOT;')
    if not filename.endswith(".h"):
        probe_builds.append("probebuild:" + name)
        obj("probebuild:" + name, f'isa = PBXBuildFile; fileRef = {uid(name)};')
obj("probeapp", 'isa = PBXFileReference; explicitFileType = wrapper.application; path = RuntimeDeviceProbe.app; sourceTree = BUILT_PRODUCTS_DIR;')
obj("products", f'isa = PBXGroup; children = ({refs(["app", "probeapp"])}); name = Products; sourceTree = "<group>";')
obj("group", f'isa = PBXGroup; children = ({refs(file_names + probe_files + ["products"])}); sourceTree = "<group>";')
obj("probesources", f'isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = ({refs(probe_builds)}); runOnlyForDeploymentPostprocessing = 0;')
for phase, isa in [("probeframeworks", "PBXFrameworksBuildPhase"), ("proberesources", "PBXResourcesBuildPhase")]:
    obj(phase, f'isa = {isa}; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0;')
if include_tci:
    archive = ROOT / 'ThirdParty/build/unicorn-tci-current-ios/libunicorn.a'
    if not archive.is_file():
        raise SystemExit('Build the pinned iOS TCI library before generating this research configuration.')
    obj('tcifixture', 'isa = PBXFileReference; lastKnownFileType = file; path = "PCGameRuntime/Fixtures/hello-x64.exe"; sourceTree = SOURCE_ROOT;')
    obj('tcifixturebuild', f'isa = PBXBuildFile; fileRef = {uid("tcifixture")};')
    obj('proberesources', f'isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = ({uid("tcifixturebuild")},); runOnlyForDeploymentPostprocessing = 0;')
    obj('probecoreproduct', f'isa = XCSwiftPackageProductDependency; package = {uid("package")}; productName = RuntimeCore;')
    obj('probecorebuild', f'isa = PBXBuildFile; productRef = {uid("probecoreproduct")};')
    obj('probeframeworks', f'isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = ({uid("probecorebuild")},); runOnlyForDeploymentPostprocessing = 0;')
    probe_files.append('tcifixture')
    obj('group', f'isa = PBXGroup; children = ({refs(file_names + probe_files + ["products"])}); sourceTree = "<group>";')
elif include_bridge:
    obj('probecoreproduct', f'isa = XCSwiftPackageProductDependency; package = {uid("package")}; productName = RuntimeCore;')
    obj('probecorebuild', f'isa = PBXBuildFile; productRef = {uid("probecoreproduct")};')
    obj('probeframeworks', f'isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = ({uid("probecorebuild")},); runOnlyForDeploymentPostprocessing = 0;')
if include_wine:
    # The Mac-verified fixture is already a resource in the interpreter build.
    wine_resources = [] if include_tci else [('wineprobefixture', 'PCGameRuntime/Fixtures/hello-x64.exe', 'file')]
    wine_resources += [('wineexecmemoryfixture', 'Reports/local/windows-fixtures/exec-memory.exe', 'file'),
                       ('wineapihooksfixture', 'Reports/local/windows-fixtures/api-hooks.exe', 'file'),
                       ('winethreadcontextfixture', 'Reports/local/windows-fixtures/thread-context.exe', 'file'),
                       ('winenetworkfixture', 'Reports/local/windows-fixtures/network.exe', 'file'),
                       ('wined3d11fixture', 'Reports/local/windows-fixtures/d3d11-triangle.exe', 'file'),
                       ('winegeometryfixture', 'Reports/local/windows-fixtures/d3d11-geometry.exe', 'file'),
                       ('winepresentfixture', 'Reports/local/windows-fixtures/d3d11-present.exe', 'file'),
                       ('wineservicesfixture', 'Reports/local/windows-fixtures/services-wmi.exe', 'file'),
                       ('winesessionbootstrap', 'Reports/local/windows-fixtures/runtime-bootstrap.exe', 'file'),
                       ('winewmimodule', 'Reports/local/windows-fixtures/wbemprox.dll', 'file'),
                       ('winewmiregistrar', 'Reports/local/windows-fixtures/atl100.dll', 'file'),
                       ('winemodules', module_folder, 'folder'),
                       ('winenativemodules', f'{MADEIRA_APP}/aarch64-windows', 'folder'),
                       ('winenls', f'{MADEIRA_APP}/nls', 'folder'),
                       ('winecabundle', f'{MADEIRA_APP}/cacert.pem', 'file'),
                       ('wineprefixtemplate', f'{MADEIRA_APP}/prefix-template.tar.gz', 'file')]
    for font in ('tahoma', 'tahomabd', 'marlett'):
        wine_resources.append(('winefont' + font, f'ThirdParty/downloads/madeira/wine/fonts/{font}.ttf', 'file'))
    resource_builds = ['tcifixturebuild'] if include_tci else []
    if include_bridge: resource_builds += ['jitfreewinemetalfixturebuild','jitfreewineshaderfixturebuild']
    for key, path, kind in wine_resources:
        obj(key, f'isa = PBXFileReference; lastKnownFileType = {kind}; path = "{path}"; sourceTree = SOURCE_ROOT;')
        obj(key + 'build', f'isa = PBXBuildFile; fileRef = {uid(key)};')
        resource_builds.append(key + 'build')
        probe_files.append(key)
    obj('proberesources', f'isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = ({refs(resource_builds)}); runOnlyForDeploymentPostprocessing = 0;')
    obj('group', f'isa = PBXGroup; children = ({refs(file_names + probe_files + ["products"])}); sourceTree = "<group>";')
for config in ["Debug", "Release"]:
    opt = "-Onone" if config == "Debug" else "-O"
    probe_platforms = "iphoneos" if include_tci or include_fex or include_wine else "iphoneos iphonesimulator"
    definitions = ((['PC_TCI_PROBE'] if include_tci else []) + (['PC_FEX_PROBE'] if include_fex else [])
                   + (['PC_WINE_PROBE'] if include_wine else []) + (['PC_JIT_FREE_BRIDGE'] if include_bridge else []))
    defines = ', '.join('"' + value + '=1"' for value in definitions)
    links = (['$(SRCROOT)/ThirdParty/build/unicorn-tci-current-ios/libunicorn.a'] if include_tci or include_bridge else [])
    if include_fex: links += ['$(SRCROOT)/ThirdParty/build/fex-probe-ios/libFEXProbe.a', '-lc++']
    headers = ['$(SRCROOT)/ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include']
    if include_wine:
        links += ['$(SRCROOT)/' + path for path in wine_link['appLinkInputs']] + wine_link['appLinkFlags'] + ['-lz']
        headers += ['$(SRCROOT)/ThirdParty/Compat', '$(SRCROOT)/' + MADEIRA_APP]
    link_settings = ', '.join('"' + value + '"' for value in links)
    header_settings = ', '.join('"' + value + '"' for value in headers)
    # The Wine/DXMT runtime objects are built for iOS 18.0.
    deployment = ('IPHONEOS_DEPLOYMENT_TARGET = 18.0; CLANG_ENABLE_OBJC_ARC = YES; '
                  'CODE_SIGN_ENTITLEMENTS = RuntimeDeviceProbe/WineProbe.entitlements;') if include_wine else ''
    tci_settings = f'''
        GCC_PREPROCESSOR_DEFINITIONS = ("$(inherited)", {defines});
        SWIFT_ACTIVE_COMPILATION_CONDITIONS = "$(inherited) {' '.join(definitions)}";
        HEADER_SEARCH_PATHS = ({header_settings});
        OTHER_LDFLAGS = ("$(inherited)", {link_settings}); {deployment}
    ''' if definitions else ''
    obj("probe:" + config, f'''isa = XCBuildConfiguration; name = {config}; buildSettings = {{
        PRODUCT_NAME = "$(TARGET_NAME)"; PRODUCT_BUNDLE_IDENTIFIER = local.RuntimeDeviceProbe;
        INFOPLIST_FILE = RuntimeDeviceProbe/Info.plist; GENERATE_INFOPLIST_FILE = NO;
        CODE_SIGN_STYLE = Automatic; TARGETED_DEVICE_FAMILY = "1";
        SWIFT_VERSION = 5.0; SWIFT_OPTIMIZATION_LEVEL = "{opt}";
        SWIFT_OBJC_BRIDGING_HEADER = RuntimeDeviceProbe/ExecutionProbe.h;
        SUPPORTED_PLATFORMS = "{probe_platforms}"; ENABLE_USER_SCRIPT_SANDBOXING = YES;
        GCC_WARN_64_TO_32_BIT_CONVERSION = YES; {tci_settings} }};''')
obj("probeconfig", f'isa = XCConfigurationList; buildConfigurations = ({refs(["probe:Debug", "probe:Release"])}); defaultConfigurationIsVisible = 0; defaultConfigurationName = Debug;')
if include_wine_app:
    # The main app hosts the same Wine runtime; a build file belongs to one
    # phase, so the main target gets its own references to the shared files.
    host_sources = ["RuntimeDeviceProbe/WineProbe.m", "RuntimeDeviceProbe/ExecutionProbe.c",
                    f"{MADEIRA_APP}/PrefixExtractor.c"] + bridge_sources + independent_sources
    for name in host_sources:
        obj("mainbuild:" + name, f'isa = PBXBuildFile; fileRef = {uid(name)};')
    obj("sources", f'isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = ({refs(build_names + ["mainbuild:" + n for n in host_sources])}); runOnlyForDeploymentPostprocessing = 0;')
    host_resources = ['winemodules', 'winenativemodules', 'winenls', 'wineprefixtemplate',
                      'winecabundle',
                      'winefonttahoma', 'winefonttahomabd', 'winefontmarlett',
                      # The game session starts services and WMI through these.
                      'wineservicesfixture', 'winesessionbootstrap', 'winewmimodule', 'winewmiregistrar']
    if include_bridge: host_resources += ['jitfreefixture', 'jitfreetlsfixture', 'jitfreemodulefixtures', 'jitfreememoryfixture', 'jitfreewinecorefixture', 'jitfreewineprocessfixture', 'jitfreewinefilefixture', 'jitfreewineloaderfixture', 'jitfreewinemetalfixture','jitfreewineshaderfixture']
    host_resources += ['phase3privacy']
    if include_telegram: host_resources += ['telegramconfig', 'telegramlicenses']
    if include_independent: host_resources += ['independentfixture']
    for key in host_resources:
        obj("mainbuild:" + key, f'isa = PBXBuildFile; fileRef = {uid(key)};')
    obj("resources", f'isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = ({refs(["mainbuild:" + k for k in host_resources])}); runOnlyForDeploymentPostprocessing = 0;')
    host_links = ', '.join('"' + value + '"' for value in
                           ['$(inherited)'] + ['$(SRCROOT)/' + path for path in wine_link['appLinkInputs']]
                           + wine_link['appLinkFlags'] + ['-lz'] + telegram_links
                           + (['$(SRCROOT)/ThirdParty/build/unicorn-tci-current-ios/libunicorn.a'] if include_bridge else []))
    host_definitions = ['PC_WINE_PROBE', 'PC_WINE_HOST_ALWAYS'] + (['PC_JIT_FREE_BRIDGE'] if include_bridge else []) + (['PC_INDEPENDENT_WINDOWS_MAIN_APP'] if include_independent else [])
    host_defines = ', '.join('"' + value + '=1"' for value in host_definitions + (['PCGR_TELEGRAM_CLIENT', 'TDJSON_STATIC_DEFINE'] if include_telegram else []))
    host_headers = ['$(SRCROOT)/RuntimeDeviceProbe', '$(SRCROOT)/ThirdParty/Compat', '$(SRCROOT)/' + MADEIRA_APP]
    if include_bridge: host_headers.append('$(SRCROOT)/ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include')
    if include_independent: host_headers.append('$(SRCROOT)/ThirdParty/build/unicorn-tci-current-ios')
    host_headers += telegram_headers
    host_header_settings = ', '.join('"' + value + '"' for value in host_headers)
    for config in ["Debug", "Release"]:
        opt = "-Onone" if config == "Debug" else "-O"
        obj("target:" + config, f'''isa = XCBuildConfiguration; name = {config}; buildSettings = {{
        PRODUCT_NAME = "$(TARGET_NAME)"; PRODUCT_BUNDLE_IDENTIFIER = local.PCGameRuntime;
        INFOPLIST_FILE = PCGameRuntime/Resources/Info.plist; GENERATE_INFOPLIST_FILE = NO;
        CODE_SIGN_STYLE = Automatic; TARGETED_DEVICE_FAMILY = "1";
        SWIFT_VERSION = 5.0; SWIFT_OPTIMIZATION_LEVEL = "{opt}";
        SWIFT_EMIT_LOC_STRINGS = YES; SUPPORTED_PLATFORMS = iphoneos;
        ENABLE_USER_SCRIPT_SANDBOXING = YES; IPHONEOS_DEPLOYMENT_TARGET = 18.0; CLANG_ENABLE_OBJC_ARC = YES;
        CODE_SIGN_ENTITLEMENTS = RuntimeDeviceProbe/WineProbe.entitlements;
        SWIFT_OBJC_BRIDGING_HEADER = RuntimeDeviceProbe/ExecutionProbe.h;
        GCC_PREPROCESSOR_DEFINITIONS = ("$(inherited)", {host_defines});
        SWIFT_ACTIVE_COMPILATION_CONDITIONS = "$(inherited) {' '.join(host_definitions)}";
        HEADER_SEARCH_PATHS = ({host_header_settings});
        OTHER_LDFLAGS = ({host_links}); }};''')
obj("probetarget", f'''isa = PBXNativeTarget; buildConfigurationList = {uid("probeconfig")};
    buildPhases = ({refs(["probesources", "probeframeworks", "proberesources"])}); buildRules = (); dependencies = ();
    name = RuntimeDeviceProbe; productName = RuntimeDeviceProbe; packageProductDependencies = ({refs(['probecoreproduct']) if include_tci or include_bridge else ''});
    productReference = {uid("probeapp")}; productType = "com.apple.product-type.application";''')
obj("project", f'''isa = PBXProject; attributes = {{ LastUpgradeCheck = 1610; }};
    buildConfigurationList = {uid("projectconfig")}; compatibilityVersion = "Xcode 14.0";
    developmentRegion = en; hasScannedForEncodings = 0; knownRegions = (en, Base,);
    mainGroup = {uid("group")}; productRefGroup = {uid("products")};
    packageReferences = ({uid("package")},); projectDirPath = ""; projectRoot = ""; targets = ({refs(["target", "probetarget"])});''')
project = ROOT / (args.project_name + ".xcodeproj")
project.mkdir(exist_ok=True)
content = "// !$*UTF8*$!\n{ archiveVersion = 1; classes = {}; objectVersion = 56; objects = {\n"
content += "\n".join(f"{k} = {{ {v} }};" for k, v in objects.items())
content += f"\n}}; rootObject = {uid('project')}; }}\n"
(project / "project.pbxproj").write_text(content)
schemes = project / "xcshareddata/xcschemes"; schemes.mkdir(parents=True, exist_ok=True)
(schemes / "PCGameRuntime.xcscheme").write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion="1610" version="1.3">
<BuildAction parallelizeBuildables="YES" buildImplicitDependencies="YES"><BuildActionEntries>
<BuildActionEntry buildForTesting="YES" buildForRunning="YES" buildForProfiling="YES" buildForArchiving="YES" buildForAnalyzing="YES">
<BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="{uid('target')}" BuildableName="PCGameRuntime.app" BlueprintName="PCGameRuntime" ReferencedContainer="container:{project.name}"/>
</BuildActionEntry></BuildActionEntries></BuildAction>
<LaunchAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" launchStyle="0" useCustomWorkingDirectory="NO" ignoresPersistentStateOnLaunch="NO" debugDocumentVersioning="YES" allowLocationSimulation="YES"><BuildableProductRunnable runnableDebuggingMode="0"><BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="{uid('target')}" BuildableName="PCGameRuntime.app" BlueprintName="PCGameRuntime" ReferencedContainer="container:{project.name}"/></BuildableProductRunnable></LaunchAction>
<AnalyzeAction buildConfiguration="Debug"/>
<ArchiveAction buildConfiguration="Release" revealArchiveInOrganizer="YES"/>
</Scheme>''')
probe_scheme = (schemes / "PCGameRuntime.xcscheme").read_text().replace(uid("target"), uid("probetarget"))
probe_scheme = probe_scheme.replace('BuildableName="PCGameRuntime.app"', 'BuildableName="RuntimeDeviceProbe.app"')
probe_scheme = probe_scheme.replace('BlueprintName="PCGameRuntime"', 'BlueprintName="RuntimeDeviceProbe"')
(schemes / "RuntimeDeviceProbe.xcscheme").write_text(probe_scheme)
print(project)

#!/bin/zsh
set -eu
cd "${0:A:h:h}"
mkdir -p Reports/local
python3 Scripts/make_fixture.py
python3 Scripts/generate_project.py
swift test --jobs 2 > Reports/local/swift-tests.log 2>&1
if [[ ! -x .venv/bin/python ]]; then
    print -u2 'Run Scripts/setup_host_engine.sh to install the pinned, Mac-only conformance dependency.'
    exit 2
fi
.venv/bin/python Scripts/run_x64_conformance.py > Reports/x64-conformance.json
.build/debug/runtime-tool inspect PCGameRuntime/Fixtures/hello-x64.exe > Reports/pe-fixture.json
cache_dir=$(mktemp -d "${TMPDIR:-/tmp}/pcgame-metal.XXXXXXXX")
trap 'rm -rf "$cache_dir"' EXIT
.build/debug/runtime-tool metal-test "$cache_dir" > Reports/metal-cold.json
.build/debug/runtime-tool metal-test "$cache_dir" > Reports/metal-warm.json
clang -Wall -Wextra -Werror Scripts/probe_execmem.c -o Reports/local/probe-execmem
Reports/local/probe-execmem > Reports/mac-executable-memory.json
xcodebuild -project PCGameRuntime.xcodeproj -scheme PCGameRuntime -configuration Debug \
    -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' -derivedDataPath DerivedData \
    -jobs 2 CODE_SIGNING_ALLOWED=NO build > Reports/local/simulator-build.log 2>&1
xcodebuild -project PCGameRuntime.xcodeproj -scheme PCGameRuntime -configuration Debug \
    -sdk iphoneos -destination 'generic/platform=iOS' -derivedDataPath DerivedData \
    -jobs 2 CODE_SIGNING_ALLOWED=NO build > Reports/local/ios-build.log 2>&1
print 'Host conformance and unsigned iOS builds completed. Physical iPhone execution was not tested.'

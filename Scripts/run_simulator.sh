#!/bin/zsh
set -eu
cd "${0:A:h:h}"
if [[ $# != 1 ]]; then
    print -u2 'Usage: Scripts/run_simulator.sh SIMULATOR_UDID (list with xcrun simctl list devices available)'
    exit 2
fi
simulator_id="$1"
mkdir -p Reports/local
xcrun simctl list devices available -j > Reports/local/simulator-devices.json
state=$(python3 - "$simulator_id" <<'PY'
import json,sys
devices=json.load(open('Reports/local/simulator-devices.json'))['devices']
matches=[d for runtime in devices.values() for d in runtime if d['udid']==sys.argv[1] and d.get('isAvailable')]
if len(matches)!=1: raise SystemExit('Choose exactly one available simulator identifier; physical devices are not accepted.')
print(matches[0]['state'])
PY
)
if [[ "$state" != Booted ]]; then
    xcrun simctl boot "$simulator_id"
fi
xcrun simctl bootstatus "$simulator_id" -b
xcrun simctl install "$simulator_id" DerivedData/Build/Products/Debug-iphonesimulator/PCGameRuntime.app
xcrun simctl launch "$simulator_id" local.PCGameRuntime
print 'Simulator launch only; no physical device was targeted.'

#!/bin/zsh
# JSNOW Cells: build, install and run the measured benchmark on the iPhone, then fetch and score the results.
#   ./run_phone.sh own       needs an Apple account signed in to Xcode (Settings > Accounts); uses its own app ID local.JSNOWCells
#   ./run_phone.sh replace   no account needed; signs with the existing profile of the "UITests-Runner" helper app and REPLACES that app
# Optional second argument: minutes of the sustained run (default 10; the plan's heat gate is 60), or one of: play, hallow, hallow-check,
#   longplay [MINUTES] [LEVEL]   the real game plays by itself for hours and the phone's state is recorded every second.
# The phone must be connected, unlocked and awake. Nothing in HALLOW, Telegram or any other app is touched.
set -e
MODE=${1:?own or replace}; MINUTES=${2:-10};      # optional third argument: extra launch options in quotes, e.g. "-pack lq_e3m1 -only"
 DEVICE=00008150-0011394A0E61401C; TEAM=5D24ZUVL72
HERE=${0:A:h}; ROOT=${HERE:h:h}; PKG=$ROOT/Reports/local/jsnow-neural-world-20261203/package-start-g128
OUT=$PKG/phone-$(date +%Y%m%d-%H%M%S); DD=${TMPDIR:-/tmp}/jsnow-cells-dd; PY=$ROOT/Reports/local/jsnow-graphics-preview-20261201/neural-env/bin/python
xcrun devicectl list devices 2>/dev/null | grep "$DEVICE" | grep -q "available (paired)" || { echo "the iPhone is not connected and unlocked; nothing was done"; exit 1 }
$HERE/prepare_app.sh; mkdir -p $OUT
cd $HERE
if [[ $MODE == own ]]; then
  BUNDLE=local.JSNOWCells
  xcodebuild -project JSNOWCells.xcodeproj -scheme JSNOWCells -configuration Release -destination "id=$DEVICE" -derivedDataPath $DD \
    -allowProvisioningUpdates -allowProvisioningDeviceRegistration INFOPLIST_KEY_CADisableMinimumFrameDurationOnPhone=YES build > $OUT/build.log 2>&1
  APP=$DD/Build/Products/Release-iphoneos/JSNOWCells.app
  /usr/libexec/PlistBuddy -c "Add :CADisableMinimumFrameDurationOnPhone bool true" $APP/Info.plist 2>/dev/null && codesign -f -s "Apple Development" --preserve-metadata=entitlements $APP
else
  BUNDLE=local.drive.uitests.xctrunner; PROFILE=$(grep -l "$BUNDLE" ~/Library/Developer/Xcode/UserData/Provisioning\ Profiles/*.mobileprovision | head -1)
  xcodebuild -project JSNOWCells.xcodeproj -scheme JSNOWCells -configuration Release -destination 'generic/platform=iOS' -derivedDataPath $DD \
    PRODUCT_BUNDLE_IDENTIFIER=$BUNDLE CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO IPHONEOS_DEPLOYMENT_TARGET=18.0 SWIFT_OBJC_BRIDGING_HEADER=$HERE/Sources/Bridge.h \
    "HEADER_SEARCH_PATHS=$ROOT/jsnow/Phase0 $ROOT/Experiments/JSNOWNeuralWorld" "OTHER_LDFLAGS=$HERE/build-ios/libjsnowbridge.a" build > $OUT/build.log 2>&1
  APP=$DD/Build/Products/Release-iphoneos/JSNOWCells.app
  /usr/libexec/PlistBuddy -c "Add :CADisableMinimumFrameDurationOnPhone bool true" $APP/Info.plist 2>/dev/null || true
  security cms -D -i "$PROFILE" > $OUT/profile.plist; /usr/libexec/PlistBuddy -x -c "Print :Entitlements" $OUT/profile.plist > $OUT/entitlements.plist
  cp "$PROFILE" $APP/embedded.mobileprovision
  IDENTITY=$(security find-identity -v -p codesigning | awk '/Apple Development/{print $2; exit}')
  codesign -f -s $IDENTITY --entitlements $OUT/entitlements.plist --generate-entitlement-der $APP
fi
codesign --verify --deep --strict $APP
/usr/libexec/PlistBuddy -c "Print :CADisableMinimumFrameDurationOnPhone" $APP/Info.plist | grep -q true || { echo "120 Hz key missing from the app"; exit 1 }
xcrun devicectl device install app --device $DEVICE $APP > $OUT/install.log 2>&1
if [[ $MINUTES == hallow-check ]]; then
  # The HALLOW rehearsal, judged: first start with game files only, Exit (save), library, Continue; then a second start from the save.
  copyh() { xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/hallow-mode/$1 --destination $OUT/$1 > /dev/null 2>&1 }
  for n in 1 2; do
    if [[ $n == 1 ]]; then FRESH=-fresh; else FRESH=; fi
    xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- -hallow -check $FRESH > $OUT/launch-$n.log 2>&1
    for i in {1..40}; do sleep 5; copyh hallow-check-$n.json && break; done
    [[ -f $OUT/hallow-check-$n.json ]] || { echo "rehearsal start $n wrote no result"; exit 1 }
  done
  $PY -B $HERE/hallow_check.py $OUT || true
  xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- -hallow > $OUT/launch.log 2>&1
  echo "results in $OUT; the game is open on the phone the way HALLOW will open it"; exit 0
fi
if [[ $MINUTES == longplay ]]; then
  # Long automatic play: the real rules run for the given minutes (third argument, default 300) in one level (fourth argument).
  # The timeline is fetched every minute, so a run that is cut off still leaves its record.
  LONG=${3:-300}; LEVEL=${4:-lq_e3m1}
  copyl() { xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/$1 --destination $OUT/$1.part > /dev/null 2>&1 && mv $OUT/$1.part $OUT/$1 }
  xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- -longplay $LONG -level $LEVEL > $OUT/launch.log 2>&1
  echo "long play running on the phone for $LONG minutes; keep it on the charger, unlocked and untouched"
  for i in {1..$((LONG + 15))}; do sleep 60; copyl longplay-timeline.jsonl || true; if copyl longplay.json; then break; fi; done
  copyl longplay-timeline.jsonl || true; copyl play-status.json || true; copyl error.txt || true
  $PY -B $HERE/longplay_table.py $OUT || true
  echo "results in $OUT"; exit 0
fi
if [[ $MINUTES == hallow ]]; then xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- -hallow > $OUT/launch.log 2>&1; echo "the game is open on the phone the way HALLOW will open it: game files only, levels prepared on the phone"; exit 0; fi
if [[ $MINUTES == play ]]; then xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE > $OUT/launch.log 2>&1; echo "the game is open on the phone (no benchmark)"; exit 0; fi
xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- -bench -minutes $MINUTES ${=3} > $OUT/launch.log 2>&1
echo "benchmark running on the phone for about $((MINUTES + 2)) minutes; keep it unlocked"
copy() { xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/$1 --destination $OUT/$1 > /dev/null 2>&1 }
for i in {1..$((MINUTES * 4 + 70))}; do sleep 15; copy finished.json && break; rm -f $OUT/status.json; copy status.json || true; done
for f in results-bighall.json results-start.json results-lq_e3m1.json results-prepare.json capture-bighall.rgb capture-start.rgb capture-start-preparedOnPhone.rgb play-status.json error.txt status.json timeline.jsonl; do copy $f || true; done
$PY -B $HERE/score_run.py $OUT
echo "results in $OUT"

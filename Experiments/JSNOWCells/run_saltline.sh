#!/bin/zsh
# SALTLINE on the iPhone: build JSNOWCells with the SALTLINE level (Reports/local/saltline-stream/saltline.stream), install it in
# place of the "UITests-Runner" helper (the same signing as ./run_phone.sh replace: no account needed), then:
#   ./run_saltline.sh build   build and install only
#   ./run_saltline.sh auto    build, install, the car drives itself for 75 s; status, log and screenshots fetched to Reports/local/saltline-phone/<time>,
#                             then the game is left open for the player
#   ./run_saltline.sh play    open the installed game for the player
#   ./run_saltline.sh compile only compile the app (no level needed, nothing installed)
#   (build with no level yet: builds and installs without it, to check signing and the connection to the phone)
# The phone must be connected, unlocked and awake. Nothing in HALLOW, Telegram or any other app is touched.
set -e
MODE=${1:-auto}
DEVICE=00008150-0011394A0E61401C; BUNDLE=local.drive.uitests.xctrunner
HERE=${0:A:h}; ROOT=${HERE:h:h}; STREAM=$ROOT/Reports/local/saltline-stream/saltline.stream
OUT=$ROOT/Reports/local/saltline-phone/$(date +%Y%m%d-%H%M%S); mkdir -p $OUT; DD=${TMPDIR:-/tmp}/jsnow-cells-dd
ARGS=(-drive -pack saltline-streamed -only -render-scale 0.5 -link 400)
echo "output: $OUT"
if [[ $MODE != compile ]]; then
  xcrun devicectl list devices 2>/dev/null | grep "$DEVICE" | grep -q "available (paired)" || { echo "the iPhone is not connected and unlocked; nothing was done"; exit 1 }
fi
if [[ $MODE == play ]]; then xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- $ARGS > $OUT/launch.log 2>&1; echo "SALTLINE is open on the phone"; exit 0; fi
NOLEVEL=0; [[ -f $STREAM/base.jsnw ]] || NOLEVEL=1
[[ $MODE == compile || $MODE == build || $NOLEVEL == 0 ]] || { echo "no SALTLINE level at $STREAM"; exit 1 }
# The app's Data folder carries only SALTLINE; the earlier test data is kept beside it (moved once, never deleted)
cd $HERE
if [[ -d Data && ! -f Data/.saltline ]]; then mv Data Data-before-saltline-$(date +%Y%m%d-%H%M%S); fi
rm -rf Data; mkdir -p Data/games Data/brutal.stream; touch Data/.saltline        # brutal.stream: the Xcode project copies that folder by name (left empty)
KEEP=$(ls -d Data-before-saltline-* 2>/dev/null | head -1)
if [[ -n $KEEP && -f $KEEP/TelegramConfig.plist ]]; then cp $KEEP/TelegramConfig.plist Data/; else print -r -- '<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict/></plist>' > Data/TelegramConfig.plist; fi
# The level is not built into the app: it is copied into the app's own storage on the phone after installing (Documents/games),
# so the Mac holds it once and a new level needs no new build.
print -r -- "$ARGS" > Data/launch-args.txt
python3 $HERE/assemble_sources.py
echo "checking the Metal shaders (built on the phone at run time, so Xcode does not see them)"
python3 $HERE/metal_check.py $HERE/Sources > $OUT/metal.log 2>&1 || { grep -v ": ok" $OUT/metal.log | head -60; echo "A METAL SHADER DOES NOT COMPILE; nothing was installed"; exit 3 }
echo "building"
PROFILE=$(grep -l "$BUNDLE" ~/Library/Developer/Xcode/UserData/Provisioning\ Profiles/*.mobileprovision | head -1)
xcodebuild -project JSNOWCells.xcodeproj -scheme JSNOWCells -configuration Release -destination 'generic/platform=iOS' -derivedDataPath $DD \
  PRODUCT_BUNDLE_IDENTIFIER=$BUNDLE CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO IPHONEOS_DEPLOYMENT_TARGET=18.0 SWIFT_OBJC_BRIDGING_HEADER=$HERE/Sources/Bridge.h \
  "HEADER_SEARCH_PATHS=$ROOT/jsnow/Phase0 $ROOT/Experiments/JSNOWNeuralWorld" "OTHER_LDFLAGS=$HERE/build-ios/libjsnowbridge.a" build > $OUT/build.log 2>&1 || {
  echo "BUILD FAILED"; grep -E "error:|error :" $OUT/build.log | head -60; tail -5 $OUT/build.log; exit 2 }
if [[ $MODE == compile ]]; then echo "COMPILED OK"; exit 0; fi
APP=$DD/Build/Products/Release-iphoneos/JSNOWCells.app
/usr/libexec/PlistBuddy -c "Add :CADisableMinimumFrameDurationOnPhone bool true" $APP/Info.plist 2>/dev/null || true
security cms -D -i "$PROFILE" > $OUT/profile.plist; /usr/libexec/PlistBuddy -x -c "Print :Entitlements" $OUT/profile.plist > $OUT/entitlements.plist
/usr/libexec/PlistBuddy -c "Print :ExpirationDate" $OUT/profile.plist > $OUT/profile-expires.txt 2>/dev/null || true
cp "$PROFILE" $APP/embedded.mobileprovision
IDENTITY=$(security find-identity -v -p codesigning | awk '/Apple Development/{print $2; exit}')
for fw in $APP/Frameworks/*.framework(N) $APP/Frameworks/*.dylib(N); do codesign -f -s $IDENTITY $fw >> $OUT/sign.log 2>&1; done     # embedded frameworks first (TDLib)
codesign -f -s $IDENTITY --entitlements $OUT/entitlements.plist --generate-entitlement-der $APP >> $OUT/sign.log 2>&1
codesign --verify --deep --strict $APP
echo "installing"
xcrun devicectl device install app --device $DEVICE $APP > $OUT/install.log 2>&1 || { echo "INSTALL FAILED"; tail -20 $OUT/install.log; exit 3 }
if [[ $NOLEVEL == 0 ]]; then
  SUM=$(cat $STREAM/manifest.json | shasum | cut -c1-12); LAST=$ROOT/Reports/local/saltline-phone/level-on-phone.txt
  if [[ $(cat $LAST 2>/dev/null) != $SUM || -n $FORCE_LEVEL ]]; then
    echo "copying the level onto the phone ($(du -sh $STREAM | cut -f1))"
    xcrun devicectl device copy to --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source $STREAM --destination Documents/games/saltline.stream > $OUT/level-copy.log 2>&1 && echo $SUM > $LAST || { echo "LEVEL COPY FAILED"; tail -15 $OUT/level-copy.log; exit 4 }
  else echo "the phone already has this level"; fi
fi
if [[ $MODE == build ]]; then echo "INSTALLED OK"; cat $OUT/profile-expires.txt 2>/dev/null; exit 0; fi
echo "driving by itself for 75 s"
xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- $ARGS -autodrive > $OUT/launch-auto.log 2>&1
sleep 75
xcrun devicectl device info processes --device $DEVICE 2>&1 | grep -i -E "JSNOW|xctrunner" > $OUT/processes.txt || echo "the app is not running (crashed or closed)" >> $OUT/processes.txt
xcrun devicectl device info files --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --subdirectory Documents > $OUT/documents.txt 2>&1 || true
xcrun devicectl device info files --device $DEVICE --domain-type systemCrashLogs > $OUT/crashes.txt 2>&1 || true
CRASH=$(grep -o -E 'JSNOWCells[^ ]*\.ips' $OUT/crashes.txt | sort | tail -1)
if [[ -n $CRASH ]]; then xcrun devicectl device copy from --device $DEVICE --domain-type systemCrashLogs --source "$CRASH" --destination $OUT/crash.ips >> $OUT/copy.log 2>&1 || true; echo "crash report: $CRASH"; fi
copyf() { xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/$1 --destination $OUT/$1 >> $OUT/copy.log 2>&1 || true }
for f in drive-status.json error.txt status.json drive-shot-0.png drive-shot-1.png drive-shot-2.png drive-shot-3.png drive-shot-4.png drive-shot-5.png drive-shot-6.png; do copyf $f; done
ls -la $OUT; echo "--- processes"; cat $OUT/processes.txt; echo "--- documents"; tail -30 $OUT/documents.txt
[[ -f $OUT/drive-status.json ]] && cat $OUT/drive-status.json
[[ -f $OUT/error.txt ]] && { echo "APP ERROR:"; cat $OUT/error.txt }
xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- $ARGS > $OUT/launch.log 2>&1 || true
echo "done; SALTLINE is open on the phone for the player"

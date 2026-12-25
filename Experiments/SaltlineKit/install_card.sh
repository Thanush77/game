#!/bin/zsh
# SALTLINE's title card into the HALLOW that is on the iPhone (25 December 2026). Started by run_saltline.sh when the lane file HALLOW_CARD exists (its first word: look = only say what is there, install = do it).
# The app keeps its name, its version, its rights and so its data and its Telegram session; it only gets the card (weakly linked: without it HALLOW starts as before). Nothing is taken off the phone.
# Stops, with the phone untouched, when: HALLOW is not on the phone, the phone's HALLOW is another version than the Mac's copy, there is no profile that is still good, the rights would change.
HERE=${0:A:h}; ROOT=${HERE:h:h}; OUT=$1; WHAT=${2:-look}; DEVICE=$3; ID=local.HaloCubeNode; mkdir -p $OUT
APP=$ROOT/Reports/local/jsnow-native-recovery-20261212/test-slot-signed-v1/HALLOW.app
stop() { echo "HALLOW CARD: $1; the phone's HALLOW was not touched"; exit ${2:-1} }
[[ -d $APP ]] || stop "no copy of HALLOW on this Mac ($APP)" 2
xcrun devicectl device info apps --device $DEVICE --bundle-id $ID --json-output $OUT/hallow-apps.json > $OUT/hallow-apps.log 2>&1 || stop "the phone did not answer" 3
python3 - $OUT/hallow-apps.json $APP/Info.plist <<'P' || stop "not the same HALLOW, or none" 4
import json, plistlib, sys
j = json.load(open(sys.argv[1])); a = [x for x in j['result']['apps'] if x.get('bundleIdentifier') == 'local.HaloCubeNode']; p = plistlib.load(open(sys.argv[2], 'rb'))
if not a: print('HALLOW is not on the phone'); sys.exit(1)
a = a[0]; print('on the phone:', a.get('name'), a.get('version'), a.get('bundleVersion'), '| on the Mac:', p.get('CFBundleDisplayName'), p['CFBundleShortVersionString'], p['CFBundleVersion'])
sys.exit(0 if str(a.get('bundleVersion')) == str(p['CFBundleVersion']) and str(a.get('version')) == str(p['CFBundleShortVersionString']) else 1)
P
NAME=$(python3 -c "import json,sys;print([x for x in json.load(open(sys.argv[1]))['result']['apps'] if x.get('bundleIdentifier')=='local.HaloCubeNode'][0].get('name') or 'HALLOW')" $OUT/hallow-apps.json)
PROFILE=$(python3 $ROOT/Experiments/JSNOWCells/signing.py pick $ID 2> $OUT/hallow-signing.txt); GOOD=$?; cat $OUT/hallow-signing.txt; [[ $GOOD == 0 ]] || stop "no profile for HALLOW that is still good" 6
IDENTITY=$(security find-identity -v -p codesigning | awk '/Apple Development/{print $2; exit}'); [[ -n $IDENTITY ]] || stop "no certificate" 6
# the profile must allow what the app has (else its data would be another app's)
codesign -d --entitlements :- $APP > $OUT/hallow-rights.plist 2>/dev/null; security cms -D -i "$PROFILE" > $OUT/hallow-profile.plist
python3 - $OUT/hallow-rights.plist $OUT/hallow-profile.plist <<'P' || stop "the profile does not allow HALLOW's rights" 7
import plistlib, sys
r = plistlib.load(open(sys.argv[1], 'rb')); p = plistlib.load(open(sys.argv[2], 'rb'))['Entitlements']; bad = [k for k in r if k not in p]; ok = r.get('application-identifier') == p.get('application-identifier') and not bad
print('rights:', len(r), 'not in the profile:', bad); sys.exit(0 if ok else 1)
P
echo "HALLOW CARD: everything is there"; [[ $WHAT == install ]] || exit 0
zsh $HERE/build.sh > $OUT/hallow-build.log 2>&1 || { tail -5 $OUT/hallow-build.log; stop "the card did not build" 8 }
python3 -I $HERE/add_to_hallow.py $APP $OUT/hallow "$PROFILE" $IDENTITY "$NAME" > $OUT/hallow-add.log 2>&1 || { tail -5 $OUT/hallow-add.log; stop "the card could not be put into the copy" 9 }
tail -1 $OUT/hallow-add.log | cut -c1-200
xcrun devicectl device install app --device $DEVICE $OUT/hallow/HALLOW.app > $OUT/hallow-install.log 2>&1 || { tail -5 $OUT/hallow-install.log; echo "HALLOW CARD: the phone refused the installation; the old HALLOW stays"; exit 10 }
echo "HALLOW CARD: installed as $NAME"
xcrun devicectl device process launch --device $DEVICE --terminate-existing $ID > $OUT/hallow-launch.log 2>&1; sleep 12
xcrun devicectl device info processes --device $DEVICE 2>/dev/null | grep -i PCGameRuntime > /dev/null && echo "HALLOW CARD: HALLOW runs with it" || { echo "HALLOW CARD: HALLOW DID NOT STAY OPEN; putting the old one back"; cp "$PROFILE" /tmp/hallow.mobileprovision
  rm -rf $OUT/old; mkdir -p $OUT/old; cp -cR $APP $OUT/old/HALLOW.app; cp "$PROFILE" $OUT/old/HALLOW.app/embedded.mobileprovision; codesign -f -s $IDENTITY --entitlements $OUT/hallow-rights.plist --generate-entitlement-der $OUT/old/HALLOW.app >> $OUT/hallow-add.log 2>&1
  xcrun devicectl device install app --device $DEVICE $OUT/old/HALLOW.app >> $OUT/hallow-install.log 2>&1 && echo "the old HALLOW is back"; exit 11 }

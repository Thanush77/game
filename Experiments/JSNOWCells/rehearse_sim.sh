#!/bin/zsh
# Rehearsal on the Mac: the same app, in the iOS Simulator, through the whole flow (install, benchmark, collect, score).
# It proves the flow and the pictures. It says nothing about phone speed.
set -e
HERE=${0:A:h}; ROOT=${HERE:h:h}; SIM=${SIM:-449194D5-5C77-4F78-90CD-EF65810A6A3F}; DD=${TMPDIR:-/tmp}/jsnow-cells-dd-sim
OUT=$ROOT/Reports/local/jsnow-neural-world-20261203/rehearsal-$(date +%Y%m%d-%H%M%S); PY=$ROOT/Reports/local/jsnow-graphics-preview-20261201/neural-env/bin/python
$HERE/prepare_app.sh; mkdir -p $OUT; cd $HERE
xcodebuild -project JSNOWCells.xcodeproj -scheme JSNOWCells -configuration Release -destination "platform=iOS Simulator,id=$SIM" -derivedDataPath $DD CODE_SIGNING_ALLOWED=NO build > $OUT/build.log 2>&1
APP=$DD/Build/Products/Release-iphonesimulator/JSNOWCells.app
xcrun simctl boot $SIM 2>/dev/null || true; xcrun simctl bootstatus $SIM -b > $OUT/boot.log 2>&1
open -a Simulator --args -CurrentDeviceUDID $SIM; sleep 8
xcrun simctl install $SIM $APP; xcrun simctl launch $SIM local.JSNOWCells -bench -minutes 0.3 > $OUT/launch.log 2>&1
DOCS=$(xcrun simctl get_app_container $SIM local.JSNOWCells data)/Documents
for i in {1..120}; do sleep 5; [[ -f $DOCS/finished.json ]] && break; [[ $i == 9 ]] && { echo "status after 45 s:"; cat $DOCS/status.json 2>/dev/null; echo }; done
cp $DOCS/* $OUT/ 2>/dev/null || true; xcrun simctl terminate $SIM local.JSNOWCells 2>/dev/null || true; xcrun simctl shutdown $SIM 2>/dev/null || true
$PY -B $HERE/score_run.py $OUT --rehearsal; echo "rehearsal files in $OUT"

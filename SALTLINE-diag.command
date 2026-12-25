#!/bin/zsh
# SALTLINE: a one-off look at the iPhone from the Mac (what the test app is doing): its processes, its Documents folder,
# the Telegram status file and the newest crash report, written to Reports/local/saltline-diag/. Changes nothing on the phone.
ROOT=${0:A:h}; OUT=$ROOT/Reports/local/saltline-diag; mkdir -p $OUT; cd $OUT
DEVICE=00008150-0011394A0E61401C; BUNDLE=local.drive.uitests.xctrunner
date > when.txt
xcrun devicectl list devices > devices.txt 2>&1
xcrun devicectl device info processes --device $DEVICE 2>&1 | grep -i -E "JSNOW|xctrunner|Claude|Telegram" > processes.txt
xcrun devicectl device info files --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --subdirectory Documents > documents.txt 2>&1
rm -f tg-status.json drive-status.json
xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/tg-status.json --destination $OUT/tg-status.json > copy.log 2>&1
xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/drive-status.json --destination $OUT/drive-status.json >> copy.log 2>&1
xcrun devicectl device info files --device $DEVICE --domain-type systemCrashLogs > crashes.txt 2>&1
CRASH=$(grep -o -E 'JSNOWCells-[^ ]*\.ips' crashes.txt | sort | tail -1)
[[ -n $CRASH ]] && xcrun devicectl device copy from --device $DEVICE --domain-type systemCrashLogs --source "$CRASH" --destination $OUT/crash.ips >> copy.log 2>&1
echo "$CRASH" > crash-name.txt
date > done.txt
echo "SALTLINE diagnostics written to $OUT"

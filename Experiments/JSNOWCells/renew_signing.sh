#!/bin/zsh
# Renews the seven days the iPhone app is signed for. Xcode does it by itself once Andrew's Apple ID is signed in there (Xcode, Settings, Accounts); this
# script never asks for an Apple ID or a password. The iPhone must be connected and unlocked. Afterwards: ./run_saltline.sh build puts the app on the iPhone
# again (over the old one: its files, best times and Telegram sign-in stay).
#   ./renew_signing.sh          renews when less than three days are left
#   ./renew_signing.sh now      renews in any case
#   ./renew_signing.sh now local.HaloCubeNode      the same for HALLOW Test
HERE=${0:A:h}; ROOT=${HERE:h:h}; BUNDLE=${2:-local.drive.uitests.xctrunner}; DEVICE=00008150-0011394A0E61401C; KEEP=$ROOT/Reports/local/saltline-lane/old-profiles
python3 $HERE/signing.py state $BUNDLE; OLD=$(python3 $HERE/signing.py pick $BUNDLE 2>/dev/null)
if [[ $1 != now && -n $OLD ]]; then
  python3 -c "import sys,datetime as D;sys.path.insert(0,sys.argv[1]);import signing;sys.exit(0 if (signing.mine(sys.argv[2])[-1][0]-D.datetime.now(D.timezone.utc)).days>=3 else 1)" $HERE $BUNDLE && { echo "nothing to do yet"; exit 0 }
fi
PROJECT=$HERE/JSNOWCells.xcodeproj; SCHEME=JSNOWCells; [[ $BUNDLE == local.HaloCubeNode ]] && { PROJECT=$ROOT/PCGameRuntime.xcodeproj; SCHEME=PCGameRuntime }      # (HALLOW's own rights stand in its own project; it does not build any more, but the profile comes first)
[[ -d $HERE/Data ]] || { mkdir -p $HERE/Data; touch $HERE/Data/.saltline }          # (a Data folder that is there is left as it is)
mkdir -p $KEEP $HERE/Data/games $HERE/Data/brutal.stream; LOG=$KEEP/renew-$(date +%Y%m%d-%H%M%S).log
# (the project names these files; they are there after any build)
[[ -f $HERE/Data/launch-args.txt ]] || echo > $HERE/Data/launch-args.txt
[[ -f $HERE/Data/TelegramConfig.plist ]] || print -r -- '<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict/></plist>' > $HERE/Data/TelegramConfig.plist
# the old profiles are laid aside, not deleted: while Xcode sees one that is still valid it makes no new one
typeset -a ASIDE; for p in ${(f)"$(python3 -c "import sys;sys.path.insert(0,sys.argv[1]);import signing;print('\n'.join(p for _,p in signing.mine(sys.argv[2])))" $HERE $BUNDLE)"}; do [[ -n $p ]] && mv $p $KEEP/ && ASIDE+=($p); done
echo "asking Apple for a new one through Xcode (one to five minutes)"
xcodebuild -project $PROJECT -scheme $SCHEME -configuration Release -destination "id=$DEVICE" -derivedDataPath ${TMPDIR:-/tmp}/jsnow-cells-signing \
  -allowProvisioningUpdates -allowProvisioningDeviceRegistration build > $LOG 2>&1 &
X=$!; NEW=""
for i in {1..100}; do sleep 3; NEW=$(python3 $HERE/signing.py pick $BUNDLE 2>/dev/null); [[ -n $NEW ]] && break; kill -0 $X 2>/dev/null || { NEW=$(python3 $HERE/signing.py pick $BUNDLE 2>/dev/null); break }; done
kill $X 2>/dev/null; wait $X 2>/dev/null          # (only the profile was wanted, not this build)
if [[ -z $NEW ]]; then
  for p in $ASIDE; do mv $KEEP/${p:t} $p; done
  echo "NO NEW PROFILE CAME; the old one is back in its place. What Xcode said:"; grep -E "error:|No Accounts|No profiles|session has expired|unable to" $LOG | sort -u | head -8
  grep -q -E "No Accounts|No account|session has expired|log in|sign in" $LOG && echo "-> Andrew: open Xcode, Settings, Accounts, and sign in with your Apple ID; then start this again."
  exit 1
fi
python3 $HERE/signing.py state $BUNDLE; echo "now: ./run_saltline.sh build (puts the app on the iPhone again)"

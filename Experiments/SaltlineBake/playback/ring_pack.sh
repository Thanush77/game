#!/bin/bash
# Cuts one machine's pictures of the ring into phone files and publishes them: ring_pack.sh RAWDIR PACK NAME   (GH_TOKEN, GITHUB_REPOSITORY set) -> branch saltline-ringp-PACK-NAME
set -e
HERE=$(cd "$(dirname "$0")" && pwd); URL="https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"; B=saltline-ringp-$2-$3
pip -q install numpy opencv-python-headless
if [ -z "$ASTC_BIN" ]; then
  A=$(curl -sSL -H "Authorization: Bearer $GH_TOKEN" https://api.github.com/repos/ARM-software/astc-encoder/releases/latest | python3 -c "import json,sys; print(next(a['browser_download_url'] for a in json.load(sys.stdin)['assets'] if 'linux-x64' in a['name']))")
  curl -sSL -o ~/a.zip "$A"; mkdir -p ~/a; unzip -q -o ~/a.zip -d ~/a; export ASTC_BIN=$(find ~/a -type f -name 'astcenc-avx2' | head -1); chmod +x $ASTC_BIN
fi
rm -rf ~/ringpub; mkdir -p ~/ringpub; python3 $HERE/ring.py pack "$1" ~/ringpub/ring
grep -q '"views": \[\], "turn": \[\]' ~/ringpub/ring/index.json && { echo "nothing to publish"; exit 0; }
rm -rf ~/ringpub/ring-cut          # (the cutting's working files: five times the phone files, not for the Mac)
cd ~/ringpub; git init -q -b $B; git config user.name saltline-bake; git config user.email saltline-bake@users.noreply.github.com; git add -A; git commit -q -m "SALTLINE ring phone files, pack $2, $3"
git remote add origin "$URL"; for k in 1 2 3 4; do git push -qf origin $B && exit 0; sleep $((k * 20)); done; exit 1

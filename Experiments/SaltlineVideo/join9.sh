#!/bin/sh
# Cut 9: the parts in a row (no second encoding of the picture), then the sound.  join9.sh [wav] [out]
set -e; cd /home/claude/w/trailer/c9; W=${1:-../full9.wav}; O=${2:-full9.mp4}
for p in p1 p2 p3 p4 p5a p5b p6a p6b; do echo "file '$p.mp4'"; done > list.txt
ffmpeg -v error -y -f concat -safe 0 -i list.txt -c copy tmp-v.mp4
ffmpeg -v error -y -i tmp-v.mp4 -i $W -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -t 105 -movflags +faststart tmp-$O; mv tmp-$O $O; rm tmp-v.mp4; ls -la $O

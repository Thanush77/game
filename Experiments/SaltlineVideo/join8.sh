#!/bin/sh
# Cut 8: the parts in a row (no second encoding of the picture), then the sound.  join8.sh [wav] [out]
set -e; cd /home/claude/w/trailer/c8; W=${1:-../full8.wav}; O=${2:-full8.mp4}
for p in p1 p2 p3 p4 p5 p6; do echo "file '$p.mp4'"; done > list.txt
ffmpeg -v error -y -f concat -safe 0 -i list.txt -c copy tmp-v.mp4
ffmpeg -v error -y -i tmp-v.mp4 -i $W -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -t 105 -movflags +faststart tmp-$O; mv tmp-$O $O; rm tmp-v.mp4; ls -la $O

#!/bin/bash
# The film from its parts: pictures copied as they are, the sound laid under.  ->  full5.mp4
cd /home/claude/w/trailer; rm -f c5list.txt
for p in A B C D1 D2 D3 E F G H; do [ -s c5p$p.mp4 ] || { echo "part $p is missing"; exit 1; }; echo "file 'c5p$p.mp4'" >> c5list.txt; done
ffmpeg -v error -y -f concat -safe 0 -i c5list.txt -i full5.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart tmp-full5.mp4 && mv tmp-full5.mp4 full5.mp4 && ffprobe -v error -show_entries format=duration,size -of default=nw=1 full5.mp4

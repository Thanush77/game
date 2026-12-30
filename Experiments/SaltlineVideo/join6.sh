#!/bin/bash
# Cut 6 from its parts: pictures copied as they are, the sound laid under.  ->  full6.mp4
cd /home/claude/w/trailer; rm -f c6list.txt
for p in A A2 B C D D3 E F H; do [ -s c6p$p.mp4 ] || { echo "part $p is missing"; exit 1; }; echo "file 'c6p$p.mp4'" >> c6list.txt; done
ffmpeg -v error -y -f concat -safe 0 -i c6list.txt -i full6.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart tmp-full6.mp4 && mv tmp-full6.mp4 full6.mp4 && ffprobe -v error -show_entries format=duration,size -of default=nw=1 full6.mp4

#!/bin/bash
# Generates the test's audio into ./audio (not kept in git): per-slide voice-overs and span tracks,
# all tones, so that each part is audibly distinct.
set -e
cd "$(dirname "$0")"
mkdir -p audio

tone() {  # tone <file> <frequency> <seconds>
    ffmpeg -loglevel error -y -f lavfi -i "sine=f=$2:d=$3" -ac 1 -ar 48000 -b:a 128k "audio/$1"
}

# Voice-overs, one per slide (seconds): 0:1  1-3:2  4-5:1.5  6:1  7-9:1
tone v0.mp3 300 1.0
for i in 1 2 3; do tone v$i.mp3 330 2.0; done
for i in 4 5; do tone v$i.mp3 370 1.5; done
for i in 6 7 8 9; do tone v$i.mp3 300 1.0; done

# Span A over slides 1-3, 7 s: a section per slide (starts 0, 2.5, 5.0 with advance 0.5 s).
ffmpeg -loglevel error -y -filter_complex \
  "sine=f=600:d=2.5[a];sine=f=700:d=2.5[b];sine=f=800:d=2.0[c];[a][b][c]concat=n=3:v=0:a=1" \
  -ac 1 -ar 48000 -b:a 128k audio/spanA.mp3

# Span B over slides 4-5, 2.5 s: shorter than its 3.5 s timeline, so it ends early on slide 5.
tone spanB.mp3 900 2.5

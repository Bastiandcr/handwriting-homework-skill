#!/usr/bin/env bash
# Build the finished v6 MP4 from the rendered segments (see BUILD_V6.md). Run from tiktok/v6-source.
set -euo pipefail
OUT=${1:-out/handwriting-homework-tiktok-v6.mp4}
mkdir -p out
SEG=(rest/out/hook.mp4 classroom/stills/classroom_silent.mp4 rest/out/steps.mp4 rest/out/abend.mp4)
: > out/concat.txt; for s in "${SEG[@]}"; do echo "file '$PWD/$s'" >> out/concat.txt; done
ffmpeg -y -v error -f concat -safe 0 -i out/concat.txt -c copy out/video_silent.mp4
python3 make_v6_audio.py out/mix.wav
ffmpeg -y -v error -i out/video_silent.mp4 -i out/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -ac 2 \
  -af "loudnorm=I=-14:TP=-2.0:LRA=11,alimiter=limit=0.8:level=false" -ar 48000 -shortest -movflags +faststart "$OUT"
python3 check_v6.py "$OUT" out/check

#!/bin/sh
# Regenerates the built-in assets of the DeathEffects phonk edit: synthesizes the music loops into a temporary
# folder and encodes them to OGG Vorbis (mono, 44.1 kHz) with ffmpeg in docker, then draws the skull PNGs.
# Usage: tools/phonk/build.sh   (from anywhere; needs python3 and docker)
set -eu

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
SOUNDS="$ROOT/src/main/resources/assets/euclient/sounds/phonk"
TEXTURES="$ROOT/src/main/resources/assets/euclient/textures/phonk"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

python3 -I "$ROOT/tools/phonk/generate_music.py" "$TMP/wav"
mkdir -p "$TMP/ogg"

docker run --rm -v "$TMP:/w" alpine sh -c '
  apk add --no-cache ffmpeg >/dev/null
  cd /w/wav
  for f in *.wav; do
    ffmpeg -v error -y -i "$f" -ac 1 -ar 44100 -c:a libvorbis -q:a 6 "/w/ogg/${f%.wav}.ogg"
  done
  chown -R '"$(id -u):$(id -g)"' /w/ogg'

rm -rf "$SOUNDS" "$TEXTURES"
mkdir -p "$SOUNDS" "$TEXTURES"
cp "$TMP"/ogg/*.ogg "$SOUNDS/"
python3 -I "$ROOT/tools/phonk/generate_skulls.py" "$TEXTURES"
echo "Wrote $(find "$SOUNDS" -name '*.ogg' | wc -l) tracks to $SOUNDS and $(find "$TEXTURES" -name '*.png' | wc -l) skulls to $TEXTURES"

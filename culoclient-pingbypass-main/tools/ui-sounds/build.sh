#!/bin/sh
# Regenerates the UI sounds: synthesizes the WAVs into a temporary folder and encodes them to
# OGG Vorbis (mono, 44.1 kHz) with ffmpeg in docker, straight into the mod's assets.
# Usage: tools/ui-sounds/build.sh   (from anywhere; needs python3 and docker)
set -eu

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
OUT="$ROOT/src/main/resources/assets/euclient/sounds/ui"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

python3 -I "$ROOT/tools/ui-sounds/generate.py" "$TMP/wav"
mkdir -p "$TMP/ogg"

docker run --rm -v "$TMP:/w" alpine sh -c '
  apk add --no-cache ffmpeg >/dev/null
  cd /w/wav
  for f in */*.wav; do
    mkdir -p "/w/ogg/$(dirname "$f")"
    ffmpeg -v error -y -i "$f" -ac 1 -ar 44100 -c:a libvorbis -q:a 5 "/w/ogg/${f%.wav}.ogg"
  done
  chown -R '"$(id -u):$(id -g)"' /w/ogg'

rm -rf "$OUT"
mkdir -p "$OUT"
cp -r "$TMP/ogg/." "$OUT/"
echo "Wrote $(find "$OUT" -name '*.ogg' | wc -l) sounds to $OUT"

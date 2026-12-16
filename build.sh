#!/usr/bin/env bash
# Nav-Bharat 3D build entrypoint.
#   ./build.sh dev    fast, small, offline-safe (fixtures, 512px textures)
#   ./build.sh full   4K textures, historical news backfill, Android AAB + APK
set -euo pipefail
PROFILE="${1:-dev}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PYTHON:-python3}"

echo "== Nav-Bharat 3D :: profile=$PROFILE =="
"$PY" "$HERE/tools/pipeline.py" --profile "$PROFILE"

# Disconnection invariant is a build gate, not a suggestion.
"$PY" "$HERE/tools/lint/disconnected_check.py" --repo "$HERE"

if [[ "${SKIP_UNITY:-0}" != "1" ]]; then
  UNITY="${UNITY_PATH:-}"
  if [[ -z "$UNITY" ]]; then
    echo "-- UNITY_PATH not set; skipping player build."
    echo "   Set UNITY_PATH=/path/to/Unity (the Editor binary) to compile the app."
    exit 0
  fi
  METHOD="NavBharat.EditorTools.PlayerBuilder.BuildAndroid"
  [[ "$PROFILE" == "full" ]] && TARGET=Release || TARGET=Dev
  echo "== Unity player build ($TARGET) =="
  "$UNITY" -batchmode -quit -nographics -projectPath "$HERE/unity" \
    -executeMethod "$METHOD" -nbProfile "$TARGET" \
    -logFile "$HERE/tools/out/unity_build.log" || {
      echo "Unity build failed. See tools/out/unity_build.log"; exit 1; }
  echo "== done: unity/Builds/Android =="
fi

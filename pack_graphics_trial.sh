#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
MUNCH_GRAPHICS_VENDOR=1 ANDROID_IMAGE_DIR="$PWD/android/images-graphics-aidl-v44" exec ./android/pack.sh

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$PWD/out-6.6-phase1"
mkdir -p "$OUT"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
dtc -@ -I dts -O dtb -o "$OUT/munch-empty.dtbo" android/munch-empty-dtbo.dts
python3 - "$OUT/munch-empty.dtbo" "$OUT/dtbo-6.6-munch-empty.img" <<'PY'
import struct, sys
dtbo = open(sys.argv[1], "rb").read()
hdr_size = 32
entry_size = 32
entry_off = 32
dt_off = hdr_size + entry_size
total_size = dt_off + len(dtbo)
hdr = struct.pack(">8I", 0xd7b7ab1e, total_size, hdr_size, entry_size, 1, entry_off, 4096, 0)
entry = struct.pack(">8I", len(dtbo), dt_off, 0, 0, 0, 0, 0, 0)
blob = hdr + entry + dtbo
pad = (4096 - (len(blob) % 4096)) % 4096
with open(sys.argv[2], "wb") as f:
    f.write(blob + b"\x00" * pad)
PY
mkdir -p "$TMP/boot"
echo "phase1-6.6" > "$TMP/boot/.phase1_boot"
(cd "$TMP/boot" && find . -print0 | cpio --null -H newc -o --owner=0:0 --quiet | gzip -9 > "$OUT/min-boot-ramdisk.cpio.gz")

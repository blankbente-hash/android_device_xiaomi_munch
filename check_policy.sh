#!/usr/bin/env bash
# Check both stock and amended source with neverallow checks enabled.
# Host compiler output is for checking only. The device uses its own secilc.
set -euo pipefail
cd "$(dirname "$0")"
(cd ref && sha256sum --quiet -c ../references.sha256)
cd ref/policy
fetch_policy_tool() {
    if [ ! -f "$1" ]; then curl --max-time 60 -fsSL "https://deb.debian.org/debian/pool/main/$2" -o "$1"; fi
    echo "$3  $1" |sha256sum -c -
    ar p "$1" data.tar.xz |bsdtar -xf -
}
fetch_policy_tool libsepol.deb libs/libsepol/libsepol2_3.12-1_amd64.deb 1ea71cc34b1580181bde5bf9c58bc75a0260338ec8528c52a6b3d59527e26a54
fetch_policy_tool secilc.deb s/secilc/secilc_3.12-1_amd64.deb 633830008d41b0355348ba404b55f8b67ef6b434f794881375afb6da01d0a596
compile_policy() {
export LD_LIBRARY_PATH="$PWD/usr/lib/x86_64-linux-gnu"
usr/bin/secilc -m -M true -G -c 30 -f /dev/null -o "$1" \
 system/selinux/{plat_sepolicy.cil,mapping/202604.cil,plat_sepolicy_genfs_202604.cil} \
 system_ext/selinux/{system_ext_sepolicy.cil,mapping/202604.cil} \
 product/selinux/{product_sepolicy.cil,mapping/202604.cil} \
 vendor/selinux/{plat_pub_versioned.cil,vendor_sepolicy.cil} odm/selinux/odm_sepolicy.cil "${@:2}"
}
compile_policy baseline
# Android's compiler uses Android-specific config flags in the policy header.
# Reject any change to the baseline outside that byte.
python3 - <<'PY'
from pathlib import Path
src = Path("baseline").read_bytes()
installed = Path("odm/selinux/precompiled_sepolicy").read_bytes()
if src[:23] != installed[:23] or src[24:] != installed[24:]:
    raise SystemExit("stock policy mismatch")
PY
compile_policy proposal ../../gatekeeper.cil
compile_policy graphics-proposal ../../gatekeeper.cil ../../graphics/diagnostic.cil
sha256sum baseline proposal ../../gatekeeper.cil

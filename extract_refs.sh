#!/usr/bin/env bash
# Offline inputs only. Never read or write a connected device.
set -euo pipefail
cd "$(dirname "$0")"
images=${1:-"$HOME/.cache/munch-caf-build/caf_build"}
mkdir -p ref logs
temp=$(mktemp -d "$PWD/ref/extract.XXXXXXXX")
trap 'rm -rf "$temp"' EXIT
mkdir -p "$temp/live"
for part in system system_ext vendor product odm; do
    test -f "$images/$part.img"
    path=/etc/selinux
    if [ "$part" = system ]; then path=/system/etc/selinux; fi
    mkdir -p "$temp/policy/$part"
    debugfs -R "rdump $path $temp/policy/$part" "$images/$part.img"
done
debugfs -R "dump /system/etc/init/hw/init.rc $temp/init.rc" "$images/system.img"
debugfs -R "dump /etc/build.prop $temp/live/product-build.prop" "$images/product.img"
debugfs -R "dump /etc/vintf/manifest.xml $temp/live/manifest.xml" "$images/vendor.img"
cp "$temp/policy/vendor/selinux/vendor_sepolicy.cil" "$temp/"
cp "$temp/policy/vendor/selinux/vendor_service_contexts" "$temp/live/"
(cd "$temp" && sha256sum -c ../../references.sha256)
cp -a "$temp"/{policy,live,init.rc,vendor_sepolicy.cil} ref/

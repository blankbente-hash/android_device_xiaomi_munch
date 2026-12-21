#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run as an unprivileged user on a dedicated x86-64 Linux build host.
set -eo pipefail
cd "$(dirname "$0")/../../../.."
test "$(uname -m)" = x86_64
export USE_CCACHE=0
export GIT_TERMINAL_PROMPT=0
export LC_ALL=C.UTF-8
export JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=4"
d=device/xiaomi/munch
v=vendor/xiaomi/munch
k=kernel/xiaomi/sm8250
test -s "$d/AndroidProducts.mk" && test -s "$v/munch-vendor.mk" && test -s "$k/arch/arm64/configs/munch_lineage.config" || exit 1
if [ "${1:-all}" != build ]; then
    repo init -u https://github.com/LineageOS/android.git -b lineage-23.2 --depth=1 --no-clone-bundle --git-lfs
    mkdir -p .repo/local_manifests
    cp "$d/local_manifest.xml" .repo/local_manifests/munch.xml
    repo sync -c -j4 --no-tags --no-clone-bundle --retry-fetches=3
    repo manifest -r -o "$HOME/lineage-munch-revisions.xml"
fi
if [ "${1:-all}" = sync ]; then exit 0; fi
test "$(git -C device/linaro/dragonboard rev-parse HEAD)" = 52d8d570f0128a1a73370dc60451913c4893256c
(cd "$v" && grep '  firmware/' inputs.sha256 | grep -vE 'a650_zap\.(b[0-9]+|mdt)$' | sha256sum -c -)
bash "$v/fetch-mesa.sh"
source build/envsetup.sh
source vendor/lineage/vars/aosp_target_release
lunch "lineage_munch-${aosp_target_release}-userdebug"
test "$(get_build_var TARGET_KERNEL_SOURCE)" = "$k"
test "$(get_build_var PLATFORM_VERSION)" = 16
m -j3 bacon
out="$(get_build_var PRODUCT_OUT)"
test -s "$out/boot.img"
test -s "$out/vendor_boot.img"
test -s "$out/dtbo.img"
grep -qx '# CONFIG_MUNCH_ANDROID_TRIAL is not set' "$out/obj/KERNEL_OBJ/.config"
sha256sum "$out"/lineage-23.2-*-munch.zip "$out"/{boot,vendor_boot,dtbo,vbmeta}.img > "$HOME/munch-output.sha256"
echo MUNCH_BUILD_COMPLETE

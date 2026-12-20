#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/tools-bin:$PATH"
out="${ANDROID_OUT:-$PWD/android/out}"
mkdir -p "$out"
src="$PWD/kernel-6.6-munch"
build_munch_kernel() { make -C "$src" O="$out" ARCH=arm64 LLVM=1 LLVM_IAS=1 DTC_FLAGS=-@ -j"${NPROC:-4}" "$@"; }
build_munch_kernel gki_defconfig
KCONFIG_CONFIG="$out/.config" "$src/scripts/kconfig/merge_config.sh" -m -O "$out" \
    "$out/.config" "$src"/arch/arm64/configs/munch_{6.6_phase1,6.6_phase4,android17_trial}.fragment
build_munch_kernel olddefconfig
for opt in MUNCH_ANDROID_TRIAL U_SERIAL_CONSOLE DMABUF_HEAPS_SYSTEM DMABUF_HEAPS_CMA TMPFS_XATTR; do
    grep -qx "CONFIG_$opt=y" "$out/.config"
done
build_munch_kernel Image.gz qcom/sm8250-xiaomi-munch.dtb
test "$(fdtget -t u "$out/arch/arm64/boot/dts/qcom/sm8250-xiaomi-munch.dtb" /opp-table-cpu7/opp-3187200000 opp-hz)" = '0 3187200000'
mkdir -p android/kernel
cp "$out"/{.config,arch/arm64/boot/Image.gz,arch/arm64/boot/dts/qcom/sm8250-xiaomi-munch.dtb} android/kernel/
echo TRIAL_KERNEL_BUILT

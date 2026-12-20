#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/tools-bin:$PATH"
T="$PWD/android"
R="$T/work"
K="$T/kernel"
O="${ANDROID_IMAGE_DIR:-$T/images}"
if ! [[ ${MUNCH_SERIAL:-} =~ ^[A-Za-z0-9]{6,32}$ ]]; then
    echo "Set MUNCH_SERIAL to the intended handset serial (6-32 alphanumeric characters)." >&2
    exit 2
fi
mkdir -p "$O"
(cd "$T/ref" && sha256sum --quiet -c ../references.sha256)
python3 "$T/prepare.py"
printf '#define MUNCH_SERIAL "%s"\n' "$MUNCH_SERIAL" > "$R/trial_serial.h"
NDK_BIN=$(dirname "$(find "$HOME/Android/Sdk/ndk/27.2.12479018" -name aarch64-linux-android34-clang -print -quit)")
"$NDK_BIN/aarch64-linux-android34-clang" -I"$R" -Wall -Wextra -Werror -O2 -static -s "$T/first_stage.c" -o "$R/init"
for o in DMABUF_HEAPS_SYSTEM U_SERIAL_CONSOLE MUNCH_ANDROID_TRIAL BLK_DEV_RAM SECURITY_SELINUX BLK_DEV_DM OVERLAY_FS DM_VERITY; do
    grep -x "CONFIG_$o=y" "$K/.config"
done
mkdir -p "$R"/{dev,proc,sys,config,rom,lib/firmware/qcom/sm8250}
cp firmware/qcom/a650_* "$R/lib/firmware/qcom/"
cp firmware/qcom/a650_zap.elf "$R/lib/firmware/qcom/sm8250/a650_zap.mbn"
rm -rf "$R/lib/firmware/ath11k" "$R/lib/firmware/qca" "$R/lib/firmware/regulatory.db" "$R/lib/firmware/regulatory.db.p7s"
if [ "${MUNCH_GRAPHICS_VENDOR:-0}" = 1 ]; then
    (cd firmware && grep -E '  (ath11k|qca)/' phase3.sha256 | sha256sum --quiet -c -)
    mkdir -p "$R/lib/firmware/ath11k/QCA6390/hw2.0" "$R/lib/firmware/qca"
    cp firmware/ath11k/QCA6390/hw2.0/{amss.bin,m3.bin,board.bin,board-2.bin,regdb.bin} "$R/lib/firmware/ath11k/QCA6390/hw2.0/"
    cp firmware/qca/{htbtfw20.tlv,htnv20.bin} "$R/lib/firmware/qca/"
    cp firmware/regulatory.db firmware/regulatory.db.p7s "$R/lib/firmware/"
fi
(cd "$R" && find init dev proc sys config rom lib ram{0,1,2}.blocks -print0 |sort -z |cpio --null -o -H newc --owner=0:0 --quiet|gzip -1 > "$O/first.cpio.gz")
cp "$K/sm8250-xiaomi-munch.dtb" "$O/base.dtb"
fdtput -t x "$O/base.dtb" / qcom,board-id 0 0
if [ "${MUNCH_GRAPHICS_VENDOR:-0}" = 1 ]; then
    for n in slpi adsp cdsp; do
        fdtput -t s "$O/base.dtb" "$(fdtget "$O/base.dtb" /__symbols__ "$n")" status disabled
    done
    # Global WLAN BDF reports an all-zero MAC and BT NVM uses a placeholder.
    # Assign deterministic locally-administered test addresses for this lab DTB.
    fdtput -t bx "$O/base.dtb" /soc@0/pci@1c00000/pcie@0/wifi@0 local-mac-address 02 6d 75 6e 63 68
    fdtput -t bx "$O/base.dtb" /soc@0/geniqup@9c0000/serial@998000/bluetooth local-bd-address 69 63 6e 75 6d 02
else
    for n in slpi adsp cdsp pcie0 uart6; do
        fdtput -t s "$O/base.dtb" "$(fdtget "$O/base.dtb" /__symbols__ "$n")" status disabled
    done
fi
echo "$(cat "$T/dtbo.sha256")  out-6.6-phase1/dtbo-6.6-munch-empty.img" | sha256sum -c -
fdtoverlay -i "$O/base.dtb" -o "$R/merged.dtb" out-6.6-phase1/munch-empty.dtbo
test "$(fdtget -t x "$R/merged.dtb" / qcom,msm-id)" = "164 20001"
test "$(fdtget "$R/merged.dtb" /battery constant-charge-voltage-max-microvolt)" = 4450000
test "$(fdtget -t u "$R/merged.dtb" /opp-table-cpu7/opp-3187200000 opp-hz)" = '0 3187200000'
CMDLINE="console=tty0 console=ttyGS0 loglevel=7 printk.devkmsg=on sysctl.kernel.unprivileged_bpf_disabled=2 firmware_class.path=/vendor/firmware mem_sleep_default=s2idle pd_ignore_unused clk_ignore_unused ramdisk_size=2097152 brd.rd_nr=3 androidboot.hardware=qcom androidboot.usbcontroller=a600000.usb androidboot.init_rc=/system/etc/init/hw/init.rc androidboot.init_fatal_reboot_target=bootloader androidboot.selinux=enforcing reboot=panic_warm"
mkbootimg --header_version 3 --kernel "$K/Image.gz" --ramdisk out-6.6-phase1/min-boot-ramdisk.cpio.gz \
    --os_version 17.0.0 --os_patch_level 2026-12 -o "$O/boot.img"
pack_munch_vendor_boot() {
    mkbootimg --header_version 3 --base 0 --pagesize 4096 --kernel_offset 0x00008000 --ramdisk_offset 0x01000000 \
        --tags_offset 0x100 --dtb_offset 0x01f00000 --dtb "$O/base.dtb" --vendor_ramdisk "$O/first.cpio.gz" \
        --vendor_cmdline "$CMDLINE$2" --vendor_boot "$O/$1"
}
if [ "${MUNCH_GRAPHICS_VENDOR:-0}" = 1 ]; then
    pack_munch_vendor_boot vendor_boot.img " munch_trial.timeout_sec=300"
    pack_munch_vendor_boot vendor_boot-untimed.img " munch_trial.timeout_sec=0"
    (cd "$O" && sha256sum boot.img vendor_boot.img vendor_boot-untimed.img > images.sha256)
else
    pack_munch_vendor_boot vendor_boot.img ""
fi
unpack_bootimg --boot_img "$O/boot.img" --out "$R/b" >"$R/boot.info"
unpack_bootimg --boot_img "$O/vendor_boot.img" --out "$R/v" >"$R/vendor.info"
cmp "$K/Image.gz" "$R/b/kernel"
cmp "$O/first.cpio.gz" "$R/v/vendor_ramdisk"
cmp "$O/base.dtb" "$R/v/dtb"
grep -q 'androidboot.init_fatal_reboot_target=bootloader' "$R/vendor.info"
grep -q "sysctl.kernel.unprivileged_bpf_disabled=2 " "$R/vendor.info"
kernel-6.6-munch/scripts/extract-ikconfig "$R/b/kernel" > "$R/packed.config"
cmp "$R/packed.config" "$K/.config"
test "$(stat -c%s "$O/boot.img")" -lt 201326592
test "$(stat -c%s "$O/vendor_boot.img")" -lt 100663296
if [ "${MUNCH_GRAPHICS_VENDOR:-0}" = 1 ]; then
    cp "$T/ref/ci/com.android.hardware.graphics.composer.drm_hwcomposer.apex" "$O/composer.apex"
    (cd "$O" && sha256sum boot.img vendor_boot.img vendor_boot-untimed.img composer.apex ../work/{layout.h,init.rc,fstab.qcom,manifest.xml,odm_sepolicy.cil,build.prop,vendor_service_contexts,settings_global.xml} ../gatekeeper.cil ../ref/{init.rc,live/manifest.xml} > trial.sha256 && sha256sum -c trial.sha256)
else
    (cd "$O" && sha256sum boot.img vendor_boot.img ../work/{layout.h,init.rc,fstab.qcom,manifest.xml,odm_sepolicy.cil,build.prop,vendor_service_contexts,settings_global.xml} ../gatekeeper.cil ../ref/{init.rc,live/manifest.xml} > trial.sha256 && sha256sum -c trial.sha256)
fi
echo ANDROID_TRIAL_VERIFIED

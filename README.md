> **Android 16 branch**  See [the LineageOS build notes](README.lineage.md). The Android 17 notes below describe the earlier trial.

# POCO F4 (munch) · Android 17 device integration

This tree assembles a V44 laboratory boot environment for a Snapdragon 870
POCO F4. It contains first-stage init, configuration fragments, offline
packing tools and host checks. It requires a matching installed PenguinOS
layout and external inputs. It does not define a standalone AOSP lunch target.

| Checkout | Branch | Contents |
| --- | --- | --- |
| [Kernel](https://github.com/blankbente-hash/android_kernel_xiaomi_sm8250/tree/munch-6.6) | munch-6.6 | Linux 6.6.144, [board DTS](https://github.com/blankbente-hash/android_kernel_xiaomi_sm8250/blob/munch-6.6/arch/arm64/boot/dts/qcom/sm8250-xiaomi-munch.dts), drivers and config |
| This device repository | android-17 | Init, RAM disks, DT overlay, boot images and graphics build fragments |
| [Vendor](https://github.com/blankbente-hash/android_vendor_xiaomi_munch/tree/android-17) | android-17 | Vendor staging, hardware interface sources, policy and input checksums |

## Boot model and limitations

[First-stage init](first_stage.c) checks for slot A and a configured serial.
It uses read-only mappings of the slot B system, system_ext, product, vendor
and ODM partitions. Data, metadata and the trial vendor changes live in RAM
and disappear at reboot. The packer targets a specific partition layout and
ROM revision. Keep the geometry, snapshot, digest and device checks enabled.

Earlier trials reached Android setup with working touch. The V44 camera
experiment is still under development. Brightness changes have caused
flicker, audio is stubbed, and USB charging may not sustain the phone.
Software KeyMint and Gatekeeper are for empty lab data only. Avoid personal
accounts, real credentials and sensitive data. The graphics configuration
sets fixed test radio addresses, so isolate test units from one another.

## Prepare a local workspace

Use a Linux x86-64 host with Bash, Python 3.10+, Git, make, LLVM/Clang, LLD,
bc, flex, bison, libelf and OpenSSL headers, dtc, cpio, gzip, e2fsprogs,
binutils, bsdtar, curl, protoc, mkbootimg, unpack_bootimg and avbtool.
The scripts expect Android NDK 27.2.12479018 and build-tools 36.0.0 under
`$HOME/Android/Sdk`. PyUSB is optional for the receive-only console.

Use [local_manifest.xml](local_manifest.xml) in a compatible repo client
with no conflicting project paths, or clone the three private repositories
as siblings. From the parent of the sibling checkouts, run

```bash
python3 android_device_xiaomi_munch/assemble.py \
    --kernel android_kernel_xiaomi_sm8250 \
    --vendor android_vendor_xiaomi_munch --out munch-lab
cd munch-lab
./android/build_support.sh
./android/build_kernel.sh
```

The assembler takes a fresh directory outside all three checkouts, copies
the two source lists into `android/` and links the kernel checkout. Reassemble
in a fresh directory after editing either source list. Kernel output stays
under `android/out/`. The support script generates the empty overlay, DTBO
container and minimal boot ramdisk.

## Local inputs and image validation

1. Supply matching offline ext4 images named `system.img`, `system_ext.img`,
   `product.img`, `vendor.img` and `odm.img` under
   `$HOME/.cache/munch-caf-build/caf_build/`. Run `./android/extract_refs.sh`.
2. Place the paired text reports for metadata slots 0 and 1 from the same
   installed ROM in `android/logs/lpdump0.txt` and `android/logs/lpdump1.txt`.
   [prepare.py](prepare.py) requires active slot B, consistent mappings and
   no pending update or snapshot.
3. Populate the [vendor input list](https://github.com/blankbente-hash/android_vendor_xiaomi_munch/blob/android-17/inputs.sha256)
   following the vendor README. Keep blobs, extracted ROM files and firmware
   outside the repositories. The commands below derive the wireless checksum
   list from the same manifest.
4. Run the following from `munch-lab`. The policy checker may download
   checksum-pinned Debian tools locally. Use a dummy serial for offline
   validation. A real build must use the intended handset's exact serial.

```bash
set -eu
inputs=../android_vendor_xiaomi_munch/inputs.sha256
sha256sum --quiet -c "$inputs"
sed -n -E 's@^([a-f0-9]{64}  )firmware/((ath11k|qca)/.*)$@\1\2@p' "$inputs" > firmware/phase3.sha256
./android/check_policy.sh
MUNCH_SERIAL=LABTEST01 ./android/pack_graphics_trial.sh
python3 android/graphics/prebuilt/validate_aidl.py
```

The output directory `android/images-graphics-aidl-v44/` contains boot.img,
a five-minute vendor_boot.img and vendor_boot-untimed.img. The serial is
compiled into first-stage init. Treat generated files as private. Packaging
does not flash a phone. The original lab also used device-specific bootloader
and partition prerequisites. No flashing or slot-switch scripts are included.

See [credits and source notices](NOTICE.md). For contributions, include
the affected revisions, validation commands and sanitized results.

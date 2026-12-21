# LineageOS 23.2 for POCO F4 with Linux 6.6

This branch targets Android 16 userdebug using the standard LineageOS
lunch target and bacon task. The existing Android 17 scripts and notices
describe an earlier RAM-only experiment. Do not run them for this target.

## Build inputs

Stage the matching lineage-23.2-munch-6.6 branches under device/xiaomi/munch,
vendor/xiaomi/munch and kernel/xiaomi/sm8250 in a dedicated build root.
Stage the private files listed in the vendor tree’s proprietary-blobs.mk.
Before building run the vendor stage-firmware.py with your local firmware
directory. Keep the staged files private. On a dedicated Ubuntu 24.04 guest,
run build/setup-ubuntu.sh once, followed by build/lineage16.sh from this tree.
The latter initializes and syncs the LineageOS source tree, adds the Android
16 Linaro reference and builds lineage_munch-bp4a-userdebug. Use its build
argument to retry from synced sources.

## Development limits

The fstab marks userdata and metadata as formattable. Back up all data before testing.
The standard Android ramdisk replaces trial init. Normal Android storage,
A/B updates and AVB are enabled. These images can change real partitions.
They are incompatible with existing PenguinOS keys and data. Do not flash
them on a phone containing data you need. This target uses development
signing keys and software KeyMint and Gatekeeper. Hardware security, audio,
camera, cellular, DSPs, wireless, thermal management, charging and suspend
need separate bring-up and testing. A successful build alone does not
demonstrate that the phone will boot or that daily use is safe.

## Credits

The LineageOS Project supplies the OS and build infrastructure, the original
[device product](https://github.com/LineageOS/android_device_xiaomi_munch/tree/5106fab34a20eaece6178232c93c40eb404ac868)
and [board settings](https://github.com/LineageOS/android_device_xiaomi_sm8250-common/tree/da4ba935256abcc07973fb17d6b7729058fc9f9b).
Hardware integration draws on AOSP and
[Linaro's SM8x50 and DRM files](https://android.googlesource.com/device/linaro/dragonboard/+/52d8d570f0128a1a73370dc60451913c4893256c/).
See NOTICE.md, vendor notices and MUNCH_HISTORY.md for additional credits.

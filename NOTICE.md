# Credits and provenance

This independent integration was exported from the POCO F4 Linux 6.6
development workspace at the Android V44 packaging stage. Local publication
changes split the source lists, parameterized the serial, added exact kernel
argument matching, and replaced the dependency on a private backup DTBO
with a generator and pinned digest. No ROM or recovery installer is bundled.

* The [Android Open Source Project](https://source.android.com/) provides
  Android init, boot image tools, device-mapper conventions, SELinux and
  Cuttlefish development services. See [system/core](https://android.googlesource.com/platform/system/core/)
  and [mkbootimg](https://android.googlesource.com/platform/system/tools/mkbootimg/).
* The optional graphics make fragments refer to
  [Linaro's Android 17 graphics configuration](https://android.googlesource.com/device/linaro/dragonboard/+/refs/heads/android17-release/shared/graphics/).
  They require the corresponding Android platform sources and have not
  been validated by a complete ROM build.
* Thanks to PenguinOS maintainers for the target Android distribution,
  Xiaomi and Qualcomm for device support, and the Linux MSM, Android Common
  Kernel, Mesa, minigbm and DRM Hardware Composer communities.
* For board-level references and authors see the
  [kernel history](https://github.com/blankbente-hash/android_kernel_xiaomi_sm8250/blob/munch-6.6/MUNCH_HISTORY.md).
  The [vendor notices](https://github.com/blankbente-hash/android_vendor_xiaomi_munch/blob/android-17/NOTICE.md)
  cover the companion integration.

[first_stage.c](first_stage.c) carries an Apache-2.0 identifier. See the
[license text](LICENSES/Apache-2.0.txt). Retain file-level notices and
upstream attribution. No license change is asserted for unmarked files or
external dependencies. Do not include credentials, device reports, firmware,
partition images or private signing material in patches.

# Device tree for POCO F4 (munch) · LineageOS 23.2 (Android 16)

This device tree defines the unofficial `lineage_munch` product for the
Snapdragon 870 POCO F4. It builds Android 16 with Linux 6.6.144 from source.

**Development build.** Recovery has displayed on the phone. A normal boot into
Android remains unverified for this source revision. The build uses test keys,
software KeyMint and software Gatekeeper. Back up the phone before testing.
The Android 16 fstab allows formatting userdata and metadata.

## Build the ROM

Use the same `lineage-23.2-munch-6.6` branch for all three repositories.
The Android platform branch is `lineage-23.2`.

| Repository | Checkout path | Role |
| --- | --- | --- |
| [Device](https://github.com/blankbente-hash/android_device_xiaomi_munch/tree/lineage-23.2-munch-6.6) | `device/xiaomi/munch` | Product, partitions, init and recovery |
| [Vendor](https://github.com/blankbente-hash/android_vendor_xiaomi_munch/tree/lineage-23.2-munch-6.6) | `vendor/xiaomi/munch` | Hardware services, firmware and SELinux policy |
| [Kernel](https://github.com/blankbente-hash/android_kernel_xiaomi_sm8250/tree/lineage-23.2-munch-6.6) | `kernel/xiaomi/sm8250` | ARM64 kernel, drivers and device tree |

### 1. Check out the project

Start in a fresh directory on an x86-64 Linux build host with Git and access
to the three private repositories. Run these commands as a regular user.

```bash
mkdir -p "$HOME/lineage-munch"
cd "$HOME/lineage-munch"
branch=lineage-23.2-munch-6.6
git clone -b "$branch" https://github.com/blankbente-hash/android_device_xiaomi_munch.git device/xiaomi/munch
git clone -b "$branch" https://github.com/blankbente-hash/android_vendor_xiaomi_munch.git vendor/xiaomi/munch
git clone -b "$branch" https://github.com/blankbente-hash/android_kernel_xiaomi_sm8250.git kernel/xiaomi/sm8250
```

On a **dedicated Ubuntu 24.04 guest**, review [setup-ubuntu.sh](build/setup-ubuntu.sh)
before running it once. It installs packages with sudo, changes the user's
global Git settings and can allocate a 48 GiB swap file.

```bash
bash device/xiaomi/munch/build/setup-ubuntu.sh
```

### 2. Stage private inputs

Follow the [vendor instructions](https://github.com/blankbente-hash/android_vendor_xiaomi_munch/tree/lineage-23.2-munch-6.6#stage-private-inputs) to
supply the proprietary files and firmware. These files are required for the
build and are excluded from Git.

### 3. Sync and compile

From the same source root, run the [build script](build/lineage16.sh).

```bash
bash device/xiaomi/munch/build/lineage16.sh
```

The script initializes the LineageOS manifest, adds the pinned Linaro project
from [local_manifest.xml](local_manifest.xml), syncs sources and verifies inputs.
It reads the release name from LineageOS, selects the `lineage_munch` userdebug
target and runs `m -j3 bacon`. The first build used `lineage_munch-bp4a-userdebug`.

For a retry in an already synced tree, keep `out/` and use the build-only mode.

```bash
bash device/xiaomi/munch/build/lineage16.sh build
```

Find the ROM ZIP and boot images under `out/target/product/munch/`.
Verify the outputs from the source root with `sha256sum -c "$HOME/munch-output.sha256"`.

## Credits

The LineageOS Project supplies the OS and build infrastructure, the original
[device product](https://github.com/LineageOS/android_device_xiaomi_munch/tree/5106fab34a20eaece6178232c93c40eb404ac868)
and [board settings](https://github.com/LineageOS/android_device_xiaomi_sm8250-common/tree/da4ba935256abcc07973fb17d6b7729058fc9f9b).
Hardware integration draws on AOSP and
[Linaro's SM8x50 and DRM files](https://android.googlesource.com/device/linaro/dragonboard/+/52d8d570f0128a1a73370dc60451913c4893256c/).
See the [device notices](NOTICE.md), [vendor notices](https://github.com/blankbente-hash/android_vendor_xiaomi_munch/blob/lineage-23.2-munch-6.6/NOTICE.md) and [kernel history](https://github.com/blankbente-hash/android_kernel_xiaomi_sm8250/blob/lineage-23.2-munch-6.6/MUNCH_HISTORY.md).

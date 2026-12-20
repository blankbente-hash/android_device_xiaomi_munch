# SPDX-License-Identifier: Apache-2.0
$(call inherit-product, $(SRC_TARGET_DIR)/product/virtual_ab_ota/launch_with_vendor_ramdisk.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/updatable_apex.mk)
$(call inherit-product, vendor/xiaomi/munch/munch-vendor.mk)

PRODUCT_SHIPPING_API_LEVEL := 31
PRODUCT_USE_DYNAMIC_PARTITIONS := true
PRODUCT_BUILD_SUPER_PARTITION := true
PRODUCT_PACKAGES += \
    com.android.hardware.boot \
    android.hardware.boot-service.default_recovery \
    update_engine update_engine_sideload update_verifier \
    fastbootd

PRODUCT_COPY_FILES += \
    device/xiaomi/munch/rootdir/fstab.munch:$(TARGET_COPY_OUT_VENDOR_RAMDISK)/first_stage_ramdisk/fstab.munch \
    device/xiaomi/munch/rootdir/fstab.munch:$(TARGET_COPY_OUT_VENDOR)/etc/fstab.munch \
    device/xiaomi/munch/rootdir/init.munch.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/hw/init.munch.rc \
    device/linaro/dragonboard/init.common.usb.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/hw/init.munch.usb.rc \
    device/xiaomi/munch/graphics/ueventd.munch.rc:$(TARGET_COPY_OUT_VENDOR)/etc/ueventd.rc

PRODUCT_VENDOR_PROPERTIES += \
    ro.sf.lcd_density=440 \
    ro.soc.manufacturer=Qualcomm \
    ro.soc.model=SM8250-AC \
    ro.opengles.version=196608 \
    debug.stagefright.c2inputsurface=-1

# Copyright (C) 2021-2024 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
# Adapted from LineageOS/android_device_xiaomi_munch, lineage-23.2.
# Android 16 base_vendor already includes AIDL CAS. API 31 would also add
# the deprecated HIDL 1.2 service, which is incompatible with FCM 202404.
TARGET_REQUIRES_HIDL_CAS_HAL := false

$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit_only.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)
$(call inherit-product, vendor/lineage/config/common_full_phone.mk)
$(call inherit-product, device/xiaomi/munch/device.mk)

PRODUCT_NAME := lineage_munch
PRODUCT_DEVICE := munch
PRODUCT_MANUFACTURER := Xiaomi
PRODUCT_BRAND := POCO
PRODUCT_MODEL := POCO F4

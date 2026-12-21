# Include from the mainline munch BoardConfig.mk in an Android 16 tree.
# The Linaro shared fragments provide DRM HWC and Mesa build integration.
TARGET_BUILD_MESA := false
TARGET_USES_VULKAN := false
include device/linaro/dragonboard/shared/graphics/drm_hwcomposer/BoardConfig.mk
include device/linaro/dragonboard/shared/graphics/mesa/BoardConfig.mk
BOARD_SEPOLICY_DIRS += device/linaro/dragonboard/shared/graphics/minigbm_msm/sepolicy

# Inherit in a dedicated mainline device product, excluding QTI graphics packages,
# their VINTF fragments and adreno property assignments in that product.
TARGET_BUILD_MESA := true
$(call soong_config_set,minigbm,platform,msm)
PRODUCT_SOONG_NAMESPACES += external/mesa3d
PRODUCT_PACKAGES += \
    android.hardware.graphics.allocator-service.minigbm \
    mapper.minigbm \
    com.android.hardware.graphics.composer.drm_hwcomposer \
    libGLES_mesa \
    libEGL_mesa \
    libGLESv1_CM_mesa \
    libGLESv2_mesa \
    libgallium_dri \
    libglapi \
    vulkan.freedreno

# Keep munch density and panel settings. Select GL for initial RenderEngine tests.
PRODUCT_VENDOR_PROPERTIES += \
    ro.hardware.egl=mesa \
    ro.hardware.vulkan=freedreno \
    ro.hardware.gralloc=minigbm \
    debug.hwui.renderer=skiagl

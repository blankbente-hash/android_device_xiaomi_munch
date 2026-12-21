# Inherit in a dedicated mainline device product, excluding QTI graphics packages,
# their VINTF fragments and adreno property assignments in that product.
TARGET_BUILD_MESA := false
$(call soong_config_set,minigbm,platform,msm)
PRODUCT_PACKAGES += \
    android.hardware.graphics.allocator-service.minigbm \
    mapper.minigbm \
    libEGL_mesa \
    libGLESv1_CM_mesa \
    libGLESv2_mesa \
    libgallium_dri \
    vulkan.freedreno

# Mainline Adreno 650 / Mesa / minigbm / drm_hwcomposer 120Hz + UBWC settings.
PRODUCT_VENDOR_PROPERTIES += \
    ro.hardware.egl=mesa \
    ro.hardware.vulkan=freedreno \
    ro.hardware.gralloc=minigbm \
    ro.hwui.use_vulkan=false \
    debug.hwui.renderer=skiagl \
    debug.renderengine.backend=skiaglthreaded \
    ro.zygote.disable_gl_preload=true \
    ro.surface_flinger.has_wide_color_display=false \
    ro.surface_flinger.max_frame_buffer_acquired_buffers=3 \
    ro.surface_flinger.set_display_power_timer_ms=1000 \
    ro.surface_flinger.set_touch_timer_ms=1000 \
    ro.surface_flinger.set_idle_timer_ms=1100 \
    ro.surface_flinger.use_content_detection_for_refresh_rate=false \
    debug.graphics.game_default_frame_rate.disabled=1 \
    debug.sf.predict_hwc_composition_strategy=0 \
    debug.sf.defer_refresh_rate_when_off=1 \
    debug.sf.disable_client_composition_cache=0 \
    debug.sf.hwc_hotplug_error_via_neg_vsync=1 \
    debug.sf.latch_unsignaled=1 \
    debug.sf.enable_gl_backpressure=1 \
    debug.sf.enable_advanced_sf_phase_offset=1 \
    debug.sf.high_fps_early_phase_offset_ns=-4000000 \
    debug.sf.high_fps_early_gl_phase_offset_ns=-4000000 \
    debug.sf.high_fps_late_sf_phase_offset_ns=-4000000 \
    debug.sf.high_fps_late_app_phase_offset_ns=1000000 \
    vendor.hwc.use_overlay_planes=true \
    ro.vendor.hwc.use_overlay_planes=true

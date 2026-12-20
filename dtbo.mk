# SPDX-License-Identifier: Apache-2.0
# Build the single munch overlay, never concatenate unrelated Qualcomm DTBOs.
MUNCH_DTBO := $(DTBO_OUT)/munch.dtbo
MUNCH_MKDTBOIMG := $(HOST_OUT_EXECUTABLES)/mkdtboimg$(HOST_EXECUTABLE_SUFFIX)
$(MUNCH_DTBO): device/xiaomi/munch/munch-empty-dtbo.dts $(DTC)
	@mkdir -p $(dir $@)
	$(hide) $(DTC) -@ -I dts -O dtb -o $@ $<
$(BOARD_PREBUILT_DTBOIMAGE): $(MUNCH_DTBO) $(MUNCH_MKDTBOIMG)
	@mkdir -p $(dir $@)
	$(hide) $(MUNCH_MKDTBOIMG) create $@ --page_size=4096 $(MUNCH_DTBO)

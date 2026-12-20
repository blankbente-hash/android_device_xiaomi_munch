#!/usr/bin/env python3
"""Check an unpacked vendor directory or raw ext4 image before graphics testing."""
import argparse
from pathlib import Path
import re
import subprocess as sp
import xml.etree.ElementTree as ET


class Vendor:
    def __init__(self, path):
        self.path = path
        if not path.exists():
            raise FileNotFoundError(path)

    def debugfs(self, cmd):
        return sp.check_output(["debugfs", "-R", cmd, self.path], stderr=sp.DEVNULL)

    def read(self, name):
        if self.path.is_dir():
            path = self.path/name
            if not path.resolve().is_relative_to(self.path.resolve()):
                raise ValueError("symlink outside vendor tree")
            return path.read_bytes() if path.is_file() else b""
        return self.debugfs("cat /"+name)

    def entries(self, folder):
        if self.path.is_dir():
            return [p.name for p in (self.path/folder).glob("*")]
        return [line.split("/")[5] for line in self.debugfs("ls -p /"+folder).decode().splitlines()
                if line.count("/") >= 7]


def audit(vendor, config):
    issues = []
    for opt in ("DRM_MSM", "DRM_MSM_DPU", "SYNC_FILE", "DMABUF_HEAPS_SYSTEM", "ANDROID_BINDER_IPC"):
        if f"CONFIG_{opt}=y" not in config.splitlines():
            issues.append("Kernel missing "+opt)
    props = (vendor.read("build.prop")+b"\n"+vendor.read("etc/build.prop")).decode()
    for key, expected in [("egl","mesa"), ("gralloc","minigbm"), ("vulkan","freedreno")]:
        found = re.findall(r"^ro\.hardware\."+key+"=(.*)$", props, re.M)
        if found != [expected]:
            issues.append(f"ro.hardware.{key} expects {expected}, found {found}")
    rules = vendor.read("etc/ueventd.rc").decode().splitlines()
    for device in ("card0", "renderD128"):
        if not any(line.strip().startswith("/dev/dri/"+device+" ") or
                   line.strip().startswith("/dev/dri/* ") for line in rules):
            issues.append(f"Check ueventd permissions for /dev/dri/{device}")
    for path in ["lib64/egl/libEGL_mesa.so", "lib64/egl/libGLESv2_mesa.so",
                 "lib64/hw/vulkan.freedreno.so", "lib64/hw/mapper.minigbm.so",
                 "bin/hw/android.hardware.graphics.allocator-service.minigbm"]:
        data = vendor.read(path)
        if data[:6] != b"\x7fELF\x02\x01" or data[18:20] != b"\xb7\x00":
            issues.append("Missing ARM64 "+path)
    if not (vendor.read("bin/hw/android.hardware.composer.hwc3-service.drm").startswith(b"\x7fELF")
            or any(n.startswith("com.android.hardware.graphics.composer") and n.endswith(".apex")
                   for n in vendor.entries("apex"))):
        issues.append("Missing graphics composer")
    for name in vendor.entries("etc/vintf/manifest"):
        if not re.fullmatch(r"[a-zA-Z0-9._@+-]+\.xml", name):
            continue
        xml = ET.fromstring(vendor.read("etc/vintf/manifest/"+name))
        if any(h.get("format") == "hidl" and h.findtext("name","").startswith("android.hardware.graphics.")
               for h in xml.findall("hal")):
            issues.append("Legacy graphics declaration in "+name)
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vendor", type=Path)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1]/"kernel/.config")
    args = parser.parse_args()
    errors = audit(Vendor(args.vendor), args.config.read_text())
    for error in errors:
        print(error)
    print(f"{len(errors)} graphics issues. Static checks cannot establish runtime compatibility.")
    raise SystemExit(int(bool(errors)))

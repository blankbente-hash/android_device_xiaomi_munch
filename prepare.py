#!/usr/bin/env python3
"""Build a read-only layout from the paired stock lpdump reports and seed blank RAM disks."""
import errno
import os
import path_a
from pathlib import Path
import re
import struct
import subprocess as sp
import sys
import tempfile

base = Path(__file__).resolve().parent
work = base / "work"
work.mkdir(exist_ok=True)
names = "system system_ext product vendor odm".split()


def parse(path, slot):
    data = path.read_text()
    def field(prefix, expected):
        return [s for s in data.splitlines() if s.startswith(prefix)] == [prefix + expected]

    if not (data.startswith(f"Slot {slot}:\n") and field("Update state: ", "none")
            and field("Current slot: ", "_b")):
        raise ValueError("slot or OTA state is unsafe")
    if not field("Using snapuserd: ", "0") or not field("Using userspace snapshots: ", "0"):
        raise ValueError("snapshot mapping is active")
    size = int(re.search(r"Partition name: super\n  First sector: \d+\n  Size: (\d+) bytes", data)[1])
    if size != 9126805504 or not field("  Partition name: ", "super"):
        raise ValueError("unexpected super geometry")
    declared = re.findall(r"^  Name: (\S+)$", data.split("Super partition layout:")[0], re.M)
    if sorted(declared) != sorted(f"{name}_{side}" for name in names for side in "ab"):
        raise ValueError("unexpected logical partition set")
    regions = {}
    for name in names:
        for side in ("a", "b"):
            part = f"{name}_{side}"
            block = re.search(rf"  Name: {part}\n  Group: qti_dynamic_partitions_{side}\n  Attributes: readonly\n  Extents:\n(.*?)-{{8,}}", data, re.S)[1]
            if side == "a":
                if block.strip():
                    raise ValueError(f"{part} in use")
                continue
            m = re.fullmatch(r"    0 \.\. (\d+) linear super (\d+)\n", block)
            if not m:
                raise ValueError(f"{part} requires one linear extent")
            length, start = int(m[1]) + 1, int(m[2])
            if start % 8 or length % 8 or start < 2048 or (start+length)*512 > size:
                raise ValueError("bad super extent")
            if any(start < s+l and s < start+length for s, l in regions.values()):
                raise ValueError("overlapping extents")
            regions[name] = (start, length)
    rows = [line for line in data.splitlines() if line.startswith("super: ")]
    expected = [f"super: {s} .. {s+n}: {name}_b ({n} sectors)" for name, (s,n) in regions.items()]
    if sorted(rows) != sorted(expected):
        raise ValueError("inconsistent super layout")
    return size, regions


def layout(folder):
    a, b = [parse(folder/f"lpdump{i}.txt", i) for i in (0,1)]
    if a != b:
        raise ValueError("slot maps differ")
    size, regions = a
    return (f"#define SUPER_SIZE {size}ULL\nstatic const struct region regions[] = {{\n"
            + "".join(f'    {{"{n}", {s}, {l}}},\n' for n,(s,l) in regions.items()) + "};\n")


def boot_script():
    # Import an explicit set of stock services. Do not run stock update, recovery,
    # snapshot or QTI vendor startup actions against a temporary RAM filesystem.
    services = """aconfigd android.system.suspend-service apexd casefolding_remover
    bootanim gatekeeperd gpuservice installd keystore2 lmkd logd netbpfload netd odsign prng_seeder
    servicemanager surfaceflinger tombstoned vold""".split()
    if os.environ.get("MUNCH_GRAPHICS_VENDOR") == "1":
        services += ["audioserver", "cameraserver", "idmap2d", "storaged",
                     "mediaserver_dynamic", "mediaextractor", "mediametrics",
                     "media.codeclist.generator"]
    result = [f"import /system/etc/init/{name}.rc" for name in services]
    result.append("import /system_ext/etc/init/hwservicemanager.rc")
    if os.environ.get("MUNCH_GRAPHICS_VENDOR") == "1":
        result.append("import /system_ext/etc/init/wificond.rc")
        result.append("import /dev/trial/vendor/etc/init/android.hardware.graphics.allocator-service.minigbm.rc")
        result.append("import /dev/trial/vendor/etc/init/hwc3-drm.rc")
        result.append("import /dev/trial/vendor/etc/init/android.hardware.health-service.qti.rc")
        result.append("import /dev/trial/vendor/etc/init/android.hardware.audio.service.rc")
        result.append("import /dev/trial/vendor/etc/init/android.hardware.camera.provider@2.4-service_64.rc")
        result.append("import /dev/trial/vendor/etc/init/android.hardware.wifi.supplicant-service.rc")
        result.append("import /dev/trial/vendor/etc/init/bluetooth-service-default.rc")
    for line in (base/"ref/init.rc").read_text().splitlines():
        op = line.strip()
        if not op or op.startswith("#"):
            continue
        if op.startswith("import ") and not any(x in op for x in ("init.environ.rc","init.boringssl.","init.$" + "{ro.zygote}")):
            continue
        if op.startswith(("mount configfs", "exec_start init_dev_config", "installkey ",
                          "start vndservicemanager", "verity_update_state", "start snapuserd",
                          "exec - root root system -- /system/bin/snapshotctl")):
            continue
        if "/system/bin/vdc checkpoint" in op:
            continue
        if op.startswith("mkdir "):
            # Android 17 init requires an explicit encryption action for every
            # top-level /data directory. The trial /data disk is a plain
            # volatile ext4 RAM disk without FBE, so avoid applying fscrypt
            # policies and drop key options that are invalid with None.
            line = re.sub(r" encryption=(?:Require|Attempt|DeleteIfNecessary)\b",
                          " encryption=None", line)
            if " encryption=None" in line:
                line = re.sub(r" key=\S+", "", line)
        if op.startswith("wait_for_prop "):
            result.append("    write /dev/kmsg munch-wait-"+op.split()[1])
        result.append(line)
        if op == "chmod 0755 /sys/kernel/tracing" and os.environ.get("MUNCH_GRAPHICS_VENDOR") == "1":
            # Stock atrace.rc sets 0222 on late-init; without it, CONFIG_TRACING=y on 6.6
            # leaves trace_marker 0220 and aborts webview_zygote on open().
            result.append("    chmod 0222 /sys/kernel/tracing/trace_marker")
        if op.startswith("mkdir /data/misc ") and os.environ.get("MUNCH_GRAPHICS_VENDOR") == "1":
            # Keep the framework's key directory from init.usb.rc without
            # importing adbd or USB gadget triggers into the RAM trial.
            result.append("    mkdir /data/misc/adb 02750 system shell")
        if op.startswith("mkdir /data/vendor/tombstones/wifi ") and os.environ.get("MUNCH_GRAPHICS_VENDOR") == "1":
            # Create Wi-Fi and Bluetooth runtime directories normally created by init.qcom.rc.
            result += [
                "    mkdir /data/vendor/wifi 0770 wifi wifi",
                "    mkdir /data/vendor/wifi/sockets 0770 wifi wifi",
                "    mkdir /data/vendor/wifi/wpa 0770 wifi wifi",
                "    mkdir /data/vendor/wifi/wpa/sockets 0770 wifi wifi",
                "    mkdir /data/vendor/wifi/hostapd 0770 wifi wifi",
                "    mkdir /data/vendor/wifi/hostapd/ctrl 0770 wifi wifi",
                "    mkdir /data/vendor/bluetooth 0770 bluetooth bluetooth",
            ]
        if op == "class_start core" and os.environ.get("MUNCH_GRAPHICS_VENDOR") == "1":
            # First stage already mounted blank RAM data. There is no stock
            # mount_all event to trigger the main and late_start classes.
            # Start only the framework dependencies needed by this profile.
            result += ["    start installd", "    start idmap2d", "    start gatekeeperd", "    start storaged",
                       "    start mediametrics", "    start mediaextractor", "    start media.swcodec", "    start media",
                       "    start cameraserver", "    start wificond"]
        if op.startswith("wait_for_prop "):
            result.append("    write /dev/kmsg munch-passed-"+op.split()[1])
        if op in ("on early-init", "on init", "on late-init", "on post-fs-data", "on zygote-start","on boot"):
            result.append("    write /dev/kmsg munch-stage-"+op.split()[1])
    for prop, val in [("apexd.status","activated"),("apexd.status","ready"),("bpf.progs_loaded","1"),
                      ("init.svc.vendor.keymint-default","running"),("init.svc.vendor.gatekeeper_nonsecure","running"),
                      ("sys.boot_completed","1"),("init.svc.zygote","running"),("init.svc.surfaceflinger","running")]:
        result += [f"on property:{prop}={val}",f"    write /dev/kmsg munch-event-{prop}-{val}"]
    if os.environ.get("MUNCH_GRAPHICS_VENDOR") == "1":
        for key, value in (("ro.cp_system_other_odex", "0"), ("sys.cppreopt", "requested"),
                           ("ro.zygote.disable_gl_preload", "true")):
            result += [f"on property:{key}={value}", f"    write /dev/kmsg munch-event-{key}-{value}"]
        for service in ("vendor.graphics.allocator", "vendor.hwcomposer-3", "bootanim",
                        "installd", "idmap2d", "gatekeeperd", "storaged",
                        "vendor.health-default", "audioserver", "vendor.audio-hal",
                        "mediametrics", "mediaextractor", "media.swcodec", "media",
                        "vendor.wifi_hal_legacy", "wpa_supplicant", "wificond",
                        "vendor.bluetooth-default",
                        "cameraserver", "vendor.camera-provider-2-4"):
            result += [f"on property:init.svc.{service}=running",
                       f"    write /dev/kmsg munch-event-init.svc.{service}-running"]
    return "\n".join(result)+"\n"


def seed(idx, mb, label, context, extra=""):
    with tempfile.TemporaryDirectory(dir=work) as td:
        image = Path(td)/"blank.ext4"
        sp.run(["mke2fs","-q","-F","-t","ext4","-O","^has_journal,^orphan_file","-m","0","-b","4096",
                "-E","lazy_itable_init=1","-L",label,str(image),f"{mb}M"],check=True)
        cmds = f"ea_set / security.selinux u:object_r:{context}:s0\n"+extra
        r = sp.run(["debugfs","-w","-f","-",str(image)],input=cmds,text=True,capture_output=True,check=True)
        if len(r.stderr.strip().splitlines())>1:
            raise RuntimeError(r.stderr)
        sp.run(["e2fsck","-fn",str(image)],check=True,stdout=sp.DEVNULL)
        with image.open("rb") as f, (work/f"ram{idx}.blocks").open("wb") as out:
            empty = bytes(4096)
            offset = 0
            while offset < mb*1024*1024:
                try:
                    offset = f.seek(offset,3)   # SEEK_DATA
                except OSError as exc:
                    if exc.errno == errno.ENXIO:
                        break
                    raise
                end = f.seek(offset,4)          # SEEK_HOLE
                f.seek(offset)
                while offset < end:
                    buf = f.read(4096)
                    if len(buf)!=4096:
                        raise ValueError("short filesystem block")
                    if buf != empty:
                        out.write(struct.pack("<I",offset//4096)+buf)
                    offset += 4096


if __name__ == "__main__":
    if len(sys.argv)>1:
        if layout(Path(sys.argv[1])) != (work/"layout.h").read_text():
            raise SystemExit("live layout differs from compiled table")
        print("LIVE_LAYOUT_CONFIRMED")
        sys.exit(0)
    (work/"layout.h").write_text(layout(base/"logs"))
    (work/"init.rc").write_text(boot_script())
    fstab = [f"/dev/block/dm-{n} /{name} ext4 ro,noload wait" for n,name in enumerate(names)]
    fstab += ["/dev/block/ram0 /data ext4 nosuid,nodev,noatime wait",
              "/dev/block/ram1 /metadata ext4 nosuid,nodev,noatime wait"]
    (work/"fstab.qcom").write_text("\n".join(fstab)+"\n")
    settings_global = work/"settings_global.xml"
    settings_global.write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<settings version="121">'
        '<setting id="1" name="fstrim_mandatory_interval" value="0" package="android"/>'
        '<setting id="2" name="stay_on_while_plugged_in" value="2" package="android"/>'
        '</settings>\n')
    seed(0,2048,"trial-data","system_data_root_file",f"""mkdir /system
ea_set /system security.selinux u:object_r:system_data_file:s0
set_inode_field /system mode 040775
set_inode_field /system uid 1000
set_inode_field /system gid 1000
mkdir /system/users
ea_set /system/users security.selinux u:object_r:system_data_file:s0
set_inode_field /system/users mode 040775
set_inode_field /system/users uid 1000
set_inode_field /system/users gid 1000
mkdir /system/users/0
ea_set /system/users/0 security.selinux u:object_r:system_data_file:s0
set_inode_field /system/users/0 mode 040700
set_inode_field /system/users/0 uid 1000
set_inode_field /system/users/0 gid 1000
write {settings_global} /system/users/0/settings_global.xml
ea_set /system/users/0/settings_global.xml security.selinux u:object_r:system_data_file:s0
set_inode_field /system/users/0/settings_global.xml mode 0100600
set_inode_field /system/users/0/settings_global.xml uid 1000
set_inode_field /system/users/0/settings_global.xml gid 1000
""")
    seed(1,64,"trial-metadata","metadata_file")
    seed(2,128,"trial-config","system_file",f"""write {work}/init.rc /init.rc
ea_set /init.rc security.selinux u:object_r:system_file:s0
write {work}/fstab.qcom /fstab.qcom
ea_set /fstab.qcom security.selinux u:object_r:vendor_configs_file:s0
mkdir /empty
ea_set /empty security.selinux u:object_r:vendor_configs_file:s0
""" + path_a.layer(work) + path_a.network_and_policy(work))

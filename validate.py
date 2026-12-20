#!/usr/bin/env python3
"""Report the last verified milestone in a munch USB console recording."""
import re
from pathlib import Path
import sys
from prepare import names


def check_duration(data, seconds, lines):
    """Require repeated post-boot observations, even if a crash log was dropped."""
    trace = [(float(stamp), msg) for stamp, msg in re.findall(
        r"^\[\s*([0-9]+\.\d+)\]\[.*?\]\s+(.*)$", data, re.M)]
    start = next((t for t, msg in trace if "munch-event-sys.boot_completed-1" in msg), None)
    stop = next((t for t, msg in trace if "munch trial: timeout, returning to fastboot" in msg), None)
    if start is None:
        lines.append("No timestamped Android boot completion")
        return False
    if seconds == 0:
        if stop is not None or "USB disconnected" in data or trace[-1][0] < 120:
            lines.append("Untimed trial did not stay connected through two minutes")
            return False
        stop = trace[-1][0]
        lines.append(f"Android boot completed at {start:.2f}s, observed through {stop:.2f}s")
    # At HZ=250 a 300s delayed_work timer lands in wheel level 4.
    # Rounding can add 4096 ticks (16.384s) after the late-init start.
    # The trial's late init precedes first stage, observed by 5s.
    elif stop is None or not seconds <= stop <= seconds + 5 + 4096 / 250:
        lines.append("Missing or unexpected trial deadline")
        return False
    else:
        lines.append(f"Android boot completed at {start:.2f}s, timer fired at {stop:.2f}s")
    if stop - start < (60 if seconds == 0 else 180):
        lines.append("Insufficient post-boot observation")
        return False
    stable = True
    for task in ("system_server", "ndroid.systemui", "droid.launcher3"):
        samples = [(t, pid) for t, msg in trace if start <= t <= stop and msg.startswith("munch trial:")
                   for pid in re.findall(r" (\d+):" + re.escape(task) + r"\b", msg)]
        times = [start] + [t for t, _ in samples] + [stop]
        gap = max(b - a for a, b in zip(times, times[1:]))
        pids = {pid for _, pid in samples}
        lines.append(f"{task} post-boot samples {len(samples)}, distinct PIDs {len(pids)}, longest gap {gap:.2f}s")
        if len(pids) != 1 or gap > 25:
            stable = False
    return stable


def evaluate(data, expected_seconds=None):
    checks = ["Linux version 6.6.144-munch-mainline", "androidboot.slot_suffix=_a",
              "munch-init: super ", "verified read-only"]
    checks += [f"munch-init: {name}_b /dev/block/dm-{idx} mounted ro,noload at /rom"
               for idx, name in enumerate(names)]
    checks += [f"{mp} is volatile ext4 on /dev/block/ram{i}"
               for i, mp in enumerate(("/rom/data", "/rom/metadata", "/dev/trial"))]
    checks += ["enforcing=1 old_enforcing=0", "init: init second stage started!"]
    missing = [k for k in checks if k not in data]
    timers = re.findall(r"Kernel command line: .*?\bmunch_trial\.timeout_sec=(\d+)\b", data)
    if expected_seconds is not None and timers != [str(expected_seconds)]:
        missing.append(f"confirmed kernel timeout of {expected_seconds}")
    errors = re.findall(r"(?:Kernel panic|BUG: |Oops: |munch-init: ABORT |enforcing=0 old_enforcing=1).*", data)
    lines = ["Missing evidence for " + name for name in missing] + errors
    seen = set()
    crashes = 0
    composer_crashes = 0
    allocator_exits = 0
    zygote_exits = 0
    secondary_exits = 0
    sf_exits = 0
    servers = set()
    ui_samples = []
    launcher_samples = []
    for line in data.splitlines():
        if re.search(r"Service 'zygote_secondary' .* (received SIG|exited with status)", line):
            secondary_exits += 1
            if secondary_exits == 1:
                lines.append(line)
            continue
        if re.search(r"Service 'zygote' .* (received SIG|exited with status)", line):
            zygote_exits += 1
            if zygote_exits == 1:
                lines.append(line)
            continue
        if re.search(r"Service 'surfaceflinger' .* (received SIG|exited with status)", line):
            sf_exits += 1
        if "munch trial:" in line:
            servers.update(re.findall(r" (\d+):system_server\b", line))
            ui_samples.extend(re.findall(r" (\d+):ndroid\.systemui\b", line))
            launcher_samples.extend(re.findall(r" (\d+):droid\.launcher3\b", line))
        if re.search(r"Service 'vendor.hwcomposer-3' .*(received SIG|exited with status)", line):
            composer_crashes += 1
            if composer_crashes == 1:
                lines.append(line)
            continue
        if re.search(r"Service 'vendor.graphics.allocator' .*(exited|received SIG)", line):
            allocator_exits += 1
            if allocator_exits == 1:
                lines.append(line)
            continue
        if re.search(r"Service 'surfaceflinger' .*received SIGABRT", line):
            crashes += 1
            if crashes > 1:
                continue
        if "munch-event-" in line:
            key = line.split("munch-event-")[-1]
            if key in seen:
                continue
            seen.add(key)
        if re.search(r"munch-(stage-|wait-|passed-|event-|gfx:)|munch trial: timeout|"
                     r"munch-init: (Path A|power supply|using RAM-only|masking unstarted ODM)|healthd: battery l=|"
                     r"l11r (panel dimming|brightness)|Dimming failed|dpu_encoder_frame_done_timeout:|"
                     r"dsi_err_worker:|munch DSI ", line):
            lines.append(line)
        elif re.search(r"init: (Got shutdown_command|Service '.*' .*received SIG(ABRT|SEGV|BUS|ILL)|Service '(netd1shot|bpfloader)' .*exited)|NetBpfLoad: .*kver:", line):
            lines.append(line)
    failures = data.count("Could not find 'android.hardware.keymaster@")
    denials = len(re.findall(r"avc:\s+denied", data))
    frame_timeouts = data.count("dpu_encoder_frame_done_timeout:")
    if frame_timeouts:
        lines.append(f"Display warning, DPU frame completion timeouts {frame_timeouts}")
    if "l11r panel dimming enabled" in data or "l11r brightness " in data:
        lines.append(f"Panel dimming enables observed {data.count('l11r panel dimming enabled')}")
        lines.append(f"Brightness samples logged {len(re.findall('l11r brightness [0-9]+', data))}")
        lines.append(f"DSI error reports {data.count('dsi_err_worker: status=')}")
        lines.append(f"Brightness idle timeouts {data.count('munch DSI brightness busy')}")
        lines.append(f"Brightness write failures {data.count('l11r brightness write failed')}")
    ui_deaths = len(re.findall(r"ActivityManager Process com\.android\.systemui \(pid \d+\) has died", data))
    launcher_deaths = len(re.findall(r"ActivityManager Process com\.android\.launcher3 \(pid \d+\) has died", data))
    lines += [f"Distinct system_server PIDs sampled {len(servers)}", f"Zygote exits {zygote_exits}",
              f"Secondary Zygote exits {secondary_exits}",
              f"SurfaceFlinger exits {sf_exits}", f"SurfaceFlinger aborts {crashes}", f"DRM composer exits {composer_crashes}",
              f"Allocator exits {allocator_exits}", f"Keymaster start requests failed {failures}",
              f"SELinux denials observed {denials}", f"System UI deaths observed {ui_deaths}",
              f"Launcher deaths observed {launcher_deaths}"]
    for name, samples in (("System UI", ui_samples), ("Launcher", launcher_samples)):
        lines.append(f"{name} PID samples " + (" ".join(samples) or "unavailable"))
    if errors or missing:
        return 1, lines + ["Incomplete capture or failed trial"]
    # Never infer framework readiness from elapsed time, task names or the return to slot B.
    complete = ["munch-passed-keystore.module_hash.sent", "munch-stage-zygote-start",
                "munch-event-init.svc.zygote-running", "munch-event-init.svc.surfaceflinger-running",
                "munch-event-sys.boot_completed-1"]
    if (all(k in data for k in complete) and not (sf_exits or crashes or composer_crashes or allocator_exits or zygote_exits or secondary_exits)
            and "init: Got shutdown_command" not in data):
        if ui_deaths or launcher_deaths or len(set(ui_samples)) > 1 or len(set(launcher_samples)) > 1:
            return 2, lines + ["Android reported boot complete, but the UI was unstable."]
        if timers and not check_duration(data, int(timers[0]), lines):
            return 2, lines + ["Sustained UI startup could not be confirmed."]
        return 0, lines + ["Android reported boot complete. Confirm display and input separately."]
    return 2, lines + ["Partial startup. No verified full Android boot."]


if __name__ == "__main__":
    run = Path(sys.argv[1])
    info = run / "vendor.info"
    timeout = re.search(r"\bmunch_trial\.timeout_sec=(\d+)\b", info.read_text()) if info.exists() else None
    status, lines = evaluate((run/"console").read_text(errors="replace"),
                             int(timeout[1]) if timeout else None)
    report = "\n".join(lines)+"\n"
    (run/"report.txt").write_text(report)
    print(report, end="")
    sys.exit(status)

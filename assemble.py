#!/usr/bin/env python3
"""Stage the device and vendor sources without linking any local ROM inputs."""
import argparse
from pathlib import Path
import shutil

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--kernel", required=True, type=Path)
parser.add_argument("--vendor", required=True, type=Path)
parser.add_argument("--out", required=True, type=Path)
args = parser.parse_args()
device = Path(__file__).resolve().parent
vendor = args.vendor.resolve(strict=True)
kernel = args.kernel.resolve(strict=True)
out = args.out.resolve()
if any(out.is_relative_to(root) for root in [kernel, device, vendor]):
    parser.error("choose a new work directory outside the checkouts")
if not (kernel / "arch/arm64/configs/munch_android17_trial.fragment").is_file():
    parser.error("missing munch trial fragment")
if not (vendor / "path_a.py").is_file():
    parser.error("missing vendor sources")
files = {}
for root in [device, vendor]:
    for name in (root / "sources.txt").read_text().splitlines():
        rel = Path(name)
        src = root / rel
        if (rel.is_absolute() or ".." in rel.parts or src.resolve() != src
                or not src.is_file() or rel in files):
            parser.error(f"invalid or duplicate source {name}")
        files[rel] = src
out.mkdir(parents=True, mode=0o700, exist_ok=False)
for rel, src in files.items():
    dest = out / "android" / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
(out / "kernel-6.6-munch").symlink_to(kernel, target_is_directory=True)
print(f"Staged {len(files)} source files in {out}")

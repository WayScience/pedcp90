#!/usr/bin/env python3
"""Place raw scan folders into `images/<batch>/images/<full-plate-name>/`, driven by a manifest.

Dry run by default. Each raw folder's contents (Images/, Assaylayout/, FFC_Profile/) are
copied through unchanged; files already placed by an earlier run are skipped.

    python reorganize.py MANIFEST --target /media/18tbdrive/cpg_pilot_transfer [--execute [--hardlink]]
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

from cpg_lib import load_manifest, place_file


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--target", type=Path, required=True, help="Local mirror root (project/source folders go under it)")
    ap.add_argument("--execute", action="store_true", help="Place files (default: dry run)")
    ap.add_argument("--hardlink", action="store_true", help="Hardlink instead of copy (same filesystem, no extra disk)")
    args = ap.parse_args()

    manifest = load_manifest(args.manifest)
    manifest.plate_batches()  # fails if a plate is split across batches
    images_root = manifest.root(args.target) / "images"

    missing = [p.raw_source for p in manifest.plates if not p.raw_source.is_dir()]
    scans = defaultdict(int)
    for p in manifest.plates:
        scans[(p.batch, p.plate_name)] += 1
        print(f"[{p.batch}] {p.raw_source}\n    -> {images_root / p.batch / 'images' / p.full_plate_name}")

    n_reimaged = sum(n > 1 for n in scans.values())
    print(f"\n{len(manifest.plates)} raw folder(s), {len(scans)} plate(s) ({n_reimaged} with reimage passes).")
    if missing:
        sys.exit("Missing raw sources:\n" + "\n".join(f"  {m}" for m in missing))
    if not args.execute:
        print("Dry run only. Re-run with --execute to place files.")
        return

    for p in manifest.plates:
        dest = images_root / p.batch / "images" / p.full_plate_name
        counts = defaultdict(int)
        for src in (f for f in p.raw_source.rglob("*") if f.is_file()):
            counts[place_file(src, dest / src.relative_to(p.raw_source), args.hardlink)] += 1
        print(f"{dest.relative_to(images_root)}: {counts['placed']} placed, {counts['skipped']} already present")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Place illumination functions and profiles for every plate in a manifest.

    illum:    <illum-dir>/<plate>/<plate>_Illum<Channel>.npy -> images/<batch>/illum/<plate>/
    profiles: <profile-dir>/<plate>_{bulk*,converted,cleaned,sc_*}.parquet
                                                      -> workspace/profiles/<batch>/<plate>/

Filenames are kept unchanged. Dry run by default; one plate failing does not stop the rest.

    python relocate_illum_and_profiles.py MANIFEST --target T \\
        --illum-dir .../illum_directory/Round_1_data \\
        --profile-dir .../bulk_profiles/Round_1_data --profile-dir .../single_cell_profiles/Round_1_data \\
        [--execute [--hardlink]]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from cpg_lib import load_manifest, place_file

PROFILE_PATTERNS = ("{p}_bulk*.parquet", "{p}_converted.parquet", "{p}_cleaned.parquet", "{p}_sc_*.parquet")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--target", type=Path, required=True)
    ap.add_argument("--illum-dir", type=Path, required=True, help="Round-level dir with one <plate>/ subfolder per plate")
    ap.add_argument("--profile-dir", type=Path, action="append", required=True, help="Repeatable")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--hardlink", action="store_true", help="Strongly recommended: single-cell parquet is 1-13 GB per file")
    args = ap.parse_args()

    manifest = load_manifest(args.manifest)
    root = manifest.root(args.target)
    failures = []

    for plate, batch in manifest.plate_batches().items():
        jobs = [(f, root / "images" / batch / "illum" / plate) for f in sorted((args.illum_dir / plate).glob(f"{plate}_Illum*.npy"))]
        n_illum = len(jobs)
        for d in args.profile_dir:
            for pattern in PROFILE_PATTERNS:
                jobs += [(f, root / "workspace" / "profiles" / batch / plate) for f in sorted(d.glob(pattern.format(p=plate)))]

        n_profiles = len(jobs) - n_illum
        gb = sum(f.stat().st_size for f, _ in jobs) / 1e9
        print(f"{batch}/{plate}: {n_illum} illum, {n_profiles} profile file(s), {gb:,.1f} GB")
        if not n_illum or not n_profiles:
            failures.append(f"{plate}: missing {'illum' if not n_illum else 'profiles'}")
        if not args.execute:
            continue
        try:
            results = [place_file(src, dest_dir / src.name, args.hardlink) for src, dest_dir in jobs]
            print(f"    {results.count('placed')} placed, {results.count('skipped')} already present")
        except OSError as e:
            failures.append(f"{plate}: {e}")

    if failures:
        sys.exit("Problems:\n" + "\n".join(f"  {f}" for f in failures))
    if not args.execute:
        print("Dry run only. Re-run with --execute --hardlink to place files.")


if __name__ == "__main__":
    main()

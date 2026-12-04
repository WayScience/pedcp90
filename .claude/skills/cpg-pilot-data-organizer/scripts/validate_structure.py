#!/usr/bin/env python3
"""Check a local CPG mirror before upload to staging.

For every plate found under images/<batch>/images/, checks folder naming, that image files
exist, and that the plate has illum, a load_data.csv (load_data_csv_analysis/) and a
barcode_platemap.csv row whose platemap .txt exists. Prints failures only.

    python validate_structure.py /media/18tbdrive/cpg_pilot_transfer/cpg0041-pccma
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def validate(project_dir: Path) -> tuple[int, list[str]]:
    failures: list[str] = []
    n_checks = 0

    def check(ok: bool, msg: str) -> None:
        nonlocal n_checks
        n_checks += 1
        if not ok:
            failures.append(msg)

    check(bool(re.fullmatch(r"[a-z0-9_-]+", project_dir.name)), f"project id {project_dir.name!r} must be lowercase [a-z0-9_-]")
    sources = [p for p in project_dir.iterdir() if p.is_dir()]
    check(bool(sources), f"no source folder under {project_dir}")

    for source in sources:
        images, workspace = source / "images", source / "workspace"
        check(images.is_dir(), f"missing {images}")
        check(workspace.is_dir(), f"missing {workspace}")
        if not images.is_dir():
            continue
        load_data = workspace / "load_data_csv_analysis"
        platemaps = workspace / "metadata" / "platemaps"

        for batch_dir in sorted(p for p in images.iterdir() if p.is_dir()):
            batch = batch_dir.name
            check(bool(NAME_RE.match(batch)), f"batch name {batch!r} has disallowed characters")
            scans = [p for p in (batch_dir / "images").glob("*") if p.is_dir()]
            check(bool(scans), f"{batch}: no plate folders under images/")
            for scan in scans:
                check(bool(NAME_RE.match(scan.name)), f"{batch}: plate folder {scan.name!r} has disallowed characters")
                check(any(f.is_file() for f in scan.rglob("*")), f"{batch}/{scan.name}: no files")

            barcode_csv = platemaps / batch / "barcode_platemap.csv"
            check(barcode_csv.is_file(), f"missing {barcode_csv}")
            platemap_of = {}
            if barcode_csv.is_file():
                with barcode_csv.open(newline="") as fh:
                    platemap_of = {r["Assay_Plate_Barcode"]: r["Plate_Map_Name"] for r in csv.DictReader(fh)}

            for plate in sorted({s.name.split("__", 1)[0] for s in scans}):
                check(any((batch_dir / "illum" / plate).glob(f"{plate}_Illum*.npy")), f"{batch}/{plate}: no illum files")
                check((load_data / batch / plate / "load_data.csv").is_file(), f"{batch}/{plate}: no load_data_csv_analysis load_data.csv")
                check(plate in platemap_of, f"{batch}/{plate}: no row in barcode_platemap.csv")
                if plate in platemap_of:
                    txt = platemaps / batch / "platemap" / f"{platemap_of[plate]}.txt"
                    check(txt.is_file(), f"{batch}/{plate}: missing {txt.name}")

    return n_checks, failures


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir", type=Path, help="Local <target>/<project_id> folder")
    args = ap.parse_args()
    if not args.project_dir.is_dir():
        sys.exit(f"{args.project_dir} does not exist")

    n_checks, failures = validate(args.project_dir)
    for f in failures:
        print(f"FAIL  {f}")
    print(f"{n_checks - len(failures)}/{n_checks} checks passed.")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Write CPG platemap metadata for every batch in a manifest.

    workspace/metadata/platemaps/<batch>/barcode_platemap.csv
        Assay_Plate_Barcode,Plate_Map_Name, then any extra source columns (time_point)
    workspace/metadata/platemaps/<batch>/platemap/<Plate_Map_Name>.txt
        tab-separated: plate_map_name, well_position, then the source platemap's other columns

Sources (0.download_data/metadata/platemaps/):
    Barcode_platemap_pilot_data.csv   Assay_Plate_Barcode,time_point,Plate_Map_Name
    <Plate_Map_Name>.csv              cell_line,row,column,well,seeding_density,condition

Dry run by default. Existing files are compared ignoring line endings and never overwritten.

    python relocate_metadata.py MANIFEST --target T --platemap-dir .../platemaps [--execute]
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
from collections import defaultdict
from pathlib import Path

from cpg_lib import load_manifest


def platemap_txt(source_csv: Path, plate_map_name: str) -> str:
    with source_csv.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    extra = [c for c in rows[0] if c != "well"]
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter="\t", lineterminator="\n")
    writer.writerow(["plate_map_name", "well_position", *extra])
    writer.writerows([plate_map_name, r["well"], *(r[c] for c in extra)] for r in rows)
    return buf.getvalue()


def write_if_new(dest: Path, content: str, execute: bool) -> None:
    if dest.exists():
        if dest.read_text() != content:
            sys.exit(f"{dest} exists with different content; refusing to overwrite.")
        print(f"  unchanged     {dest}")
        return
    print(f"  {'wrote' if execute else 'would write'}   {dest}")
    if execute:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--target", type=Path, required=True)
    ap.add_argument("--platemap-dir", type=Path, required=True)
    ap.add_argument("--barcode-csv", default="Barcode_platemap_pilot_data.csv", help="Filename inside --platemap-dir")
    ap.add_argument("--execute", action="store_true")
    args = ap.parse_args()

    manifest = load_manifest(args.manifest)
    with (args.platemap_dir / args.barcode_csv).open(newline="") as fh:
        reader = csv.DictReader(fh)
        columns = ["Assay_Plate_Barcode", "Plate_Map_Name"]
        if not set(columns) <= set(reader.fieldnames):
            sys.exit(f"{args.barcode_csv} needs columns {columns} (got {reader.fieldnames}); use main's platemaps.")
        columns += [c for c in reader.fieldnames if c not in columns]
        barcodes = {r["Assay_Plate_Barcode"]: r for r in reader}

    plates_by_batch = defaultdict(list)
    for plate, batch in manifest.plate_batches().items():
        if plate not in barcodes:
            sys.exit(f"No platemap listed for {plate} in {args.barcode_csv}")
        plates_by_batch[batch].append(plate)

    out_root = manifest.root(args.target) / "workspace" / "metadata" / "platemaps"
    for batch, plates in sorted(plates_by_batch.items()):
        lines = [",".join(columns)] + [",".join(barcodes[p][c] for c in columns) for p in sorted(plates)]
        print(batch)
        write_if_new(out_root / batch / "barcode_platemap.csv", "\n".join(lines) + "\n", args.execute)
        for name in sorted({barcodes[p]["Plate_Map_Name"] for p in plates}):
            txt = platemap_txt(args.platemap_dir / f"{name}.csv", name)
            write_if_new(out_root / batch / "platemap" / f"{name}.txt", txt, args.execute)

    if not args.execute:
        print("Dry run only. Re-run with --execute to write files.")


if __name__ == "__main__":
    main()

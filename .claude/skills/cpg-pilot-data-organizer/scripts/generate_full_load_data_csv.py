#!/usr/bin/env python3
"""Build one complete LoadData CSV per raw scan folder for every plate in a manifest.

    workspace/load_data_csv/<batch>/<plate>/load_data_<MeasurementN>[_with_illum].csv

Rows come straight from each folder's Images/Index.xml (see harmony_xml.py), so every image in
the folder is listed, including wells superseded by a later reimage. URL_ columns only.
Illum is per plate, so every MeasurementN of a plate references the same illum files.

--mapping-out writes a reference table (batch, plate, scan folder, measurement, is_reimage,
cell_line, rows). Keep it outside the mirror; it is not part of the deposit.

    python generate_full_load_data_csv.py MANIFEST --target T --channel-config .../config.yml \\
        [--mapping-out scratch/measurement_cell_line_map.csv [--mapping-append]]
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import yaml

from build_load_data_csvs import write_csv
from cpg_lib import DEFAULT_S3_BASE, load_manifest
from harmony_xml import normalize_channel_name, parse_index_xml

MEASUREMENT_RE = re.compile(r"(Measurement\d+)$", re.IGNORECASE)
# Reimage parent folders: "Plate 3 A673 Reimage" (Rounds 2-4) or "20240717_A-673_Re-imaged" (Round 1)
REIMAGE_PARENT_RE = re.compile(r"^(?:\d{8}_|Plate\s*\d+\s+)(?P<cell_line>.+?)(?:_|\s+)Re-?imaged?$", re.IGNORECASE)
MAPPING_FIELDS = ["batch_name", "plate_name", "full_plate_name", "measurement", "is_reimage", "cell_line", "row_count"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--target", type=Path, required=True)
    ap.add_argument("--channel-config", type=Path, required=True, help="1.illumination_correction/config_files/config.yml")
    ap.add_argument("--s3-base", default=DEFAULT_S3_BASE)
    ap.add_argument("--mapping-out", type=Path)
    ap.add_argument("--mapping-append", action="store_true", help="Append to --mapping-out (one run per round)")
    args = ap.parse_args()

    channels = yaml.safe_load(args.channel_config.read_text())["channels"]
    name_to_stain = {normalize_channel_name(k): v for k, v in channels.items()}
    stains = list(name_to_stain.values())

    manifest = load_manifest(args.manifest)
    root = manifest.root(args.target)
    s3_root = manifest.s3_root(args.s3_base)
    mapping = []

    for p in manifest.plates:
        measurement = MEASUREMENT_RE.search(p.full_plate_name)
        if not measurement:
            sys.exit(f"No MeasurementN in {p.full_plate_name}")
        measurement = measurement.group(1)
        reimage = REIMAGE_PARENT_RE.match(p.raw_source.parent.name)
        s3_images = f"{s3_root}/images/{p.batch}/images/{p.full_plate_name}/Images"

        sites = parse_index_xml(p.raw_source / "Images", name_to_stain)
        meta = sorted({k for s in sites for k in s if k.startswith("Metadata_")})
        rows = [
            {
                **{f"URL_{st}": f"{s3_images}/{s[f'FileName_{st}']}" for st in stains},
                "Metadata_Plate": p.plate_name,
                **{c: s[c] for c in meta},
                "Metadata_Reimaged": str(bool(reimage)),
            }
            for s in sites
        ]
        url_cols = [f"URL_{st}" for st in stains]
        out_dir = root / "workspace" / "load_data_csv" / p.batch / p.plate_name
        write_csv(out_dir / f"load_data_{measurement}.csv", url_cols + ["Metadata_Plate", *meta, "Metadata_Reimaged"], rows)

        illum_dir = root / "images" / p.batch / "illum" / p.plate_name
        illum = sorted(f.stem.removeprefix(f"{p.plate_name}_Illum") for f in illum_dir.glob(f"{p.plate_name}_Illum*.npy"))
        if illum:
            illum_urls = {
                f"URL_Illum{s}": f"{s3_root}/images/{p.batch}/illum/{p.plate_name}/{p.plate_name}_Illum{s}.npy" for s in illum
            }
            write_csv(
                out_dir / f"load_data_{measurement}_with_illum.csv",
                url_cols + ["Metadata_Plate", *meta, *illum_urls, "Metadata_Reimaged"],
                [{**r, **illum_urls} for r in rows],
            )
        print(f"{p.batch}/{p.plate_name}/load_data_{measurement}.csv: {len(rows)} rows{' (+ _with_illum)' if illum else ''}")
        mapping.append(
            dict(zip(MAPPING_FIELDS, [p.batch, p.plate_name, p.full_plate_name, measurement, bool(reimage),
                                      reimage.group("cell_line") if reimage else "", len(rows)]))
        )

    if args.mapping_out:
        append = args.mapping_append and args.mapping_out.exists()
        args.mapping_out.parent.mkdir(parents=True, exist_ok=True)
        with args.mapping_out.open("a" if append else "w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=MAPPING_FIELDS)
            if not append:
                writer.writeheader()
            writer.writerows(mapping)


if __name__ == "__main__":
    main()

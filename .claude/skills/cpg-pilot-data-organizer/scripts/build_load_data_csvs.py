#!/usr/bin/env python3
"""Build the per-plate (analysis) LoadData CSVs for every plate in a manifest.

Input: the pipeline's merged `<plate>_concatenated.csv` (pe2loaddata output with reimaged wells
already folded in; local FileName_/PathName_ columns). Output under workspace/:

    load_data_csv_analysis/<batch>/<plate>/load_data[_with_illum].csv
        URL_<Channel> columns only (s3://cellpainting-gallery/...), plus Metadata_*
    load_data_csv_analysis_orig/<batch>/<plate>/load_data[_with_illum].csv
        the same rows with local FileName_/PathName_ columns and no URL_ columns

Each row's local path is resolved to its CPG location through the manifest, so a plate whose
wells come from several scan folders gets the right URL per row. Nothing is written for a plate
if any path fails to resolve. `_with_illum` files are written only when the plate's illum
files exist in the mirror (images/<batch>/illum/<plate>/).

    python build_load_data_csvs.py MANIFEST --target T --loaddata-dir .../loaddata_csvs/Round_1_data
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from cpg_lib import DEFAULT_S3_BASE, Manifest, load_manifest


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def url_resolver(manifest: Manifest, s3_base: str):
    """Return a function mapping (local dir, filename) -> S3 URL, or None if unmatched."""
    prefixes = sorted(
        ((str(p.raw_source), f"{manifest.s3_root(s3_base)}/images/{p.batch}/images/{p.full_plate_name}") for p in manifest.plates),
        key=lambda t: -len(t[0]),
    )

    def resolve(local_dir: str, filename: str) -> str | None:
        for raw, s3_dir in prefixes:
            if local_dir == raw or local_dir.startswith(raw + "/"):
                return f"{s3_dir}{local_dir[len(raw):]}/{filename}"
        return None

    return resolve


def build_plate(manifest, resolve, csv_path, batch, plate, root, s3_base) -> None:
    with csv_path.open(newline="") as fh:
        reader = csv.DictReader(fh)
        fields, rows = reader.fieldnames, list(reader)
    if any(r["Metadata_Plate"] != plate for r in rows):
        raise ValueError(f"{csv_path}: Metadata_Plate does not match {plate}")

    channels = [c.removeprefix("PathName_") for c in fields if c.startswith("PathName_")]
    url_cols = [f"URL_{ch}" for ch in channels]
    meta = [c for c in fields if c.startswith("Metadata_")]

    url_rows, unresolved = [], []
    for i, r in enumerate(rows):
        out = {c: r[c] for c in meta}
        for ch in channels:
            url = resolve(r[f"PathName_{ch}"], r[f"FileName_{ch}"])
            if url is None:
                unresolved.append(f"row {i} {ch}: {r[f'PathName_{ch}']}")
            out[f"URL_{ch}"] = url
        url_rows.append(out)
    if unresolved:
        raise ValueError(f"{len(unresolved)} path(s) not in manifest, e.g. {unresolved[:3]}")

    analysis = root / "workspace" / "load_data_csv_analysis" / batch / plate
    orig = root / "workspace" / "load_data_csv_analysis_orig" / batch / plate
    write_csv(orig / "load_data.csv", fields, rows)
    write_csv(analysis / "load_data.csv", url_cols + meta, url_rows)

    illum_dir = root / "images" / batch / "illum" / plate
    stains = sorted(f.stem.removeprefix(f"{plate}_Illum") for f in illum_dir.glob(f"{plate}_Illum*.npy"))
    if not stains:
        print(f"{batch}/{plate}: {len(rows)} rows (no illum, skipped _with_illum)")
        return

    # Column order matches pe2loaddata --illum: images, metadata, illum (alphabetical), Metadata_Reimaged last.
    tail = ["Metadata_Reimaged"] if "Metadata_Reimaged" in meta else []
    meta_head = [c for c in meta if c not in tail]
    orig_images = [c for c in fields if c.startswith(("FileName_Orig", "PathName_Orig"))]
    illum_s3 = f"{manifest.s3_root(s3_base)}/images/{batch}/illum/{plate}"

    orig_illum_cols = [c for s in stains for c in (f"FileName_Illum{s}", f"PathName_Illum{s}")]
    orig_illum = {}
    for s in stains:
        orig_illum[f"FileName_Illum{s}"] = f"{plate}_Illum{s}.npy"
        orig_illum[f"PathName_Illum{s}"] = str(illum_dir)
    write_csv(
        orig / "load_data_with_illum.csv",
        orig_images + meta_head + orig_illum_cols + tail,
        [{**{c: r[c] for c in orig_images + meta}, **orig_illum} for r in rows],
    )

    url_illum = {f"URL_Illum{s}": f"{illum_s3}/{plate}_Illum{s}.npy" for s in stains}
    write_csv(
        analysis / "load_data_with_illum.csv",
        url_cols + meta_head + list(url_illum) + tail,
        [{**r, **url_illum} for r in url_rows],
    )
    print(f"{batch}/{plate}: {len(rows)} rows (+ _with_illum)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--target", type=Path, required=True)
    ap.add_argument("--loaddata-dir", type=Path, required=True, help="Folder of <plate>_concatenated.csv files")
    ap.add_argument("--s3-base", default=DEFAULT_S3_BASE)
    args = ap.parse_args()

    manifest = load_manifest(args.manifest)
    resolve = url_resolver(manifest, args.s3_base)
    root = manifest.root(args.target)
    failures = []
    for plate, batch in manifest.plate_batches().items():
        csv_path = args.loaddata_dir / f"{plate}_concatenated.csv"
        try:
            build_plate(manifest, resolve, csv_path, batch, plate, root, args.s3_base)
        except (OSError, ValueError, KeyError) as e:
            failures.append(f"{plate}: {e}")
    if failures:
        sys.exit("Failed:\n" + "\n".join(f"  {f}" for f in failures))


if __name__ == "__main__":
    main()

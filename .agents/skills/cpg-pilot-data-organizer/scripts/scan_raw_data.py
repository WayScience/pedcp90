#!/usr/bin/env python3
"""Draft a manifest from one round's raw folder. Review the output before using it.

Recognized layouts (each pools the base scan and all reimages of a plate design into one batch):

    Rounds 2-4: <raw>/Plate <N> All Cell Lines/<barcode>__...   -> batch <Round>_Plate<N>
                <raw>/Plate <N> <CellLine> Reimage/<barcode>__...
    Round 1:    <raw>/<barcode>__...                            -> batch <Round>
                <raw>/<YYYYMMDD>_<CellLine>_Re-imaged/<barcode>__...

Unrecognized folders are reported on stderr, not guessed at.

    python scan_raw_data.py --raw-dir /media/18tbdrive/ALSF_pilot_data/Round_2_data --round-label Round2 --out -
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

PLATE_DIR_RE = re.compile(r"^Plate\s+(\d+)\s+(?:All\s+Cell\s+Lines|.+?\s+Reimage)$", re.IGNORECASE)
DATED_REIMAGE_RE = re.compile(r"^\d{8}_.+?_Re-?imaged?$", re.IGNORECASE)


def subdirs(path: Path) -> list[Path]:
    return sorted(p for p in path.iterdir() if p.is_dir())


def scan(raw_dir: Path, round_label: str) -> dict[str, list[Path]]:
    batches: dict[str, list[Path]] = defaultdict(list)
    for entry in subdirs(raw_dir):
        if m := PLATE_DIR_RE.match(entry.name):
            batches[f"{round_label}_Plate{m.group(1)}"] += subdirs(entry)
        elif DATED_REIMAGE_RE.match(entry.name):
            batches[round_label] += subdirs(entry)
        elif "__" in entry.name:
            batches[round_label].append(entry)
        else:
            print(f"SKIPPED (unrecognized): {entry.name}", file=sys.stderr)
    return batches


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--round-label", required=True, help="e.g. Round2")
    ap.add_argument("--project-id", default="cpg0041-pccma")
    ap.add_argument("--source-id", default="alexslemonade")
    ap.add_argument("--out", required=True, help="Output YAML path, or - for stdout")
    args = ap.parse_args()

    batches = scan(args.raw_dir, args.round_label)
    if not batches:
        sys.exit(f"No recognized plate folders under {args.raw_dir}")

    lines = [f"project_id: {args.project_id}", f"source_id: {args.source_id}", "batches:"]
    for name, plates in sorted(batches.items()):
        lines += [f"  - batch_name: {name}", "    plates:"]
        lines += [f'      - raw_source: "{p}"' for p in sorted(plates)]
    text = "\n".join(lines) + "\n"

    print(f"{len(batches)} batch(es), {sum(map(len, batches.values()))} raw folder(s)", file=sys.stderr)
    if args.out == "-":
        print(text, end="")
    else:
        Path(args.out).write_text(text)


if __name__ == "__main__":
    main()

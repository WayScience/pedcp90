"""Shared helpers: manifest parsing, CPG naming rules, and rerun-safe file placement."""

from __future__ import annotations

import errno
import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_S3_BASE = "s3://cellpainting-gallery"


def sanitize_name(name: str) -> str:
    """Drop whitespace and anything other than letters, digits, `_` and `-`.

    Whitespace is removed rather than replaced ("Measurement 2" -> "Measurement2").
    """
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", re.sub(r"\s+", "", name))
    if not cleaned:
        raise ValueError(f"{name!r} sanitized to an empty string")
    return cleaned


def derive_plate_name(full_plate_name: str) -> str:
    """`BR00143976__2024-07-04T16_04_45-Measurement2` -> `BR00143976` (text before the first `__`)."""
    return full_plate_name.split("__", 1)[0]


@dataclass(frozen=True)
class Plate:
    """One raw scan folder and where it lands in the CPG tree."""

    batch: str
    raw_source: Path
    full_plate_name: str
    plate_name: str


@dataclass
class Manifest:
    project_id: str
    source_id: str
    plates: list[Plate]

    def root(self, target: Path) -> Path:
        """Local `<target>/<project_id>/<source_id>` folder."""
        return target / self.project_id / self.source_id

    def s3_root(self, s3_base: str = DEFAULT_S3_BASE) -> str:
        return f"{s3_base.rstrip('/')}/{self.project_id}/{self.source_id}"

    def plate_batches(self) -> dict[str, str]:
        """{plate_name: batch}. Every plate must belong to exactly one batch."""
        mapping: dict[str, str] = {}
        for p in self.plates:
            if mapping.setdefault(p.plate_name, p.batch) != p.batch:
                raise ValueError(
                    f"Plate {p.plate_name} appears in batches {mapping[p.plate_name]} and {p.batch}; "
                    "pool every scan of a plate into one batch."
                )
        return dict(sorted(mapping.items()))


MANIFEST_KEYS = {"project_id", "source_id", "batches"}
BATCH_KEYS = {"batch_name", "plates"}
PLATE_KEYS = {"raw_source"}
PLATE_OPTIONAL_KEYS = {"full_plate_name", "plate_name"}


def _check_keys(entry: object, required: set[str], optional: set[str], where: str) -> None:
    """Raise if `entry` is not a mapping, misses a required key, or has an unknown (e.g. misspelled) key."""
    if not isinstance(entry, dict):
        raise ValueError(f"{where}: expected a mapping, got {type(entry).__name__}")
    if missing := required - entry.keys():
        raise ValueError(f"{where}: missing key(s) {sorted(missing)}")
    if unknown := entry.keys() - required - optional:
        raise ValueError(f"{where}: unknown key(s) {sorted(unknown)}; allowed: {sorted(required | optional)}")


def load_manifest(path: Path) -> Manifest:
    """Parse and check a manifest (YAML or JSON). See assets/manifest_round*.yaml for the schema."""
    text = Path(path).read_text()
    data = yaml.safe_load(text) if Path(path).suffix in (".yaml", ".yml") else json.loads(text)
    _check_keys(data, MANIFEST_KEYS, set(), str(path))

    project_id = data["project_id"].lower()
    if not re.fullmatch(r"[a-z0-9_-]+", project_id):
        raise ValueError(f"Invalid project_id {data['project_id']!r}")
    if not data["batches"]:
        raise ValueError(f"{path}: 'batches' is empty")

    plates = []
    seen: dict[tuple[str, str], Path] = {}
    for i, batch in enumerate(data["batches"]):
        _check_keys(batch, BATCH_KEYS, set(), f"{path}: batches[{i}]")
        batch_name = sanitize_name(batch["batch_name"])
        if not batch["plates"]:
            raise ValueError(f"{path}: batch {batch_name} has no plates")
        for j, entry in enumerate(batch["plates"]):
            _check_keys(entry, PLATE_KEYS, PLATE_OPTIONAL_KEYS, f"{path}: {batch_name} plates[{j}]")
            raw_source = Path(entry["raw_source"])
            full_plate_name = sanitize_name(entry.get("full_plate_name") or raw_source.name)
            plate_name = entry.get("plate_name") or derive_plate_name(full_plate_name)
            # Two entries with the same name (a repeated raw_source, or names that differ only by
            # spaces) would land in one folder.
            if (key := (batch_name, full_plate_name)) in seen:
                raise ValueError(
                    f"{path}: {batch_name}/{full_plate_name} comes from more than one entry "
                    f"({seen[key]} and {raw_source})"
                )
            seen[key] = raw_source
            plates.append(Plate(batch_name, raw_source, full_plate_name, plate_name))

    manifest = Manifest(project_id, sanitize_name(data["source_id"]), plates)
    manifest.plate_batches()  # raises if a plate is split across batches
    return manifest


def place_file(src: Path, dst: Path, hardlink: bool) -> str:
    """Copy or hardlink `src` to `dst`, skipping files already placed by an earlier run.

    Returns "placed" or "skipped". Raises if `dst` exists with a different size, or if a
    hardlink crosses filesystems.
    """
    if dst.exists():
        if dst.samefile(src) or dst.stat().st_size == src.stat().st_size:
            return "skipped"
        raise FileExistsError(f"{dst} exists with a different size than {src}; remove it first.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if hardlink:
        try:
            os.link(src, dst)
        except OSError as e:
            if e.errno == errno.EXDEV:
                raise OSError(f"Cannot hardlink across filesystems ({src} -> {dst}); drop --hardlink.") from e
            raise
    else:
        shutil.copy2(src, dst)
    return "placed"

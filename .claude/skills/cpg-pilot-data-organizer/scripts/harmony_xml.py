"""Parse a Harmony/Opera Phenix Index.xml into LoadData-style rows (one per site).

Used instead of pe2loaddata 0.2.0, which raises `KeyError: 'Brightfieldhigh'` on this
project's data: it strips spaces from XML channel names in one code path but not the other.

Channels are matched by NAME from each acquisition's own <Maps> block, never by channel ID,
because channel IDs are not stable across imaging sessions (e.g. AGP is ch3 in some scans of
BR00143976 and ch4 in others). Metadata_ChannelID is omitted since it varies by channel.
"""

from __future__ import annotations

import re
import string
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{43B2A954-E3C3-47E1-B392-6635266B0DD3/HarmonyV7}"
SITE_FIELDS = ("Row", "Col", "FieldID", "PlaneID", "PositionX", "PositionY", "PositionZ", "AbsPositionZ")


def normalize_channel_name(name: str) -> str:
    """Remove whitespace so config.yml names match XML ChannelName text ("Brightfield high")."""
    return re.sub(r"\s+", "", name)


def channel_names(root: ET.Element) -> dict[str, str]:
    """{ChannelID: ChannelName} from the <Maps> entries that carry a ChannelName."""
    names = {
        entry.get("ChannelID"): entry.findtext(f"{NS}ChannelName")
        for entry in root.iterfind(f"{NS}Maps/{NS}Map/{NS}Entry")
        if entry.get("ChannelID") and entry.findtext(f"{NS}ChannelName")
    }
    if not names:
        raise ValueError("No ChannelID -> ChannelName entries in Index.xml <Maps>")
    return names


def parse_index_xml(images_dir: Path, name_to_stain: dict[str, str]) -> list[dict]:
    """Return one dict per (Row, Col, FieldID) with FileName_/PathName_<Stain> and Metadata_* keys.

    `name_to_stain` keys must be normalized channel names. Raises if a configured stain is
    absent from the XML or any site is missing a stain.
    """
    index_xml = images_dir / "Index.xml"
    root = ET.parse(index_xml).getroot()

    names = channel_names(root)
    id_to_stain = {cid: name_to_stain[normalize_channel_name(n)] for cid, n in names.items() if normalize_channel_name(n) in name_to_stain}
    expected = set(name_to_stain.values())
    if missing := expected - set(id_to_stain.values()):
        raise ValueError(f"{index_xml}: no channel for {sorted(missing)} (channels: {sorted(names.values())})")

    sites: dict[tuple[str, str, str], dict] = {}
    for image in root.iterfind(f"{NS}Images/{NS}Image"):
        stain = id_to_stain.get(image.findtext(f"{NS}ChannelID"))
        if stain is None:
            continue
        values = {f: image.findtext(f"{NS}{f}") for f in SITE_FIELDS}
        key = (values["Row"], values["Col"], values["FieldID"])
        site = sites.setdefault(key, {
            "Metadata_Well": f"{string.ascii_uppercase[int(values['Row']) - 1]}{int(values['Col']):02d}",
            "Metadata_Site": values["FieldID"],
            **{f"Metadata_{f}": v for f, v in values.items()},
        })
        site[f"FileName_{stain}"] = image.findtext(f"{NS}URL")
        site[f"PathName_{stain}"] = str(images_dir)

    for key, site in sites.items():
        if missing := expected - {k.removeprefix("FileName_") for k in site if k.startswith("FileName_")}:
            raise ValueError(f"{index_xml}: site {key} missing {sorted(missing)}")
    return list(sites.values())

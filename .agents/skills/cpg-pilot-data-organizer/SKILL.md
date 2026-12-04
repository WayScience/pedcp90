---
name: cpg-pilot-data-organizer
description: Builds the Cell Painting Gallery (CPG) deposit for the pediatric cancer pilot (cpg0041-pccma, source alexslemonade). Takes raw Opera Phenix/Harmony plate folders plus this repo's illum, profiles and platemaps, lays them out in CPG's project/source/batch/plate structure, writes load_data CSVs and platemap metadata, validates the result, and documents the upload to the CPG staging bucket. Use for anything about cpg0041-pccma, the Round 1-4 pilot deposit, adding a round or screen to CPG, regenerating load_data_csv or metadata, or CPG folder/naming rules.
---

# CPG pilot data organizer

Builds a local mirror of the `cpg0041-pccma` deposit that is synced as-is to CPG staging.
Everything is driven by the manifests in `assets/` (one per round), which list every raw scan
folder and the batch it belongs to. Read `references/cpg_data_structure.md` for general CPG
rules and `references/pccma_project_notes.md` for project facts, decisions and open questions.

## Deposited layout

```text
<target>/cpg0041-pccma/alexslemonade/
├── images/<batch>/
│   ├── images/<full-plate-name>/          # raw scan folder, unchanged (Images/, Assaylayout/, FFC_Profile/)
│   └── illum/<plate>/<plate>_Illum<Channel>.npy
└── workspace/
    ├── load_data_csv/<batch>/<plate>/load_data_<MeasurementN>[_with_illum].csv
    ├── load_data_csv_analysis/<batch>/<plate>/load_data[_with_illum].csv
    ├── load_data_csv_analysis_orig/<batch>/<plate>/load_data[_with_illum].csv
    ├── metadata/platemaps/<batch>/barcode_platemap.csv
    │                             /platemap/<Plate_Map_Name>.txt
    └── profiles/<batch>/<plate>/<plate>_{bulk*,converted,cleaned,sc_*}.parquet
```

- **batch** = one plate design: `Round1`, `Round2_Plate3` ... `Round4_Plate13` (12 batches).
  A batch pools the base "All Cell Lines" scan and every reimage pass of its barcodes, because
  illum and analysis were computed once per barcode over all of its scans.
- **full-plate-name** = raw folder name with whitespace removed
  (`BR00143976__2024-07-04T16_04_45-Measurement2`); **plate** = text before `__` (`BR00143976`).
  A reimaged plate has several sibling scan folders.
- **load_data CSVs** (URL columns point at `s3://cellpainting-gallery/...`, never staging):
  - `load_data_csv_analysis`: one per plate, the deduplicated rows actually analyzed
    (reimaged wells replace originals), `URL_` columns only. This is CPG's required 1:1 load_data.
  - `load_data_csv_analysis_orig`: the same rows with local `FileName_`/`PathName_` paths.
  - `load_data_csv`: one per raw scan folder, every image present, read from `Index.xml`.
  - `_with_illum` siblings add `URL_Illum<Channel>` (or local illum paths), alphabetical by channel.
- **metadata**: `barcode_platemap.csv` (`Assay_Plate_Barcode,Plate_Map_Name,time_point`) and
  tab-separated `platemap/*.txt` (`plate_map_name`, `well_position`, then the platemap columns).
- **profiles**: pipeline parquet files with their original names.

## Workflow

1. **Manifest.** Rounds 1-4 are done (`assets/manifest_round{1..4}.yaml`). For a new round, draft
   one with `scripts/scan_raw_data.py`, review it with the user, and save it next to the others.
   Never infer rounds from folder names: Round 1 lives under `SN0313537`, not "Round 1".
2. **Dry run** (from this folder; prints every planned placement, changes nothing):
   `./cpg_pilot_transfer.sh`
3. **Build:** `./cpg_pilot_transfer.sh --execute`. Hardlinks everything (the drive is nearly full
   and single-cell parquet is 1-13 GB per file), writes metadata and all load_data CSVs, then
   runs the validator. Every step skips files already in place, so reruns are safe. Limit with
   `ROUNDS="3 4"`; change the mirror location with `TARGET=...`. The user runs this in their own
   terminal (about 1 TB of images).
4. **Validate** (also run by step 3): `python scripts/validate_structure.py <target>/cpg0041-pccma`.
   Fix every FAIL before uploading.
5. **Upload.** The user runs these with their own credentials. Never handle AWS credentials yourself.

   ```bash
   # 12-hour token scoped to our prefix (credentials come from Erin Weisbart / Shantanu Singh)
   aws s3control get-data-access --account-id 309624411020 \
     --target "s3://staging-cellpainting-gallery/cpg0041-pccma/*" \
     --permission READWRITE --duration-seconds 43200 --region us-east-1
   # export AccessKeyId / SecretAccessKey / SessionToken as AWS_* env vars, then:
   aws s3 sync <target>/cpg0041-pccma s3://staging-cellpainting-gallery/cpg0041-pccma/ --region us-east-1
   ```

   `sync` resumes where it stopped if the token expires. Compare object counts
   (`find <target>/cpg0041-pccma -type f | wc -l` against `aws s3 ls --recursive ... | wc -l`), then
   tell the maintainers in [discussion #98](https://github.com/broadinstitute/cellpainting-gallery/discussions/98).

## Scripts

All scripts take a manifest and `--target`, and default to a dry run where they move data.

| Script | Writes |
| --- | --- |
| `reorganize.py` | `images/<batch>/images/<full-plate-name>/` (`--execute [--hardlink]`) |
| `relocate_illum_and_profiles.py` | `images/<batch>/illum/<plate>/`, `workspace/profiles/<batch>/<plate>/` |
| `relocate_metadata.py` | `workspace/metadata/platemaps/<batch>/` from `0.download_data/metadata/platemaps/` |
| `build_load_data_csvs.py` | `load_data_csv_analysis[_orig]/` from `1.illumination_correction/loaddata_csvs/*/<plate>_concatenated.csv` |
| `generate_full_load_data_csv.py` | `load_data_csv/` from each scan's `Images/Index.xml` (via `harmony_xml.py`) |
| `validate_structure.py` | nothing; checks naming and 1:1 images/illum/load_data/metadata per plate |
| `scan_raw_data.py` | a draft manifest for a raw round folder |
| `cpg_lib.py` | shared manifest parsing, naming rules, rerun-safe file placement |

Channels are matched by name through `1.illumination_correction/config_files/config.yml`, never
by channel number (channel IDs change between imaging sessions). `harmony_xml.py` replaces
pe2loaddata for `load_data_csv/` because pe2loaddata 0.2.0 fails on channel names with spaces.

## Check every time

- Source id is `alexslemonade`, not `broad`.
- `SN0306333` (Atlas) and `incomplete-broken-data/` are not part of this deposit.
- Nothing local-only (e.g. `scratch/`) goes inside the mirror.
- Platemaps come from `main`'s `0.download_data/metadata/platemaps/` (CPG column names).

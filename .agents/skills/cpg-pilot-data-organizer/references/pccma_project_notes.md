# cpg0041-pccma project notes

Maintainer thread: [cellpainting-gallery discussion #98](https://github.com/broadinstitute/cellpainting-gallery/discussions/98).
Contacts: Erin Weisbart (@ErinWeisbart) and Shantanu Singh (@shntnu) for CPG;
Jenna Tomkinson (@jenna-tomkinson) for the Way Lab.

## Identifiers and sources

- Project `cpg0041-pccma`, source `alexslemonade` (not `broad`, even though imaging used Broad's
  Opera Phenix).
- Raw data: `/media/18tbdrive/ALSF_pilot_data/`
  - `SN0313537/` = Round 1: bare barcode folders plus `YYYYMMDD_<CellLine>_Re-imaged/` reimages.
  - `Round_{2,3,4}_data/`: `Plate <N> All Cell Lines/` and `Plate <N> <CellLine> Reimage/`, each
    holding one `<barcode>__<timestamp>-Measurement <N>` folder per barcode.
  - Excluded: `SN0306333/` (Atlas) and `incomplete-broken-data/`.
- Pipeline inputs from this repo (all gitignored, local only):
  - `1.illumination_correction/illum_directory/Round_N_data/<plate>/`
  - `1.illumination_correction/loaddata_csvs/Round_N_data/<plate>_concatenated.csv`
  - `3.preprocessing_features/data/{bulk,converted,cleaned,single_cell}_profiles/Round_N_data/`
- Platemaps: `0.download_data/metadata/platemaps/` (13 designs; `Round1` uses two of them).
- Local mirror: `/media/18tbdrive/cpg_pilot_transfer/`. Hardlinked to the raw data on the same
  drive, so it uses almost no extra space.

## Contents (verified 2026-12-04)

12 batches, 39 plates, 160 raw scan folders. Round1 has 6 plates, Round2 6, Round3 12, Round4 15.
`validate_structure.py` passes 516/516 checks. Rerunning every script reproduces the mirror's
load_data CSVs and metadata exactly (metadata compared ignoring line endings).

## Decisions

- **Batch = plate design** (2026-09-02, following Erin's suggestion in #98). Illumination
  correction and analysis pooled every scan of a barcode (base and all reimages), so all of a
  plate's scans share one batch. This replaced 54 per-reimage batches. The 42 obsolete batch
  folders are gone from the local mirror.
- **Reimage merge.** `0.create_loaddata_csvs` concatenates a barcode's scans, sorts reimaged rows
  first, and keeps the first row per Well+Site, so reimaged wells replace the original images.
  `load_data_csv_analysis` holds exactly these rows. This is correct because each reimage folder
  targets one cell line's wells and no well belongs to two cell lines.
- **Three load_data variants** (2026-10-27). The maintainers were confused that `images/` is
  organized per scan folder while load_data was per plate. So `load_data_csv/` is per scan folder
  (complete, from `Index.xml`), `load_data_csv_analysis/` is per plate (what was analyzed, URLs
  only), and `load_data_csv_analysis_orig/` has the same rows with local paths. The URL-only and
  local-path split follows cpg0037-oasis. The bare `load_data_csv` name was given to the
  per-scan variant at Jenna's request.
- **Index.xml instead of pe2loaddata for `load_data_csv/`.** pe2loaddata 0.2.0 fails with
  `KeyError: 'Brightfieldhigh'`. Splitting the deduplicated per-plate CSV by scan folder would
  drop superseded wells (BR00143976's base scan has 2160 images, but only 1473 survive the merge).
- **Illum once per plate**, inside the plate's single batch, and shared by all of its scans.
- **Profiles** are deposited as parquet with pipeline names (`_bulk*`, `_converted`, `_cleaned`,
  `_sc_*`), not renamed to CPG's `.csv.gz` convention.
- **Metadata** uses `main`'s platemaps (CPG column names, media/empty wells as `NaN`) and keeps
  `time_point` as a third `barcode_platemap.csv` column.

## Open items

- Confirm with the maintainers that parquet profiles, including single-cell parquet in
  `profiles/` (CPG documents no location for it), are acceptable.
- Confirm staging matches the local mirror after the 2026-09-02 batch restructure and the
  2026-10-27 load_data split: no obsolete per-reimage batches, and matching object counts.
- `load_data_csv_analysis_orig/` contains local `/media/18tbdrive/...` paths but sits inside the
  mirror, so a full `aws s3 sync` uploads it. Ask the maintainers whether they want it; if not,
  sync with `--exclude "*/load_data_csv_analysis_orig/*"`.
- Per-experiment and per-channel metadata for the CPG harmonized ontology is requested in #98. A
  draft is in `scratch/cpg0041_pccma_pilot_data_per_experiment_channel.md`; `CP_Version` and
  `Cell_Line_Modification` are still unknown.
- `backend/` and `analysis/` (CellProfiler SQLite and per-site CSVs) are not deposited.
- 7 of the uploaded metadata files have CRLF line endings and the rest LF (cosmetic).
  `relocate_metadata.py` writes LF.

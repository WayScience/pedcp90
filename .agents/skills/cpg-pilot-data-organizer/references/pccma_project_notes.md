# cpg0041-pccma project notes

Discussion with the maintainers: [cellpainting-gallery discussion #98](https://github.com/broadinstitute/cellpainting-gallery/discussions/98).
Contacts: Erin Weisbart (@ErinWeisbart) and Shantanu Singh (@shntnu) for CPG. Jenna Tomkinson (@jenna-tomkinson) for the Way Lab.

## Names and data locations

- The project is `cpg0041-pccma`.
  The source is `alexslemonade`, not `broad`, although the imaging used the Broad Opera Phenix.
- The raw data is in `/media/18tbdrive/ALSF_pilot_data/`:
  - `SN0313537/` is Round 1.
    It has barcode folders and reimage folders named `YYYYMMDD_<CellLine>_Re-imaged/`.
  - `Round_{2,3,4}_data/` has `Plate <N> All Cell Lines/` and `Plate <N> <CellLine> Reimage/` folders.
    Each of these folders has one `<barcode>__<timestamp>-Measurement <N>` folder for each barcode.
  - `SN0306333/` (Atlas) and `incomplete-broken-data/` are not part of the deposit.
- The pipeline outputs in this repository are local only, because git ignores them:
  - `1.illumination_correction/illum_directory/Round_N_data/<plate>/`
  - `1.illumination_correction/loaddata_csvs/Round_N_data/<plate>_concatenated.csv`
  - `3.preprocessing_features/data/{bulk,converted,cleaned,single_cell}_profiles/Round_N_data/`
- The platemaps are in `0.download_data/metadata/platemaps/`.
  There are 13 plate designs, and `Round1` uses two of them.
- The local copy of the deposit is in `/media/18tbdrive/cpg_pilot_transfer/`.
  Its files are hardlinks to the raw data on the same drive, so it uses almost no more disk space.
- The `/media/18tbdrive/` paths are on the original workstation.
  If a path does not exist, ask the user for the correct path.
  The `raw_source` paths in the manifests and the `TARGET` default in `cpg_pilot_transfer.sh` use the same drive, so update them too, or set `TARGET=...`.

## Contents on 2026-12-04

The local copy has 12 batches, 39 plates, and 160 raw scan folders.
Round1 has 6 plates, Round2 has 6, Round3 has 12, and Round4 has 15.
`validate_structure.py` passes 516 of 516 tests.
When the scripts run again, they make load_data CSVs and metadata that are the same as the local copy.
The metadata comparison ignores line endings.

## Decisions

- A batch is one plate design (2026-09-02, after a suggestion from Erin in #98).
  The pipeline calculated illumination correction and analysis from all scans of a barcode together.
  Thus all scans of a plate are in one batch.
  This change replaced 54 batches that had one batch for each reimage.
  The 42 old batch folders are not in the local copy.
- The notebook `0.create_loaddata_csvs` merges the reimages.
  It joins the scans of a barcode and sorts the reimaged rows first.
  Then it keeps the first row for each Well and Site, so reimaged wells replace the first images.
  `load_data_csv_analysis` has these rows.
  This method is correct because each reimage folder has the wells of one cell line, and each well has only one cell line.
- The deposit has three types of load_data CSV (2026-10-27).
  The maintainers did not understand why `images/` has one folder for each scan but load_data has one file for each plate.
  Now `load_data_csv/` has one complete file for each scan, from `Index.xml`.
  `load_data_csv_analysis/` has one file for each plate, with the analyzed rows and only URLs.
  `load_data_csv_analysis_orig/` has the same rows with local paths.
  The separate URL and local-path folders follow the cpg0037-oasis deposit.
  Jenna asked for the name `load_data_csv` for the type with one file for each scan.
- `load_data_csv/` comes from `Index.xml`, not from pe2loaddata.
  pe2loaddata 0.2.0 fails with `KeyError: 'Brightfieldhigh'`.
  The per-plate CSV cannot be divided by scan folder, because the merge removed the replaced wells.
  For example, the first scan of BR00143976 has 2160 images, but only 1473 stay after the merge.
- Each plate has one set of illumination files in its batch.
  All scans of the plate use this set.
- The profiles are parquet files with the pipeline names (`_bulk*`, `_converted`, `_cleaned`, `_sc_*`).
  They do not use the CPG `.csv.gz` names.
- The metadata uses the platemaps on `main`.
  These platemaps have the CPG column names and show media and empty wells as `NaN`.
  `barcode_platemap.csv` keeps `time_point` as a third column.

## Open items

- Ask the maintainers if parquet profiles are acceptable.
  This includes the single-cell parquet files in `profiles/`, because CPG gives no location for single-cell parquet.
- Make sure that staging is the same as the local copy after the batch change on 2026-09-02 and the load_data change on 2026-10-27.
  Staging must have no old reimage batches, and the object counts must be equal.
- `load_data_csv_analysis_orig/` has local `/media/18tbdrive/...` paths.
  It is in the deposit folder, so a full `aws s3 sync` uploads it.
  Ask the maintainers if they want it.
  If they do not want it, add `--exclude "*/load_data_csv_analysis_orig/*"` to the sync command.
- In #98, the maintainers ask for metadata about each experiment and each channel for the CPG harmonized ontology.
  A draft is in `scratch/cpg0041_pccma_pilot_data_per_experiment_channel.md`.
  The values for `CP_Version` and `Cell_Line_Modification` are not known yet.
- The deposit does not include `backend/` or `analysis/` (the CellProfiler SQLite files and the CSV files for each site).
- 7 of the uploaded metadata files have CRLF line endings, and the other files have LF.
  This difference does not change the content.
  `relocate_metadata.py` writes LF.

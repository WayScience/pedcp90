# Cell Painting Gallery structure (general rules)

Sources: [data structure](https://broadinstitute.github.io/cellpainting-gallery/data_structure.html),
[contributing](https://broadinstitute.github.io/cellpainting-gallery/contributing_to_cpg.html),
[uploading](https://broadinstitute.github.io/cellpainting-gallery/uploading_to_cpg.html).

This file is a summary and can be out of date.
The naming rules were checked against the sources on 2026-12-07.
If this file differs from the sources, the sources win.
Decisions with the maintainers in `pccma_project_notes.md` win over both.
Tell the user about the difference and update this file.

## Hierarchy

```text
cellpainting-gallery/<project>/<source>/
├── images/<batch>/
│   ├── illum/<plate>/<plate>_Illum<Channel>.npy
│   └── images/<full-plate-name>/...          # raw microscope output, unchanged
├── workspace/
│   ├── analysis/<batch>/<plate>/analysis/<plate>-<well>-<site>/   # CellProfiler CSVs, outlines
│   ├── backend/<batch>/<plate>/<plate>.sqlite, <plate>.csv
│   ├── load_data_csv/<batch>/<plate>/load_data.csv, load_data_with_illum.csv
│   ├── metadata/platemaps/<batch>/barcode_platemap.csv, platemap/<name>.txt
│   └── profiles/<batch>/<plate>/<plate>*.csv.gz
└── workspace_dl/                               # deep-learning embeddings
```

## Naming rules

- A project name uses lowercase letters, digits, `_`, and `-`, for example `cpg0041-pccma`.
  The source is the institution that gives the data.
  A source folder is necessary even when there is only one source.
- Folder names have no spaces.
  The only special characters are `_` and `-`.
- `_` and `-` have no different meaning in CPG.
  Project names use CPG's format `cpgNNNN-<tag>`, with a dash, for example `cpg0041-pccma`.
  Batch names usually use `_`, for example `2021_04_26_Batch1` or `Round2_Plate3`.
  Full plate names keep the characters the microscope used.
- A batch is one folder with no subfolders for other levels.
  Join the levels in one name, such as `Round2_Plate3`.
  Do not put one level inside another, such as `Round2/Plate3`.
  A `YYYY_MM_DD_` prefix is usual but not necessary.
- The full plate name is the name of the acquisition folder.
  The plate name is a short, unique form of it, for example `BR00117035__2021-05-02T16_02_51-Measurement1` becomes `BR00117035`.
  The relation between the two names must be clear.
  All folders in `workspace/` use the plate name.

## Necessary content

- A deposit must have images, metadata that is not blinded, and load_data CSVs.
  The `analysis/`, `backend/`, and `profiles/` folders are optional.
- Each plate must have one load_data CSV and one metadata entry.
  The same files can be in more than one batch.
- A load_data CSV has `URL_<Channel>` columns with full `s3://cellpainting-gallery/...` paths.
  These paths point to the production bucket, although the first upload goes to staging.
  The CSV also has `Metadata_Plate`, `Metadata_Well`, and `Metadata_Site`.
- The deposit cpg0037-oasis keeps the local-path versions in a separate folder, `load_data_csv_orig/`.
  It never puts URL columns and path columns in the same file.
- `barcode_platemap.csv` is comma-separated, with `Assay_Plate_Barcode` (the plate name) and `Plate_Map_Name`.
  Each `platemap/<Plate_Map_Name>.txt` file is tab-separated, with at least `plate_map_name` and `well_position`.

## Process

The user uploads the data to `s3://staging-cellpainting-gallery/<project>/`.
The maintainers give credentials for each project prefix.
They review the data and then move it to the public bucket.
When the data is public, open a pull request that adds the dataset to the cellpainting-gallery README.

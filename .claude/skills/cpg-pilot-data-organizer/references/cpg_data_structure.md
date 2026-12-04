# Cell Painting Gallery structure (general rules)

Sources: [data_structure](https://broadinstitute.github.io/cellpainting-gallery/data_structure.html),
[contributing](https://broadinstitute.github.io/cellpainting-gallery/contributing_to_cpg.html),
[uploading](https://broadinstitute.github.io/cellpainting-gallery/uploading_to_cpg.html).

## Hierarchy

```text
cellpainting-gallery/<project>/<source>/
├── images/<batch>/
│   ├── illum/<plate>/<plate>_Illum<Channel>.npy
│   └── images/<full-plate-name>/...          # raw microscope output, untouched
├── workspace/
│   ├── analysis/<batch>/<plate>/analysis/<plate>-<well>-<site>/   # CellProfiler CSVs, outlines
│   ├── backend/<batch>/<plate>/<plate>.sqlite, <plate>.csv
│   ├── load_data_csv/<batch>/<plate>/load_data.csv, load_data_with_illum.csv
│   ├── metadata/platemaps/<batch>/barcode_platemap.csv, platemap/<name>.txt
│   └── profiles/<batch>/<plate>/<plate>*.csv.gz
└── workspace_dl/                               # deep-learning embeddings
```

## Naming rules

- `project`: lowercase letters, digits, `_`, `-` (e.g. `cpg0041-pccma`). `source`: the
  contributing institution, required even for a single source.
- Folder names: no whitespace, no special characters other than `_` and `-`.
- `batch` is one flat folder (a `YYYY_MM_DD_` prefix is conventional, not required). **No double
  nesting**: concatenate levels (`Round2_Plate3`), never nest them (`Round2/Plate3`).
- `full-plate-name` is the acquisition folder name; `plate` is a short unique form whose
  relationship is obvious (`BR00117035__2021-05-02T16_02_51-Measurement1` -> `BR00117035`).
  `plate` is the name used everywhere in `workspace/`.

## Required content

- Minimum deposit: images, unblinded metadata, and load_data CSVs. `analysis/`, `backend/` and
  `profiles/` are optional.
- Exactly one load_data CSV and one metadata entry per plate (duplication across batches is
  allowed).
- load_data CSVs: `URL_<Channel>` columns holding full `s3://cellpainting-gallery/...` paths
  (the production bucket, even though data is first uploaded to staging), plus `Metadata_Plate`,
  `Metadata_Well`, `Metadata_Site`. The real deposit cpg0037-oasis keeps local-path versions in a
  separate sibling folder (`load_data_csv_orig/`) and never mixes URL and path columns in one file.
- `barcode_platemap.csv`: comma-separated, `Assay_Plate_Barcode` (= `plate`) and
  `Plate_Map_Name`. `platemap/<Plate_Map_Name>.txt`: tab-separated, at least `plate_map_name`
  and `well_position`.

## Process

Upload to `s3://staging-cellpainting-gallery/<project>/` with per-prefix credentials from the
maintainers. They review manually and then move the data to the public bucket. After the data is
public, open a PR adding the dataset to the cellpainting-gallery README.

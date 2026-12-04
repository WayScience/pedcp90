---
name: cpg-pilot-data-organizer
description: Builds the Cell Painting Gallery (CPG) deposit for the pediatric cancer pilot (cpg0041-pccma, source alexslemonade). It puts raw Opera Phenix plate folders and this repository's illumination files, profiles, and platemaps into the CPG folder structure. It writes load_data CSVs and platemap metadata, tests the result, and describes the upload to the CPG staging bucket. Use it for cpg0041-pccma, the Round 1-4 pilot deposit, a new round or screen for CPG, new load_data_csv or metadata files, or CPG folder and naming rules.
---

# CPG pilot data organizer

This skill builds a local copy of the `cpg0041-pccma` deposit. The user then uploads this copy to CPG staging without changes.
The manifests in `assets/` control all steps. A manifest is a YAML list of raw scan folders and their batches. There is one manifest for each round.
For general CPG rules, read `references/cpg_data_structure.md`. For project facts, decisions, and open items, read `references/pccma_project_notes.md`.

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

A batch is one plate design. There are 12 batches: `Round1` and `Round2_Plate3` to `Round4_Plate13`.
Each batch holds the first "All Cell Lines" scan and all reimage scans of its barcodes. The pipeline calculated illumination correction and analysis once for each barcode from all of its scans.

The full plate name is the raw folder name without spaces, for example `BR00143976__2024-07-04T16_04_45-Measurement2`. The plate name is the text before `__`, for example `BR00143976`. A reimaged plate has more than one scan folder.

The deposit has three types of load_data CSV. All URL columns point to `s3://cellpainting-gallery/...`. They never point to the staging bucket.

- `load_data_csv_analysis` has one file for each plate. It holds the rows that the analysis used, after reimaged wells replaced the first images. It has only `URL_` columns. This file is the 1:1 load_data that CPG requires.
- `load_data_csv_analysis_orig` has the same rows with local `FileName_` and `PathName_` columns.
- `load_data_csv` has one file for each raw scan folder. It lists every image in the folder and comes from `Index.xml`.

Each type also has a `_with_illum` file. This file adds the illumination files as `URL_Illum<Channel>` columns or as local paths, in alphabetical order of channel.

The metadata has two parts. `barcode_platemap.csv` has the columns `Assay_Plate_Barcode,Plate_Map_Name,time_point`. Each `platemap/*.txt` file is tab-separated, with `plate_map_name`, `well_position`, and then the platemap columns.
The profiles are the parquet files from the pipeline, with their original names.

## Workflow

1. Prepare the manifest. Rounds 1-4 are complete in `assets/manifest_round{1..4}.yaml`. For a new round, make a draft with `scripts/scan_raw_data.py`. Review the draft with the user and save it in `assets/`. Do not find rounds from folder names. Round 1 is in `SN0313537`, not in a folder named "Round 1".
2. Do a dry run from this folder: `./cpg_pilot_transfer.sh`. It shows each planned file location and changes nothing.
3. Build the deposit: `./cpg_pilot_transfer.sh --execute`. The script uses hardlinks because the drive is almost full and each single-cell parquet file is 1-13 GB. It writes the metadata and all load_data CSVs, and then runs `validate_structure.py`. Each step skips files that are already in place, so you can run it again safely. To process only some rounds, set `ROUNDS="3 4"`. To use a different copy location, set `TARGET=...`. The user must run this command in their own terminal, because the images are approximately 1 TB.
4. Run `python scripts/validate_structure.py <target>/cpg0041-pccma`. Step 3 also runs this script. Correct each FAIL before the upload.
5. Upload the deposit. The user must run these commands with their own credentials. Never handle AWS credentials yourself.

   ```bash
   # 12-hour token for our prefix (credentials come from Erin Weisbart / Shantanu Singh)
   aws s3control get-data-access --account-id 309624411020 \
     --target "s3://staging-cellpainting-gallery/cpg0041-pccma/*" \
     --permission READWRITE --duration-seconds 43200 --region us-east-1
   # export AccessKeyId / SecretAccessKey / SessionToken as AWS_* env vars, then:
   aws s3 sync <target>/cpg0041-pccma s3://staging-cellpainting-gallery/cpg0041-pccma/ --region us-east-1
   ```

   If the token expires, get a new token and run `sync` again. It continues from where it stopped.
   After the upload, compare the object counts. Use `find <target>/cpg0041-pccma -type f | wc -l` for the local copy and `aws s3 ls --recursive ... | wc -l` for the bucket. Then tell the maintainers in [discussion #98](https://github.com/broadinstitute/cellpainting-gallery/discussions/98).

## Scripts

All scripts take a manifest and `--target`. A script that moves data does a dry run unless you add `--execute`.

| Script | Output |
| --- | --- |
| `reorganize.py` | `images/<batch>/images/<full-plate-name>/` (`--execute [--hardlink]`) |
| `relocate_illum_and_profiles.py` | `images/<batch>/illum/<plate>/`, `workspace/profiles/<batch>/<plate>/` |
| `relocate_metadata.py` | `workspace/metadata/platemaps/<batch>/` from `0.download_data/metadata/platemaps/` |
| `build_load_data_csvs.py` | `load_data_csv_analysis[_orig]/` from `1.illumination_correction/loaddata_csvs/*/<plate>_concatenated.csv` |
| `generate_full_load_data_csv.py` | `load_data_csv/` from the `Images/Index.xml` of each scan (with `harmony_xml.py`) |
| `validate_structure.py` | No output. It tests the names, and that each plate has images, illumination files, load_data, and metadata. |
| `scan_raw_data.py` | A draft manifest for one raw round folder |
| `cpg_lib.py` | Shared code for manifests, naming rules, and safe file placement |

The scripts match channels by name through `1.illumination_correction/config_files/config.yml`. They never match channels by number, because channel numbers change between imaging sessions.
`harmony_xml.py` replaces pe2loaddata for `load_data_csv/`. pe2loaddata 0.2.0 fails when a channel name contains a space.

## Before each run

- Make sure that the source is `alexslemonade`, not `broad`.
- Do not include `SN0306333` (Atlas) or `incomplete-broken-data/`.
- Keep local-only files, such as `scratch/`, out of the deposit folder.
- Use the platemaps in `0.download_data/metadata/platemaps/` on `main`. They have the CPG column names.

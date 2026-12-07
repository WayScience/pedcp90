# AGENTS.md

This repository processes Cell Painting images of pediatric cancer cell lines.
It makes single-cell and well-level morphology profiles from the pilot dataset.
For the assay, data, and environments, read [README.md](README.md).
For scientific context and how to cite this work, read [CITATION.cff](CITATION.cff): it has the abstract, authors, software DOI, and the preprint that reports PedCP90.

## Modules

The numbered folders run in order.
Each folder has a README.

| Folder | Purpose |
| --- | --- |
| `0.download_data/` | Data access instructions and platemaps (`metadata/platemaps/`) |
| `1.illumination_correction/` | LoadData CSVs, illumination correction functions, image quality metrics |
| `2.feature_extraction/` | CellProfiler segmentation and feature extraction |
| `3.preprocessing_features/` | Single-cell QC and pycytominer profiles |
| `4.optimization/` | Best seeding density and time point for each cell line |

Large outputs (images, SQLite files, single-cell parquet files) are local only, because git ignores them.

## Skills

Skills are task instructions for agents.
They are in `.agents/skills/<skill name>/SKILL.md`.

| Skill | Use it for |
| --- | --- |
| [`cpg-pilot-data-organizer`](.agents/skills/cpg-pilot-data-organizer/SKILL.md) | The Cell Painting Gallery deposit of the pilot data (`cpg0041-pccma`): folder layout, load_data CSVs, platemap metadata, structure tests, and the upload to staging |

Read the `SKILL.md` file of a skill before you do its task.

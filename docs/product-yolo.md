# AI Dataset

This guide describes the **AI Dataset** product type — a dataset in YOLO training
format — what it is, how it's obtained, and what gets published. See the
[Products](products.md) page for an index of every product type, and the [Publishing
Guide](publishing-guide.md) (plus the per-repository guides it links to) for how the
publishing process itself works.

---

## 1. What is a YOLO dataset

[YOLO](https://docs.ultralytics.com/datasets/) (You Only Look Once) is a widely used
family of object-detection models, and its own dataset format — plain image files
organised into `train`/`val`/`test` splits, each image paired with a `.txt` label file
of normalised bounding boxes — has become a de-facto standard beyond YOLO itself, read
directly by most modern object-detection training frameworks.

Unlike Camtrap DP, this project doesn't fetch YOLO datasets from any external service —
a YOLO dataset is expected to already exist as a local directory (produced by whatever
annotation/export tool you use) and is published directly from there.

## 2. Raw dataset layout

```
.
├── images/
│   ├── train/         ← training images (required, at least one image)
│   ├── val/           ← validation images (required, at least one image)
│   └── test/          ← test images (optional)
├── labels/            ← optional, one .txt per image, same split layout as images/
│   ├── train/
│   ├── val/
│   └── test/
└── data.yaml           ← standard Ultralytics/YOLO config
```

This `images/<split>` layout is the one read in place. Images can be nested in subfolders inside each split.

**Roboflow layout.** A dataset written as `<split>/images` and `<split>/labels` (`train/`, `valid/` or `val/`,
`test/`) is taken too, in the web app: it makes its working copy in the `images/<split>` layout above, `valid` becoming
`val`, with the files linked (no second copy of the images) and the split paths of its `data.yaml` rewritten. Your folder
is not changed, and what is published is in the layout above. A split in two folders (`val/` and `valid/`) is refused.
The command line reads a dataset in place, so it asks for the `images/<split>` layout.

**NDJSON.** The single-file format of Ultralytics, with the address of each image, is read too, in the web app: give the
`.ndjson` file (or its address) where a folder or a zip goes. The images are downloaded, and the labels and a `data.yaml` are
written beside them as `images/<split>` and `labels/<split>`, in a folder of the app (your file is not changed). Only object
detection is read, and every image needs its `url`. The addresses of an export from the Ultralytics Platform are signed and
expire: if one has, the error names the image and asks you to export the dataset again. The command line reads folders, so it
needs the dataset already converted.

Examples of each are in `examples/ai_datasets`. A folder with no `data.yaml` and a single `.ndjson` file is read through that file; the "ZIP / NDJSON…" button lists such files.

A label file shares its image's relative
path (`images/train/site-a/0001.jpg` ↔ `labels/train/site-a/0001.txt`).

Hidden files and folders (`.env`, `.DS_Store`, `.git`…) and `__MACOSX` are never published, wherever they are.

`data.yaml` is the standard YOLO training config (split paths, number of classes, class
id → name mapping). It can additionally carry a handful of optional descriptive keys —
harmless to any YOLO trainer, which simply ignores keys it doesn't recognise:

```yaml
train: images/train
val: images/val
test: images/test
nc: 8
names: [red_deer, fallow_deer, wild_boar, iberian_lynx, red_fox, mongoose, rabbit, badger]

# Optional, read by wildintel-publisher only:
title: My YOLO Dataset
description: A camera-trap object-detection dataset.
version: "1.0"
license: CC-BY-4.0                 # a bare string id, or {id, name, url}
authors:
  - name: Jane Doe
    affiliation: My Institution
    orcid: 0000-0002-1825-0097       # optional: the iD, or its address on orcid.org
    ror: https://ror.org/03a1kt624   # optional: the ROR of the organization of the affiliation (not of the person), or its identifier
homepage: https://example.org
keywords: [camera-trap, wildlife]   # a list, or words separated by commas
funding: Additional support by the Example Foundation.   # appended to "Funding"
acknowledgements: Thanks to the park rangers.            # appended to "Acknowledgements"
publisher:                         # credited in CITATION.cff's preferred-citation
  name: University of Huelva
  website: https://www.uhu.es/
copyright_holders:                 # "© <year> <names>" in the citation
  - Spanish National Research Council
collection_period:                 # first/last day the images were taken (optional)
  start: 2020-10-19
  end: 2023-03-17
```

### Optional documentation sections

Besides the descriptive keys, `data.yaml` can carry sections that document the dataset
scientifically. Every one is optional, and nothing is invented: what you leave out is not
written.

```yaml
acquisition:
  description: How the images were obtained (cameras, sensors, external sources…).
  period: {start: 2026-01-01, end: 2026-01-31}
annotation:
  tool: CVAT
  criteria: What counts as an object and how a box is drawn.
  annotators:                      # like authors: name, affiliation, orcid (a bare name also works)
    - {name: Jane Doe, affiliation: Example University, orcid: 0000-0002-1825-0097}
inclusion_criteria: Which images and objects were kept, and which were left out.
preprocessing: Resizing, normalization, removal of duplicates…
limitations: When the dataset should not be used or generalized.
usage:                             # "Reproducibility and usage" in the README
  yolo_version: ultralytics >= 8.3
  python: ">=3.10"
  dependencies: [ultralytics]
  train_example: yolo detect train data=data.yaml model=yolo11n.pt epochs=50 imgsz=640
related_publications:
  - citation: Doe, J. (2026). A paper about this dataset.
    doi: 10.1234/example
contact: {name: Jane Doe, email: jane.doe@example.org}
language: eng                      # three letters (ISO 639-3); "en", "es"… also read
grants:                            # the grants that funded it
  - {funder_doi: 10.13039/501100000780, code: "101052342", funder: European Commission, title: WildINTEL}
```

What reaches a Zenodo record besides the documents:

| `data.yaml` | In the record |
|---|---|
| `language` | the language of the record (`eng`, `spa`…), and `dataset_metadata.json` |
| `grants` | the grants of the record (`funder DOI::code`), the *Funding* section of the README and `dataset_metadata.json`. Zenodo only accepts a funder and a grant it knows: if it refuses one, the upload says so |
| `related_publications` | the references of the record; one with a DOI is also a related identifier, "is referenced by" |
| `contact.name` | a contributor of type *Contact person*, and the `contact` of CITATION.cff. The email is never sent: the record is public |
| `ror` of an author | `metadata.json` and `dataset_metadata.json`. Zenodo's deposit API has no field for it in the creators, so it is not sent there |

A Zenodo or B2SHARE record keeps loose files, no folders, so the documents are written beside
the README (not in a `documentation/` folder). Hugging Face Hub does keep folders, so there the same
documents are written in `documentation/` and the README lists them with that path:

| File | When |
|---|---|
| `methodology.md` | there is an `acquisition`, `inclusion_criteria`, `preprocessing` or `limitations` |
| `annotation_guidelines.md` | there is an `annotation` |
| `data_dictionary.md` | always: the classes, the files and how to read a label |
| `quality_report.md` | always: totals, objects per image, empty images, resolutions, shares per split and class, duplicates between splits and the result of the structure checks |
| `dataset_metadata.json` | always: the metadata of the dataset, the sections and the statistics |

If your dataset has `documentation/<name>.md` with one of those names, it is copied as it is
and nothing is written in its place. The checksums manifest covers them all, and the README
lists them. The *quality report* reads every image once (for its size and to find
duplicates), so it takes as long as reading the dataset. In the README's *Acknowledgements*,
the standard text thanks for the data collection and the annotation only if the dataset
declares `acquisition` or `annotation`.

In the web app, the metadata step edits these descriptive keys on a copy of
`data.yaml` kept inside the session — your own dataset directory is never modified.
The publisher and rights holder are picked from the organizations configured in
`settings.toml` (`[[PRODUCT.organizations]]`), the same list Camtrap DP uses. The license
is picked from a list of common ones (CC-BY-NC-4.0 by default, WildINTEL's own policy),
which fills in its id, full name and URL at once; "Other…" lets you type any other.
In **Settings → Products → AI Dataset** (`[PRODUCT.yolo]` in `settings.toml`) you set what every
AI Dataset starts with: `default_license` (CC-BY-NC-4.0 unless you change it), which the editor proposes
only when the dataset's `data.yaml` has no license, and `acknowledgements_suffix`, a text added at the end
of the README's *Acknowledgements*, after the dataset's own text. That text is added when the README is
written and is not saved in each `data.yaml`, so changing it in the settings changes every README written
afterwards; the editor shows it under the *Acknowledgements* field.
The authors listed in `data.yaml` are shown as they are; the "Add a saved author…" menu
adds one of the authors saved in the settings page's *Authors* section
(`[[PRODUCT.authors]]` in `settings.toml`) with one click, and each one stays editable.
The *Additional funding text* field is appended to the README's *Funding* section
(saved as `funding` in the copy of `data.yaml`). The *Additional acknowledgements
text* field works the same way for the README's *Acknowledgements* section (saved as
`acknowledgements`): the standard thanks are always included, and your text is
appended after them.

Unlike Camtrap DP, there is no `filePublic`/privacy concept — every image under
`images/` is treated as publishable, and no media-reference URL needs rewriting: the
images themselves either travel with the export (mirror mode) or are simply left out
of that particular publish (link mode) — see
[Publishing modes](publishing-guide.md#publishing-modes) in the Publishing Guide.

## 3. Validation

The dataset is validated before anything is published. Errors stop the process;
warnings are only logged.

| Check | Result |
|---|---|
| `data.yaml` exists and is valid YAML | error |
| `train`/`val` (and `test`, if present) point to `images/train`, `images/val`, `images/test` | error |
| `names` lists at least one class; a mapping uses consecutive ids starting at 0 | error |
| `nc`, if present, equals the number of `names` | error |
| `images/train` and `images/val` contain at least one image (`.jpg`, `.png`, `.tif`, `.webp`, …) | error |
| Every line of every `labels/` file is `class x y w h` (box) or `class x1 y1 x2 y2 x3 y3 …` (polygon), with the class id lower than the number of classes and every coordinate between 0 and 1 | error, listing the file and line of the first 10 problems |
| `data.yaml` declares `test` but `images/test` has no images | warning |
| Images with no label file (background images) | warning |
| Label files with no matching image | warning |
| Non-image files inside `images/<split>` | warning (they're published as-is) |

## 4. What gets published

Before a YOLO dataset can be published anywhere, it's given a common description — the
same envelope every product type carries, regardless of its own underlying format:

| Description field | Derived from `data.yaml` |
|---|---|
| Title, description, version, homepage | same-named top-level keys |
| License (id, name, URL) | the license key — a bare string id, or an id/name/URL mapping |
| Authors (name, affiliation, ORCID) | the authors list. An ORCID is checked, with its check digit; a wrong one is left out and the editor says so |
| Keywords | the keywords list, or words separated by commas; repeated ones are taken once |
| Publisher, rights holders | the publisher mapping and copyright_holders list (optional) |
| Collection period | the collection_period mapping, start and end as YYYY-MM-DD (optional) |

Title, description, version, license, and authors are **required** — if `data.yaml`
didn't provide one of them, it needs to be added by hand (or via the web app's wizard,
which prompts for whatever's missing) before publishing can proceed.

From there, publishing a YOLO dataset copies `data.yaml` (and, in mirror mode, the whole
`images/` tree), and generates a `README.md`, a machine-readable `CITATION.cff`, a
`LICENSE` file, and a checksums manifest covering everything — the README's dataset
format section is rendered specifically for YOLO (split layout, class count and names),
distinct from Camtrap DP's own wording.

!!! note "Mirror and Link are the same for YOLO"
    For Camtrap DP, mirror mode downloads remote images that otherwise wouldn't exist
    locally, and link mode points at a copy hosted elsewhere. A YOLO dataset's images are
    already local and have nowhere else to point at, so every export always includes
    `data.yaml`, `images/` and `labels/`: loose on Hugging Face Hub, bundled into a single zip
    on Zenodo and B2SHARE (see below).

!!! note "One zip on Zenodo and B2SHARE"
    Those two repositories only host files, not folders, so the dataset is zipped into a
    single `yolo.zip` that holds `data.yaml`, `images/`, `labels/` and `additional_info/` with
    the dataset's own layout. The images and labels are zipped straight from your dataset's folder,
    never copied first, so the disk needed is about the dataset's own size once more; the
    repository's size and file-count limits (see the settings) are checked before the zip is
    written. Zenodo's limit is 50 GB per record (and 100 files), not per file, so a dataset bigger
    than that cannot be published there however it is zipped.

!!! note "Very large splits on Hugging Face Hub"
    Hugging Face Hub accepts at most 10,000 files per folder. A split over that limit is
    spread, on Hugging Face Hub only, over hash-named subfolders
    (`images/train/3f/img.jpg`, with its label at `labels/train/3f/img.txt`) — still valid
    YOLO, since trainers look for images recursively. Your own dataset, the zips and
    the local output folders keep the original layout.

## 5. Where it can be published

| Repository | Availability |
|---|---|
| [Hugging Face Hub](publishing-hfh.md) | ✅ Available |
| [Zenodo](publishing-zenodo.md) | ✅ Available |
| [B2SHARE (EUDAT)](publishing-b2share.md) 🇪🇺 | ✅ Available |
| [GBIF](https://www.gbif.org/) | ❌ Not applicable |

YOLO datasets are machine-learning training data rather than biodiversity occurrence
records, so GBIF isn't a fit for them — see
[Products](products.md#where-products-can-be-published) for how this compares to the
other product types.

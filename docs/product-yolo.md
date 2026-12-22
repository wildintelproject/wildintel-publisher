# AI Dataset

This guide describes the **AI Dataset** product type — a dataset in YOLO training format — what
it is, which layouts it can come in, the metadata that describes it, and what gets published. See
the [Publishing Guide](publishing-guide.md) (plus the per-repository guides it links to) for how the
publishing process itself works.

---

## 1. What is a YOLO dataset

[YOLO](https://docs.ultralytics.com/datasets/) (You Only Look Once) is a widely used
family of object-detection models, and its own dataset format — plain image files
organised into `train`/`val`/`test` splits, each image paired with a `.txt` label file
of normalised bounding boxes — has become a de-facto standard beyond YOLO itself, read
directly by most modern object-detection training frameworks.

A YOLO dataset is expected to already exist, produced by whatever annotation or export tool you use. It can
be given to `wildintel-publisher` as a folder or a zip file on this computer, or as the address of a zip file
(a direct link that serves the zip itself, not a web page, with no user or password in it).

Also, a dataset written as a single NDJSON file — or the address of one — is read; see [NDJSON](#ndjson) below.

!!! note "The source is never modified"
    Whichever way a dataset is given, your own files are never modified: the app works on a copy of
    `data.yaml` and, where it has to arrange or download something, in a folder of its own.

The command line reads a dataset in place, so it asks for a folder already in the layout below; the zip, the
address and the NDJSON file are handled by the web app.

## 2. Raw dataset layout

Three formats are supported today. The first is read as it is; the other two are rearranged into it by
the web app, so that what is published is always the same layout. Examples of each, ready to try, are
in `examples/ai_datasets`.

| Format | How the files are laid out | Support |
|---|---|---|
| [Ultralytics](#ultralytics-layout) | `images/<split>` and `labels/<split>` | Read in place (web app and command line) |
| [Roboflow](#roboflow-layout) | `<split>/images` and `<split>/labels`, `valid` for validation | The web app arranges it |
| [NDJSON](#ndjson) | One file with the annotations and the address of each image | The web app downloads the images |

### Ultralytics layout

The layout most used with Ultralytics, and the one that is published whatever the format it came in.

```
.
├── data.yaml
├── images/
│   ├── train/         ← training images (required, at least one image)
│   ├── val/           ← validation images (required, at least one image)
│   └── test/          ← test images (optional)
└── labels/            ← optional, one .txt per image, same split layout as images/
    ├── train/
    ├── val/
    └── test/
```

!!! note "What is `data.yaml`?"
    The configuration file of the dataset: it says where the images of each split are and lists the classes,
    and wildintel-publisher also reads from it the metadata that describes the dataset. See
    [Metadata](#3-metadata) and [The `data.yaml` file](#31-the-datayaml-file).

A complete example, `examples/ai_datasets/ultralytics/basic`, with 3 classes (deer, fox, bird) and 8 images:

```
basic/
├── data.yaml
├── images/
│   ├── train/   img_bird_001.jpg  img_deer_001.jpg  img_deer_002.jpg  img_fox_001.jpg
│   ├── val/     img_deer_001.jpg  img_fox_001.jpg
│   └── test/    img_bird_001.jpg  img_deer_001.jpg
└── labels/
    ├── train/   img_bird_001.txt  img_deer_001.txt  img_deer_002.txt  img_fox_001.txt
    ├── val/     img_deer_001.txt  img_fox_001.txt
    └── test/    img_bird_001.txt  img_deer_001.txt
```

```yaml
# data.yaml
train: images/train
val: images/val
test: images/test
nc: 3
names: [deer, fox, bird]
title: Example Wildlife Detection Dataset
version: "1.0"
license: CC-BY-4.0
authors:
  - name: Jane Researcher
    affiliation: WildINTEL Example Institute
```

```text
# labels/train/img_deer_002.txt  — one object per line: class x_center y_center width height
0 0.539 0.573 0.266 0.229
```

Images can be nested in subfolders inside each split. A label file shares its image's relative path
(`images/train/site-a/0001.jpg` ↔ `labels/train/site-a/0001.txt`). A zip of this folder, with
`data.yaml` at its root or inside its only folder, works the same:
`examples/ai_datasets/ultralytics/zip/example-dataset.zip`. The address of a zip is downloaded and extracted into a folder of the app, after checking that the size the server announces fits in the free disk space; an address with a user or a password (`https://user:secret@…`) is refused, because it would end up written down.

### Roboflow layout

A dataset exported by Roboflow, written as `<split>/images` and `<split>/labels` (`train/`, `valid/` or
`val/`, `test/`). In the web app it makes its working copy in the layout above, `valid` becoming `val`,
with the files linked (no second copy of the images) and the split paths of its `data.yaml` rewritten. Your
folder is not changed. A split in two folders (`val/` and `valid/`) is refused.

```
roboflow/basic/
├── data.yaml
├── train/
│   ├── images/   img_bird_001.jpg  img_deer_001.jpg  img_deer_002.jpg  img_fox_001.jpg
│   └── labels/   img_bird_001.txt  img_deer_001.txt  img_deer_002.txt  img_fox_001.txt
├── valid/
│   ├── images/   img_deer_001.jpg  img_fox_001.jpg
│   └── labels/   img_deer_001.txt  img_fox_001.txt
└── test/
    ├── images/   img_bird_001.jpg  img_deer_001.jpg
    └── labels/   img_bird_001.txt  img_deer_001.txt
```

```yaml
# data.yaml, as Roboflow writes it
train: ../train/images
val: ../valid/images
test: ../test/images
nc: 3
names: ['deer', 'fox', 'bird']
roboflow:
  workspace: wildintel-example
  project: example-wildlife-detection
  version: 1
  license: CC BY 4.0
  url: https://universe.roboflow.com/wildintel-example/example-wildlife-detection/dataset/1
```

The `roboflow:` block is Roboflow's own, and it is not read as metadata: the title, version, license and
authors are still to be given (the wizard asks for them). The command line reads a dataset in place, so it
asks for the `images/<split>` layout. A zip of this folder is in `examples/ai_datasets/roboflow/zip`.

### NDJSON

The single-file format of Ultralytics. Give the `.ndjson` file (or its address) where a folder or a zip
goes: the web app downloads the images and writes the labels and a `data.yaml` beside them, as
`images/<split>` and `labels/<split>`, in a folder of its own. Only object detection is read, and every image
needs its `url`.

```
{"type": "dataset", "task": "detect", "name": "Example Wildlife Detection Dataset", "class_names": {"0": "deer", "1": "fox", "2": "bird"}, "version": 1, ...}
{"type": "image", "file": "img_bird_001.jpg", "url": "https://example.org/images/train/img_bird_001.jpg", "width": 640, "height": 480, "split": "train", "annotations": {"boxes": [[2, 0.52, 0.573, 0.102, 0.063]]}}
{"type": "image", "file": "img_deer_001.jpg", "url": "https://example.org/images/train/img_deer_001.jpg", "width": 640, "height": 480, "split": "train", "annotations": {"boxes": [[0, 0.539, 0.573, 0.266, 0.229]]}}
…
```

The first line describes the dataset (task, name, class names); each following line is one image, with its
split, its size, its boxes (`[class_id, x_center, y_center, width, height]`) and the address it is downloaded
from. The addresses of an export from the Ultralytics Platform are signed and expire: if one has, the error
names the image and asks you to export the dataset again. A folder with no `data.yaml` and a single `.ndjson`
file is read through that file; the "ZIP / NDJSON…" button lists such files. The files of the example are in
`examples/ai_datasets/ndjson/basic` (its README explains how to serve the images locally to try it for real).

## 3. Metadata

A YOLO dataset says nothing about who made it, under which license or how it was labelled. That is
what the metadata is for: the same description every product type carries, so that whichever you publish
ends up equally documented and citable. It is written in `data.yaml`.

### 3.1 The `data.yaml` file

`data.yaml` is the standard YOLO training config. Originally it holds only what a trainer needs:

| Key | Meaning |
|---|---|
| `train`, `val`, `test` | Where the images of each split are (`test` is optional) |
| `nc` | The number of classes (optional; if present, it must equal the number of `names`) |
| `names` | The classes: a list, or a mapping from id to name, with consecutive ids starting at 0 |

`wildintel-publisher` adds a set of optional keys. A YOLO trainer ignores any key it does not recognise,
so the same file keeps working for training.

The information asked for is not particular to this tool: it is based on the standards and references that
the repositories and the research community already use, listed in the [References](#references) below.

| What is described | Based on |
|---|---|
| The classes, the splits and the labels | The YOLO dataset format of [Ultralytics](https://docs.ultralytics.com/datasets/detect/) |
| The citation: title, authors, version, license, keywords, publisher and copyright | [Citation File Format](https://citation-file-format.github.io/) ([`CITATION.cff`](#file-citation)) |
| The record: creators, contributors (such as the contact person), dates (such as *Collected*), related identifiers, language and grants | [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/), which [Zenodo](https://developers.zenodo.org/) takes as it is |
| People, organizations and funders | [ORCID](https://orcid.org/), [ROR](https://ror.org/) and the [Crossref Funder Registry](https://www.crossref.org/services/funder-registry/) |
| The language and the license | [ISO 639-3](https://iso639-3.sil.org/) codes and [SPDX](https://spdx.org/licenses/) license identifiers |

Some of these fields are required and the rest are optional: the five marked **required** below must be there
before publishing. Next is an example of a `data.yaml` file that contains every field it recognises.

```yaml
# What YOLO reads
train: images/train
val: images/val
test: images/test
nc: 8
names: [red_deer, fallow_deer, wild_boar, iberian_lynx, red_fox, mongoose, rabbit, badger]

# Read by wildintel-publisher only
title: My YOLO Dataset
description: A camera-trap object-detection dataset.
version: "1.0"
license: CC-BY-4.0                 # a bare string id, or {id, name, url}
authors:
  - name: Jane Doe
    affiliation: My Institution
    orcid: 0000-0002-1825-0097       # optional: the iD, or its address on orcid.org
    ror: https://ror.org/03a1kt624   # optional: the ROR of the organization of the affiliation (not of the person)
homepage: https://example.org
keywords: [camera-trap, wildlife]   # a list, or words separated by commas
language: eng
funding: Additional support by the Example Foundation.
acknowledgements: Thanks to the park rangers.
publisher:
  name: University of Huelva
  website: https://www.uhu.es/
copyright_holders:
  - Spanish National Research Council
collection_period:
  start: 2020-10-19
  end: 2023-03-17
grants:
  - {funder_doi: 10.13039/501100000780, code: "101052342", funder: European Commission, title: WildINTEL}
acquisition:
  description: How the images were obtained (cameras, sensors, external sources…).
annotation:
  tool: CVAT
  criteria: What counts as an object and how a box is drawn.
  annotators:
    - {name: Jane Doe, affiliation: Example University, orcid: 0000-0002-1825-0097}
inclusion_criteria: Which images and objects were kept, and which were left out.
preprocessing: Resizing, normalization, removal of duplicates…
limitations: When the dataset should not be used or generalized.
usage:
  yolo_version: ultralytics >= 8.3
  python: ">=3.10"
  dependencies: [ultralytics]
  train_example: yolo detect train data=data.yaml model=yolo11n.pt epochs=50 imgsz=640
related_publications:
  - citation: Doe, J. (2026). A paper about this dataset.
    doi: 10.1234/example
contact: {name: Jane Doe, email: jane.doe@example.org}
```

A complete one, with every key filled in, is `examples/ai_datasets/ultralytics/extras/data.yaml`.

| Group | Fields |
|---|---|
| Description (all five **required**) | [`title`](#title), [`description`](#description), [`version`](#version), [`license`](#license), [`authors`](#authors) |
| About the dataset | [`homepage`](#homepage), [`keywords`](#keywords), [`language`](#language), [`collection_period`](#collection_period) |
| Credits and rights | [`publisher`](#publisher), [`copyright_holders`](#copyright_holders), [`contact`](#contact) |
| Funding and thanks | [`grants`](#grants), [`funding`](#funding), [`acknowledgements`](#acknowledgements) |
| How it was made | [`acquisition`](#acquisition), [`annotation`](#annotation), [`inclusion_criteria`](#inclusion_criteria), [`preprocessing`](#preprocessing), [`limitations`](#limitations) |
| How to use it | [`usage`](#usage), [`related_publications`](#related_publications) |

A value that is not valid is left out and does not stop the publication, except in the five required
fields.

### 3.2 The fields

Each field says in which of the files of the export it ends up; those files are explained in
[5.2](#52-the-files-of-the-export).

#### `title`

**Required.** Text. The name of the dataset. It is the title of the record in every repository, the
heading of the README, the `title` of [`CITATION.cff`](#file-citation) and of [`dataset_metadata.json`](#file-dataset-metadata).

```yaml
title: My YOLO Dataset
```

#### `description`

**Required.** Text (Markdown is fine, and `>-` keeps a long one on several lines). What the dataset is
and what it is for. It is the description of the record, and appears in the README and
[`dataset_metadata.json`](#file-dataset-metadata).

```yaml
description: A camera-trap object-detection dataset.
```

#### `version`

**Required.** Text: write it between quotes (`"1.0"`) so YAML does not read it as a number. It is the version
of the record, the `version` of [`CITATION.cff`](#file-citation) and of [`dataset_metadata.json`](#file-dataset-metadata). When you publish a new
version of a dataset already published, the wizard refuses a version that is not newer than the last one.

```yaml
version: "1.0"
```

#### `license`

**Required.** Either a bare id (`CC-BY-4.0`) or a mapping `{id, name, url}`; one of `id` or `name` is
needed. It is the license of the record, the content of the [`LICENSE`](#file-license) file, the `license` of [`CITATION.cff`](#file-citation)
and the `license:` of the README header. In the wizard it is chosen from a list of common ones, which fills in
the three parts; `CC-BY-NC-4.0` is proposed when the file has none (see *Settings* below).

```yaml
license: CC-BY-4.0                 # a bare string id, or {id, name, url}
```

#### `authors`

**Required**, at least one. A list; each author needs a `name` and can have:

- `affiliation`: the organization, as text.
- `orcid`: the iD (`0000-0002-1825-0097`) or its address on orcid.org. It is checked, with its check digit:
  a wrong one is left out (the author is not) and the editor says so. It reaches [`CITATION.cff`](#file-citation) and Zenodo.
- `ror`: the [ROR](https://ror.org/) identifier of the organization of the affiliation, not of the person. It
  is written in [`metadata.json`](#file-metadata) and [`dataset_metadata.json`](#file-dataset-metadata); Zenodo's deposit API has no field for it in the
  creators, so it is not sent there.

The order is the order of citation. An author who has no name is skipped.

```yaml
authors:
  - name: Jane Doe
    affiliation: My Institution
    orcid: 0000-0002-1825-0097       # optional: the iD, or its address on orcid.org
    ror: https://ror.org/03a1kt624   # optional: the ROR of the organization of the affiliation (not of the person)
```

#### `homepage`

Optional. Text: the address of a page about the dataset. It is kept in [`metadata.json`](#file-metadata) and
[`dataset_metadata.json`](#file-dataset-metadata).

```yaml
homepage: https://example.org
```

#### `keywords`

Optional. A list, or words separated by commas. They are cleaned (trimmed, a repeated one taken once) and
become the keywords of the Zenodo record, those of [`CITATION.cff`](#file-citation) and the tags of the README header.

```yaml
keywords: [camera-trap, wildlife]   # a list, or words separated by commas
```

#### `language`

Optional. The language of the text of the record, as three letters ([ISO 639-3](https://iso639-3.sil.org/):
`eng`, `spa`…); `en`, `es`… are read and converted. It is the language of the Zenodo record and a key of
[`dataset_metadata.json`](#file-dataset-metadata).

```yaml
language: eng
```

#### `collection_period`

Optional. `start` and `end`, two ISO dates (`2026-01-31`); the end cannot come before the start. It is the
date "Collected" of the Zenodo record. If it is missing, the `period` of `acquisition` is used.

```yaml
collection_period:
  start: 2020-10-19
  end: 2023-03-17
```

#### `publisher`

Optional. `name` (needed), `website` and `email`: the organization that publishes the dataset. It is
credited in the `preferred-citation` of [`CITATION.cff`](#file-citation). In the wizard it is chosen from the organizations of
`settings.toml`, the same list Camtrap DP uses.

```yaml
publisher:
  name: University of Huelva
  website: https://www.uhu.es/
```

#### `copyright_holders`

Optional. A list of names. They are written as `© <year> <names>` in the citation (for example
`© 2026 University of Huelva`). In the wizard it is chosen from the same list of organizations.

```yaml
copyright_holders:
  - Spanish National Research Council
```

#### `contact`

Optional. `name` and `email`: who answers about the dataset. The name becomes a contributor of type *Contact
person* in Zenodo and the `contact` of [`CITATION.cff`](#file-citation). **The email is never sent anywhere**, because the
record is public; it must have one `@` between two parts, or it is refused.

```yaml
contact: {name: Jane Doe, email: jane.doe@example.org}
```

#### `grants`

Optional. A list of the grants that funded the dataset; each one needs:

- `funder_doi`: the DOI of the funder in the Crossref Funder Registry (`10.13039/501100000780`); the address
  `https://doi.org/…` is accepted and removed.
- `code`: the number of the grant.
- `funder` and `title`: only to read them in the README.

Zenodo links the record to the grant by `funder DOI::code`, and shows it in the README's *Funding* section
and in [`dataset_metadata.json`](#file-dataset-metadata). Zenodo only accepts a funder and a grant it knows: if it refuses one, the
upload says so.

```yaml
grants:
  - {funder_doi: 10.13039/501100000780, code: "101052342", funder: European Commission, title: WildINTEL}
```

#### `funding`

Optional. Text (Markdown) that is appended to the README's *Funding* section, after the standard WildINTEL
text. In the wizard it is the *Additional funding text* field.

```yaml
funding: Additional support by the Example Foundation.
```

#### `acknowledgements`

Optional. Text (Markdown) that is appended to the README's *Acknowledgements* section, after the standard
thanks, which are always included. In the wizard it is the *Additional acknowledgements text* field.

```yaml
acknowledgements: Thanks to the park rangers.
```

#### `acquisition`

Optional. How the images were obtained: `description` (cameras, sensors, external sources…) and `period`
(`start` and `end`, ISO dates). It is the *Data acquisition* section of [`methodology.md`](#file-methodology) and a key of
[`dataset_metadata.json`](#file-dataset-metadata).

```yaml
acquisition:
  description: How the images were obtained (cameras, sensors, external sources…).
```

#### `annotation`

Optional. How the dataset was labelled: `tool`, `criteria` (what counts as an object and how a box is
drawn) and `annotators`, a list of people (a bare name works; or `name`, `affiliation` and `orcid`, checked as
in `authors`). It is [`annotation_guidelines.md`](#file-annotation-guidelines), with the sections *Tool*, *Criteria*, *Annotators* and
*Format of the labels*.

```yaml
annotation:
  tool: CVAT
  criteria: What counts as an object and how a box is drawn.
  annotators:
    - {name: Jane Doe, affiliation: Example University, orcid: 0000-0002-1825-0097}
```

#### `inclusion_criteria`

Optional. Text: which images and objects were kept, and which were left out. It is the *Inclusion and
exclusion criteria* section of [`methodology.md`](#file-methodology).

```yaml
inclusion_criteria: Which images and objects were kept, and which were left out.
```

#### `preprocessing`

Optional. Text: resizing, normalization, removal of duplicates… It is the *Preprocessing* section of
[`methodology.md`](#file-methodology).

```yaml
preprocessing: Resizing, normalization, removal of duplicates…
```

#### `limitations`

Optional. Text: when the dataset should not be used or generalized. It is the *Limitations* section of
[`methodology.md`](#file-methodology). The README has its own standard *Limitations and ethical considerations* section, which
this does not replace.

```yaml
limitations: When the dataset should not be used or generalized.
```

#### `usage`

Optional. What it takes to use the dataset: `yolo_version`, `python`, `dependencies` (a list) and
`train_example` (the command to train). It is the README's *Reproducibility and usage* section.

```yaml
usage:
  yolo_version: ultralytics >= 8.3
  python: ">=3.10"
  dependencies: [ultralytics]
  train_example: yolo detect train data=data.yaml model=yolo11n.pt epochs=50 imgsz=640
```

#### `related_publications`

Optional. A list of works related to the dataset; each one needs its `citation` and can have a `doi`. They
are the references of the Zenodo record, and one with a DOI is also a related identifier, *is referenced by*.

```yaml
related_publications:
  - citation: Doe, J. (2026). A paper about this dataset.
    doi: 10.1234/example
```

[`methodology.md`](#file-methodology) is written only when at least one of `acquisition`, `inclusion_criteria`, `preprocessing` or
`limitations` says something, and [`annotation_guidelines.md`](#file-annotation-guidelines) only when there is an `annotation`.

### 3.3 Editing the metadata

In the web app, the metadata step edits these keys on a copy of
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

There is no `filePublic`/privacy concept: every image under
`images/` is treated as publishable, and no media-reference URL needs rewriting: the
images themselves either travel with the export (mirror mode) or are simply left out
of that particular publish (link mode) — see
[Publishing modes](publishing-guide.md#publishing-modes) in the Publishing Guide.

## 4. Validation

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

## 5. What gets published

Between validating the dataset and sending it to a repository there is a step in which the export is
built. It can be run on its own (`wildintel-publisher zenodo prepare`, `hfh prepare` or `b2share prepare`),
writes everything into a folder and sends nothing, so you can read it before anything leaves your computer.
The sections below describe that folder, built from `examples/ai_datasets/ultralytics/extras` (14 images,
16 objects, 5 classes).

### 5.1 The description

Before a YOLO dataset can be published anywhere, it is given a common description — the same envelope every
product type carries, regardless of its own underlying format — and saved as [`metadata.json`](#file-metadata):

| Description field | Derived from `data.yaml` |
|---|---|
| Title, description, version, homepage | same-named top-level keys |
| License (id, name, URL) | the license key — a bare string id, or an id/name/URL mapping |
| Authors (name, affiliation, ORCID, ROR) | the authors list. An ORCID is checked, with its check digit; a wrong one is left out and the editor says so |
| Keywords | the keywords list, or words separated by commas; repeated ones are taken once |
| Publisher, rights holders | the publisher mapping and copyright_holders list (optional) |
| Collection period | the collection_period mapping, start and end as YYYY-MM-DD (optional) |
| Contact, language, grants, references | `contact`, `language`, `grants` and `related_publications` |

Title, description, version, license, and authors are **required** — if `data.yaml` didn't provide one of them,
it needs to be added by hand (or via the web app's wizard, which prompts for whatever's missing) before
publishing can proceed.

### 5.2 The files of the export

Whatever the repository, the export has these files. They are generated and never read from your dataset, and
each one is built from the fields of [`data.yaml`](#32-the-fields) that its description names.

#### `README.md` {#file-readme}

The description of the record, the first thing anyone reads. It starts with a header (`license`, `pretty_name`,
`task_categories`, `size_categories`, `tags`) and has the sections *About this record*, *Dataset statistics*
(images and objects per split and per class), *Documentation*, *Reproducibility and usage* (from `usage`),
*Integrity verification*, *Source*, *Contributing*, *Funding* (the standard text, the grants and the `funding`
text), *Acknowledgements*, *License*, *Citation* and *Limitations and ethical considerations*. The part about the
format is written specifically for YOLO: split layout, number of classes and their names.

#### `CITATION.cff` {#file-citation}

The citation of the dataset in a machine-readable file, written in the
[Citation File Format](https://citation-file-format.github.io/). It carries the title, the authors (with their
affiliation and ORCID), the contact, the version, the date it was released, the license and the keywords, and
a `preferred-citation` with the publisher and the copyright (`© <year> <rights holders>`). It is what makes the
dataset citable by a tool and not only by a person.

#### `LICENSE` {#file-license}

The text of the license chosen in `license`.

#### `metadata.json` {#file-metadata}

The description of [5.1](#51-the-description) saved as it is, the same for every product type. It also keeps a
`publish_history` of what was published before.

#### `methodology.md` {#file-methodology}

How the dataset was made: *Data acquisition*, *Inclusion and exclusion criteria*, *Preprocessing* and *Limitations*.
It is written only when there is something for it, that is, when `acquisition`, `inclusion_criteria`,
`preprocessing` or `limitations` says something.

#### `annotation_guidelines.md` {#file-annotation-guidelines}

How the dataset was labelled: *Tool*, *Criteria*, *Annotators* and *Format of the labels*. It is written only when
there is an `annotation`.

#### `data_dictionary.md` {#file-data-dictionary}

Always written. The classes with their number of objects, the files, and how to read a label
(`class cx cy w h`, normalized, or a polygon).

#### `quality_report.md` {#file-quality-report}

Always written. *Totals*, *Splits*, *Classes*, *Duplicates* and *Checks*: objects per image, empty images,
resolutions, shares per split and class, duplicate images between splits and the result of the structure checks.

#### `dataset_metadata.json` {#file-dataset-metadata}

Always written. The whole metadata and the sections of `data.yaml` in one machine-readable file, with the
statistics of the dataset (`classes`, `statistics` and `format`).

#### `checksums-sha256.txt` {#file-checksums}

The SHA-256 of every file of the record, to verify that nothing was corrupted or truncated after downloading.

The *quality report* reads every image once (for its size and to find duplicates), so it takes as long as
reading the dataset. If your dataset has `documentation/<name>.md` with one of those names, it is copied as it is
and nothing is written in its place.

**Extra files.** Anything in your dataset's root that is not `data.yaml`, `images/` or `labels/` (lists,
statistics, a spreadsheet…) is gathered under `additional_info/`, so it never collides with a generated file.
A dataset's own `additional_info/` is copied as it is. Hidden files and folders, and whatever is in `images/` or
`labels/` outside the splits, are not published (the second is reported as a warning).

### 5.3 Where each file goes

**Zenodo and B2SHARE** keep loose files, no folders, so the dataset is one zip and the documents are beside the README:

```
zenodo-out/
├── yolo.zip                  ← data.yaml, images/, labels/ and additional_info/, with the dataset's own layout
├── yolo-source.json          ← bookkeeping (where your dataset's folder is); it is not uploaded or listed in the checksums
├── README.md   CITATION.cff   LICENSE   metadata.json   checksums-sha256.txt
├── methodology.md   annotation_guidelines.md   data_dictionary.md
└── quality_report.md   dataset_metadata.json
```

**Hugging Face Hub** keeps folders, so the dataset is loose and the documents live in `documentation/`:

```
hfh-out/
├── data.yaml
├── images/<split>/…          ← the images, and a metadata.jsonl per split with each image's boxes and classes
├── labels/<split>/…
├── additional_info/…
├── documentation/            ← methodology, annotation_guidelines, data_dictionary, quality_report, dataset_metadata.json
├── README.md   CITATION.cff   LICENSE   checksums-sha256.txt
└── hfh-viewer-files.json     ← bookkeeping: names the files added only for the Hub's viewer; it is not uploaded
```

The `metadata.jsonl` files are what lets the Hub show each image with its boxes (`bbox` and `categories`).
They are written for the export and are not part of your dataset.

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

## 6. Where it can be published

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

## References

- Ultralytics, [Object detection datasets](https://docs.ultralytics.com/datasets/detect/) — the YOLO layout, `data.yaml`
  and label format, and its [NDJSON format](https://docs.ultralytics.com/datasets/detect/#ultralytics-ndjson-format).
- Roboflow, [Annotation formats](https://roboflow.com/formats) — the export layout read as *Roboflow*.
- Hugging Face, [Object detection datasets](https://huggingface.co/docs/datasets/object_detection) — the `metadata.jsonl`
  with `bbox` and `categories` read by the dataset viewer.
- [Citation File Format](https://citation-file-format.github.io/) — `CITATION.cff`.
- [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/) — contributor types, dates and related
  identifiers used for the Zenodo record.
- [Zenodo developers](https://developers.zenodo.org/) — the deposit metadata (creators, grants, related identifiers, language).
- [ORCID](https://orcid.org/), [ROR](https://ror.org/) and the [Crossref Funder Registry](https://www.crossref.org/services/funder-registry/)
  — the identifiers of people, organizations and funders.
- [ISO 639-3](https://iso639-3.sil.org/) — language codes; [SPDX License List](https://spdx.org/licenses/) — license ids.

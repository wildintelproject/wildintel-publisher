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

### Boxes and polygons {#boxes-and-polygons}

In the three formats a label is a line `class cx cy w h` for an object detection box, or `class x1 y1 x2 y2 …` for a
segmentation polygon (at least three points), all of it normalized. Both are accepted and checked (see [4](#4-validation)),
and they can be mixed in a dataset.

A polygon is **published as it is**: the label files travel unchanged to every repository, so no contour is lost in
Zenodo, B2SHARE or in the labels of Hugging Face Hub. The only place where it becomes a box is the `metadata.jsonl`
that Hugging Face Hub's viewer reads, which has one `bbox` per object: there the polygon is replaced by the smallest box
that contains all its points, and the contour is not shown. The statistics (objects per class) count a polygon as one
object. The wizard does not draw or convert polygons, and the formats it does not read, such as COCO, are not
supported (see [issue 206](https://github.com/wildintelproject/wildintel-publisher/issues/206)).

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
# From here on, the metadata that describes the dataset (see Metadata below)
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
`examples/ai_datasets/ultralytics/zip/example-dataset.zip`.

The address of a zip is downloaded and extracted into a folder of the app, after checking that the size the server
announces fits in the free disk space. An address with a user or a password (`https://user:secret@…`) is refused,
because it would end up written down.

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

The first line describes the dataset (task, name, class names; it is shortened here, the `...` stands for more keys, see the example); each following line is one image, with its
split, its size, its boxes (`[class_id, x_center, y_center, width, height]`) and the address it is downloaded
from. The addresses of an export from the Ultralytics Platform are signed and expire: if one has, the error
names the image and asks you to export the dataset again. A folder with no `data.yaml` and a single `.ndjson`
file is read through that file; the **Select file** button lists such files. The files of the example are in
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

`wildintel-publisher` adds a set of keys of its own. A YOLO trainer ignores any key it does not recognise,
so the same file keeps working for training.

The information asked for is not particular to this tool: it is based on the standards and references that
the repositories and the research community already use, listed in the [References](#references) below.

| What is described | Based on |
|---|---|
| The classes, the splits and the labels | The YOLO dataset format of [Ultralytics](https://docs.ultralytics.com/datasets/detect/) |
| The citation: title, authors, version, license, keywords, publisher and copyright | [Citation File Format](https://citation-file-format.github.io/) |
| The record: creators, contributors (such as the contact person), dates (such as *Collected*), related identifiers, language and grants | [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/), which [Zenodo](https://developers.zenodo.org/) follows for its records; what is sent is what the Zenodo API accepts (see [what reaches the record](publishing-zenodo-yolo.md#what-reaches-the-zenodo-record)) |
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
  - given_names: Jane              # the given and the family names apart; or a single `name: Jane Doe`
    family_names: Doe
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
split_method: Split by camera, so that no camera is in two splits.
intended_use: To train detectors of Mediterranean fauna; not to count individuals.
personal_data: No person is visible; images with people were removed.
known_biases: Few photos at night; red deer is the most frequent species.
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
| How it was made | [`acquisition`](#acquisition), [`annotation`](#annotation), [`inclusion_criteria`](#inclusion_criteria), [`preprocessing`](#preprocessing), [`split_method`](#split_method) |
| Use, people and bias | [`intended_use`](#intended_use), [`personal_data`](#personal_data), [`known_biases`](#known_biases), [`limitations`](#limitations) |
| How to use it | [`usage`](#usage), [`related_publications`](#related_publications) |

A value that is not valid is left out and does not stop the publication, except in the five required
fields.

### 3.2 The fields

Where each field ends up, in the files of the export and in the record of the repository, is explained in
[5.2](#52-the-files-of-the-export) and, for the record of Zenodo, in
[its guide](publishing-zenodo-yolo.md#what-reaches-the-zenodo-record).

#### `title`

**Required.** Text. The name of the dataset.

```yaml
title: My YOLO Dataset
```

#### `description`

**Required.** Text (Markdown is fine, and `>-` keeps a long one on several lines). What the dataset is and what it is for.

```yaml
description: A camera-trap object-detection dataset.
```

#### `version`

**Required.** Text: write it between quotes (`"1.0"`) so YAML does not read it as a number. When you publish a new version of a dataset already published, the wizard refuses a version that is not newer than the last one.

*Newer* means that its numbers are higher, compared number by number, not as text: `1.10` is newer than `1.9`. A leading
`v` is ignored, and a pre-release (`1.0-beta`) comes before its release (`1.0`). Something that is not a number
(a tag such as `latest`) counts as older than any version. The next version the wizard suggests is the next major
number with the same number of parts: `1.2.3` becomes `2.0.0`.

```yaml
version: "1.0"
```

#### `license`

**Required.** Either a bare id (`CC-BY-4.0`) or a mapping `{id, name, url}`; one of `id` or `name` is needed. The id, or the name if there is no id, has to be an [SPDX](https://spdx.org/licenses/) identifier, or `LicenseRef-…` for one of your own: `Apache 2.0` is refused. In the wizard it is chosen from a list of common ones, which fills in the three parts; `CC-BY-NC-4.0` is proposed when the file has none (see [the user guide](guide-web-yolo.md#where-the-form-gets-its-values)).

```yaml
license: CC-BY-4.0                 # a bare string id, or {id, name, url}
```

#### `authors`

**Required**, at least one. A list; each author needs a name, written in one of two ways:

- `name`: the whole name, as text (`Jane Doe`).
- `given_names` and `family_names`, together: `Ana María` and `López Pérez`. The repositories and the citation tell the two apart, which a gestor of references (Zotero, for example) cannot do from a whole name: Zenodo and B2SHARE list the author as `López Pérez, Ana María`, and `CITATION.cff` writes `given-names` and `family-names`. If one of the two is missing, neither is used and the author is read by its `name`. If `name` is missing, it is written from them (`Ana María López Pérez`).

Each author can also have:

- `affiliation`: the organization, as text.
- `orcid`: the iD (`0000-0002-1825-0097`) or its address on orcid.org. It is checked, with its check digit: a wrong one is left out (the author is not) and the editor says so.
- `ror`: the [ROR](https://ror.org/) identifier of the organization of the affiliation, not of the person.

The order is the order of citation. An author who has no name is skipped. The web app asks for the given and the family names apart in two fields; an author that `data.yaml` gives as a single `name` is kept as it is until you fill in both.

```yaml
authors:
  - given_names: Jane
    family_names: Doe
    affiliation: My Institution
    orcid: 0000-0002-1825-0097       # optional: the iD, or its address on orcid.org
    ror: https://ror.org/03a1kt624   # optional: the ROR of the organization of the affiliation (not of the person)
  - name: Wildlife Monitoring Team    # a group has no given or family names: only a name
```

#### `homepage`

Optional. Text: the address of a page about the dataset.

```yaml
homepage: https://example.org
```

#### `keywords`

Optional. A list, or words separated by commas. They are cleaned: trimmed, and a repeated one is taken once.

```yaml
keywords: [camera-trap, wildlife]   # a list, or words separated by commas
```

#### `language`

Optional. The language of the text of the record, as three letters ([ISO 639-3](https://iso639-3.sil.org/): `eng`, `spa`…); `en`, `es`… are read and converted.

```yaml
language: eng
```

#### `collection_period`

Optional. `start` and `end`, two ISO dates (`2026-01-31`); the end cannot come before the start. If it is missing, the `period` of `acquisition` is used, and that is the one the web app edits (*Acquired from* and *Acquired until*, see [3.2 of the web guide](guide-web-yolo.md#32-fill-in-the-description)), so there is no separate field for it there.

```yaml
collection_period:
  start: 2020-10-19
  end: 2023-03-17
```

#### `publisher`

Optional. `name` (needed), `website` and `email`: the organization that publishes the dataset. In the wizard it is chosen from the organizations of `settings.toml`, the same list Camtrap DP uses.

```yaml
publisher:
  name: University of Huelva
  website: https://www.uhu.es/
```

#### `copyright_holders`

Optional. A list of names: whoever holds the rights over the dataset (for example `University of Huelva`). In the wizard it is chosen from the same list of organizations.

```yaml
copyright_holders:
  - Spanish National Research Council
```

#### `contact`

Optional. `name` and `email`: who answers about the dataset. **The email is never sent anywhere**, because the record is public; it must have one `@` between two parts, or it is refused.

```yaml
contact: {name: Jane Doe, email: jane.doe@example.org}
```

#### `grants`

Optional. A list of the grants that funded the dataset; each one needs:

- `funder_doi`: the DOI of the funder in the Crossref Funder Registry (`10.13039/501100000780`); the address `https://doi.org/…` is accepted and removed.
- `code`: the number of the grant.
- `funder` and `title`: only to read them in the text of the record.

Zenodo only accepts a funder and a grant it knows: if it refuses one, the upload says so.

```yaml
grants:
  - {funder_doi: 10.13039/501100000780, code: "101052342", funder: European Commission, title: WildINTEL}
```

#### `funding`

Optional. Text (Markdown) added to the funding information of the record, after the standard WildINTEL text. In the wizard it is the *Additional funding text* field.

```yaml
funding: Additional support by the Example Foundation.
```

#### `acknowledgements`

Optional. Text (Markdown) added to the acknowledgements of the record, after the standard thanks, which are always included. In the wizard it is the *Additional acknowledgements text* field.

```yaml
acknowledgements: Thanks to the park rangers.
```

#### `acquisition`

Optional. How the images were obtained: `description` (cameras, sensors, external sources…) and `period` (`start` and `end`, ISO dates).

```yaml
acquisition:
  description: How the images were obtained (cameras, sensors, external sources…).
```

#### `annotation`

Optional. How the dataset was labelled: `tool`, `criteria` (what counts as an object and how a box is drawn) and `annotators`, a list of people (a bare name works; or `name`, `affiliation` and `orcid`, checked as in `authors`).

```yaml
annotation:
  tool: CVAT
  criteria: What counts as an object and how a box is drawn.
  annotators:
    - {name: Jane Doe, affiliation: Example University, orcid: 0000-0002-1825-0097}
```

#### `inclusion_criteria`

Optional. Text: which images and objects were kept, and which were left out.

```yaml
inclusion_criteria: Which images and objects were kept, and which were left out.
```

#### `preprocessing`

Optional. Text: resizing, normalization, removal of duplicates…

```yaml
preprocessing: Resizing, normalization, removal of duplicates…
```

#### `split_method`

Optional. Text: how the images were divided into `train`, `val` and `test`: at random, by camera, by date… It says whether the
same place or the same day can be in two splits, which no check can find out. Without it, a reader cannot tell whether
the evaluation is fair ([Kapoor and Narayanan, 2023](#references)).

```yaml
split_method: Split by camera, so that no camera is in two splits.
```

#### `intended_use`

Optional. Text: what the dataset was made for, and what it should not be used for. It is one of the sections that the
dataset cards of Hugging Face and the Croissant format ask for ([references](#references)).

```yaml
intended_use: To train detectors of Mediterranean fauna; not to count individuals.
```

#### `personal_data`

Optional. Text: whether the images show people, vehicles or places that identify someone, and what was done about it
(removed, blurred, not present). It is the place to say it for a camera-trap dataset, where a person can walk in front of a
camera. It does not look into the images: the only thing the wizard looks for is the position in the EXIF data, see
[the checks](#content-checks).

```yaml
personal_data: No person is visible; images with people were removed.
```

#### `known_biases`

Optional. Text: what the dataset is skewed by: few photos at night, one species much more frequent than the others, one
habitat.

```yaml
known_biases: Few photos at night; red deer is the most frequent species.
```

#### `limitations`

Optional. Text: when the dataset should not be used or generalized.

```yaml
limitations: When the dataset should not be used or generalized.
```

#### `usage`

Optional. What it takes to use the dataset: `yolo_version`, `python`, `dependencies` (a list) and `train_example` (the command to train).

```yaml
usage:
  yolo_version: ultralytics >= 8.3
  python: ">=3.10"
  dependencies: [ultralytics]
  train_example: yolo detect train data=data.yaml model=yolo11n.pt epochs=50 imgsz=640
```

#### `related_publications`

Optional. A list of works related to the dataset; each one needs its `citation` and can have a `doi`.

```yaml
related_publications:
  - citation: Doe, J. (2026). A paper about this dataset.
    doi: 10.1234/example
```

In the web app these fields are filled in a form, and some of its values come from the settings: see
[Where the form gets its values](guide-web-yolo.md#where-the-form-gets-its-values) in the user guide.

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
| An image carries GPS coordinates in its EXIF data (*No image carries GPS coordinates*, see [content checks](#content-checks)) | error, unless set to *Warn* or *Skip* in the wizard |

### Content checks {#content-checks}

The wizard can also look at the images themselves: to find the same picture where it should not be, and to find a position in them. Each one is set to
*Skip*, *Warn* or *Must pass*, as the checks above:

- **No image is in more than one split.** Two images are the same when their content is the same (their SHA-256), so a
  copy with another name is found. It matters because a model that trained on an image gets it right at the
  evaluation: the numbers look better than they are. This kind of leak is a known cause of results that cannot be
  reproduced ([Kapoor and Narayanan, 2023](#references)).
- **No image is repeated inside a split.** The same image twice in `train` weighs more in the training; in `val` it
  counts twice in the evaluation.
- **No image has a look-alike in another split.** A burst of camera-trap photos of the same animal is made of
  different files that look almost the same, so the check above does not see them. Here each image is reduced to a
  64-bit *difference hash* (a 9 by 8 grayscale version, each pixel compared with its right neighbour; see
  [Hoyt](#references)), and two images are look-alikes when at most 4 of those bits differ. A copy resized,
  recompressed or with another brightness is found; one that is rotated or cropped may not be. An exact copy is
  reported by the first check, not here. To avoid comparing every pair, only the hashes that share one of five pieces
  of the hash are compared, which finds every pair that differs in at most 4 bits
  ([Norouzi et al., 2012](#references)). It decodes every image, so it takes longer and starts as *Skip*, and two
  different photos can be flagged when they look alike.

- **No image carries GPS coordinates.** The EXIF data of a photo can say where it was taken, and it is published with the
  image, so an image with a latitude or a longitude in it is a position made public. It reads only the header of each file
  (JPEG, PNG and the other formats that hold EXIF), not the pixels, so it is fast. Unlike the others it starts as *Must pass*:
  an image that has them fails the check. To go on, remove that data from the images (with a tool such as
  [ExifTool](https://exiftool.org/), on a copy), or set the check to *Warn* if the position is meant to be public. It does not look at other places
  where a position can be written, such as XMP or the name of the file, nor remove the data itself: the images you give are
  never modified.

Each one lists the images it found, up to 1,000, and an image that cannot be read is left out and said.

None of the checks of the splits can know how the splits were made. If photos of the same camera or of the same day were shared out
between `train` and `val` at random, there can be a leak that no hash shows; the way to avoid it is to split by camera or
by date, and to say it in `methodology`.

## 5. What gets published

Between validating the dataset and sending it to a repository, the export is built: everything that is going
to be published is written into a folder, and nothing is sent yet. Next is a summary of the structure that is
generated, made of the files indicated in [5.2](#52-the-files-of-the-export); the following sections detail
each folder and file.

```
export/                           ← the example ultralytics/extras (14 images, 16 objects, 5 classes), as laid out for
│                                       Zenodo and B2SHARE; Hugging Face Hub lays it out differently (see section 6)
├── README.md                     ← generated: the description of the record
├── CITATION.cff                  ← generated: the citation
├── LICENSE                       ← generated: the text of the license
├── metadata.json                 ← generated: the description of the dataset (5.1); it stays in the folder, it is not uploaded
├── methodology.md                ← generated, only if there is something for it
├── annotation_guidelines.md      ← generated, only if there is an annotation
├── data_dictionary.md            ← generated: classes, files and how to read a label
├── quality_report.md             ← generated: totals, splits, classes, duplicates and checks
├── dataset_metadata.json         ← generated: the whole metadata and the statistics
├── checksums-sha256.txt          ← generated: the SHA-256 of every file that is uploaded
└── yolo.zip                      ← your dataset, as it is
    ├── data.yaml
    ├── images/
    │   ├── train/                   8 images
    │   ├── val/                     3 images
    │   └── test/                    3 images
    ├── labels/
    │   ├── train/                   8 label files
    │   ├── val/                     3 label files
    │   └── test/                    3 label files
    └── additional_info/             the extra files of the dataset
        ├── lists/annotations.csv
        └── statistics/statistics.csv
```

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

### 5.2 The files of the export

Whatever the repository, the export has these files. They are generated from the metadata and the files of your
dataset, and each one says which fields of [`data.yaml`](#32-the-fields) it is built from.

#### `README.md` {#file-readme}

*Built from:* [`title`](#title), [`description`](#description), [`license`](#license), [`keywords`](#keywords), [`usage`](#usage), [`limitations`](#limitations), [`grants`](#grants), [`funding`](#funding), [`acknowledgements`](#acknowledgements), and the statistics read from the files.

The description of the record, the first thing anyone reads. It starts with a header (`license`, `pretty_name`,
`task_categories`, `size_categories`, `tags`) and has the sections *About this record*, *Dataset statistics*
(images and objects per split and per class), *Documentation*, *Reproducibility and usage* (from `usage`),
*Integrity verification*, *Source*, *Contributing*, *Funding* (the standard text, the grants and the `funding`
text), *Acknowledgements*, *License*, *Citation* and *Limitations and ethical considerations* (what you wrote in
`limitations` comes first, then a general reminder). The part about the
format is written specifically for YOLO: split layout, number of classes and their names.

#### `CITATION.cff` {#file-citation}

*Built from:* [`title`](#title), [`authors`](#authors), [`contact`](#contact), [`version`](#version), [`license`](#license), [`keywords`](#keywords), [`publisher`](#publisher), [`copyright_holders`](#copyright_holders).

The citation of the dataset in a machine-readable file, written in the
[Citation File Format](https://citation-file-format.github.io/). It carries the title, the authors (with their
affiliation and ORCID), the contact, the version, the date it was released, the license and the keywords, and
a `preferred-citation` with the publisher and the copyright (`© <year> <rights holders>`). It is what makes the
dataset citable by a tool and not only by a person.

#### `LICENSE` {#file-license}

*Built from:* [`license`](#license).

The text of the license chosen in `license`.

#### `metadata.json` {#file-metadata}

*Built from:* every field of the description (see [5.1](#51-the-description)).

The description of [5.1](#51-the-description) saved as it is, the same for every product type. It also keeps a
`publish_history` of what was published before. It is bookkeeping of the export: it stays in the folder, and it is
not uploaded or listed in the checksums.

#### `methodology.md` {#file-methodology}

*Built from:* [`acquisition`](#acquisition), [`inclusion_criteria`](#inclusion_criteria), [`preprocessing`](#preprocessing), [`split_method`](#split_method), [`intended_use`](#intended_use), [`personal_data`](#personal_data), [`known_biases`](#known_biases), [`limitations`](#limitations).

How the dataset was made and what to know before using it: *Data acquisition*, *Inclusion and exclusion criteria*,
*Preprocessing*, *How the splits were made*, *Intended use*, *Personal data*, *Known biases* and *Limitations*, in that order.
It is written only when there is something for it, that is, when one of those keys says something, and each section only
when its own key does.

#### `annotation_guidelines.md` {#file-annotation-guidelines}

*Built from:* [`annotation`](#annotation).

How the dataset was labelled: *Tool*, *Criteria*, *Annotators* and *Format of the labels*. It is written only when
there is an `annotation`.

#### `data_dictionary.md` {#file-data-dictionary}

*Built from:* the classes of `data.yaml` and the files of the dataset.

Always written. The classes with their number of objects, the files, and how to read a label
(`class cx cy w h`, normalized, or a polygon).

#### `quality_report.md` {#file-quality-report}

*Built from:* the images and labels of the dataset.

Always written. *Totals*, *Splits*, *Classes*, *Duplicates* and *Checks*: objects per image, empty images,
resolutions, shares per split and class, duplicate images between splits and the result of the structure checks.
It reads every image once (for its size and to find duplicates), so it takes as long as reading the dataset.

#### `dataset_metadata.json` {#file-dataset-metadata}

*Built from:* every field of `data.yaml`, plus the statistics read from the files.

Always written. The whole metadata and the sections of `data.yaml` in one machine-readable file, with the
statistics of the dataset (`classes`, `statistics` and `format`).

#### `checksums-sha256.txt` {#file-checksums}

The SHA-256 of every file that is uploaded, `yolo.zip` among them, to verify that nothing was corrupted or truncated
after downloading. The files inside the zip are not listed one by one: the zip as a whole is. The file does not list
itself, nor the two internal files that are not uploaded (`metadata.json` and `yolo-source.json`).

#### Documents and extra files of your own {#extra-files}

If your dataset has `documentation/<name>.md` with the name of one of the documents above, it is copied as it is and
nothing is written in its place.

**Extra files.** Anything in your dataset's root that is not `data.yaml`, `images/` or `labels/` (lists,
statistics, a spreadsheet…) is gathered under `additional_info/`, so it never collides with a generated file.
A dataset's own `additional_info/` is copied as it is when nothing else is loose in the root; if there are loose
files too, they are gathered under `additional_info/` and the dataset's own folder goes one level down, as
`additional_info/additional_info/`, so that nothing is overwritten. Hidden files and folders, and whatever is in `images/` or
`labels/` outside the splits, are not published (the second is reported as a warning).

There is no privacy flag per image: every image under `images/` is treated as publishable, so check that you
are allowed to publish all of them before you start. Whatever the publishing mode, every export includes `data.yaml`,
`images/` and `labels/`: a YOLO dataset's images are already local and have nowhere else to point at.

## 6. Where it can be published

| Repository | Availability | What is stored there |
|---|---|---|
| [Hugging Face Hub](publishing-hfh.md) | ✅ Available | [AI Dataset on Hugging Face Hub](publishing-hfh-yolo.md#what-gets-stored) |
| [Zenodo](publishing-zenodo.md) | ✅ Available | [AI Dataset on Zenodo](publishing-zenodo-yolo.md#what-gets-stored) |
| [B2SHARE (EUDAT)](publishing-b2share.md) 🇪🇺 | ✅ Available | [AI Dataset on B2SHARE](publishing-b2share-yolo.md#what-gets-stored) |
| [GBIF](https://www.gbif.org/) | ❌ Not applicable | — |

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
- [Citation File Format](https://citation-file-format.github.io/) — `CITATION.cff`, with the `given-names` and `family-names` of a person.
- [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/) — contributor types, dates and related
  identifiers used for the Zenodo record.
- [Zenodo developers](https://developers.zenodo.org/) — the deposit metadata (creators, grants, related identifiers, language).
- [ORCID](https://orcid.org/), [ROR](https://ror.org/) and the [Crossref Funder Registry](https://www.crossref.org/services/funder-registry/)
  — the identifiers of people, organizations and funders.
- [ISO 639-3](https://iso639-3.sil.org/) — language codes; [SPDX License List](https://spdx.org/licenses/) — license ids.
- Hugging Face, [Dataset cards](https://huggingface.co/docs/hub/datasets-cards) — the sections they suggest (intended
  uses, personal and sensitive information, biases, limitations) behind `intended_use`, `personal_data` and `known_biases`.
- MLCommons, [Croissant RAI](https://docs.mlcommons.org/croissant/docs/croissant-rai-spec.html) — the responsible AI
  extension of the Croissant metadata format, which asks for how the data was collected and split, its biases and its personal information.
- Kapoor, S. and Narayanan, A. (2023), [Leakage and the reproducibility crisis in machine-learning-based science](https://doi.org/10.1016/j.patter.2023.100804),
  *Patterns* 4(9): 100804 — why a model must not see in training what it is evaluated on.
- Hoyt, B., [Duplicate image detection with perceptual hashing in Python](https://benhoyt.com/writings/duplicate-image-detection/)
  — the difference hash, after Krawetz, N. (2013), *Kind of Like That*, The Hacker Factor Blog.
- Norouzi, M., Punjani, A. and Fleet, D. J. (2012), [Fast search in Hamming space with multi-index hashing](https://doi.org/10.1109/CVPR.2012.6248043),
  *CVPR*, pp. 3108-3115 — comparing only the hashes that share a piece of the hash.

# AI Model

This guide describes the **AI Model** product type — a trained model, its weights and the description of what it does —
what it is, how it is laid out, the metadata that describes it, and what gets published. See the
[Publishing Guide](publishing-guide.md) (plus the per-repository guides it links to) for how the publishing process
itself works.

---

## 1. What is an AI model

An AI model, for this tool, is a trained model: **its weights** and a file, `model.yaml`, that says what it is, what it is for,
how it was trained and measured, and what it cannot do. **No source code is published**; `model.yaml` may link to it.

The weights are never opened: loading some formats runs the code they carry, so everything said about the model comes from
`model.yaml`, and the files are only read as bytes to measure them (their size and their SHA-256).

A model can be given as a folder or a zip file on this computer, or as the address of a zip file (a direct link that
serves the zip itself, not a web page, with no user or password in it). Inside the zip, `weights/` can be at its root or
inside the only folder it holds.

!!! note "The source is never modified"
    Whichever way a model is given, your own files are never modified: the app works on a copy of `model.yaml` and links the
    weights, in a folder of its own. What you write in the editor is not saved back to your folder.

It can be published to Hugging Face Hub, Zenodo and B2SHARE; the web app always includes Zenodo (see
[6](#6-where-it-can-be-published)). The [web guide](guide-web-ai-model.md) goes through the app step by step.

---

## 2. Raw model layout

```text
my-model/
├── model.yaml          what the model is (the web app writes it if there is none)
├── weights/            required: .pt, .onnx or any other format
│   ├── shapes.onnx
│   └── shapes.pt
├── additional_info/    optional: curves, confusion matrix, profiles…
│   └── results.csv
└── train.py            anything else is left out of the publication
```

`model.yaml` is explained in [3](#3-metadata); a complete one, and the folder above, are in `examples/ai_model/full`.

### The weights

`weights/` is required, with at least one file in it (the folders inside it are kept). Their format is told by the extension
of each file, which is all that is looked at:

| Extension | Format |
|---|---|
| `.pt`, `.pth` | PyTorch |
| `.onnx` | ONNX |
| `.engine`, `.trt` | TensorRT |
| `.tflite` | TensorFlow Lite |
| `.pb` | TensorFlow |
| `.h5`, `.keras` | Keras |
| `.safetensors` | safetensors |
| `.mlmodel`, `.mlpackage` | Core ML |
| `.xml` | OpenVINO |
| `.ckpt` | checkpoint |
| `.bin` | binary |
| any other | unknown |

Each weights file is listed, with its format, size and SHA-256, in the metadata that is published (see
[`model_metadata.json`](#file-model-metadata)).

### Additional information

`additional_info/` is optional and is published as it is: whatever helps to understand the model but is not the model, such as the
training curves (`results.csv`), a confusion matrix or a profile.

### What is left out

Only `model.yaml`, `weights/` and `additional_info/` are published. Anything else in the folder, such as the code that
trained the model, is left out. When the export is built, the command line prints which entries were not published; the web app writes it in its log and does not show it on screen.

---

## 3. Metadata

### 3.1 The `model.yaml` file

`model.yaml` is the description of the model. Some of its keys are required and the rest are optional: the five marked
**required** below must be there before publishing. A key that is not listed here is **refused**, so that a misspelt one is not
silently left out of the publication. Next is a `model.yaml` that contains every key it recognises; it is the one of
`examples/ai_model/full/model.yaml`.

```yaml
title: Example Shape Detector
description: A made-up detector of drawn shapes. The weights are placeholders.
version: '1.0'
license: AGPL-3.0                 # an SPDX identifier
authors:
- given_names: Jane              # a person; an organization has only a name
  family_names: Researcher
  affiliation: WildINTEL Example Institute
  orcid: 0000-0002-1825-0097
  ror: https://ror.org/03a1kt624
task: object detection
architecture: YOLOv8n
framework: Ultralytics
input_size: 320 x 320
classes:
- circle
- square
- triangle
metrics:
  Macro F1: '0.90'
  mAP50: '0.93'
limitations: It is not a real model.
training_dataset: https://github.com/wildintelproject/wildintel-publisher/tree/development/examples/ai_datasets/ultralytics/basic
code_url: https://github.com/wildintelproject/wildintel-publisher
language: eng
grants:
- funder_doi: 10.13039/501100000780
  code: '101052342'
  funder: European Commission
  title: WildINTEL
contact:
  name: Jane Researcher
  email: jane.researcher@example.org
parameters: 3.2M
intended_use: Counting the shapes of a drawing in a teaching example. It is not meant for any real detection task.
out_of_scope: Any use on photographs of animals or people.
ethics: The training images are drawings, with no people and no personal data.
base_model:
  name: YOLOv8n
  url: https://github.com/ultralytics/ultralytics
  license: AGPL-3.0
training:
  methodology: Fine-tuned from the pretrained YOLOv8n weights on the synthetic shapes dataset, with the default augmentation.
  epochs: 100
  hardware: One consumer GPU with 8 GB
  duration: 35 minutes
  seed: 42
  code_commit: 0123456789abcdef0123456789abcdef01234567
  optimizer: SGD with momentum 0.937
  scheduler: Cosine decay
  augmentation: Mosaic, horizontal flip and HSV changes.
  split_strategy: 80 % train, 10 % validation, 10 % test, by image.
  checkpoint_criterion: The best fitness (0.1 mAP50 + 0.9 mAP50-95) on the validation split.
  library_versions: {ultralytics: 8.3.0, torch: 2.2.1}
  hyperparameters:
    batch: 16
    lr0: 0.01
    imgsz: 320
evaluation:
  dataset: A held-out split of the synthetic shapes dataset, never used in the training.
  inference_time: 4 ms per image
  images: 120
  objects: 340
  thresholds: confidence 0.25, IoU 0.7
  comparison: The base model without fine-tuning reaches an mAP50 of 0.31 on the same split.
  hardware: One consumer GPU with 8 GB
  framework_version: ultralytics 8.3
  per_class:
    circle: {precision: '0.95', recall: '0.91'}
    square: {precision: '0.92', recall: '0.90'}
    triangle: {precision: '0.89', recall: '0.86'}
usage:
  python: '3.11'
  pytorch: '2.2'
  cuda: '12.1'
  operating_systems: [Linux, Windows]
  min_gpu: Any with 2 GB
  ram: 4 GB
  vram: 1 GB
  cpu: Yes, about 40 ms per image
  compatible_frameworks: [ONNX Runtime, OpenVINO]
  dependencies: [ultralytics>=8.3, torch>=2.2]
  inference_example: |
    from ultralytics import YOLO
    model = YOLO("weights/shapes.pt")
    results = model("shapes.png")
related_publications:
- citation: Jocher, G. et al. (2023). Ultralytics YOLOv8.
  doi: 10.5281/zenodo.3908559
inference:
  preprocessing: RGB image, no cropping.
  normalization: Pixels divided by 255.
  resize: Letterbox to 320 x 320, keeping the aspect ratio.
  confidence_threshold: 0.25
  iou_threshold: 0.7
  nms: Class-aware, at most 300 detections per image.
  output_format: A box (x1, y1, x2, y2 in pixels), a confidence and a class number per detection.
artifact:
  precision: FP32
  flops: 8.7 GFLOPs
  date: '2026-12-01'
```

The keys are grouped as follows:

| Group | Keys |
|---|---|
| Description (all five **required**) | [`title`](#title), [`description`](#description), [`version`](#version), [`license`](#license), [`authors`](#authors) |
| About the model | [`task`](#task), [`architecture`](#architecture), [`framework`](#framework), [`parameters`](#parameters), [`input_size`](#input_size), [`classes`](#classes), [`keywords`](#keywords), [`language`](#language) |
| Credits and rights | [`publisher`](#publisher), [`copyright_holders`](#copyright_holders), [`contact`](#contact), [`code_license`](#code_license), [`grants`](#grants) |
| Where it comes from | [`base_model`](#base_model), [`training_dataset`](#training_dataset), [`code_url`](#code_url), [`related_publications`](#related_publications) |
| How it was trained and measured | [`training`](#training), [`metrics`](#metrics), [`evaluation`](#evaluation) |
| How to run it | [`usage`](#usage), [`inference`](#inference), [`artifact`](#artifact) |
| Use and limits | [`intended_use`](#intended_use), [`out_of_scope`](#out_of_scope), [`limitations`](#limitations), [`ethics`](#ethics) |

A number is read as text (`epochs: 100`, `python: 3.11`), so it can be written without quotes; a version such as `'1.0'` is
better between quotes, or YAML reads it as the number 1.

### 3.2 The fields

Where each key ends up, in the files of the export and in the record of the repository, is explained in
[5.2](#52-the-files-of-the-export).

#### `title`

**Required.** Text. The name of the model. It is the title of the record in every repository, the heading of the README and of
the model card, and the title of the citation.

```yaml
title: Example Shape Detector
```

#### `description`

**Required.** Text (Markdown is fine). What the model is and what it detects or does. It is the description of the record
and appears in the README and the model card.

```yaml
description: A made-up detector of drawn shapes. The weights are placeholders.
```

#### `version`

**Required.** Text: write it between quotes (`'1.0'`) so YAML does not read it as a number. It is the version of the record and of the
citation. When you publish a new version of a model already published, the wizard refuses a version that is not newer than the
last one.

```yaml
version: '1.0'
```

#### `license`

**Required.** The license of **the weights**, which are what the record publishes: an [SPDX](https://spdx.org/licenses/)
identifier (`AGPL-3.0`, `CC-BY-4.0`, `MIT`). It is the license of the record, of the citation and of the model card. A model can
carry up to three licenses, see [`code_license`](#code_license) and [`base_model`](#base_model).

```yaml
license: AGPL-3.0
```

#### `authors`

**Required**, at least one. A list; each author needs a name, written in one of two ways:

- `name`: the whole name, as text (`Jane Researcher`).
- `given_names` and `family_names`, together: `Ana María` and `López Pérez`. The repositories and the citation tell the two apart.
  If only one of the two is there, neither is used and the author is read by its `name`. If `name` is missing, it is written from
  them.

Each author can also have:

- `affiliation`: the organization, as text.
- `orcid`: the iD (`0000-0002-1825-0097`) or its address on orcid.org. It is checked, with its check digit: **a wrong one makes
  `model.yaml` not valid.**
- `ror`: the [ROR](https://ror.org/) identifier of the organization of the affiliation, not of the person. It is checked too.

The order is the order of citation.

```yaml
authors:
- given_names: Jane
  family_names: Researcher
  affiliation: WildINTEL Example Institute
  orcid: 0000-0002-1825-0097
  ror: https://ror.org/03a1kt624
```

#### `task`

Optional. Text: what the model does (`object detection`, `image classification`). It is part of the overview of the model card and
of the cards of the repositories.

```yaml
task: object detection
```

#### `architecture`

Optional. Text: the architecture of the network (`YOLOv8n`, `ResNet-50`).

```yaml
architecture: YOLOv8n
```

#### `framework`

Optional. Text: the library the model was made with (`Ultralytics`, `PyTorch`).

```yaml
framework: Ultralytics
```

#### `parameters`

Optional. Text: how many parameters it has (`3.2M`).

```yaml
parameters: 3.2M
```

#### `input_size`

Optional. Text: the size of the images the model takes (`320 x 320`). Where the model needs another one at inference, see
[`inference`](#inference).

```yaml
input_size: 320 x 320
```

#### `classes`

Optional. What the model tells apart. A list of names, in the order of their numbers, or a mapping `{0: name}` as in a YOLO
`data.yaml`; with the mapping, the numbers must be whole and run 0, 1, 2… with none missing, or the model is refused.

```yaml
classes:
- circle
- square
- triangle
```

#### `keywords`

Optional. A list, or words separated by commas. They go to the records, the citation and the tags of the card of Hugging Face
Hub.

```yaml
keywords: [camera-trap, detector]
```

#### `language`

Optional. The language of the documentation, as two or three letters (`en` or `eng`); it is kept as the three letters of
[ISO 639-3](https://iso639-3.sil.org/).

```yaml
language: eng
```

#### `publisher`

Optional. `name` (needed), `website` and `email`: the organization that publishes the model. It is the same key as in the `data.yaml` of an AI dataset.

```yaml
publisher:
  name: University of Huelva
  website: https://www.uhu.es/
```

#### `copyright_holders`

Optional. A list of names: whoever holds the rights over the model (for example `University of Huelva`). It is the same key as in the `data.yaml` of an AI dataset.

```yaml
copyright_holders:
- Spanish National Research Council
```

#### `contact`

Optional. `name` and `email`: who answers about the model. The name is the contact of the records and of the citation; the
email is written only in the metadata of the model.
**`model.yaml` is published** with the model: the address is public. Leave it out if it must not be.

```yaml
contact:
  name: Jane Researcher
  email: jane.researcher@example.org
```

#### `code_license`

Optional. Text: the license of the code at [`code_url`](#code_url), only if it is not the one of the weights. The two are often
different, so the model card says each. See [Three licenses](#three-licenses).

```yaml
code_license: Apache-2.0
```

#### `grants`

Optional. A list of the grants that funded it: `funder_doi` (the DOI of the funder, with or without `https://doi.org/`),
`code` (the code of the grant) and, optionally, `funder` and `title`. Zenodo only accepts the funders and grants it knows.

```yaml
grants:
- funder_doi: 10.13039/501100000780
  code: '101052342'
  funder: European Commission
  title: WildINTEL
```

#### `base_model`

Optional. The model this one was trained from, whose license limits what can be done with the weights: `name`, `url` and
`license`. If `url` is a DOI or a web address, the record is related to it as *isDerivedFrom* (a model), the relation of the
DataCite schema for a work that comes from another one; a base model with only a name cannot be linked, so it is not. If its
`license` differs from the one of the weights, preparing the record warns you: check that the base model allows publishing the weights
under yours.

```yaml
base_model:
  name: YOLOv8n
  url: https://github.com/ultralytics/ultralytics
  license: AGPL-3.0
```

#### `training_dataset`

Optional. A DOI (`10.…/…`) or a web address (`https://…`) of the data it was trained with: anything else is refused. In Zenodo
the record is related to it as *isDerivedFrom* (a dataset).

```yaml
training_dataset: 10.5281/zenodo.123456
```

#### `code_url`

Optional. A web address (`https://…`) of the code. The code is not published: the model card and the reproducibility
document point to it, and in Zenodo the record is related to it as *isSupplementedBy* (software).

```yaml
code_url: https://github.com/user/repo
```

#### `related_publications`

Optional. A list of works about the model: `citation` (text) and, optionally, `doi`. They are listed in the model card and, in
Zenodo, the DOIs are related to the record as *references*.

```yaml
related_publications:
- citation: Jocher, G. et al. (2023). Ultralytics YOLOv8.
  doi: 10.5281/zenodo.3908559
```

#### `training`

Optional. How the model was trained. Every key is optional text:

- `methodology`: how it was trained, in words (`Fine-tuned from the pretrained YOLOv8n weights…`).
- `epochs`, `duration` and `hardware` (`One consumer GPU with 8 GB`).
- `seed`: the random seed.
- `code_commit`: the commit of the code that trained it, which with the dataset identifies what produced the weights.
- `optimizer` and `scheduler`.
- `augmentation`: the changes made to the images while training.
- `split_strategy`: how the data was divided into splits (`80 % train, 10 % validation, 10 % test, by image`).
- `checkpoint_criterion`: how the weights were chosen (`The best fitness on the validation split`).
- `library_versions`: a mapping of library to version (`{ultralytics: 8.3.0, torch: 2.2.1}`).
- `hyperparameters`: a mapping of name to value (`{batch: 16, lr0: 0.01}`).

```yaml
training:
  methodology: Fine-tuned from the pretrained YOLOv8n weights on the synthetic shapes dataset.
  epochs: 100
  seed: 42
  code_commit: 0123456789abcdef0123456789abcdef01234567
  library_versions: {ultralytics: 8.3.0, torch: 2.2.1}
  hyperparameters:
    batch: 16
    lr0: 0.01
```

#### `metrics`

Optional. A mapping of the name of a metric to its value, as text (`mAP50: '0.93'`). They are the headline results of the
model.

```yaml
metrics:
  Macro F1: '0.90'
  mAP50: '0.93'
```

#### `evaluation`

Optional. How it was measured, on data that was **not** used to train it. Every key is optional:

- `dataset`: which data (`A held-out split of the synthetic shapes dataset, never used in the training`).
- `images` and `objects`: how many.
- `thresholds`: the ones used (`confidence 0.25, IoU 0.7`).
- `inference_time`, `hardware` and `framework_version`.
- `comparison`: how it compares with the base model.
- `notes`: anything else worth saying.
- `per_class`: for each class, a mapping of metric to value.

```yaml
evaluation:
  dataset: A held-out split of the synthetic shapes dataset, never used in the training.
  images: 120
  objects: 340
  comparison: The base model without fine-tuning reaches an mAP50 of 0.31 on the same split.
  per_class:
    circle: {precision: '0.95', recall: '0.91'}
    square: {precision: '0.92', recall: '0.90'}
```

#### `usage`

Optional. What it takes to run it:

- `python`, `pytorch` and `cuda`: the versions.
- `dependencies`: a list (`[ultralytics>=8.3, torch>=2.2]`).
- `operating_systems`: a list (`[Linux, Windows]`).
- `min_gpu`, `ram`, `vram` and `cpu` (`Yes, about 40 ms per image`).
- `compatible_frameworks`: a list (`[ONNX Runtime, OpenVINO]`).
- `inference_example`: a piece of code that runs the model.

```yaml
usage:
  python: '3.11'
  dependencies: [ultralytics>=8.3, torch>=2.2]
  operating_systems: [Linux, Windows]
  min_gpu: Any with 2 GB
  inference_example: |
    from ultralytics import YOLO
    model = YOLO("weights/shapes.pt")
    results = model("shapes.png")
```

#### `inference`

Optional. How an image is given to the model and what comes out, which the results depend on: `preprocessing`,
`normalization`, `resize`, `confidence_threshold`, `iou_threshold`, `nms` (non-maximum suppression) and `output_format`. Every key is
optional text.

```yaml
inference:
  preprocessing: RGB image, no cropping.
  normalization: Pixels divided by 255.
  resize: Letterbox to 320 x 320, keeping the aspect ratio.
  confidence_threshold: 0.25
  iou_threshold: 0.7
  output_format: A box (x1, y1, x2, y2 in pixels), a confidence and a class number per detection.
```

#### `artifact`

Optional. What the weights are, beyond what their files say: `precision` (`FP32`), `flops` and `date`.

```yaml
artifact:
  precision: FP32
  flops: 8.7 GFLOPs
  date: '2026-12-01'
```

#### `intended_use`

Optional. Text: what the model is for. It is one of the sections of a model card
([Mitchell et al., 2019](#references)).

```yaml
intended_use: Counting the shapes of a drawing in a teaching example.
```

#### `out_of_scope`

Optional. Text: what it must not be used for.

```yaml
out_of_scope: Any use on photographs of animals or people.
```

#### `limitations`

Optional. Text: where it should not be trusted.

```yaml
limitations: It is not a real model.
```

#### `ethics`

Optional. Text: data protection, bias and risks.

```yaml
ethics: The training images are drawings, with no people and no personal data.
```

### Three licenses

A model can carry up to three licenses, and they are often different, so the model card says each:

| Key | Of what | Where it goes |
|---|---|---|
| [`license`](#license) | the weights, which are what the record publishes | the license of the record, the citation and the model card (*License of the weights*) |
| [`code_license`](#code_license) | the code at `code_url`, which is not published | the model card (*License of the code*) |
| [`base_model.license`](#base_model) | the model this one was trained from | the model card (*License of the base model*) |

Zenodo takes a single license for a record, so only `license` is the one of the record.

---

## 4. Validation

The model is validated before anything is published. Errors stop the process; warnings are only shown.

| Check | Result |
|---|---|
| The folder has a `model.yaml` (the web app writes an empty one if there is none) | error |
| `model.yaml` is valid YAML and has no key that is not listed above | error |
| `weights/` holds at least one file | error |
| `classes`, given as a mapping, is numbered 0, 1, 2… with none missing | error |
| `training_dataset` is a DOI or a web address, and `code_url` is a web address | error |
| An `orcid` or a `ror` is a valid one | error |
| `title`, `description`, `version`, `license` and at least one author are there | asked for in the wizard, which does not go on without them |
| The license of the weights is not the one of the `base_model` | warning |
| Entries in the folder that are not published | warning, naming them |

In the web app the last two warnings are the checks of the second part of the source step (see
[2.2](guide-web-ai-model.md#22-choose-the-checks)): each can be skipped, kept as a warning (the default) or required to pass before
the process goes on.

### How complete the description is

Besides the five required keys, the tool counts how much of the description is there, at three levels (required, recommended
and advanced), and says which are missing. It never blocks the process. For a model, the recommended ones are: at least three
`keywords`, `language`, the ORCID of an author, `contact`, `grants`, `task`, `architecture`, `classes`, `metrics`, `limitations`,
`intended_use`, `training_dataset` and the name of the `base_model`; the advanced ones are the finer details of the sections
above (the training methodology, the hyperparameters, the seed, the commit, the data of the evaluation, the preprocessing of the
inference, the least GPU it needs…). See [How complete is the description](publishing-guide.md#how-complete-is-the-description)
in the Publishing Guide.

---

## 5. What gets published

Between validating the model and sending it to a repository, the export is built: everything that is going to be published is
written into a folder, and nothing is sent yet. The weights and the folders are not changed by it; the documents are written from
`model.yaml`.

### 5.1 The description

The `README.md` has the title and the version, the description, an overview table (task, architecture, framework, parameters, input
size, base model and number of classes) with the classes, and then the intended use, the evaluation (the metrics), the training
data, the code, the limitations and the list of the documents that go beside it. It ends with how the record is laid out, how
to verify the files, the funding of the project and the grants of the model, the license and how to cite it. On Hugging Face Hub it starts with a
header with the license, the name and the keywords of the model, which the Hub reads; in the export for Zenodo and B2SHARE it does not, so that
it starts with the title. A section whose key is missing is not written.

### 5.2 The files of the export

The export for Zenodo and B2SHARE, built from `examples/ai_model/full`, is the following. Hugging Face Hub lays the same files out
differently, see [6](#6-where-it-can-be-published).

```text
zenodo-out/
├── ai_model.zip                 the model: model.yaml, weights/ and additional_info/
├── README.md
├── CITATION.cff
├── LICENSE
├── checksums-sha256.txt
├── model_card.md
├── evaluation_report.md         only if there are metrics or an evaluation
├── reproducibility.md           only if there is a training, a usage or a base model
├── inference.md                 only if there is an inference section or an example
├── model_metadata.json
└── metadata.json                bookkeeping: it stays in this folder, it is not uploaded
```

`ai_model.zip` holds the three entries of the model (`model.yaml`, `weights/`, `additional_info/`) and nothing else, so the
documents can be read without downloading the weights. A document with nothing to say is not made.

#### `README.md` {#file-readme}

*Built from:* the keys above, mainly [`title`](#title), [`description`](#description), [`version`](#version), [`license`](#license),
[`task`](#task), [`architecture`](#architecture), [`classes`](#classes), [`intended_use`](#intended_use), [`metrics`](#metrics),
[`training_dataset`](#training_dataset), [`code_url`](#code_url), [`limitations`](#limitations) and [`grants`](#grants).

The main document of the record, see [5.1](#51-the-description). The `description` field of the records of Zenodo and B2SHARE is the
[`description`](#description) key, not this file.

#### `CITATION.cff` {#file-citation}

*Built from:* [`title`](#title), [`authors`](#authors), [`version`](#version), [`license`](#license), [`keywords`](#keywords),
[`contact`](#contact) (its name) and [`code_url`](#code_url) (as the address of the code).

How to cite the model ("If you use this model, please cite it as below"), in the [Citation File Format](https://citation-file-format.github.io/), which GitHub, Zenodo and Zotero read.
A person with `given_names` and `family_names` is written as `given-names` and `family-names`, with the ORCID.

#### `LICENSE` {#file-license}

*Built from:* [`license`](#license).

The text of the license of the weights.

#### `metadata.json` {#file-metadata}

The metadata of the product, as the tool read it. It is **bookkeeping**: the tool uses it between its steps, and it is not uploaded.

#### `model_card.md` {#file-model-card}

*Built from:* every key but the details of the sections that have a document of their own.

Always written. The model card: the overview with the license of the weights, of the code and of the base model; the intended use,
the out-of-scope use, the classes, the training data and methodology, the performance, the limitations, the ethical
considerations, the code and the references; and the list of the other documents.

#### `evaluation_report.md` {#file-evaluation-report}

*Built from:* [`metrics`](#metrics) and [`evaluation`](#evaluation).

How it was measured: the setup (data, hardware, framework, time, images, objects, thresholds), the metrics, the results by class, the
comparison with the base model and the notes. It is written only when there are metrics or an `evaluation`.

#### `reproducibility.md` {#file-reproducibility}

*Built from:* [`training`](#training), [`training_dataset`](#training_dataset), [`base_model`](#base_model), [`usage`](#usage) and
[`code_url`](#code_url).

What is needed to repeat it: the training (epochs, duration, hardware, seed, commit, optimizer, scheduler, checkpoint), the data
split, the augmentation, the versions of the libraries, the hyperparameters, the training data, the base model, the environment and the
compatibility. It is written only when there is a `training`, a `usage` (besides the example) or a `base_model`.

#### `inference.md` {#file-inference}

*Built from:* [`inference`](#inference), [`input_size`](#input_size) and the `inference_example` of [`usage`](#usage).

How to run it: the input (preprocessing, normalization, resize), the detection (thresholds and non-maximum suppression), the output
and the example. It is written only when there is an `inference` or an example.

#### `model_metadata.json` {#file-model-metadata}

*Built from:* everything `model.yaml` says, plus the weights.

Always written. The structured metadata of the model, with only what the card says, and what was computed from the files: for each
weights file, its format, size and SHA-256. Nothing else is invented.

#### `checksums-sha256.txt` {#file-checksums}

The SHA-256 of each file that is uploaded (`ai_model.zip` included), so that a download can be checked. It lists the uploaded
files, not the contents of the zip.

---

## 6. Where it can be published

| Repository | What is stored there | Guide |
|---|---|---|
| **Hugging Face Hub** | A **model** repository (not a dataset one): the files as they are (`model.yaml`, `weights/`, `additional_info/`) and a `documentation/` folder with the documents, plus the README as its model card | [What gets stored on Hugging Face Hub](publishing-hfh-ai-model.md) |
| **Zenodo** | A record of the type *Model* with the files of the export above. The record links to the training dataset (*isDerivedFrom*), to the code (*isSupplementedBy*) and to its base model (*isDerivedFrom*), if `model.yaml` names them | [What gets stored in Zenodo](publishing-zenodo-ai-model.md) |
| **B2SHARE** | The same files as Zenodo, in a record of EUDAT | [What gets stored in B2SHARE](publishing-b2share-ai-model.md) |
| **GBIF** | — | — |

---

## References

- [Hugging Face model cards](https://huggingface.co/docs/hub/model-cards) and the [annotated model card template](https://github.com/huggingface/huggingface_hub/blob/main/src/huggingface_hub/templates/modelcard_template.md): the sections of a model card and the header the Hub reads.
- Mitchell, M. et al. (2019), [Model Cards for Model Reporting](https://arxiv.org/abs/1810.03993): intended use, evaluation data, ethical considerations and limitations.
- [MLflow Model](https://mlflow.org/docs/latest/model/index.html): the packaging of a model with its environment and its inference, the reference of `reproducibility.md` and `inference.md`.
- [DataCite Metadata Schema](https://schema.datacite.org/): the resource type *Model* and the relations of the Zenodo record (`IsDerivedFrom`, `IsSupplementedBy`, `References`).
- [Zenodo REST API](https://developers.zenodo.org/#depositions): the fields of the record.
- [Citation File Format](https://citation-file-format.github.io/): `CITATION.cff`, with the `given-names` and `family-names` of a person.
- [SPDX license list](https://spdx.org/licenses/): the identifiers of `license`, `code_license` and `base_model.license`.
- [ISO 639-3](https://iso639-3.sil.org/): the codes of `language`.
- [Crossref Funder Registry](https://www.crossref.org/services/funder-registry/), [ROR](https://ror.org/) and [ORCID](https://orcid.org/): the identifiers of funders, organizations and people.

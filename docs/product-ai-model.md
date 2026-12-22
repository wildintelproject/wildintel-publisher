# AI Model

A trained model: its weights and the description of what it does. **No source code** is published; `model.yaml` may link
to it.

It goes to Hugging Face Hub, Zenodo and B2SHARE; the web app always includes Zenodo.

In the web app, pick **AI Model**, give the folder, zip or address, and fill in the editor, which has four sections (Overview & Core, Credits & Rights, Funding & Notes, Documentation) with every field described below. A folder with only
`weights/` is enough: the editor writes `model.yaml` in a working copy, and your folder is not changed. What you
write there is not saved back to your folder.

## Layout

```text
my-model/
├── model.yaml          what the model is
├── weights/            .pt, .onnx or any other format
└── additional_info/    optional: curves, confusion matrix, profiles…
```

Anything else in the folder is left out of the publication.

## model.yaml

```yaml
title: My detector
description: What it detects and where.
version: "1.0"
license: AGPL-3.0            # an SPDX identifier
authors:
  - name: Jane Doe
    affiliation: Some university
# Optional
task: object detection
architecture: YOLOv8x6
framework: Ultralytics
input_size: 832 x 832
classes: [circle, square]
metrics:
  Macro F1: "0.89"
limitations: Where it should not be trusted.
training_dataset: 10.5281/zenodo.123456     # a DOI or a web address
code_url: https://github.com/user/repo
code_license: Apache-2.0          # only if the code is not under the license of the weights
keywords: [camera-trap, detector]            # a list, or words separated by commas
```

### Optional sections for the documentation

Nothing here is invented: a section you do not write is not in the documents, and a document with nothing to say is not made.

```yaml
parameters: 3.2M
intended_use: What it is for.
out_of_scope: What it must not be used for.
ethics: Data protection, bias, risks.
base_model:                    # the model it was trained from
  name: YOLOv8n
  url: https://github.com/ultralytics/ultralytics
  license: AGPL-3.0
artifact:                      # what the weights files do not say
  precision: FP32
  flops: 8.7 GFLOPs
  date: "2026-12-01"
training:
  methodology: How it was trained.
  epochs: 100
  duration: 35 minutes
  hardware: One GPU with 8 GB
  seed: 42
  code_commit: 0123456789abcdef0123456789abcdef01234567   # with the dataset, what produced the weights
  optimizer: SGD
  scheduler: Cosine decay
  split_strategy: 80/10/10 by image
  augmentation: Mosaic, flips
  checkpoint_criterion: Best fitness on validation
  library_versions: {ultralytics: 8.3.0, torch: 2.2.1}
  hyperparameters: {batch: 16, lr0: 0.01}
evaluation:                    # on data that was not used to train it
  dataset: Which data.
  inference_time: 4 ms per image
  hardware: One GPU with 8 GB
  framework_version: ultralytics 8.3
  images: 120
  objects: 340
  thresholds: confidence 0.25, IoU 0.7
  comparison: The base model reaches an mAP50 of 0.31 on the same split.
  per_class:
    circle: {precision: "0.95", recall: "0.91"}
inference:                     # what the results depend on
  preprocessing: RGB image
  normalization: Pixels divided by 255
  resize: Letterbox to 320 x 320
  confidence_threshold: 0.25
  iou_threshold: 0.7
  nms: Class-aware, 300 detections at most
  output_format: A box, a confidence and a class per detection
usage:
  python: "3.11"
  pytorch: "2.2"
  cuda: "12.1"
  dependencies: [ultralytics>=8.3, torch>=2.2]
  operating_systems: [Linux, Windows]
  min_gpu: Any with 2 GB
  ram: 4 GB
  vram: 1 GB
  cpu: Yes, about 40 ms per image
  compatible_frameworks: [ONNX Runtime, OpenVINO]
  inference_example: |
    from ultralytics import YOLO
    results = YOLO("weights/best.pt")("image.png")
language: eng                  # a language, as two or three letters
grants:                        # Zenodo only accepts the funders and grants it knows
  - {funder_doi: 10.13039/501100000780, code: "101052342"}
related_publications:
  - {citation: "Paper.", doi: 10.5281/zenodo.3908559}
contact: {name: Jane Doe, email: jane@example.org}
```

### Three licenses

A model can carry up to three licenses, and they are often different, so the card says each:

| Key | Of what | Where it goes |
|---|---|---|
| `license` | the weights, which are what the record publishes | the license of the record, the CITATION.cff and the model card (*License of the weights*) |
| `code_license` | the code at `code_url`, which is not published | the model card (*License of the code*) |
| `base_model.license` | the model this one was trained from | the model card (*License of the base model*) |

Zenodo takes a single license for a record, so only `license` is the one of the record. If `base_model.license` differs from it,
preparing warns you.

### Derived from its base model

If `base_model.url` is a DOI or a web address, the record is related to it as **isDerivedFrom** (a model), the relation of the
DataCite schema for a work that comes from another one. A `base_model` with only a name cannot be linked, so it is not.

An author may also have a `ror` (the organization of its affiliation). If `base_model.license` differs from `license`, preparing the record warns you: check that the base model allows publishing the weights under yours.

### Documents written from them

`model_card.md` and `model_metadata.json` are always written; `evaluation_report.md` when there are metrics or an `evaluation`; `reproducibility.md` when there is a `training`, a `usage` (besides the example) or a `base_model`; `inference.md` when there is an `inference` or an example of inference. `model_metadata.json` also lists each file of `weights/` with its format (by its extension), its size and its SHA-256, computed from the bytes: the weights are never loaded. On Zenodo and B2SHARE they go beside the README; on Hugging Face Hub, in `documentation/`. No source code is published: the dependencies and the example of inference are text of `reproducibility.md`. On Zenodo the record also takes the language, the grants, the references and the contact person.

Each author may also have an `orcid` (the iD, or its address on orcid.org), which is checked. The keywords go to the records, the citation and the tags of the Hugging Face card.

`classes` is a list of names, or a mapping `{0: name}` as in a YOLO `data.yaml`: its numbers must be whole and run 0, 1, 2… with none missing, or the model is refused.

`publisher` and `copyright_holders` are taken too, as in a YOLO `data.yaml`. A key not listed here is refused, so that a
misspelt one is not silently lost.

The weights are never opened: loading some formats runs the code they carry. Everything said about the model comes from
`model.yaml`.

## What is published

On Hugging Face Hub, a **model** repository (not a dataset one) with the files as they are and a model card.

On Zenodo and B2SHARE, a record with `ai_model.zip` (the three entries above), `README.md`, `CITATION.cff`, `LICENSE` and the checksums. On
Zenodo the record also links to the training dataset and to the code, if `model.yaml` names them, and to its base model as *isDerivedFrom* if that has an address.

## References

- [Hugging Face model cards](https://huggingface.co/docs/hub/model-cards) and the [annotated model card template](https://github.com/huggingface/huggingface_hub/blob/main/src/huggingface_hub/templates/modelcard_template.md): what `model_card.md` and the card of the Hub contain.
- [Model Cards for Model Reporting](https://arxiv.org/abs/1810.03993) (Mitchell et al., 2019): intended use, evaluation data, ethical considerations and limitations.
- [MLflow Model](https://mlflow.org/docs/latest/model/index.html): the packaging of a model with its environment and its inference, the reference of `reproducibility.md` and `inference.md`.
- [DataCite Metadata Schema](https://schema.datacite.org/): the resource type *Model* and the relations of the Zenodo record (`IsIdenticalTo`, `IsDerivedFrom`, `References`).
- [Zenodo REST API](https://developers.zenodo.org/#depositions): the fields of the record.
- [SPDX license list](https://spdx.org/licenses/): the identifiers of `license` and `base_model.license`.
- [Crossref Funder Registry](https://www.crossref.org/services/funder-registry/), [ROR](https://ror.org/) and [ORCID](https://orcid.org/).

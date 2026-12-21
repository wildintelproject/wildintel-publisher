# AI Model

A trained model: its weights and the description of what it does. **No source code** is published; `model.yaml` may link
to it.

It goes to Hugging Face Hub, Zenodo and B2SHARE; the web app always includes Zenodo.

In the web app, pick **AI Model**, give the folder, zip or address, and fill in the editor. A folder with only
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
training:
  methodology: How it was trained.
  epochs: 100
  hardware: One GPU with 8 GB
  hyperparameters: {batch: 16, lr0: 0.01}
evaluation:                    # on data that was not used to train it
  dataset: Which data.
  inference_time: 4 ms per image
  hardware: One GPU with 8 GB
  framework_version: ultralytics 8.3
  per_class:
    circle: {precision: "0.95", recall: "0.91"}
usage:
  python: "3.11"
  dependencies: [ultralytics>=8.3, torch>=2.2]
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

An author may also have a `ror` (the organization of its affiliation). If `base_model.license` differs from `license`, preparing the record warns you: check that the base model allows publishing the weights under yours.

### Documents written from them

`model_card.md` and `model_metadata.json` are always written; `evaluation_report.md` when there are metrics or an `evaluation`; `reproducibility.md` when there is a `training`, a `usage` or a `base_model`. On Zenodo and B2SHARE they go beside the README; on Hugging Face Hub, in `documentation/`. No source code is published: the dependencies and the example of inference are text of `reproducibility.md`. On Zenodo the record also takes the language, the grants, the references and the contact person.

Each author may also have an `orcid` (the iD, or its address on orcid.org), which is checked. The keywords go to the records, the citation and the tags of the Hugging Face card.

`classes` is a list of names, or a mapping `{0: name}` as in a YOLO `data.yaml`: its numbers must be whole and run 0, 1, 2… with none missing, or the model is refused.

`publisher` and `copyright_holders` are taken too, as in a YOLO `data.yaml`. A key not listed here is refused, so that a
misspelt one is not silently lost.

The weights are never opened: loading some formats runs the code they carry. Everything said about the model comes from
`model.yaml`.

## What is published

On Hugging Face Hub, a **model** repository (not a dataset one) with the files as they are and a model card.

On Zenodo and B2SHARE, a record with `ai_model.zip` (the three entries above), `README.md`, `CITATION.cff`, `LICENSE` and the checksums. On
Zenodo the record also links to the training dataset and to the code, if `model.yaml` names them.

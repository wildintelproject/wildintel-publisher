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

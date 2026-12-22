# B2SHARE (EUDAT) — AI Model

This publishes what's described in AI Model's
[What gets published](product-ai-model.md#5-what-gets-published) — its common description, the model itself, and the
generated documentation — to [B2SHARE](publishing-b2share.md). Here's exactly what ends up stored there.

---

## What gets stored

The record carries the model as one zip, the generated documentation (`README.md`, `LICENSE`, `CITATION.cff`,
`checksums-sha256.txt`) and the documents that describe the model (see [the files of the
export](product-ai-model.md#52-the-files-of-the-export)). One file of the export folder, `metadata.json`, stays there and
is not uploaded. Once the upload is done, the folder also gets a local `b2share_record.json`, a note of what was published.

B2SHARE only hosts files, not folders, so it gets the same layout as
[Zenodo](publishing-zenodo-ai-model.md#what-gets-stored): the model in a single `ai_model.zip` and the documents loose
beside the README. This is the export of the example `examples/ai_model/full`:

```text
b2share-out/
├── ai_model.zip             ← model.yaml, weights/ and additional_info/, with the model's own layout
├── metadata.json            ← bookkeeping: the description, which stays in the folder
├── README.md
├── CITATION.cff
├── LICENSE
├── checksums-sha256.txt
├── model_card.md
├── evaluation_report.md     ← only if there are metrics or an evaluation
├── reproducibility.md       ← only if there is a training, a usage or a base model
├── inference.md             ← only if there is an inference section or an example
└── model_metadata.json
```

The weights are always part of the record, inside `ai_model.zip`: there is no mirror or link choice. Each file is described
in [What gets published](product-ai-model.md#52-the-files-of-the-export).

## What reaches the B2SHARE record

B2SHARE gets fewer fields than Zenodo. They come from the [`model.yaml`](product-ai-model.md#3-metadata) like this:

| Field of `model.yaml` | In the B2SHARE record |
|---|---|
| [`title`](product-ai-model.md#title), [`description`](product-ai-model.md#description), [`version`](product-ai-model.md#version), [`license`](product-ai-model.md#license) | The title, description, version and rights (the SPDX id, in lower case) of the record |
| [`keywords`](product-ai-model.md#keywords) | The subjects of the record |
| [`authors`](product-ai-model.md#authors) | The creators. One with given and family names apart is a person, with its ORCID if it has one; one with a single name is an organization. The affiliation goes with it |

The record also says that its publisher is *EUDAT B2SHARE*, the day it was published, and, if Hugging Face Hub is published
first in the same run, that it is identical to its repository. Its resource type is *Dataset*, whatever the product.

The rest of `model.yaml` (the language, the grants, the related publications, the contact, the training dataset, the link to the
code and the base model) is not sent as fields of the record: it is in the files of the record, in the README and in
`model_metadata.json`.

## References

- [B2SHARE (EUDAT)](https://b2share.eudat.eu/) — the service and its record limits.
- [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/) — the creators, subjects and related identifiers of a record.

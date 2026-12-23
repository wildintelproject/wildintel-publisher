# Zenodo — AI Model

This publishes what's described in AI Model's
[What gets published](product-ai-model.md#5-what-gets-published) — its common description, the model itself, and the
generated documentation — to [Zenodo](publishing-zenodo.md). Here's exactly what ends up stored there.

---

## What gets stored

The record carries the model as one zip, the generated documentation (`README.md`, `LICENSE`, `CITATION.cff`,
`checksums-sha256.txt`) and the documents that describe the model (see [the files of the
export](product-ai-model.md#52-the-files-of-the-export)). One file of the export folder, `metadata.json`, stays there and
is not uploaded. Once the upload is done, the folder also gets a local `zenodo_record.json`, a note of what was published.

Zenodo only hosts files, not folders, so the model travels as one zip and the documents are loose beside the README. This is
the export of the example `examples/ai_model/full`:

```text
zenodo-out/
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

The weights are always part of the record, inside `ai_model.zip`: they have nowhere else to point at, so there is no mirror
or link choice, and the command line does not need `--self-contained` for a model. Each file is described in
[What gets published](product-ai-model.md#52-the-files-of-the-export).

!!! note "Size"
    Zenodo's limit is 50 GB per record (and 100 files), not per file, so a model bigger than that cannot be published there
    however it is zipped.

## What reaches the Zenodo record

Zenodo takes the metadata of the record as fields, apart from the files. The record is of the type **Model**. The fields
come from the [`model.yaml`](product-ai-model.md#3-metadata) of the model like this:

| Field of `model.yaml` | In the Zenodo record |
|---|---|
| [`title`](product-ai-model.md#title), [`description`](product-ai-model.md#description), [`version`](product-ai-model.md#version), [`license`](product-ai-model.md#license), [`keywords`](product-ai-model.md#keywords) | The title, description, version, license (its SPDX id, in lower case) and keywords of the record |
| [`authors`](product-ai-model.md#authors) | The creators, as *Family, Given* when the names are apart, with their affiliation and ORCID. The ROR is not sent: Zenodo's deposit API has no field for it in the creators |
| [`language`](product-ai-model.md#language) | The language of the record (`eng`, `spa`…) |
| [`grants`](product-ai-model.md#grants) | The grants of the record (`funder DOI::code`) |
| [`related_publications`](product-ai-model.md#related_publications) | The references of the record (with the link of the DOI added when the citation lacks it); one with a DOI is also a related identifier, *references* |
| [`contact`](product-ai-model.md#contact) | A contributor of type *Contact person*. Only the name is sent: the record is public, so the email is not |
| [`training_dataset`](product-ai-model.md#training_dataset) | A related identifier, *is derived from*, of the type dataset (a DOI or an address) |
| [`code_url`](product-ai-model.md#code_url) | A related identifier, *is supplemented by*, of the type software |
| [`base_model`](product-ai-model.md#base_model) | A related identifier, *is derived from*, of the type model: only if its `url` is a DOI or a web address; a name alone cannot be linked |

If Hugging Face Hub is published first in the same run, the record is also related to its repository: *is identical to* (the
same model, which the Hub keeps unzipped), of the type model.

## References

- [Zenodo developers](https://developers.zenodo.org/) — the deposit metadata (creators, grants, related identifiers, language).
- [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/) — the resource type *Model*, contributor types and the relations `IsDerivedFrom`, `IsSupplementedBy`, `IsIdenticalTo` and `References`.

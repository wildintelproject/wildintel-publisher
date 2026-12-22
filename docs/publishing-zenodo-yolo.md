# Zenodo — AI Dataset

This publishes what's described in AI Dataset's
[What gets published](product-yolo.md#5-what-gets-published) — its common description,
the dataset itself, and the generated documentation — to
[Zenodo](publishing-zenodo.md). Here's exactly what ends up stored there.

---

## What gets stored

The record carries the dataset as one zip, the generated documentation (`README.md`, `LICENSE`, `CITATION.cff`,
`checksums-sha256.txt`) and the documents that describe the dataset (see [the files of the
export](product-yolo.md#52-the-files-of-the-export)). Two files of the export folder, `metadata.json` and
`yolo-source.json`, stay there and are not uploaded. Once the upload is done, the folder also gets a local
`zenodo_record.json`, a note of what was published.

Zenodo only hosts files, not folders, so the dataset travels as one zip and the documents are loose beside the
README. This is the export of the example `ultralytics/extras`:

```
zenodo-out/
├── yolo.zip                  ← data.yaml, images/, labels/ and additional_info/, with the dataset's own layout
├── yolo-source.json          ← bookkeeping (where your dataset's folder is); it is not uploaded or listed in the checksums
├── metadata.json             ← bookkeeping too: the description, which stays in the folder
├── README.md
├── CITATION.cff
├── LICENSE
├── checksums-sha256.txt
├── methodology.md            ← only if there is something for it
├── annotation_guidelines.md  ← only if there is an annotation
├── data_dictionary.md
├── quality_report.md
└── dataset_metadata.json
```

The images are always part of the record, inside `yolo.zip`: a YOLO dataset's images are already local and have
nowhere else to point at, so there is no mirror or link choice. Each file is described in
[What gets published](product-yolo.md#52-the-files-of-the-export).

!!! note "One zip"
    The dataset is zipped into a single `yolo.zip` with the dataset's own layout. The images and labels are zipped
    straight from your dataset's folder, never copied first, so the disk needed is about the dataset's own size once
    more; the repository's size and file-count limits (see the settings) are checked before the zip is written.
    Zenodo's limit is 50 GB per record (and 100 files), not per file, so a dataset bigger than that cannot be
    published there however it is zipped.

## What reaches the Zenodo record

Zenodo takes the metadata of the record as fields, apart from the files. They come from the
[`data.yaml`](product-yolo.md#3-metadata) of the dataset like this:

| Field of `data.yaml` | In the Zenodo record |
|---|---|
| [`title`](product-yolo.md#title), [`description`](product-yolo.md#description), [`version`](product-yolo.md#version), [`license`](product-yolo.md#license), [`keywords`](product-yolo.md#keywords) | The title, description, version, license and keywords of the record |
| [`authors`](product-yolo.md#authors) | The creators, with their affiliation and ORCID. The ROR is not sent: Zenodo's deposit API has no field for it in the creators |
| [`language`](product-yolo.md#language) | The language of the record (`eng`, `spa`…) |
| [`collection_period`](product-yolo.md#collection_period) | A date of type *Collected* |
| [`grants`](product-yolo.md#grants) | The grants of the record (`funder DOI::code`) |
| [`related_publications`](product-yolo.md#related_publications) | The references of the record; one with a DOI is also a related identifier, *is referenced by* |
| [`contact`](product-yolo.md#contact) | A contributor of type *Contact person*. The email is never sent: the record is public |

## References

- [Zenodo developers](https://developers.zenodo.org/) — the deposit metadata (creators, grants, related identifiers, language).
- [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/) — contributor types, dates and related identifiers.

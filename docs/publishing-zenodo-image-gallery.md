# Zenodo — Image Gallery

This publishes what's described in Image Gallery's
[What gets published](product-image-gallery.md#5-what-gets-published) — its common description, the images, and the generated
documentation — to [Zenodo](publishing-zenodo.md). Here's exactly what ends up stored there.

---

## What gets stored

The record carries the gallery as one zip, the generated documentation (`README.md`, `LICENSE`, `CITATION.cff`,
`checksums-sha256.txt`), the documents that describe the gallery (see [the files of the
export](product-image-gallery.md#52-the-files-of-the-export)) and `preview_contact_sheet.jpg`, a picture of the first twelve
images, which Zenodo shows first in place of the README. One file of the export folder, `metadata.json`, stays there and is not
uploaded. Once the upload is done, the folder also gets a local `zenodo_record.json`, a note of what was published.

Zenodo only hosts files, not folders, so the images travel as one zip and the documents are loose beside the README: they can be
read without downloading the images. This is the export of the example `examples/image_gallery/cataloged`:

```text
zenodo-out/
├── image_gallery.zip            ← gallery.yaml, catalog.csv and images/, with the gallery's own layout (and thumbnails/, if asked for)
├── metadata.json                ← bookkeeping: the description, which stays in the folder
├── preview_contact_sheet.jpg
├── README.md
├── CITATION.cff
├── LICENSE
├── checksums-sha256.txt
├── image_catalog.csv
├── gallery_metadata.json
├── data_dictionary.md
├── quality_report.md
└── methodology.md               ← only if gallery.yaml has acquisition, selection, processing, privacy or ethics
```

The images are always part of the record, inside `image_gallery.zip`: they are local files with no other host, so there is no
mirror or link choice, and the command line does not need `--self-contained` for a gallery. Each file is described in
[What gets published](product-image-gallery.md#52-the-files-of-the-export).

!!! note "Size"
    Zenodo's limit is 50 GB per record (and 100 files), not per file, so a gallery bigger than that cannot be published there
    however it is zipped.

## What reaches the Zenodo record

Zenodo takes the metadata of the record as fields, apart from the files. The record is of the type **Dataset**. The fields come
from the [`gallery.yaml`](product-image-gallery.md#3-metadata) of the gallery like this:

| Field of `gallery.yaml` | In the Zenodo record |
|---|---|
| [`title`](product-image-gallery.md#title), [`description`](product-image-gallery.md#description), [`version`](product-image-gallery.md#version), [`license`](product-image-gallery.md#license), [`keywords`](product-image-gallery.md#keywords) | The title, description, version, license (its SPDX id, in lower case) and keywords |
| [`authors`](product-image-gallery.md#authors) | The creators, as *Family, Given* when the names are apart, with their affiliation and ORCID. The ROR is not sent: Zenodo's deposit API has no field for it in the creators |
| [`language`](product-image-gallery.md#language) | The language of the record (`eng`, `spa`…) |
| [`grants`](product-image-gallery.md#grants) | The grants of the record (`funder DOI::code`) |
| [`related_publications`](product-image-gallery.md#related_publications) | The references of the record (with the link of the DOI added when the citation lacks it); one with a DOI is also a related identifier, *references* |
| [`contact`](product-image-gallery.md#contact) | A contributor of type *Contact person*. Only the name is sent: the record is public, so the email is not |
| [`contributors`](product-image-gallery.md#contributors) | Contributors, each with the role it has in `gallery.yaml` (a contributor of type *Contact person* with the same name as the contact is not repeated) |
| [`related_works`](product-image-gallery.md#related_works) | Related identifiers, each with its relation and kind, as a DOI or as an address |

If Hugging Face Hub is published first in the same run, the record is also related to its repository: *is supplement to*, of
the type dataset.

Not sent as fields of the record: the [`credit`](product-image-gallery.md#credit), the
[`publisher`](product-image-gallery.md#publisher), the [`copyright_holders`](product-image-gallery.md#copyright_holders), the
[`metadata_license`](product-image-gallery.md#metadata_license) and the method and privacy sections
([`acquisition`](product-image-gallery.md#acquisition), [`selection`](product-image-gallery.md#selection),
[`processing`](product-image-gallery.md#processing), [`privacy`](product-image-gallery.md#privacy) and
[`ethics`](product-image-gallery.md#ethics)): they are in the files of the record, in the README and in `methodology.md`.
Zenodo takes a single license for a record, so the license of an image that differs from the gallery's is not in the record
(see [Validation](product-image-gallery.md#4-validation)).

## References

- [Zenodo developers](https://developers.zenodo.org/) — the deposit metadata (creators, grants, related identifiers, language).
- [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/) — the resource type *Dataset*, contributor types
  and the relations `IsDerivedFrom`, `IsSupplementTo` and `References`.

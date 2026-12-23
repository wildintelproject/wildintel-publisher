# B2SHARE (EUDAT) — Image Gallery

This publishes what's described in Image Gallery's
[What gets published](product-image-gallery.md#5-what-gets-published) — its common description, the images, and the generated
documentation — to [B2SHARE](publishing-b2share.md). Here's exactly what ends up stored there.

---

## What gets stored

The record carries the gallery as one zip, the generated documentation (`README.md`, `LICENSE`, `CITATION.cff`,
`checksums-sha256.txt`), the documents that describe the gallery (see [the files of the
export](product-image-gallery.md#52-the-files-of-the-export)) and `preview_contact_sheet.jpg`. One file of the export folder,
`metadata.json`, stays there and is not uploaded. Once the upload is done, the folder also gets a local `b2share_record.json`, a
note of what was published.

B2SHARE only hosts files, not folders, so it gets the same layout as
[Zenodo](publishing-zenodo-image-gallery.md#what-gets-stored): the images in a single `image_gallery.zip` and the documents
loose beside the README. This is the export of the example `examples/image_gallery/cataloged`:

```text
b2share-out/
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

The images are always part of the record, inside `image_gallery.zip`: there is no mirror or link choice. Each file is described
in [What gets published](product-image-gallery.md#52-the-files-of-the-export).

## What reaches the B2SHARE record

B2SHARE gets fewer fields than Zenodo. They come from the [`gallery.yaml`](product-image-gallery.md#3-metadata) like this:

| Field of `gallery.yaml` | In the B2SHARE record |
|---|---|
| [`title`](product-image-gallery.md#title), [`description`](product-image-gallery.md#description), [`version`](product-image-gallery.md#version), [`license`](product-image-gallery.md#license) | The title, description, version and rights (the SPDX id, in lower case) |
| [`keywords`](product-image-gallery.md#keywords) | The subjects of the record |
| [`authors`](product-image-gallery.md#authors) | The creators. One with given and family names apart is a person, with its ORCID if it has one; one with a single name is an organization. The affiliation goes with it |

The record also says that its publisher is *EUDAT B2SHARE*, the day it was published, and, if Hugging Face Hub is published
first in the same run, that it is identical to its repository. Its resource type is *Dataset*, as in Zenodo.

The rest of `gallery.yaml` (the language, the grants, the related publications and works, the contact, the contributors and the
method and privacy sections) is not sent as fields of the record: it is in the files of the record, in the README and in
`gallery_metadata.json`.

## References

- [B2SHARE (EUDAT)](https://b2share.eudat.eu/) — the service and its record limits.
- [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/) — the creators, subjects and related identifiers of a record.

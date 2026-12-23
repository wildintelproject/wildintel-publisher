# B2SHARE (EUDAT) — Software Application

This publishes what's described in Software Application's
[What gets published](product-software.md#5-what-gets-published) — its common description, the code, and the generated
documentation — to [B2SHARE](publishing-b2share.md). Here's exactly what ends up stored there.

---

## What gets stored

The record carries the code as one zip, the generated documentation (`README.md`, `LICENSE`, `CITATION.cff`,
`checksums-sha256.txt`) and `codemeta.json` (see [the files of the export](product-software.md#52-the-files-of-the-export)). One
file of the export folder, `metadata.json`, stays there and is not uploaded. Once the upload is done, the folder also gets a local
`b2share_record.json`, a note of what was published.

B2SHARE only hosts files, not folders, so it gets the same layout as
[Zenodo](publishing-zenodo-software.md#what-gets-stored): the code in a single `software.zip` and the documents loose beside it.
This is the export of the example `examples/software/full`:

```text
b2share-out/
├── software.zip            ← the repository at the tag, without .git: CITATION.cff, README.md, main.py, software.yaml
├── README.md
├── CITATION.cff
├── LICENSE
├── codemeta.json
├── checksums-sha256.txt
└── metadata.json           ← bookkeeping: the description, which stays in the folder
```

## What reaches the B2SHARE record

B2SHARE gets fewer fields than Zenodo. They come from [`CITATION.cff`](product-software.md#31-the-citationcff-file) and
[`software.yaml`](product-software.md#33-the-softwareyaml-file) like this:

| Field | In the B2SHARE record |
|---|---|
| `title`, `abstract` (or `description`), `version`, `license` | The title, description, version and rights (the SPDX id, in lower case) |
| `keywords` | The subjects of the record |
| [`authors`](product-software.md#authors) (or [those of `software.yaml`](product-software.md#authors-1)) | The creators. One with given and family names apart is a person, with its ORCID if it has one; one with only a `name` is an organization, so write a person as `given_names` and `family_names`. The affiliation goes with it |

The record also says that its publisher is *EUDAT B2SHARE* and the day it was published. Its resource type is *Dataset*, whatever
the product: B2SHARE is not told that it is software.

The rest (the language, the grants, the references, the contact, the contributors, the related works, the link to the repository
at the tag and to the documentation) is not sent as fields of the record: it is in the files of the record, in the README and in
`codemeta.json`.

## References

- [B2SHARE (EUDAT)](https://b2share.eudat.eu/) — the service and its record limits.
- [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/) — the creators, subjects and related identifiers of a record.

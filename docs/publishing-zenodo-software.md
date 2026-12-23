# Zenodo — Software Application

This publishes what's described in Software Application's
[What gets published](product-software.md#5-what-gets-published) — its common description, the code, and the generated
documentation — to [Zenodo](publishing-zenodo.md). Here's exactly what ends up stored there.

---

## What gets stored

The record carries the code as one zip (the repository at the tag of the version, without its `.git/`), the generated
documentation (`README.md`, `LICENSE`, `CITATION.cff`, `checksums-sha256.txt`) and `codemeta.json` (see [the files of the
export](product-software.md#52-the-files-of-the-export)). One file of the export folder, `metadata.json`, stays there and is not
uploaded. Once the upload is done, the folder also gets a local `zenodo_record.json`, a note of what was published.

Zenodo only hosts files, not folders, so the code travels as one zip and the documents are loose beside it. This is the export
of the example `examples/software/full`:

```text
zenodo-out/
├── software.zip            ← the repository at the tag, without .git: CITATION.cff, README.md, main.py, software.yaml
├── README.md
├── CITATION.cff
├── LICENSE
├── codemeta.json
├── checksums-sha256.txt
└── metadata.json           ← bookkeeping: the description, which stays in the folder
```

The zip archives the code, so that the DOI names an artifact that exists even if the repository changes or disappears. With
`--no-self-contained` in the command line, the zip is left out and the record only cites the repository; it is the exception.

## What reaches the Zenodo record

Zenodo takes the metadata of the record as fields, apart from the files. The record is of the type **Software**. The fields come
from [`CITATION.cff`](product-software.md#31-the-citationcff-file) and [`software.yaml`](product-software.md#33-the-softwareyaml-file)
like this:

| Field | In the Zenodo record |
|---|---|
| `title`, `abstract` (or `description`), `version`, `license`, `keywords` | The title, description, version, license (its SPDX id, in lower case) and keywords |
| [`authors`](product-software.md#authors) (or [those of `software.yaml`](product-software.md#authors-1)) | The creators, with their affiliation and ORCID. The ROR is not sent: Zenodo's deposit API has no field for it in the creators |
| [`language`](product-software.md#language) | The language of the record (`eng`, `spa`…) |
| [`grants`](product-software.md#grants) | The grants of the record (`funder DOI::code`) |
| [`related_publications`](product-software.md#related_publications) and the references of `CITATION.cff` | The references of the record (with the link of the DOI added when the citation lacks it); one with a DOI is also a related identifier, *references* |
| `contact` | A contributor of type *Contact person*. Only the name is sent: the record is public, so the email is not |
| [`contributors`](product-software.md#contributors) | Contributors, each with the role it has in `software.yaml` (a contributor of type *Contact person* with the same name as the contact is not repeated) |
| `repository-code` and the git tag | A related identifier: the release of the repository at the tag (`.../releases/tag/v1.0.0`), *is supplement to*, of the type software |
| [`documentation_url`](product-software.md#documentation_url) | A related identifier, *is documented by*, with an address on a branch changed to the tag of the version |
| [`related_works`](product-software.md#related_works) | Related identifiers, each with its relation and kind, as a DOI or as an address |

The technical data that Zenodo has no field for (the programming language, the operating systems, the requirements, the runtime,
the category, the release notes, the build instructions, the continuous integration, the issue tracker and the status) is in
`codemeta.json` and in the *Technical details* of the README. The description of the record also gets the requirements, the
installation and what the zip holds, for the page that shows it when the README does not render.

## References

- [Zenodo developers](https://developers.zenodo.org/) — the deposit metadata (creators, grants, related identifiers, language).
- [DataCite Metadata Schema](https://datacite-metadata-schema.readthedocs.io/) — the resource type *Software*, contributor types
  and the relations `IsSupplementTo`, `IsDocumentedBy`, `IsSupplementedBy` and `References`.
- [CodeMeta](https://codemeta.github.io/) — the terms of `codemeta.json`.

# Software Application

This guide describes the **Software Application** product type — what it is, how it's
obtained, and what gets published. See the [Products](products.md) page for an index of
every product type, and the [Publishing Guide](publishing-guide.md) (plus the
per-repository guides it links to) for how the publishing process itself works.

---

## 1. What is a software application product

A software application in this sense is source code that lives in its own git
repository — a WildINTEL tool, script, or library that's worth archiving as its own
citable artifact, separately from any dataset it might produce or consume.

Unlike YOLO's local-directory pick, this project fetches a software application by
running `git clone` against a repository URL you provide — the web app's wizard clones a
shallow copy locally before anything else happens, the same way it fetches a Camtrap DP
package from Trapper.

## 2. Raw layout

```
.
├── .git/               ← removed before publishing — never part of the export
├── CITATION.cff         ← required — the source of title/description/version/license/authors
└── ...                  ← the rest of the repository's own files
```

Beyond having actually come from a `git clone` (i.e. having a `.git/` directory), a
[`CITATION.cff`](https://citation-file-format.github.io/) file at the repository root is
**required** — it's the sole source of the product's own description, the same standard
this project's own generated exports already use for every product type:

```yaml
cff-version: 1.2.0
title: my-tool
abstract: A WildINTEL command-line tool.
version: 1.0.0
license: MIT
authors:
  - given-names: Jane
    family-names: Doe
    affiliation: WildINTEL project
repository-code: https://github.com/wildintelproject/my-tool
```

Authors can also be an "entity" (an organization, with just a `name`) instead of a
"person" (`given-names`/`family-names`). Whatever field `CITATION.cff` itself doesn't
provide is asked for by hand — the web app's wizard prompts for whatever's still
missing, same as every other product type. The repository's own git remote URL is used
as a fallback homepage when `CITATION.cff` has neither `repository-code` nor `url`.

### software.yaml, codemeta.json and the rest of CITATION.cff

`CITATION.cff` has no place for everything a record of software can say. Three sources are read, and when two say the same thing
`software.yaml` wins over `CITATION.cff` and this over `codemeta.json`:

- **`CITATION.cff`**: besides the above, its `keywords`, `contact` and `references` (each with its DOI) and `repository-code`.
- **`codemeta.json`**, if the repository has one: `programmingLanguage`, `operatingSystem`, `softwareRequirements`, `keywords`,
  `issueTracker` and `developmentStatus`.
- **`software.yaml`**, optional, at the repository root. Everything in it is optional and a key that is not listed is refused:

```yaml
language: eng                       # of the documentation: two or three letters
documentation_url: https://example.org/docs
issue_tracker: https://github.com/o/r/issues
development_status: active
programming_languages: [Python]
operating_systems: [Linux, Windows, macOS]
requirements: [Python >= 3.11]
authors:                            # replaces those of CITATION.cff: adds the ROR of the affiliation
  - {name: Jane Doe, affiliation: Some university, orcid: 0000-0002-1825-0097, ror: https://ror.org/03a1kt624}
contact: {name: Jane Doe, email: jane@example.org}
contributors:                       # with the role of the DataCite schema
  - {name: Some university, type: RightsHolder}
  - {name: Jane Doe, type: ProjectLeader}
grants:
  - {funder_doi: 10.13039/501100000780, code: "101052342", funder: European Commission}
related_publications:
  - {citation: "Paper.", doi: 10.5281/zenodo.3908559}
related_works:                      # datasets, models, a paper… of the ecosystem
  - {identifier: 10.5281/zenodo.123456, relation: isSupplementedBy, resource_type: dataset}
```

The relations and the kinds of work (`resource_type`) are those of the [DataCite Metadata Schema](https://schema.datacite.org/).
If the remote of the clone has a user and a token in its address, they are removed before anything is written.

### What the record gets

A record of software is of type *Software* on Zenodo. It gets the language, the grants, the references (which are also related
identifiers, `References`), the contact person and the other contributors with their roles. It is related to the repository at the
tag of the version (`IsSupplementTo`; the tag is found as in the next section), to its documentation (`IsDocumentedBy`) and to
each of `related_works`. Beside the README the record has a generated `codemeta.json` (CodeMeta 3.0) with the technical data that
Zenodo has no field for: programming language, operating systems, requirements, authors with their ORCID and ROR, funding, issue
tracker and status. A `codemeta.json` of your own stays in the code; the one beside the README is the generated one.

### Which commit gets published

The initial `git clone` just fetches the default branch's current tip — but once
`CITATION.cff`'s `version` is known, a second step tries to switch to the matching git
tag (`1.2.0` or `v1.2.0`, whichever exists) before anything gets packaged, so what's
published actually matches the version being cited rather than whatever unreleased
commits happen to sit on the default branch. If neither tag exists (or the repository
doesn't tag releases at all), the default branch's latest commit is used, same as
before — this is entirely best-effort and never fails the flow.

Either way, the outcome is visible: the CLI's `product generate-metadata` prints which
tag was checked out (or that none matched), and the web wizard shows the same as a note
right on the package confirmation screen — a green confirmation when the tag matched, or
an amber warning when it didn't, so a version/commit mismatch is never silent.

## 3. What gets published

Before a software application can be published anywhere, it's given a common
description — the same envelope every product type carries, regardless of its own
underlying format:

| Description field | Derived from |
|---|---|
| Title, description, version | `CITATION.cff`'s own `title`/`abstract`/`version` |
| License (id, name, URL) | `CITATION.cff`'s own `license` (a bare SPDX identifier) |
| Authors (name, affiliation) | `CITATION.cff`'s own `authors` list |
| Homepage | `CITATION.cff`'s own `repository-code`/`url`, else the repository's own git remote URL |

Title, description, version, license, and authors are **required** — if `CITATION.cff`
didn't provide one of them, it needs to be added by hand before publishing can proceed.

From there, publishing a software application always generates a `README.md`, a
machine-readable `CITATION.cff`, a `LICENSE` file, and a checksums manifest — but
whether the source code itself is copied depends on the mode (Zenodo/B2SHARE's own
"Mode" choice, same setting every other product type has, just relabeled here since
there's no Hugging Face Hub to link to):

- **Mirror** (self-contained): bundles the whole cloned tree (minus `.git/`), under its
  own real file names, into a single zip — everything needed to use the software
  offline, in one archive. If the repository already had its own
  `README.md`/`LICENSE`/`CITATION.cff`, those travel inside the zip exactly as the
  repository had them; the generated `README.md`/`LICENSE`/`CITATION.cff`/checksums sit
  alongside the zip itself (not inside it), so nothing gets silently overwritten either
  way.
- **Reference only**: no source code is copied at all — only the generated
  `README.md`/`CITATION.cff`/`LICENSE`/checksums are published, citing the repository
  directly (its `homepage`). Gives the software a permanent, citable DOI/PID without
  duplicating code that already has a canonical home on GitHub/GitLab/etc.

## 4. Where it can be published

| Repository | Availability |
|---|---|
| [Hugging Face Hub](publishing-hfh.md) | ❌ Not applicable |
| [Zenodo](publishing-zenodo.md) | ✅ Available |
| [B2SHARE (EUDAT)](publishing-b2share.md) 🇪🇺 | ✅ Available |
| [GBIF](https://www.gbif.org/) | ❌ Not applicable |

A software application has no media or biodiversity occurrence content, so neither
Hugging Face Hub nor GBIF is a fit for it — only Zenodo and B2SHARE, which mint a DOI for
the code itself. In the web app's wizard, Zenodo is **mandatory** for this product
type — pre-selected and not deselectable, since its DOI is always the one used to cite
the software (B2SHARE stays optional, alongside it or on its own via the CLI). See
[Products](products.md#where-products-can-be-published) for how this compares to the
other product types.

## References

- [Citation File Format (CITATION.cff)](https://citation-file-format.github.io/): the file the title, authors, version, license, keywords, contact and references are read from.
- [CodeMeta](https://codemeta.github.io/) and its [terms](https://codemeta.github.io/terms/): the vocabulary of `codemeta.json`, read from the repository and written beside the README.
- [DataCite Metadata Schema](https://schema.datacite.org/): the resource types, the contributor roles and the relations (`IsSupplementTo`, `IsDocumentedBy`, `References`…) of `software.yaml` and of the Zenodo record.
- [Zenodo: upload software](https://help.zenodo.org/docs/deposit/describe-records/) and its [REST API](https://developers.zenodo.org/#depositions): the fields of the record.
- [SPDX license list](https://spdx.org/licenses/): the identifiers of `license`.
- [Crossref Funder Registry](https://www.crossref.org/services/funder-registry/): the DOIs of the funders of `grants`.
- [ROR](https://ror.org/) and [ORCID](https://orcid.org/): the identifiers of the affiliations and of the authors.

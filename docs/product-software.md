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
  - {identifier: 10.5281/zenodo.3908559, relation: requires, resource_type: software}   # a dependency
# How it is run and built (the names of CodeMeta, which they go to):
runtime_platform: [Python 3.11]
application_category: Research software
release_notes: https://example.org/CHANGELOG.md
build_instructions: https://example.org/install
continuous_integration: https://example.org/actions
# For the README and the page of the record:
installation: pip install my-tool
usage: my-tool drawing.png
contributing: Open an issue first.
hardware: [4 GB of memory]
copyright_holders: [Some institute]
```

A reference of `CITATION.cff` that is of type `software` or `dataset` and has a DOI is a related work of that kind
(`References`), not a publication. A dependency is better said in `related_works` with the relation `requires`.
`codemeta.json` also gets `readme`, the address of the README at the tag of the version, on GitHub and GitLab.

The relations and the kinds of work (`resource_type`) are those of the [DataCite Metadata Schema](https://schema.datacite.org/).
If the remote of the clone has a user and a token in its address, they are removed before anything is written.

### What the record gets

A record of software is of type *Software* on Zenodo. It gets the language, the grants, the references (which are also related
identifiers, `References`), the contact person and the other contributors with their roles. It is related to the repository at the
tag of the version (`IsSupplementTo`; the tag is found as in the next section), to its documentation (`IsDocumentedBy`) and to
each of `related_works`. Beside the README the record has a generated `codemeta.json` (CodeMeta 3.0) with the technical data that
Zenodo has no field for: programming language, operating systems, requirements, authors with their ORCID and ROR, funding, issue
tracker and status. A `codemeta.json` of your own stays in the code; the one beside the README is the generated one.

### What the record holds, and how it is cited

The record archives the code: it holds a zip of the repository at the version (without its `.git`), so that the DOI names an
artifact that exists even if the repository changes or disappears. The web app has always done it; the command line does it
now too (before, `zenodo prepare` only cited the repository, and `--no-self-contained` still does that).

It is cited as software: `CITATION.cff` has `type: software` and the citation of the README says `[Computer software]`, as the
APA style does for a program; an AI model is cited the same way. The description of the record gets the requirements, the
installation and what the zip holds, for the page that shows it when the README does not render.

A link to the documentation that is on a branch (`.../tree/main/docs`) is changed to the tag of the version in the record
(`.../tree/v1.0.0/docs`), so that it shows what that version had. Any other address is left as it is: use one that does not
change.

### Which commit gets published

A software application is published **only at the git tag of its version**. The initial `git clone` fetches the
default branch's tip, but once the `version` of `CITATION.cff` is known the clone is switched to the tag with that name
(`1.2.0` or `v1.2.0`, whichever exists; a tag the repository itself has counts as well as one on its remote) before anything
is packaged. The tag is what makes the record say which code it is: the Zenodo record is related to the repository at that
tag, the link to its documentation is fixed to it and the archive holds that version.

If neither tag exists, publishing is refused, in the command line (`zenodo prepare`, `b2share prepare`) and in the web app
(the **Next** button stays disabled), with a message that says what was looked for. Tag the release and read the
repository again. `product generate-metadata` still writes the metadata and says that no tag matched, so that the problem can
be seen before publishing; in `product completeness` the tag is a *required* check.

The outcome is visible in the CLI (`product generate-metadata` prints which tag was checked out, or that none matched) and
in the web wizard, on the package confirmation screen: a green note when the tag matched, a red one when it did not.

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
- [The FAIR4RS principles](https://doi.org/10.1038/s41597-022-01710-x) and [Software Citation Principles](https://doi.org/10.7717/peerj-cs.86): why the code is archived and the software is cited as software.
- [APA Style: software references](https://apastyle.apa.org/style-grammar-guidelines/references/examples/software-references): `[Computer software]` in the citation.
- [Zenodo: software and GitHub](https://help.zenodo.org/docs/github/): a record per release with the code archived.

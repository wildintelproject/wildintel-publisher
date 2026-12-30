# Software Application

This guide describes the **Software Application** product type — source code, with the `CITATION.cff` that describes it — what it
is, how it is laid out, the metadata that describes it, and what gets published. See the [Publishing Guide](publishing-guide.md) (plus the
per-repository guides it links to) for how the publishing process itself works.

---

## 1. What is a software application

A software application is source code — a WildINTEL tool, script, or library that is worth archiving as its own citable artifact,
separately from any dataset it might produce or consume.

It can be given to the web app as:

- a folder on this computer, with or without its git history;
- a zip file on this computer, such as the one GitHub makes of a release;
- the address of a zip, a direct link (`https://…/code-1.2.0.zip`) that the app downloads and extracts into a folder of its own;
- the address of a git repository (`https://…`, `http://…`, `git://…`, `ssh://…` or the `git@host:path` form), which the app clones
  into a folder of its own.

There is one box for all of them, and the app tells which is which from what is given: an address whose path ends in `.zip` is a
file to download, any other address is a repository to clone. A zip must hold `CITATION.cff` at its root or inside the only folder
it contains. The command line reads a folder in place.

!!! note "The source is never modified"
    Your folder, your zip and your repository are never modified: the app works on a copy, or on its own clone, in a folder of
    its own. If the address of the remote carries a user and a token, they are removed before anything is written. What you write in
    the editor is not saved back to the source.

It can be published to Zenodo and B2SHARE, which mint a DOI for the code itself (see [6](#6-where-it-can-be-published)). The
[web guide](guide-web-software.md) goes through the app step by step.

---

## 2. Raw software layout

```text
my-tool/                 a git repository, at the tag of the version
├── .git/                optional, only in a clone or a folder that has it: removed before publishing, never part of the export
├── CITATION.cff         required: the source of the title, the description, the version, the license and the authors
├── codemeta.json        optional: the technical data of the software
├── software.yaml        optional: what the two others cannot say
├── README.md            optional: travels inside the zip, as the repository has it
├── LICENSE              optional: the same
└── ...                  the rest of the files of the repository
```

`CITATION.cff` is explained in [3.1](#31-the-citationcff-file), `codemeta.json` in [3.2](#32-the-codemetajson-file) and
`software.yaml` in [3.3](#33-the-softwareyaml-file); a repository with the first and the last is `examples/software/full`, and `codemeta.json` is optional (a repository may have one; it
is read for the technical data it says). The `examples/software/make_repos.py` script makes a git repository of each example, tagged
with its version.

### What is published

From a source with git history, only the files git follows: ignored and untracked files stay on your computer. From a folder or a
zip without it, every file but those that usually hold a secret (`.env`, `*.pem`, `*.key`, SSH keys, `.netrc`, `.npmrc`,
`.pypirc`, `.git-credentials`). A symbolic link must point at a file that is published too. Read the list of the files left out,
and check that what stays holds no password or token: a published record can't be taken back.

A version with a git tag is published as it was committed: with uncommitted changes in tracked files, or new files only staged,
publishing stops and lists them. Nothing of yours is discarded.

### The git tag

A software application taken from **git** (a repository address, or a folder that has `.git/`) is published **only at the git tag
of its version**. The initial clone fetches the tip of the default branch, but once the `version` of `CITATION.cff` is known the clone is switched to the tag with that name (`1.2.0` or `v1.2.0`,
whichever exists; a tag the repository itself has counts as well as one on its remote) before anything is packaged. The tag is
what makes the record say which code it is: the Zenodo record is related to the repository at that tag, the link to its
documentation is fixed to it and the archive holds that version.

If neither tag exists, publishing is refused, in the command line (`zenodo prepare`, `b2share prepare`) and in the web app (the
**Next** button stays disabled), with a message that says what was looked for. Tag the release and read the repository again.
`product generate-metadata` still writes the metadata and says that no tag matched, so that the problem can be seen before
publishing; in `product completeness` the tag is a *required* check, and it counts as found once `metadata.json` says the tag the
clone was switched to.

A folder or a zip **with no git history** has no tag to look for. Its snapshot is taken as the exact code of the version in its
`CITATION.cff`, `metadata.json` says `source_snapshot: true`, and the rule above does not apply to it. The record then has no tag:
its links point at the repository of `CITATION.cff` without one, and the documentation link is not fixed to a version. If you want the
record tied to a tag, give the repository.

---

## 3. Metadata

Three sources are read. When two say the same thing, `software.yaml` wins over `CITATION.cff`, and this over `codemeta.json`.

### 3.1 The `CITATION.cff` file

`CITATION.cff` is **required**: a file at the root of the repository, in the [Citation File Format](https://citation-file-format.github.io/)
that GitHub, Zenodo and Zotero read. It is the default source of the five things a software needs to be published (its **required**
keys are the first five below), and it supplies others; [`software.yaml`](#33-the-softwareyaml-file) can replace them. Next is the `CITATION.cff` of `examples/software/full`:

```yaml
cff-version: 1.2.0
message: If you use this software, please cite it as below.
title: Example Shape Counter
abstract: A made-up command-line tool that counts the shapes of a drawing. It exists to show how a software record is published.
version: 1.0.0
date-released: '2026-12-01'
license: MIT
repository-code: https://github.com/wildintelproject/wildintel-publisher
url: https://wildintel.eu/
keywords:
  - research-software
  - camera-trap
authors:
  - given-names: Jane
    family-names: Researcher
    affiliation: WildINTEL Example Institute
    orcid: https://orcid.org/0000-0002-1825-0097
references:
  - type: software
    title: Ultralytics YOLOv8
    authors:
      - family-names: Jocher
        given-names: Glenn
    year: 2023
    doi: 10.5281/zenodo.3908559
```

#### `title`

**Required.** Text. The name of the software. It is the title of the record and the heading of the README.

#### `abstract`

**Required.** Text. What the software is for: it is the description of the record. (`software.yaml` can give it as `description`.)

#### `version`

**Required.** Text, the version of the software (`1.0.0`). It must be the name of a git tag, with or without a `v` (see [the git
tag](#the-git-tag)). It is also the version of the record; when you publish a new version of a software already published, the
wizard refuses a version that is not newer than the last one.

#### `license`

**Required.** An [SPDX](https://spdx.org/licenses/) identifier (`MIT`, `Apache-2.0`, `AGPL-3.0-or-later`), as text (the first, if it is a list). It is the license of the
record and of the generated `LICENSE`. One that is not an identifier (`Apache 2.0`) is refused.

#### `authors`

**Required**, at least one. A list; each is a *person*, with `given-names` and `family-names` (they are read as one name), or an *entity* (an
organization), with just a `name`. They can have an `affiliation` and an `orcid` (an ORCID that is not valid is left out; the author stays). `software.yaml` can replace the list (see
[`authors`](#authors-1)) to add the ROR of the affiliation.

#### `repository-code`, `url`

The address of the code and of the home page. The first is the homepage of the record, and the repository the record is related
to; without it, the home page is `url` and, without that too, the address of the remote of the clone (without credentials). That
home page is also the `url` of `codemeta.json`, so a `url` that differs from `repository-code` is not carried over while there is a
`repository-code`.

#### `keywords`

A list of words. They go to the record and to `codemeta.json`.

#### `contact`

A list; each name is a contact of the record (*Contact person* on Zenodo). Only the names are sent: the record is public.

#### `references`

A list of works. One that is of type `software` or `dataset` and has a DOI is a *related work* of that kind (it *references* it), not a
publication; one of another type with a DOI is a publication of the record. A dependency is better said in
[`related_works`](#related_works) with the relation `requires`.

#### `date-released`

Not used as it is: the record, and the `CITATION.cff` and `preferred-citation` that are generated, take the day it was published.

### 3.2 The `codemeta.json` file

Optional. A [CodeMeta](https://codemeta.github.io/) file at the root of the repository. These of its terms are read (they are the
lowest priority): `programmingLanguage`, `operatingSystem`, `softwareRequirements`, `keywords`, `issueTracker` and
`developmentStatus`. A `codemeta.json` of your own stays in the code, inside the zip; the one beside the README is the generated
one (see [5.2](#52-the-files-of-the-export)).

### 3.3 The `software.yaml` file

Optional, at the root of the repository. It says what `CITATION.cff` has no place for. **Everything in it is optional** and a key
that is not listed here is **refused**, so that a misspelt one is not silently lost. Next is the `software.yaml` of
`examples/software/full`, with every key it recognises (the keys of the first group are also accepted, to replace what
`CITATION.cff` says):

```yaml
# What a CITATION.cff cannot say. All optional; this file wins over CITATION.cff and over a codemeta.json.
language: eng
# On a branch: the record links it at the tag of the version, so that it shows what that version had.
documentation_url: https://github.com/wildintelproject/wildintel-publisher/tree/development/docs
issue_tracker: https://github.com/wildintelproject/wildintel-publisher/issues
development_status: active
programming_languages: [Python]
operating_systems: [Linux, Windows, macOS]
requirements: [Python >= 3.11, ultralytics >= 8.3]
runtime_platform: [Python 3.11]
hardware: [4 GB of memory, a GPU is optional]
application_category: Research software
keywords: [research-software, camera-trap, wildlife, yolo, fair-data]
copyright_holders: [WildINTEL Example Institute]
release_notes: https://github.com/wildintelproject/wildintel-publisher/blob/development/CHANGELOG.md
build_instructions: https://github.com/wildintelproject/wildintel-publisher#installation
continuous_integration: https://github.com/wildintelproject/wildintel-publisher/actions
installation: |
  pip install shape-counter
usage: |
  shape-counter drawing.png
contributing: Open an issue first; pull requests are welcome.
authors:
  - given_names: Jane
    family_names: Researcher
    affiliation: WildINTEL Example Institute
    orcid: 0000-0002-1825-0097
    ror: https://ror.org/03a1kt624
contact:
  name: Jane Researcher
  email: jane.researcher@example.org
contributors:
  - name: WildINTEL Example Institute
    type: RightsHolder
  - name: Jane Researcher
    type: ProjectLeader
    affiliation: WildINTEL Example Institute
grants:
  - funder_doi: 10.13039/501100000780
    code: '101052342'
    funder: European Commission
    title: WildINTEL
related_works:
  - identifier: 10.5072/zenodo.668896
    relation: isSupplementedBy
    resource_type: model
```

The keys are grouped as follows:

| Group | Keys |
|---|---|
| Replace `CITATION.cff` | `title`, `description`, `version`, `license`, `homepage`, `repository`, [`authors`](#authors-1) |
| About the software | [`language`](#language), [`documentation_url`](#documentation_url), [`issue_tracker`](#issue_tracker), [`development_status`](#development_status), [`keywords`](#keywords-1) |
| Technical | [`programming_languages`](#programming_languages), [`operating_systems`](#operating_systems), [`requirements`](#requirements), [`runtime_platform`](#runtime_platform), [`hardware`](#hardware), [`application_category`](#application_category), [`release_notes`](#release_notes), [`build_instructions`](#build_instructions), [`continuous_integration`](#continuous_integration) |
| For the README | [`installation`](#installation), [`usage`](#usage), [`contributing`](#contributing) |
| Credits and rights | [`contact`](#contact-1), [`contributors`](#contributors), [`copyright_holders`](#copyright_holders), [`grants`](#grants) |
| Related works | [`related_publications`](#related_publications), [`related_works`](#related_works) |

#### `authors` {#authors-1}

A list that **replaces** the authors of `CITATION.cff`: it adds the `ror` of the affiliation (the [ROR](https://ror.org/) identifier of
the organization, not of the person). Each has a `name` (or `given_names` and `family_names` together), `affiliation`, `orcid` and
`ror`.

#### `language`

The language of the documentation, as two or three letters (`en` or `eng`); it is kept as the three letters of ISO 639-3. It is the
language of the record.

#### `documentation_url`

The address of the documentation. It is in the *Technical details* of the README, and the record *is documented by* it. An address on a branch (`.../tree/main/docs`) is changed to
the tag of the version in the *is documented by* link of the Zenodo record (`.../tree/v1.0.0/docs`), so that it shows what that
version had; the README and `codemeta.json` keep the address as you wrote it, and so does any other address, so use one that does
not change.

#### `issue_tracker`

Where to report problems. It goes to `codemeta.json` (`issueTracker`) and to the README, as *Report a problem*.

#### `development_status`

Text (`active`). It goes to `codemeta.json` (`developmentStatus`).

#### `keywords` {#keywords-1}

A list, or words separated by commas, added to those of `CITATION.cff`.

#### `programming_languages`

A list (`[Python]`). It is in the *Technical details* of the README and in `codemeta.json` (`programmingLanguage`).

#### `operating_systems`

A list (`[Linux, Windows, macOS]`). It is in the *Technical details* of the README and in `codemeta.json` (`operatingSystem`).

#### `requirements`

A list (`[Python >= 3.11]`). It is in the *Technical details* of the README, in `codemeta.json` (`softwareRequirements`) and in the description of the record.

#### `runtime_platform`

A list (`[Python 3.11]`): what it runs on. It is in the *Technical details* of the README and in `codemeta.json` (`runtimePlatform`).

#### `hardware`

A list (`[4 GB of memory]`): the minimum hardware, if it matters. It is in the *Technical details* of the README; `codemeta.json` has no term for it.

#### `application_category`

Text (`Research software`). It is in the *Technical details* of the README and in `codemeta.json` (`applicationCategory`).

#### `release_notes`

An address: where the changes of this version are told (a `CHANGELOG.md`). It is in the *Technical details* of the README and in `codemeta.json` (`releaseNotes`).

#### `build_instructions`

An address: how to build it. It is in the *Technical details* of the README and in `codemeta.json` (`buildInstructions`).

#### `continuous_integration`

An address: its continuous integration. It is in the *Technical details* of the README and in `codemeta.json` (`contIntegration`).

#### `installation`

Text: how to install it (`pip install my-tool`). It is written in the README and in the description of the record.

#### `usage`

Text: a minimal run (`my-tool drawing.png`). It is written in the README.

#### `contributing`

Text: how to contribute. It is the *Contributing* section of the README.

#### `contact` {#contact-1}

`name` and `email`: who answers about the software. Only the name reaches the record.

#### `contributors`

A list of the people or organizations who took part, each with a `name`, a `type` (a role of the
[DataCite](https://schema.datacite.org/) schema: `ProjectLeader`, `RightsHolder`, `DataCollector`… or `Other`) and, optionally, an
`affiliation` and an `orcid`. Zenodo shows them as contributors with that role.

#### `copyright_holders`

A list of names: whoever holds the rights over the software. It is written in the README.

#### `grants`

A list of the grants that funded it: `funder_doi`, `code` and, optionally, `funder` and `title`. Zenodo only accepts the funders and
grants it knows.

#### `related_publications`

A list of works about the software: `citation` and, optionally, `doi`. They are the references of the record.

#### `related_works`

Other works of the ecosystem: a dataset, a model, a paper, a dependency. Each has an `identifier` (a DOI or an address), a
`relation` (`isSupplementedBy`, `requires`, `isDocumentedBy`… of the DataCite schema) and a `resource_type` (`dataset`, `software`,
`model`, `publication`…; `other` if it is not given).

---

## 4. Validation

| Check | Result |
|---|---|
| `CITATION.cff` exists and is valid | error: *has no CITATION.cff* |
| `software.yaml` is valid YAML and has no key that is not listed above | error |
| the title, the description (`abstract` in `CITATION.cff`, `description` in `software.yaml`), the version, the license and at least one author are there | asked for in the wizard, which does not go on without them (the version is fixed in `CITATION.cff`, which is read again) |
| A git tag with the name of the version (`1.0.0` or `v1.0.0`), when the source has git history | error when publishing; a warning when generating the metadata. A source with no git history passes: its snapshot is the version |
| The version is newer than the last one published | refused in the wizard |

### Source checks

When the source is read, the web app offers three checks over it, each one set to **Skip**, **Warn** (shows the problem but lets you
continue) or **Must pass** (blocks you until it passes). They are also listed by `GET /api/product/source-checks?product_type=software`.

| Check | Default | What it means |
|---|---|---|
| The version has a git tag | Must pass | A source with git history is published only at the tag of its version (`1.2.0` or `v1.2.0`). The check only looks for the tag with `git tag --list`: nothing is checked out. A folder or a zip with no git history passes, because its snapshot is the version. |
| The code has a LICENSE file | Warn | The record says the license of the code; the text of it should travel with the code. `LICENSE`, `LICENCE` and `COPYING` count, with or without an extension. |
| CITATION.cff says where the repository is | Warn | Without `repository-code` the record cannot link to the code, and its documentation link is not fixed to a version. |

### How complete the description is

Besides the required ones (the five above and the tag), the tool counts how much of the description is there at three levels, and
says which are missing. It never blocks the process. The recommended ones are: three `keywords`, the language, the ORCID of an
author, the contact, the grants, the repository, the documentation, the issue tracker, the programming languages and the
requirements; the advanced ones are the operating systems, the installation, the usage, how to contribute, the runtime platform,
the category, the release notes, how to build it, the continuous integration, other contributors and the related works. See
[How complete is the description](publishing-guide.md#how-complete-is-the-description) in the Publishing Guide.

---

## 5. What gets published

Between validating the software and sending it to a repository, the export is built: everything that is going to be published is
written into a folder, and nothing is sent yet.

### 5.1 The description

The `README.md` has the title and the version, the description, and then the sections of the software: installation, usage, the
technical details (programming language, operating systems, requirements, runtime, hardware, category, documentation, release
notes, build instructions, continuous integration and where to report a problem), how the record is laid out, how to verify
the files, the source, how to contribute (the `contributing` text, followed by the address of the repository for issues and pull
requests), the funding (the text about WildINTEL that every product carries, followed by the grants of the software), the
license and how to cite it. It says that the code is in the zip
when it is. It cites the software as such: `CITATION.cff` has `type: software` and the citation says `[Computer software]`, as the
APA style does for a program.

### 5.2 The files of the export

The export for Zenodo and B2SHARE, built from `examples/software/full`, is the following:

```text
zenodo-out/
├── software.zip            the repository at the tag, without .git: CITATION.cff, README.md, main.py, software.yaml
├── README.md
├── CITATION.cff
├── LICENSE
├── codemeta.json
├── checksums-sha256.txt
└── metadata.json           bookkeeping: it stays in this folder, it is not uploaded
```

The record archives the code: `software.zip` holds the repository at the version, so that the DOI names an artifact that exists even
if the repository changes or disappears. If the repository already had its own `README.md`, `LICENSE` or `CITATION.cff`, those
travel inside the zip exactly as the repository had them; the generated ones sit beside the zip, so nothing is overwritten. The
command line archives the code too; only `--no-self-contained` leaves it out and cites the repository instead (see
[the command-line guide](guide-cli.md)).

#### `README.md` {#file-readme}

*Built from:* `CITATION.cff` and [`software.yaml`](#33-the-softwareyaml-file). See [5.1](#51-the-description).

#### `CITATION.cff` {#file-citation}

*Built from:* the title, the authors, the contact, the version, the license, the keywords, the repository, the copyright holders
and the publication date of the metadata.

How to cite the software, in the Citation File Format, with `type: software`, and a `preferred-citation` of the same software.
The `date-released` is the day it was published, and the abstract, the `url` and the `references` of the repository's own
`CITATION.cff` are not copied: the first goes to the description of the record, the last to its references and related works.

#### `LICENSE` {#file-license}

*Built from:* [`license`](#license).

The text of the license.

#### `codemeta.json` {#file-codemeta}

*Built from:* all of the above.

A generated [CodeMeta 3.0](https://codemeta.github.io/) file (`continuousIntegration` is its 3.0 name; the `contIntegration` of version 2
is still read from a file the repository has) with the technical data that Zenodo has no field for: the programming
language, the operating systems, the requirements, the runtime platform, the category, the release notes, the build
instructions, the continuous integration, the authors with their ORCID and ROR, the contributors, the funding, the issue
tracker, the status, the related links and `readme`, the address of the README at the tag of the version (on GitHub and GitLab).

#### `checksums-sha256.txt` {#file-checksums}

The SHA-256 of each file that is uploaded (`software.zip` included), so that a download can be checked.

#### `metadata.json` {#file-metadata}

The metadata of the product, as the tool read it. It is **bookkeeping**: it is not uploaded.

---

## 6. Where it can be published

| Repository | What is stored there | Guide |
|---|---|---|
| **Hugging Face Hub** | — | — |
| **Zenodo** | A record of type *Software* with the files of the export above | [What gets stored in Zenodo](publishing-zenodo-software.md) |
| **B2SHARE** | The same files as Zenodo, in a record of EUDAT | [What gets stored in B2SHARE](publishing-b2share-software.md) |
| **GBIF** | — | — |

A software application has no media or biodiversity occurrence content, so neither Hugging Face Hub nor GBIF is a fit for it. In
the web app, Zenodo is **mandatory** for this product type: pre-selected and not deselectable, because its DOI is always the one
used to cite the software (B2SHARE stays optional alongside it). See [Products](products.md#where-products-can-be-published) for how
this compares to the other product types.

---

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

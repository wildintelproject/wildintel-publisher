# Publishing Guide

This document explains the general publishing process this project follows, regardless
of which product type or repository you're publishing to. It is aimed at whoever is
running the CLI or the web app to fetch and publish a product.

---

!!! note "The metadata follows the DataCite Metadata Schema"
    What the records say of a product (the resource type, the related identifiers and the relation of each, the contributors, the
    funding references, the language, the version) follows the [DataCite Metadata Schema](https://schema.datacite.org/), which
    Zenodo and most repositories map onto. When a field or a relation is added, take its name and meaning from there. For
    example: a model is a `Model`; a copy of the same artifact is `IsIdenticalTo`; a work the record cites is `References`
    (`IsReferencedBy` is the reverse, and was used by mistake before); what it was made from is `IsDerivedFrom`. See the
    [DataCite Metadata Schema](https://schema.datacite.org/) and its [relation types](https://support.datacite.org/docs/schema-relationtype).

## Overview

`wildintel-publisher` takes a [product](products.md) — whatever it fetches or is
pointed at — and publishes it to one or more external repositories, each serving a
different community:

```mermaid
flowchart LR
    T["🌐 Fetched from a source<br/>(e.g. Trapper)"] -->|fetch| Local["💻 Local product<br/>+ metadata.json"]
    Dir["📁 Already local"] -.-> Local

    Local --> HF["🤗 Hugging Face Hub"]
    Local --> ZN["📚 Zenodo"]
    Local --> B2["🗄️ B2SHARE 🇪🇺"]
    HF -.->|already-hosted URL| GB["🌐 GBIF<br/>(Camtrap DP only)"]
    ZN -.-> GB
    B2 -.-> GB
```

- **[Hugging Face Hub](publishing-hfh.md)** — the platform the AI/ML community actually
  works with day to day. It's the one repository here that hosts the media itself by
  default, with no DOI from this app — built for hosting and versioning data, not for
  formal citation.
- **[Zenodo](publishing-zenodo.md)** — a citable, permanent-DOI record for the scientific
  community, run by CERN. It can either host a full self-contained copy of the media or
  just a citable metadata record linking back to wherever the media actually lives
  (typically Hugging Face Hub).
- **[B2SHARE (EUDAT)](publishing-b2share.md)** 🇪🇺 — the European counterpart to Zenodo,
  for the EU scientific community. Same linked/self-contained choice as Zenodo, with
  community submission and moderator review built in.
- **[GBIF](publishing-gbif.md)** — the global biodiversity data network, for Camtrap DP
  only (see [Products](products.md#where-products-can-be-published)). Unlike the other
  three, it doesn't host anything itself: it only registers a URL where the Camtrap DP
  is already hosted (typically one of the repositories above), so its own crawler can
  index it.

---

## The generic pipeline

Every product/repository combination goes through the same shape:

1. **Obtain the raw product.** Fetched from a source (Trapper, for Camtrap DP) or
   simply already sitting on disk (YOLO) — see [Camtrap DP](product-camtrapdp.md) /
   [YOLO](product-yolo.md) for what's expected in each case.
2. **Describe it.** The product is validated and given the common description every
   product type carries — title, description, version, license, authors, homepage (see
   [Products](products.md#supported-product-types)). Every later phase
   reads this description, never the raw product's own metadata directly, which is why
   every repository ends up with identical title/description/license/authors.
3. **Build the export.** A fresh copy of the product is prepared for a specific
   repository and product according to the chosen [publishing mode](#publishing-modes), and
   that repository's own documentation (a description page, a machine-readable citation
   file, a license file, a checksums manifest) is generated on top.
4. **Push it.** The prepared export is sent to the repository, creating it — or the
   underlying draft/deposition — the first time, and updating it on any later run.
5. **Lock it.** What exactly this means differs by repository — see
   [Locking a publish](#locking-a-publish) below.
6. **Cross-reference DOIs, if applicable** (optional) — an already-obtained DOI/PID from
   one repository can be copied into an existing Hugging Face Hub export's citation
   file, so all your citable identifiers end up cross-referenced rather than scattered
   across repositories that don't know about each other.

!!! note "Not every DOI is obtained the same way"
    Most of the repositories in this project can provide a DOI, but not all of them
    obtain it the same way: some generate it automatically as part of the publishing
    process itself, while others need it requested manually ahead of time, before
    publishing can happen at all.

!!! note "GBIF doesn't follow this same shape"
    Steps 3–4 above (build an export, push it) assume the repository hosts a copy of the
    product — GBIF never does. `gbif register` skips straight from a `metadata.json`
    description to registering a dataset in the GBIF Registry that points at a URL you
    already host elsewhere (see [Publishing to GBIF](publishing-gbif.md)); there is no
    `prepare`/`upload` pair for it, and no publishing mode to choose.

## How complete is the description

For a software application, an AI model and an image gallery, `product generate-metadata` ends by saying how much of the
description is there, at three levels, and `product completeness --input-dir DIR --product-type TYPE` lists every check:

| Level | What it is | Effect |
|---|---|---|
| required | title, description, version, license, authors | Without it the product cannot be published |
| recommended | what a record needs to be found, cited and understood: keywords (three at least), language, an ORCID, a contact, funding, and what is proper to the type | Only reported |
| advanced | what makes it reproducible and reusable by someone who was not there: install and usage of a software, seed, split and thresholds of a model, acquisition, processing and ethics of a gallery | Only reported |

A field counts when the authors gave it: nothing is guessed. The command exits with an error only if a required field is
missing. The checks are in `modules/products/domain/completeness.py`.

In the web app, the step **Where do you want to publish it?** opens with a folded panel, *How complete the description is*,
with the number of suggestions. Opened, it lists each level with what it has (✓) and what it lacks (✗). It reads what was
saved in the working copy, so it reflects the editor after **Continue** or **Save the metadata**. It is advice only: it never
blocks the step. The same answer is at `GET /api/product/completeness?path=…&product_type=…`.

## Publishing modes

Every repository's export can be built in one of two modes:

- **Mirror** — the export tries to be self-contained. Wherever the product references
  something that lives outside it — typically images hosted somewhere else — that
  reference is resolved and the file itself is downloaded/copied into the export,
  rather than left as just a pointer.
- **Link** — the export is not self-contained. Whatever it references outside itself
  stays exactly that: a reference (typically a URL pointing at an existing Hugging Face
  Hub copy) — nothing extra is downloaded or copied in.

For Camtrap DP, mirror downloads every public image and either uploads them
individually (Hugging Face Hub) or bundles them into a single zip (Zenodo/B2SHARE —
also needed because [B2SHARE caps a record at 100 files](publishing-b2share.md#2-main-characteristics)),
rewriting `media.csv`'s media references accordingly; link instead rewrites those same
references to point at an existing Hugging Face Hub copy, without downloading anything.
For YOLO, both modes are the same: the whole `images/` (and `labels/`) tree is always
copied — it's already local, so there's nothing to resolve, and there's no external host
its images could point to instead.

## What you get back locally

Once a repository finishes publishing, its own local output can be one of three
things — this mainly matters when chaining more than one repository, since each next
one uses whatever the previous left behind as its own input:

- **Unmodified** — the original product, exactly as it came in, untouched. Nothing new
  is written to this output.
- **Modified** — the product's own files with whatever changed while preparing and
  uploading it — for example, image references rewritten to point at wherever they
  actually ended up published, in a mirror-mode publish — without the extra files
  (documentation, images, a local zip) meant only for that one repository.
- **Exactly what was uploaded** — a fresh copy fetched back from the repository itself,
  verifying that what's now live there truly matches what was meant to be published.

!!! note "This choice matters when publishing to more than one repository"
    Understanding this behavior is important: publishing to multiple repositories works
    like a pipe, where the output of one repository becomes the input of the next. What
    you choose to get back here directly determines what the next repository in the
    sequence actually receives to work with.

## Locking a publish

Locking means something different per repository — read the relevant guide before
relying on it being (or not being) reversible:

- **[Hugging Face Hub](publishing-hfh.md)** — tags the uploaded commit with the
  product's version (refusing to re-tag a version that's already published) and makes
  the repository public. The repository itself stays a normal, mutable git repo
  forever; only that specific version's tag is protected against being silently
  overwritten.
- **[Zenodo](publishing-zenodo.md)** — publishes the deposition for real, assigning its
  final DOI. This is **irreversible**: a published Zenodo version's files can never be
  edited or removed again — only a new version (a new DOI) can supersede it.
- **[B2SHARE](publishing-b2share.md)** — only *submits* the draft for review by a
  moderator of the EUDAT community — it does not publish it by itself. The record only
  actually becomes public (and gets its PID/DOI, if one wasn't already reserved ahead
  of time) once a moderator approves it, which can take a while and isn't guaranteed to
  happen at all.
- **[GBIF](publishing-gbif.md)** — has no separate locking step: every `gbif register`
  run (create or update) is immediately live, and — unlike Zenodo's irreversible
  `release` — re-running it later to point at a new URL is always safe; it replaces the
  dataset's `CAMTRAP_DP` endpoint in place rather than creating a new version.

## Two ways to publish

- **[CLI User Guide](guide-cli.md)** — each repository's `prepare`/`upload`/`release`
  (plus `sync-doi`/`sync-pid`) are run one at a time, by hand, in the order you choose.
  Only Hugging Face Hub has a combined `pipeline` command (`prepare → upload → release`
  in one call); Zenodo and B2SHARE have no such shortcut — run their three commands in
  sequence yourself. GBIF's single `register` command has no `pipeline` either, since it
  is itself already a single step.
- **[Web App User Guide](guide-web.md)** — a wizard-driven UI covering the same product
  types and repositories, GBIF included (Camtrap DP only). Selecting more than one
  repository publishes them automatically, one after another, and — uniquely to the web
  app — cross-references whatever DOI Zenodo/B2SHARE each managed to reserve into the
  *other's* `CITATION.cff` before either one locks. Hugging Face Hub cites Zenodo's DOI
  as primary, or B2SHARE's without Zenodo — except for Camtrap DP, where you're asked
  which one if all three repositories are selected together. This
  cross-repository DOI reflection isn't available from the CLI; the CLI's own
  `sync-doi`/`sync-pid` commands only ever push a DOI/PID one way, into a Hugging Face
  Hub export, and only after the
  source repository has already published.

Each guide has a section per product type, with the exact steps to publish it to every
repository.

## References

- [FAIR principles](https://www.go-fair.org/fair-principles/): the findable, accessible, interoperable and reusable record the recommended and advanced levels aim at.
- [Hugging Face model cards](https://huggingface.co/docs/hub/model-cards) and [CodeMeta](https://codemeta.github.io/): the fields that the model and software checks are taken from.
- [DataCite Metadata Schema](https://schema.datacite.org/): required, recommended and optional properties, the same idea of levels.


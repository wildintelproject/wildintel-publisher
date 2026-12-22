# Products

A **product** is anything generated within the WildINTEL project that is especially
worth making public: a dataset, a model, a piece of software, a gallery of images…
The objective of `wildintel-publisher` is to make that possible: to turn each product
into a documented, citable and reusable export and to publish it in open-data
repositories. This page is an index of every product type — what it contains and
which repositories it can be published to.

---

## Supported product types

| Product type | Source | Availability |
|---|---|---|
| [Camtrap DP](product-camtrapdp.md) | A [Trapper](https://gitlab.com/trapper-project/trapper) classification project | Available |
| [AI Dataset](product-yolo.md) | An already-local dataset in YOLO training format | Available |
| [Software Application](product-software.md) | A git repository, cloned via its URL | Available |
| [AI Model](product-ai-model.md) | A folder, a zip or the address of a zip, with its weights | Available |
| [Image Gallery](product-image-gallery.md) | A folder of images, a zip or the address of a zip | Available |

- **[Camtrap DP](product-camtrapdp.md)** — camera-trap deployments, media, and species
  observations, in the [Camtrap DP](https://camtrap-dp.tdwg.org/) standard. Comes from a
  Trapper classification project, with any media marked private filtered out before
  anything is published anywhere.
- **[AI Dataset](product-yolo.md)** — an object-detection training dataset in
  [YOLO](https://docs.ultralytics.com/datasets/)'s standard layout: images split into
  training/validation/test sets, each paired with its bounding-box labels.
- **[Software Application](product-software.md)** — source code archived as its own
  citable artifact. Comes from a `git clone` of a repository URL you provide.
- **[AI Model](product-ai-model.md)** — trained weights and the description of the model,
  published as their own citable artifact. No source code.
- **[Image Gallery](product-image-gallery.md)** — images on their own, with no detections,
  observations or labels.

More product types are planned as WildINTEL produces more kinds of data and models to
share. Every product type shares a common description — title, description, version,
license, and authors — so that whichever one you're publishing ends up equally
well-documented and citable. See the
[Developer Guide](developer-guide.md#adding-a-new-product-type) if you're looking to add
support for a new one to this tool.

---

## Where products can be published

Not every repository accepts every product type. Camtrap DP, being a biodiversity data
standard, is the only one GBIF (the global biodiversity data network) ever registers.
Unlike the other three, GBIF doesn't host the package itself: `gbif register` only
points GBIF's Registry at a URL where the Camtrap DP is already hosted (e.g. Hugging
Face Hub). YOLO training datasets/models are machine-learning artifacts, and a software
application is source code — neither is biodiversity occurrence data, so GBIF isn't a
fit for either. Conversely, a software application has no media/dataset content of its
own, so Hugging Face Hub isn't a fit for it either — only Zenodo/B2SHARE, which mint a
DOI for the code itself.

| Repository | Camtrap DP | AI Dataset | Software Application | AI Model | Image Gallery |
|---|:---:|:---:|:---:|:---:|:---:|
| [Hugging Face Hub](publishing-hfh.md) | ✅ | ✅ | ❌ | ✅ | ✅ |
| [Zenodo](publishing-zenodo.md) | ✅ | ✅ | ✅ | ✅ | ✅ |
| [B2SHARE (EUDAT)](publishing-b2share.md) 🇪🇺 | ✅ | ✅ | ✅ | ✅ | ✅ |
| [GBIF](publishing-gbif.md) | ✅ | ❌ | ❌ | ❌ | ❌ |

✅ available today · 🔜 planned · ❌ not applicable

!!! note "GBIF is mandatory for Camtrap DP in the web wizard"
    The table above reflects what each repository integration actually supports — the
    CLI's `hfh`/`zenodo`/`b2share`/`gbif` commands stay generic across product types (see
    the [Developer Guide](developer-guide.md)), and the web app's own wizard now offers
    the same four repositories for Camtrap DP. GBIF is **mandatory** there — pre-selected
    and not deselectable, so a Camtrap DP dataset always ends up registered with GBIF;
    Hugging Face Hub, Zenodo, and B2SHARE are all optional alongside it, any combination.

See the [Publishing Guide](publishing-guide.md) for how the publishing process itself
works, and each repository's own guide (linked above) for what publishing a given
product there actually involves.

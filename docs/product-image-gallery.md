# Image Gallery

This guide describes the **Image Gallery** product type — a collection of images, with a catalog that says what each one is —
what it is, how it is laid out, the metadata that describes it, and what gets published. See the
[Publishing Guide](publishing-guide.md) (plus the per-repository guides it links to) for how the publishing process itself
works.

---

## 1. What is an image gallery

An image gallery is a set of images and, optionally, a catalog that says what each image is (title, caption, species, tags,
date, place, credit) and a file, `gallery.yaml`, that says what the gallery is, how its images were obtained and chosen, and what
was done about positions and people. A gallery carries **no annotations** (boxes) and **no observation events**: for those,
publish an [AI Dataset](product-yolo.md) or a Camtrap DP.

A gallery can be given as a folder or a zip file on this computer, or as the address of a zip file (a direct link that serves
the zip itself, not a web page, with no user or password in it).

!!! note "The source is never modified"
    Whichever way a gallery is given, your own files are never modified: the app works on a copy of `gallery.yaml` and
    `catalog.csv`, and the images stay where they are. What you write in the editor is not saved back to your folder.

It can be published to Hugging Face Hub (as a dataset), Zenodo and B2SHARE; the web app always includes Zenodo (see
[6](#6-where-it-can-be-published)). The [web guide](guide-web-image-gallery.md) goes through the app step by step.

---

## 2. Raw gallery layout

```text
my-gallery/
├── gallery.yaml        optional in the web app, which writes it: what the gallery is
├── catalog.csv         optional: what each image is
└── images/             the images, with subfolders if you like
    ├── circle.jpg
    ├── square.jpg
    └── triangle.png
```

`gallery.yaml` is explained in [3.1](#31-the-galleryyaml-file) and `catalog.csv` in [3.3](#33-the-catalogcsv-file); a gallery
with both, and its images, is in `examples/image_gallery/cataloged`.

### The images

A folder without `images/` is taken too: every image in it and its subfolders is part of the gallery. JPEG, PNG, TIFF, WebP,
GIF and BMP are taken (by their extension); anything else is left out. They are published under `images/`, with the layout they
have in your folder. Hidden files and folders, and what macOS adds to a zip (`__MACOSX`), are not images of the gallery. A folder
with no images is refused.

### What is left out

Only `gallery.yaml`, `catalog.csv` and the images are published. Anything else in the folder is left out.

---

## 3. Metadata

### 3.1 The `gallery.yaml` file

`gallery.yaml` is the description of the gallery. Five of its keys are needed to publish: those marked **required** below must be
there before publishing (in the web app, the editor asks for what is missing). A key that is not listed here is **refused**, so
that a misspelt one is not silently left out of the publication. Next is a `gallery.yaml` that contains every key it recognises;
it is the one of `examples/image_gallery/cataloged/gallery.yaml`, with the keys that example leaves out.

```yaml
title: Example Shape Gallery with a catalog
description: Drawn shapes, not photographs, each described in image_catalog.csv.
version: '1.0'
license: CC0-1.0                       # an SPDX identifier
authors:
- name: Jane Researcher                # or the given_names and the family_names apart
  affiliation: WildINTEL Example Institute
  orcid: 0000-0002-1825-0097
  ror: https://ror.org/03a1kt624
language: eng
credit: WildINTEL Example Institute
metadata_license: CC0-1.0
keywords: [image-gallery, wildlife, camera-trap, biodiversity, fair-data]
publisher:
  name: University of Huelva
  website: https://www.uhu.es/
copyright_holders:
- WildINTEL Example Institute
contact:
  name: Jane Researcher
  email: jane.researcher@example.org
contributors:
- name: Jane Researcher
  type: ProjectLeader
  affiliation: WildINTEL Example Institute
grants:
- funder_doi: 10.13039/501100000780
  code: '101052342'
  funder: European Commission
  title: WildINTEL
related_publications:
- citation: Doe, J. (2026). The paper about these images.
  doi: 10.1234/abcd
related_works:
- identifier: 10.5281/zenodo.3908559
  relation: isDerivedFrom
  resource_type: software
acquisition:
  method: Drawn with a script, for testing.
  devices: [A drawing script]
  protocol: One image per shape.
  period_start: '2026-10-01'
  period_end: '2026-10-14'
  area: Nowhere, the shapes are drawn.
selection: All the shapes the script draws.
processing: None, the images are as the script drew them.
privacy:
  coordinates: omitted
  coordinate_decimals: 2
  strip_gps: true
  notes: The shapes have no position.
ethics: No people or animals appear.
thumbnails:
  size: 256
```

The keys are grouped as follows:

| Group | Keys |
|---|---|
| Description (all five **required**) | [`title`](#title), [`description`](#description), [`version`](#version), [`license`](#license), [`authors`](#authors) |
| About the gallery | [`language`](#language), [`credit`](#credit), [`metadata_license`](#metadata_license), [`keywords`](#keywords) |
| Credits and rights | [`publisher`](#publisher), [`copyright_holders`](#copyright_holders), [`contact`](#contact), [`contributors`](#contributors), [`grants`](#grants) |
| Related works | [`related_publications`](#related_publications), [`related_works`](#related_works) |
| Method and privacy | [`acquisition`](#acquisition), [`selection`](#selection), [`processing`](#processing), [`privacy`](#privacy), [`ethics`](#ethics), [`thumbnails`](#thumbnails) |

YAML reads `version: 1.0` as a number, and the app turns it back into text, so `1.0` stays `1.0`; but `1.10` would become `1.1`.
A version is better between quotes.

### 3.2 The fields

Where each key ends up, in the files of the export and in the record of the repository, is explained in
[5.2](#52-the-files-of-the-export).

#### `title`

**Required.** Text. The name of the gallery. It is the title of the record in every repository, the heading of the README, and
the title of the citation and of `gallery_metadata.json`.

```yaml
title: Example Shape Gallery with a catalog
```

#### `description`

**Required.** Text (Markdown is fine). What the images show and where they come from. It is the description of the record, and
appears in the README and in `gallery_metadata.json`.

```yaml
description: Drawn shapes, not photographs, each described in image_catalog.csv.
```

#### `version`

**Required.** Text: write it between quotes (`'1.0'`) so YAML does not read it as a number. It is the version of the record and of
the citation. When you publish a new version of a gallery already published, the wizard refuses a version that is not newer
than the last one.

```yaml
version: '1.0'
```

#### `license`

**Required.** The license of **the images**: an [SPDX](https://spdx.org/licenses/) identifier (`CC0-1.0`, `CC-BY-4.0`,
`CC-BY-NC-4.0`). It is the license of the record and of the citation, and the one that every image without its own license
takes (see [3.3](#33-the-catalogcsv-file)). Zenodo takes a single license for a record, so only this one is carried.

```yaml
license: CC0-1.0
```

#### `authors`

**Required**, at least one. A list; each author needs a name, written in one of two ways:

- `name`: the whole name, as text (`Jane Researcher`).
- `given_names` and `family_names`, together: `Ana María` and `López Pérez`. The repositories and the citation tell the two apart.
  If only one of the two is there, neither is used and the author is read by its `name`.

Each author can also have `affiliation` (the organization, as text), `orcid` (the iD, `0000-0002-1825-0097`, or its address on
orcid.org) and `ror` (the [ROR](https://ror.org/) identifier of the organization of the affiliation, not of the person). An
ORCID or a ROR that is not valid makes `gallery.yaml` not valid. The order is the order of citation.

```yaml
authors:
- name: Jane Researcher
  affiliation: WildINTEL Example Institute
  orcid: 0000-0002-1825-0097
  ror: https://ror.org/03a1kt624
```

#### `language`

Optional. The language of the documentation, as two or three letters (`en` or `eng`); it is kept as the three letters of
[ISO 639-3](https://iso639-3.sil.org/).

```yaml
language: eng
```

#### `credit`

Optional. Text: how the images are to be credited (`WildINTEL Example Institute`). A credit does not say who holds the rights (see
[`copyright_holders`](#copyright_holders) and, for each image, `copyright_holder` in [3.3](#33-the-catalogcsv-file)).

```yaml
credit: WildINTEL Example Institute
```

#### `metadata_license`

Optional. Text: the license of the metadata (the catalog and the documents), if it is not the one of the images. It is only
written in `gallery_metadata.json`.

```yaml
metadata_license: CC0-1.0
```

#### `keywords`

Optional. A list, or words separated by commas. They go to the records of Zenodo and B2SHARE and to the citation.

```yaml
keywords: [image-gallery, wildlife, camera-trap]
```

#### `publisher`

Optional. `name` (needed), `website` and `email`: the organization that publishes the gallery. It is the same key as in the
`data.yaml` of an AI dataset.

```yaml
publisher:
  name: University of Huelva
  website: https://www.uhu.es/
```

#### `copyright_holders`

Optional. A list of names: whoever holds the rights over the gallery (for example `University of Huelva`). It is the same key as
in the `data.yaml` of an AI dataset.

```yaml
copyright_holders:
- WildINTEL Example Institute
```

#### `contact`

Optional. `name` and `email`: who answers about the gallery. An `email` that does not look like an address (one `@` between two
parts) makes `gallery.yaml` not valid. Only the name reaches the records and the citation; the email is kept in `gallery.yaml`.
**That file is published** with the images, in the zip and on Hugging Face Hub: the address is public. Leave it out if it must
not be.

```yaml
contact:
  name: Jane Researcher
  email: jane.researcher@example.org
```

#### `contributors`

Optional. A list of the people or organizations who took part, each with a `name`, a `type` (a role of the
[DataCite](https://datacite-metadata-schema.readthedocs.io/) schema, such as `ProjectLeader`, `DataCollector`, `RightsHolder` or
`Researcher`; `Other` if it is not given) and, optionally, an `affiliation` and an `orcid`. Zenodo shows them as contributors
with that role.

```yaml
contributors:
- name: Jane Researcher
  type: ProjectLeader
  affiliation: WildINTEL Example Institute
```

#### `grants`

Optional. A list of the grants that funded it: `funder_doi` (the DOI of the funder, with or without `https://doi.org/`),
`code` (the code of the grant) and, optionally, `funder` and `title`. Zenodo only accepts the funders and grants it knows.

```yaml
grants:
- funder_doi: 10.13039/501100000780
  code: '101052342'
  funder: European Commission
  title: WildINTEL
```

#### `related_publications`

Optional. A list of works about the gallery: `citation` (text) and, optionally, `doi`. In Zenodo they are the references of the
record, and the DOIs are also related to it as *references*.

```yaml
related_publications:
- citation: Doe, J. (2026). The paper about these images.
  doi: 10.1234/abcd
```

#### `related_works`

Optional. Other works the gallery is related to: the dataset the photos come from, the software that uses them… Each has an
`identifier` (a DOI or an address), a `relation` (one of those of the DataCite schema: `isDerivedFrom`, `isSupplementTo`,
`isDocumentedBy`, `references`…) and a `resource_type` (`dataset`, `software`, `model`, `image`, `publication`…; `other` if it
is not given). Zenodo carries them as related identifiers.

```yaml
related_works:
- identifier: 10.5281/zenodo.3908559
  relation: isDerivedFrom
  resource_type: software
```

#### `acquisition`

Optional. How the images were obtained, all of it optional text: `method` (`Camera trapping`), `devices` (a list,
`[Reconyx HyperFire 2]`), `protocol` (`One image every 30 seconds at night`), `period_start` and `period_end` (two ISO dates; the
end cannot come before the start) and `area` (`Doñana National Park`). It is written in `methodology.md`, and the period is
compared with the dates of the catalog (see [Validation](#4-validation)).

```yaml
acquisition:
  method: Camera trapping
  devices: [Reconyx HyperFire 2]
  protocol: One image every 30 seconds at night.
  period_start: '2026-01-01'
  period_end: '2026-03-31'
  area: Doñana National Park
```

#### `selection`

Optional. Text: how the images were chosen out of all those taken. It is written in `methodology.md`.

```yaml
selection: All the images with an animal in them, one per event.
```

#### `processing`

Optional. Text: what was done to the images (cropping, resizing, anonymising). It is written in `methodology.md`.

```yaml
processing: Cropped to the animal and resized to 1280 pixels.
```

#### `privacy`

Optional. What is done about positions:

- `coordinates`: `exact`, `generalized` or `omitted`. It is not only a statement: it is applied to the catalog that is published
  (see [What `privacy.coordinates` does](#what-privacycoordinates-does)).
- `coordinate_decimals`: the decimals the catalog keeps if it is `generalized`, from 0 to 6 (2 by default, about a kilometre).
- `strip_gps`: `true` removes the GPS position from the EXIF data of the copies that are published (the rest of the EXIF data stays,
  and your own images are not changed). `false` by default.
- `notes`: text, written in `methodology.md`.

```yaml
privacy:
  coordinates: generalized
  coordinate_decimals: 2
  strip_gps: true
  notes: Positions rounded to 0.01 degrees.
```

##### What `privacy.coordinates` does

| Value | The published catalog |
|---|---|
| `exact`, or nothing | `latitude` and `longitude` as you wrote them |
| `generalized` | rounded to `coordinate_decimals` places (2 by default) |
| `omitted` | without the two columns |

It is applied to the `catalog.csv` that is published (the file in the zip, `image_catalog.csv` and the quality report), and your
own file is not changed. The GPS in the EXIF data of the images is separate: use `strip_gps` for it.

#### `ethics`

Optional. Text: who was asked, what permits there were, what was left out. It is written in `methodology.md`.

```yaml
ethics: The images were taken in a protected area with the permit of its management.
```

#### `thumbnails`

Optional. `size`: the longest side in pixels, from 32 to 1024 (256 if it is not given). Leave the key out for none. With it, the zip
of the record also holds `thumbnails/`, a small JPEG of each image, so that a viewer can show the gallery without downloading the
images. A thumbnail has the path of its image with `.jpg` (`images/night/b.png` has `thumbnails/night/b.jpg`; if two images would
share a name, as `a.png` and `a.jpg`, each keeps its extension in it: `thumbnails/a.png.jpg`). It is made from the copy in the
publication, has no EXIF data (so no GPS position), and the orientation of the image is already applied. A file that cannot be read
as an image has none. The images of the author are not changed, and thumbnails are not listed in `image_catalog.csv`.

```yaml
thumbnails:
  size: 256
```

### 3.3 The `catalog.csv` file

One row per image, UTF-8, with a header. Only `filename` is required: it is the path of the image under `images/` or, if no other
image has that name, the name alone. The other columns are all optional, and a column you do not give is not written:

| Column | What it is |
|---|---|
| `filename` | **Required.** The path of the image under `images/` (`night/b.png`), or its name if no other has it |
| `image_id` | A stable identifier. If missing, `image_000001`, `image_000002`… in the order of the paths |
| `title`, `caption`, `alt_text` | A short title, what it shows, and a text for those who cannot see it |
| `species`, `scientific_name`, `tags` | What it shows; the tags are separated by semicolons |
| `captured_at`, `timezone` | When it was taken, ISO 8601 |
| `location`, `location_id`, `deployment_id`, `camera_id` | Where and with what; use the identifiers of Camtrap DP if the images come from camera traps |
| `latitude`, `longitude` | Decimal degrees. Say in [`privacy.coordinates`](#privacy) what was done to them |
| `creator`, `source` | Who made it, and where it comes from (an address, or the name of the collection or the person who gave it) |
| `credit`, `copyright_holder`, `license` | How to credit it, who holds the rights, and its license (SPDX) if it is not the one of the gallery. They are different things: a credit does not say who holds the rights |
| `taxon_id`, `camera_make`, `camera_model` | The identifier of the taxon (its name is `scientific_name`), and the camera, if you want to say them |

An example of a catalog, a row of `examples/image_gallery/cataloged/catalog.csv`:

```csv
filename,title,caption,alt_text,tags,captured_at,creator,source,credit,copyright_holder,license
circle.jpg,Circle,A drawn circle.,A circle on a plain background.,round;test,2026-10-14T20:15:32Z,Jane Researcher,https://github.com/wildintelproject/wildintel-publisher/tree/development/examples,Jane Researcher,WildINTEL Example Institute,
```

The species and the tags are descriptive: there is no confidence, no method of classification and no box. A column that is not
known, a file named twice, a date that is not ISO 8601 or a latitude out of range is refused, saying
which; a row that matches no image is only a warning (see [4](#4-validation)). A catalog that is not UTF-8 is refused too.

The images without a `license` take the one of the gallery ([`license`](#license)). The record carries only the license of the
gallery, so an image with another license is said in the quality report, but not in the record itself.

### 3.4 What the images say of themselves

Whatever you write, the publication computes from the files, and never from anywhere else: the format, the size, the width and
height, the media type (`image/jpeg`), whether the EXIF data holds a GPS position, and the SHA-256 of each image. They are the
columns of `image_catalog.csv` that you do not write ([5.2](#52-the-files-of-the-export)).

!!! warning "Positions and people"
    The images are published as they are, with their EXIF data, unless [`privacy.strip_gps`](#privacy) is on. The editor says how
    many carry a GPS position: remove it first if it must not be public, for instance with sensitive species. Nothing looks for
    people in the images.

---

## 4. Validation

The gallery is validated before anything is published. Errors stop the process; the rest are warnings that are shown and kept
in the quality report.

| Check | Result |
|---|---|
| The folder has images | error: *has no images* |
| `gallery.yaml` is valid YAML and has no key that is not listed above | error |
| An `orcid` or a `ror` is a valid one; the end of the period is not before its start; `coordinates` is one of the three values | error |
| `catalog.csv` has a `filename` column and only known columns, is UTF-8, names no file twice, has ISO 8601 dates and latitudes in range | error, saying which |
| `title`, `description`, `version`, `license` and at least one author are there | asked for in the wizard, which does not go on without them |
| Rows of `catalog.csv` that match no image | warning |
| Images without a row, when there is a catalog | warning |
| An `image_id` given to more than one image | warning |
| Identical files, files that cannot be read as images | warning |
| Images taken outside `acquisition.period_start` to `period_end` | warning: the description and the catalog contradict each other |
| `privacy.coordinates` is `omitted` or `generalized` but the images still carry the exact GPS | warning: set `privacy.strip_gps` |
| Images with a license other than the gallery's | warning: the record carries only the one of the gallery |

The warnings are listed under **Checks** at the top of `quality_report.md`, and said when preparing. The gallery is still published.

In the web app these eight warnings are the checks of the second part of the source step (*Choose the checks*, then *Results*; see
[2.2](guide-web-image-gallery.md#22-choose-the-checks)). Each one can be skipped, kept as a warning (the default) or required to pass
before the process goes on. The one about the GPS is required by default, as for an AI Dataset.

### How complete the description is

Besides the five required keys, the tool counts how much of the description is there, at three levels (required, recommended and
advanced), and says which are missing. It never blocks the process. For a gallery, the recommended ones are: at least three
`keywords`, `language`, the ORCID of an author, `contact`, `grants`, `credit`, `privacy.coordinates` and a catalog that describes the
images, with the alternative text and the creator of the images and the license of those that differ from the gallery; the advanced
ones are how the images were obtained, when, how they were chosen and processed, the ethics, the source, the copyright holder and the
date of each image, and the related works. See [How complete is the description](publishing-guide.md#how-complete-is-the-description)
in the Publishing Guide.

---

## 5. What gets published

Between validating the gallery and sending it to a repository, the export is built: everything that is going to be published is
written into a folder, and nothing is sent yet. Your images and files are not changed by it; the documents are written from
`gallery.yaml`, `catalog.csv` and the images.

### 5.1 The description

The `README.md` has the title and the version, the description and a line that says how many images the gallery has and that it
carries no annotations, then the list of the documents that go beside it, how the record is laid out, how to verify the files, the
funding of the project and the grants of the gallery, the license and how to cite it. On Hugging Face Hub it starts with a header
with the license, the name, the size category and two tags, which the Hub reads; in the export for Zenodo and B2SHARE it does not,
so that it starts with the title. The `description` field of the records of Zenodo and B2SHARE is the [`description`](#description)
key, not this file.

### 5.2 The files of the export

The export for Zenodo and B2SHARE, built from `examples/image_gallery/cataloged`, is the following. Hugging Face Hub lays the same
files out differently, see [6](#6-where-it-can-be-published).

```text
zenodo-out/
├── image_gallery.zip            gallery.yaml, catalog.csv and images/ (and thumbnails/, if asked for)
├── preview_contact_sheet.jpg
├── README.md
├── CITATION.cff
├── LICENSE
├── checksums-sha256.txt
├── image_catalog.csv
├── gallery_metadata.json
├── data_dictionary.md
├── quality_report.md
├── methodology.md               only if gallery.yaml has acquisition, selection, processing, privacy or ethics
└── metadata.json                bookkeeping: it stays in this folder, it is not uploaded
```

`image_gallery.zip` holds `gallery.yaml`, `catalog.csv` (if there is one), the images and, if thumbnails were asked for, `thumbnails/`,
and nothing else, so that the documents can
be read without downloading the images. A document with nothing to say is not made.

#### `README.md` {#file-readme}

*Built from:* [`title`](#title), [`description`](#description), [`version`](#version), [`license`](#license), [`grants`](#grants) and
the number of images. See [5.1](#51-the-description).

#### `CITATION.cff` {#file-citation}

*Built from:* [`title`](#title), [`authors`](#authors), [`version`](#version), [`license`](#license), [`keywords`](#keywords) and
[`contact`](#contact) (its name).

How to cite the gallery, in the [Citation File Format](https://citation-file-format.github.io/), which GitHub, Zenodo and Zotero read.
It cites the gallery as a dataset. A person with `given_names` and `family_names` is written as `given-names` and `family-names`,
with the ORCID.

#### `LICENSE` {#file-license}

*Built from:* [`license`](#license).

The text of the license of the images.

#### `metadata.json` {#file-metadata}

The metadata of the product, as the tool read it. It is **bookkeeping**: the tool uses it between its steps, and it is not
uploaded.

#### `image_catalog.csv` {#file-image-catalog}

*Built from:* [`catalog.csv`](#33-the-catalogcsv-file) and the images.

One row per image: `image_id`, `filename` (under `images/`), `file_format`, `mime_type`, `file_size_bytes`, `width`, `height`,
`has_gps`, then the columns you wrote, then `checksum_sha256`. The coordinates are those of
[`privacy.coordinates`](#what-privacycoordinates-does). Thumbnails are not listed.

#### `gallery_metadata.json` {#file-gallery-metadata}

*Built from:* [`gallery.yaml`](#31-the-galleryyaml-file) and the images.

The gallery in a machine-readable form: the title, description, version, language, license and credit; the number, formats, size,
resolutions, dates and GPS count of the images (`collection`); the license and how many images have their own (`rights`); how many
images have an alternative text and a caption (`accessibility`); how many have a creator and a source, and whether they were
processed and the GPS removed (`provenance`); the acquisition, selection, privacy and ethics; the authors and the grants; and the
files.

#### `data_dictionary.md` {#file-data-dictionary}

*Built from:* the columns of the catalog.

What each column of `image_catalog.csv` means, and in how many images it is filled.

#### `quality_report.md` {#file-quality-report}

*Built from:* the images, the catalog and [`gallery.yaml`](#31-the-galleryyaml-file).

The images (how many, their size), the checks of [4](#4-validation), the formats, the resolutions, the identical files, the files
that cannot be read, the positions, the rights and provenance (how many images have a creator, a source, a license, a copyright
holder and an alternative text) and the catalog. The images without a license take the one of the gallery.

#### `methodology.md` {#file-methodology}

*Built from:* [`acquisition`](#acquisition), [`selection`](#selection), [`processing`](#processing), [`privacy`](#privacy) and
[`ethics`](#ethics).

How the images were obtained, chosen and treated, what was done about positions, and the ethical considerations. It is written
only when at least one of those keys is there.

#### `preview_contact_sheet.jpg` {#file-preview}

*Built from:* the first twelve images.

A picture of the first twelve images side by side, which Zenodo shows first in place of the README.

#### `checksums-sha256.txt` {#file-checksums}

The SHA-256 of each file that is uploaded (`image_gallery.zip` included), so that a download can be checked. It lists the uploaded
files, not the contents of the zip.

---

## 6. Where it can be published

| Repository | What is stored there | Guide |
|---|---|---|
| **Hugging Face Hub** | A **dataset** repository: `gallery.yaml`, `catalog.csv` and `images/` as individual files, and a `documentation/` folder with the documents. A folder with more than 10,000 images is spread over subfolders, which the Hub requires | [What gets stored on Hugging Face Hub](publishing-hfh-image-gallery.md) |
| **Zenodo** | A record with the files of the export above. It is mandatory in the web app | [What gets stored in Zenodo](publishing-zenodo-image-gallery.md) |
| **B2SHARE** | The same files as Zenodo, in a record of EUDAT | [What gets stored in B2SHARE](publishing-b2share-image-gallery.md) |
| **GBIF** | — | — |

---

## References

- [DataCite Metadata Schema 4.5](https://datacite-metadata-schema.readthedocs.io/en/4.5/), on which the record of Zenodo is built.
- [Camtrap DP](https://camtrap-dp.tdwg.org/), for the identifiers of deployments and locations and for the observations a gallery does not carry.
- [schema.org ImageObject](https://schema.org/ImageObject), for the properties of an image: caption, alternative text, creator, date, license.
- [W3C WCAG 2.2, text alternatives](https://www.w3.org/TR/WCAG22/#text-alternatives), for what `alt_text` is for.
- [Exif Version 3.0](https://www.cipa.jp/std/documents/e/DC-008-Translation-2023-E.pdf), the standard of the GPS data the images may hold.
- [ISO 8601](https://www.iso.org/iso-8601-date-and-time-format.html) for `captured_at`, [ISO 639-3](https://iso639-3.sil.org/) for `language` and [SPDX](https://spdx.org/licenses/) for the licenses.
- [FAIR principles](https://www.go-fair.org/fair-principles/), which the stable identifiers and the data dictionary follow.
- [Schema.org CreativeWork](https://schema.org/CreativeWork): `creator`, `copyrightHolder`, `license`, `isBasedOn` and `acquireLicensePage`, from which the rights columns of the catalog (`creator`, `copyright_holder`, `license`, `source`) take their meaning.
- [Camtrap DP](https://camtrap-dp.tdwg.org/data/#deployments): `deploymentID`, `locationID` and `scientificName`, the camera-trap identifiers the optional columns are compatible with.
- [IANA media types](https://www.iana.org/assignments/media-types/media-types.xhtml#image) for `mime_type`.
- [Citation File Format](https://citation-file-format.github.io/): `CITATION.cff`, with the `given-names` and `family-names` of a person.

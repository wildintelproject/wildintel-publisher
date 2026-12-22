# Image Gallery

Images with an optional catalog that says what each one is (title, caption, species, tags, date, place, credit). A gallery
carries no annotations (boxes) and no observation events: for those, publish an [AI Dataset](product-yolo.md) or a
Camtrap DP. It goes to Hugging Face Hub (as a dataset),
Zenodo and B2SHARE; the web app always includes Zenodo.

In the web app, pick **Image Gallery**, give the folder, zip or address, and fill in the editor. Your folder is not
changed, and what you write there is not saved back to it.

The editor has five tabs, with their state on each: **Overview & Core** (title, description, version, license, language,
keywords and credit), **Credits & Rights** (authors with ORCID and ROR, the contact and the contributors with their DataCite
role), **Funding & Related works** (grants, publications and related works) and **Method & Privacy** (how the images were
obtained, chosen and processed, what is done with the coordinates and the GPS of the EXIF, and the ethics). They are the
sections of `gallery.yaml` below. The fifth, **Catalog**, edits `catalog.csv`: a table with a row per image and the columns
you choose to show, a filter by name, 25 rows a page, and for each image what it still lacks (alt text, creator). **Import a CSV**
replaces the catalog with the file, refusing one with a column that is not known and saying which; **Export the CSV** downloads
what the table holds. Nothing is written until **Save the catalog**, and **Continue** stays disabled while there are changes
not saved. The `catalog.csv` of your folder is copied into the working copy, where the editor changes it: the folder is never
written. Rows that match no image are listed and can be removed.

## Layout

```text
my-gallery/
├── gallery.yaml        optional in the web app: what the gallery is
├── catalog.csv         optional: what each image is
└── images/             the images, with subfolders if you like
```

A folder without `images/` is taken too: every image in it and its subfolders is part of the gallery. JPEG, PNG, TIFF,
WebP, GIF and BMP are taken; anything else is left out. They are published under `images/`.

## gallery.yaml

```yaml
title: My gallery
description: What the images show and where they come from.
version: "1.0"
license: CC-BY-4.0           # an SPDX identifier
authors:
  - name: Jane Doe
    affiliation: Some university
```

`publisher` and `copyright_holders` are taken too, and these optional sections:

```yaml
language: eng                # three letters, ISO 639-3
credit: Some university      # how to credit the images
keywords: [image-gallery, wildlife]   # a list, or words separated by commas
contact: {name: Jane Doe}
contributors:                # with the roles of DataCite
  - {name: Jane Doe, type: ProjectLeader}
related_publications:
  - {citation: "Doe, J. (2026). The paper.", doi: 10.1234/abcd}
related_works:               # the dataset the photos come from, the software that uses them…
  - {identifier: 10.5281/zenodo.123456, relation: isDerivedFrom, resource_type: dataset}
grants:
  - funder_doi: 10.13039/501100000780
    code: "101000000"
acquisition:                 # how the images were obtained
  method: Camera trapping
  devices: [Reconyx HyperFire 2]
  protocol: One image every 30 seconds at night.
  period_start: "2026-01-01"
  period_end: "2026-03-31"
  area: Doñana National Park
selection: How the images were chosen out of all those taken.
processing: What was done to them: cropping, resizing, anonymising.
privacy:
  coordinates: generalized   # exact, generalized or omitted
  coordinate_decimals: 2     # decimals the catalog keeps if it is generalized (2 is about a kilometre)
  strip_gps: true            # removes the GPS position from the copies in the publication
  notes: Positions rounded to 0.1 degrees.
ethics: Who was asked, what permits there were, what was left out.
thumbnails:
  size: 256                  # longest side in pixels (32 to 1024); leave the key out for none
```

A key not listed here is refused.

### Thumbnails

With `thumbnails`, the zip of the record also holds `thumbnails/`, a small JPEG of each image, so that a viewer can show the
gallery without downloading the images. A thumbnail has the path of its image with `.jpg` (`images/night/b.png` has
`thumbnails/night/b.jpg`; if two images would share a name, as `a.png` and `a.jpg`, each keeps its extension in it:
`thumbnails/a.png.jpg`). It is made from the copy in the publication, has no EXIF data (so no GPS position) and the orientation
of the image is already applied. A file that cannot be read as an image has none. The images of the author are not changed.
Thumbnails are not listed in `image_catalog.csv`.

## catalog.csv

One row per image, UTF-8, with a header. Only `filename` is required: it is the path of the image under `images/` or, if
no other image has that name, the name alone. The other columns are all optional and a column you do not give is not
written:

| Column | What it is |
|---|---|
| `image_id` | A stable identifier. If missing, `image_000001`, `image_000002`… in the order of the paths |
| `title`, `caption`, `alt_text` | A short title, what it shows, and a text for those who cannot see it |
| `species`, `scientific_name`, `tags` | What it shows; the tags are separated by semicolons |
| `captured_at`, `timezone` | When it was taken, ISO 8601 |
| `location`, `location_id`, `deployment_id`, `camera_id` | Where and with what; use the identifiers of Camtrap DP if the images come from camera traps |
| `latitude`, `longitude` | Decimal degrees. Say in `privacy.coordinates` what was done to them |
| `creator`, `source` | Who made it, and where it comes from (an address, or the name of the collection or the person who gave it) |
| `credit`, `copyright_holder`, `license` | How to credit it, who holds the rights, and its license (SPDX) if it is not the one of the gallery. They are different things: a credit does not say who holds the rights |
| `taxon_id`, `camera_make`, `camera_model` | A scientific name or an identifier of the taxon, and the camera, if you want to say them |

The species and the tags are descriptive: there is no confidence, no method of classification and no box. A row that
matches no image, a file named twice, a date that is not ISO 8601 or a latitude out of range is refused, saying which.

### What `privacy.coordinates` does

It is not only a statement: it is applied to the `catalog.csv` that is published (the file in the zip, `image_catalog.csv`
and the quality report), and your own file is not changed.

| Value | The published catalog |
|---|---|
| `exact`, or nothing | `latitude` and `longitude` as you wrote them |
| `generalized` | rounded to `coordinate_decimals` places (2 by default) |
| `omitted` | without the two columns |

The GPS in the EXIF data of the images is separate: use `strip_gps` for it. If you say `generalized` or `omitted` and
the images still carry a position, the command says so.

## What the images say of themselves

Whatever you write, the publication computes from the files, and never from anywhere else, the format, the size, the
width and height, the media type (`image/jpeg`), whether the EXIF data holds a GPS position, and the SHA-256 of each image.

`privacy.strip_gps: true` removes the GPS position from the EXIF data of the copies that are published (the rest of the EXIF
data stays, and your own files are not changed). Without it the images are published as they are, and the quality report
counts how many carry a position.

A publication also gets `preview_contact_sheet.jpg`, a picture of the first twelve images, which Zenodo shows first in place
of the README. The quality report says how many images have a creator, a source, a license, a copyright holder and an
alternative text, and the images without a license take the one of the gallery.

!!! warning "Positions and people"
    The images are published as they are, with their EXIF data. The editor says how many carry a GPS position: remove
    them first if it must not be public, for instance with sensitive species. Nothing looks for people in the images.

## What is published

On Hugging Face Hub, a dataset with the files as they are; a folder with more than 10,000 images is spread over
subfolders, which the Hub requires. On Zenodo and B2SHARE, a record with `image_gallery.zip`, `README.md`,
`CITATION.cff`, `LICENSE`, the checksums and these documents, loose beside the README (in `documentation/` on Hugging Face
Hub):

| File | What it holds |
|---|---|
| `image_catalog.csv` | One row per image: what it says of itself, what you wrote, and its hash |
| `gallery_metadata.json` | The gallery in a machine-readable form: counts, formats, resolutions, dates and species |
| `data_dictionary.md` | What each column of the catalog means, and in how many images it is filled |
| `preview_contact_sheet.jpg` | The first twelve images side by side, which Zenodo previews first |
| `quality_report.md` | Checks, formats, resolutions, identical files, files that cannot be read, positions, rows without image |
| `methodology.md` | Only if `gallery.yaml` has acquisition, selection, processing, privacy or ethics |

## Checks between the parts

The images, `catalog.csv` and `gallery.yaml` are compared when the documents are written. What does not agree is listed
under **Checks** at the top of `quality_report.md`, and said when preparing. They are warnings: the gallery is still
published, and what is wrong in itself (a column that is not known, a file named twice, a date that is not ISO 8601) is
refused earlier, when the catalog is read.

| It says | Because |
|---|---|
| rows of `catalog.csv` that match no image | a typo or an image that was removed |
| images without a row | when there is a catalog, one is not described |
| an `image_id` given to more than one image | the identifier is not stable |
| identical files, files that cannot be read | a copy, or a file that is not an image |
| images taken outside `acquisition.period_start` to `period_end` | the card and the catalog contradict each other |
| coordinates `omitted` or `generalized` but the EXIF still carries the exact GPS | the catalog hides what the files give away: set `privacy.strip_gps` |
| images with a license other than the gallery's | Zenodo takes one license for the record, so only the gallery's is carried |

## References

- [DataCite Metadata Schema 4.5](https://datacite-metadata-schema.readthedocs.io/en/4.5/), on which the record of Zenodo is built.
- [Camtrap DP](https://camtrap-dp.tdwg.org/), for the identifiers of deployments and locations and for the observations a gallery does not carry.
- [schema.org ImageObject](https://schema.org/ImageObject), for the properties of an image: caption, alternative text, creator, date, license.
- [W3C WCAG 2.2, text alternatives](https://www.w3.org/TR/WCAG22/#text-alternatives), for what `alt_text` is for.
- [Exif Version 3.0](https://www.cipa.jp/std/documents/e/DC-008-Translation-2023-E.pdf), the standard of the GPS data the images may hold.
- [ISO 8601](https://www.iso.org/iso-8601-date-and-time-format.html) for `captured_at`, [ISO 639-3](https://iso639-3.sil.org/) for `language` and [SPDX](https://spdx.org/licenses/) for the licenses.
- [FAIR principles](https://www.go-fair.org/fair-principles/), which the stable identifiers and the data dictionary follow.
- [Schema.org CreativeWork](https://schema.org/CreativeWork): `creator`, `copyrightHolder`, `license`, `isBasedOn` and `acquireLicensePage`, from which the rights columns of the catalog take their names.
- [Camtrap DP](https://camtrap-dp.tdwg.org/data/#deployments): `deploymentID`, `locationID` and `scientificName`, the camera-trap identifiers the optional columns are compatible with.
- [IANA media types](https://www.iana.org/assignments/media-types/media-types.xhtml#image) for `mime_type`.

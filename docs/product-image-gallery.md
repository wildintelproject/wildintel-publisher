# Image Gallery

Images on their own: like a Camtrap DP without detections or observations. It goes to Hugging Face Hub (as a dataset),
Zenodo and B2SHARE; the web app always includes Zenodo.

In the web app, pick **Image Gallery**, give the folder, zip or address, and fill in the editor. Your folder is not
changed, and what you write there is not saved back to it.

## Layout

```text
my-gallery/
├── gallery.yaml        optional in the web app: what the gallery is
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

`publisher` and `copyright_holders` are taken too. A key not listed here is refused.

!!! warning "Positions and people"
    The images are published as they are, with their EXIF data. The editor says how many carry a GPS position: remove
    them first if it must not be public, for instance with sensitive species. Nothing looks for people in the images.

## What is published

On Hugging Face Hub, a dataset with the files as they are; a folder with more than 10,000 images is spread over
subfolders, which the Hub requires. On Zenodo and B2SHARE, a record with `image_gallery.zip`, `README.md`,
`CITATION.cff`, `LICENSE` and the checksums.

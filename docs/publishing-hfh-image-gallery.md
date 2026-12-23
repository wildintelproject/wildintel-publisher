# Hugging Face Hub — Image Gallery

This publishes what's described in Image Gallery's
[What gets published](product-image-gallery.md#5-what-gets-published) — its common description, the images, and the generated
documentation — to [Hugging Face Hub](publishing-hfh.md). Here's exactly what ends up stored there.

---

## What gets stored

The repository is a **dataset** repository (its address is `huggingface.co/datasets/<user>/<name>`). It ends with `gallery.yaml`,
`catalog.csv` and `images/` as individual files, and the generated documentation. The images are simply part of the repository,
so there is no mirror or link choice. Hugging Face Hub keeps folders, so the gallery is loose and the documents live in
`documentation/`. This is the export of the example `examples/image_gallery/cataloged`:

```text
hfh-out/
├── gallery.yaml
├── catalog.csv
├── images/
│   ├── circle.jpg
│   ├── square.jpg
│   └── triangle.png
├── documentation/
│   ├── image_catalog.csv
│   ├── gallery_metadata.json
│   ├── data_dictionary.md
│   ├── quality_report.md
│   ├── preview_contact_sheet.jpg
│   └── methodology.md           ← only if gallery.yaml has acquisition, selection, processing, privacy or ethics
├── README.md
├── CITATION.cff
├── LICENSE
├── checksums-sha256.txt
└── metadata.json                ← bookkeeping: the description, which stays in the folder and is not uploaded
```

A folder with more than 10,000 images is spread over subfolders, which the Hub requires (at most 10,000 files in one folder).
Each file is described in [What gets published](product-image-gallery.md#52-the-files-of-the-export).

## The dataset card

The `README.md` is the card of the dataset: the Hub shows it as the front page of the repository. It starts with a header the Hub
reads, with the license (its id in lower case), the name of the gallery (`pretty_name`), its size category (`n<1K` for fewer than a thousand
images) and two fixed tags, `wildlife` and `images` (the `keywords` of the gallery are not written there: they go to Zenodo and B2SHARE); the [description](product-image-gallery.md#51-the-description) follows. The
header is only written for Hugging Face Hub: Zenodo and B2SHARE get the same README without it.

## References

- Hugging Face, [Dataset cards](https://huggingface.co/docs/hub/datasets-cards) — the front page of a dataset repository and the
  header the Hub reads.
- Hugging Face, [Repository limits and recommendations](https://huggingface.co/docs/hub/repositories-recommendations) — the number
  of files in a folder.

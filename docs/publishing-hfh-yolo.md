# Hugging Face Hub — AI Dataset

This publishes what's described in AI Dataset's
[What gets published](product-yolo.md#5-what-gets-published) — its common description,
the dataset itself, and the generated documentation — to
[Hugging Face Hub](publishing-hfh.md). Here's exactly what ends up stored there.

---

## What gets stored

Regardless of publishing mode, the repository ends up with `data.yaml`, the whole `images/` and `labels/` tree as
individual files (preserving the split folders), `additional_info/`, and the generated documentation. A YOLO
dataset has no media-reference column pointing anywhere — the images are simply part of the repository itself, and
there is no mirror or link choice. Hugging Face Hub keeps folders, so the dataset is loose and the documents live in
`documentation/`. This is the export of the example `ultralytics/extras`:

```
hfh-out/
├── data.yaml
├── images/<split>/…          ← the images, and a metadata.jsonl per split with each image's boxes and classes
├── labels/<split>/…
├── additional_info/…
├── documentation/            ← methodology, annotation_guidelines, data_dictionary, quality_report, dataset_metadata.json
├── README.md
├── CITATION.cff
├── LICENSE
├── checksums-sha256.txt
└── hfh-viewer-files.json     ← bookkeeping: names the files added only for the Hub's viewer; it is not uploaded
```

The `metadata.jsonl` files are what lets the Hub show each image with its boxes (`bbox` and `categories`). They are
written for the export and are not part of your dataset. Each file is described in
[What gets published](product-yolo.md#52-the-files-of-the-export).

!!! note "Very large splits"
    Hugging Face Hub accepts at most 10,000 files per folder. A split over that limit is spread, on Hugging Face Hub
    only, over hash-named subfolders (`images/train/3f/img.jpg`, with its label at `labels/train/3f/img.txt`) — still
    valid YOLO, since trainers look for images recursively. Your own dataset, the zips and the local output folders
    keep the original layout.

## References

- Hugging Face, [Object detection datasets](https://huggingface.co/docs/datasets/object_detection) — the `metadata.jsonl`
  with `bbox` and `categories` read by the dataset viewer.
- Hugging Face, [Repository limits and recommendations](https://huggingface.co/docs/hub/repositories-recommendations) — files per folder.

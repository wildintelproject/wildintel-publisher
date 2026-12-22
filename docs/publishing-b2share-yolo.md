# B2SHARE (EUDAT) — AI Dataset

This publishes what's described in AI Dataset's
[What gets published](product-yolo.md#5-what-gets-published) — its common description,
the dataset itself, and the generated documentation — to
[B2SHARE](publishing-b2share.md). Here's exactly what ends up stored there.

---

## What gets stored

The record carries the dataset as one zip, the generated documentation (`README.md`, `LICENSE`, `CITATION.cff`,
`checksums-sha256.txt`) and the documents that describe the dataset (see [the files of the
export](product-yolo.md#52-the-files-of-the-export)). Two files of the export folder, `metadata.json` and
`yolo-source.json`, stay there and are not uploaded. Once the upload is done, the folder also gets a local
`b2share_record.json`, a note of what was published.

B2SHARE only hosts files, not folders, so it gets the same layout as [Zenodo](publishing-zenodo-yolo.md#what-gets-stored):
the dataset in a single `yolo.zip` and the documents loose beside the README. The zip is also what keeps a dataset
with more than a handful of images under B2SHARE's 100-files-per-record cap, the same reason it bundles Camtrap DP's
images too.

This is the export of the example `ultralytics/extras`:

```
b2share-out/
├── yolo.zip                  ← data.yaml, images/, labels/ and additional_info/, with the dataset's own layout
├── yolo-source.json          ← bookkeeping (where your dataset's folder is); it is not uploaded or listed in the checksums
├── metadata.json             ← bookkeeping too: the description, which stays in the folder
├── README.md
├── CITATION.cff
├── LICENSE
├── checksums-sha256.txt
├── methodology.md            ← only if there is something for it
├── annotation_guidelines.md  ← only if there is an annotation
├── data_dictionary.md
├── quality_report.md
└── dataset_metadata.json
```

The images are always part of the record, inside `yolo.zip`: a YOLO dataset's images are already local and have
nowhere else to point at, so there is no mirror or link choice. Each file is described in
[What gets published](product-yolo.md#52-the-files-of-the-export).

## References

- [B2SHARE (EUDAT)](https://b2share.eudat.eu/) — the service and its record limits.

# B2SHARE (EUDAT) — AI Dataset

This publishes what's described in AI Dataset's
[What gets published](product-yolo.md#5-what-gets-published) — its common description,
the dataset itself, and the generated documentation — to
[B2SHARE](publishing-b2share.md). Here's exactly what ends up stored there.

---

## What gets stored

The record always carries the common description (`metadata.json`), the generated
documentation (`README.md`, `LICENSE`, `CITATION.cff`, `checksums-sha256.txt`), and,
once uploaded, a local `b2share_record.json`.

B2SHARE only hosts files, not folders, so it gets the same layout as [Zenodo](publishing-zenodo-yolo.md#what-gets-stored):
the dataset in a single `yolo.zip` and the documents loose beside the README. The zip is also what keeps a dataset
with more than a handful of images under B2SHARE's 100-files-per-record cap, the same reason it bundles Camtrap DP's
images too.

The images are always part of the record, inside `yolo.zip`: a YOLO dataset's images are already local and have
nowhere else to point at, so there is no mirror or link choice. Each file is described in
[What gets published](product-yolo.md#52-the-files-of-the-export).

## References

- [B2SHARE (EUDAT)](https://b2share.eudat.eu/) — the service and its record limits.

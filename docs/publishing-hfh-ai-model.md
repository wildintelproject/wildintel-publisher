# Hugging Face Hub — AI Model

This publishes what's described in AI Model's
[What gets published](product-ai-model.md#5-what-gets-published) — its common description, the model itself, and the
generated documentation — to [Hugging Face Hub](publishing-hfh.md). Here's exactly what ends up stored there.

---

## What gets stored

The repository is a **model** repository (its address is `huggingface.co/<user>/<name>`, with no `datasets/` in it). It ends with
`model.yaml`, `weights/` and `additional_info/` as individual files, and the generated documentation. The weights are simply part of the
repository, so there is no mirror or link choice. Hugging Face Hub keeps folders, so the model is loose and the documents live
in `documentation/`. This is the export of the example `examples/ai_model/full`:

```text
hfh-out/
├── model.yaml
├── weights/
│   ├── shapes.onnx
│   └── shapes.pt
├── additional_info/
│   └── results.csv
├── documentation/
│   ├── model_card.md
│   ├── evaluation_report.md     ← only if there are metrics or an evaluation
│   ├── reproducibility.md       ← only if there is a training, a usage or a base model
│   ├── inference.md             ← only if there is an inference section or an example
│   └── model_metadata.json
├── README.md
├── CITATION.cff
├── LICENSE
├── checksums-sha256.txt
└── metadata.json                ← bookkeeping: the description, which stays in the folder and is not uploaded
```

Each file is described in [What gets published](product-ai-model.md#52-the-files-of-the-export).

## The model card

The `README.md` is the card of the model: the Hub shows it as the front page of the repository. It starts with a header the Hub
reads, with the license (its id in lower case), the name of the model and, if there are keywords, its tags; the
[description](product-ai-model.md#51-the-description) follows. The header is only written for Hugging Face Hub: Zenodo and
B2SHARE get the same README without it.

## References

- Hugging Face, [Model cards](https://huggingface.co/docs/hub/model-cards) — the front page of a model repository and the header the Hub reads.
